// Connecteur MCP « Mr investor » : chaque utilisateur se connecte avec son compte (OAuth Supabase Auth) ;
// les outils passent par un client Supabase limité à cet utilisateur (règles RLS de la base).
// Contrat : lecture des données de marché communes et des données personnelles du seul utilisateur connecté ;
// écritures limitées au journal de recommandations, aux opérations et à la note du jour de cet utilisateur.

import { createMcpHandler, McpServer } from '@modelcontextprotocol/server'
import { pipeline } from '@supabase/middleware'
import { withOAuthProtectedResource, withSupabase } from '@supabase/server'
import { z } from 'zod'

import { fraisOrdre, type Operation, positions } from './calculs.ts'
import { ANALYSE, INSTRUCTIONS } from './consignes.ts'

// deno-lint-ignore no-explicit-any
type Client = any

const VERSION = '1.0.0'
const MAX_TEXTE = 120_000 // caractères renvoyés au plus par outil
const JOUR = /^\d{4}-\d{2}-\d{2}$/
const date = z.string().regex(JOUR, 'date au format AAAA-MM-JJ')
const ticker = z.string().trim().toUpperCase().min(2).max(12)
const LECTURE = { readOnlyHint: true, openWorldHint: false }
const ECRITURE = { readOnlyHint: false, destructiveHint: false, openWorldHint: false }

/** Réponse d'outil : JSON lisible, tronqué au-delà de MAX_TEXTE caractères. */
function sortie(data: unknown) {
  let text = JSON.stringify(data, null, 1)
  if (text.length > MAX_TEXTE) text = text.slice(0, MAX_TEXTE) + '\n… (tronqué : réduis la période ou le nombre de titres)'
  return { content: [{ type: 'text' as const, text }] }
}

/** Résultat d'une requête Supabase, ou erreur lisible. */
function lignes<T>(r: { data: T | null; error: { message: string } | null }): T {
  if (r.error) throw new Error(r.error.message)
  return r.data as T
}

/** Date du jour moins `jours` jours, au format AAAA-MM-JJ. */
function ilYa(jours: number): string {
  return new Date(Date.now() - jours * 86_400_000).toISOString().slice(0, 10)
}

/** Dernier cours de clôture connu de chaque titre (60 derniers jours). */
async function derniersCours(db: Client, tickers: string[]): Promise<Record<string, number>> {
  if (tickers.length === 0) return {}
  const rows = lignes<{ ticker: string; date: string; close: number }[]>(
    await db.from('prices').select('ticker, date, close').in('ticker', tickers).gte('date', ilYa(60)).order('date', { ascending: false })
      .limit(5000),
  )
  const out: Record<string, number> = {}
  for (const r of rows) if (!(r.ticker in out) && r.close > 0) out[r.ticker] = r.close
  return out
}

/** Vérifie que le portefeuille appartient à l'utilisateur (la règle RLS ne renvoie que les siens). */
async function portefeuille(db: Client, id: number): Promise<{ id: number; name: string; note: string | null }> {
  const rows = lignes<{ id: number; name: string; note: string | null }[]>(
    await db.from('portfolios').select('id, name, note').eq('id', id),
  )
  if (rows.length !== 1) throw new Error(`portefeuille ${id} introuvable dans ton compte`)
  return rows[0]
}

/** Serveur MCP d'une requête, lié au client Supabase de l'utilisateur connecté. */
function serveur(db: Client, uid: string, email: string): McpServer {
  const s = new McpServer({ name: 'mr-investor', version: VERSION }, { instructions: INSTRUCTIONS })

  s.registerPrompt('analyse', { title: 'Analyser mon portefeuille', description: "Analyse complète et plan d'ordres sourcé" }, () => ({
    messages: [{ role: 'user' as const, content: { type: 'text' as const, text: ANALYSE } }],
  }))

  s.registerTool(
    'qui_suis_je',
    { description: 'Compte Mr investor connecté.', inputSchema: z.object({}), annotations: LECTURE },
    () => sortie({ id: uid, email }),
  )

  s.registerTool(
    'mes_portefeuilles',
    {
      description:
        'Mes portefeuilles avec lignes détenues (quantité, prix de revient moyen frais compris, dernier cours, valeur, poids), liquidités et valeur totale. Mode « concours » si la note du portefeuille contient ce mot.',
      inputSchema: z.object({}),
      annotations: LECTURE,
    },
    async () => {
      const ports = lignes<{ id: number; name: string; note: string | null }[]>(
        await db.from('portfolios').select('id, name, note').order('id'),
      )
      const ids = ports.map((p) => p.id)
      const ops = ids.length
        ? lignes<(Operation & { portfolio_id: number })[]>(
          await db.from('transactions').select('portfolio_id, date, type, ticker, quantity, net').in('portfolio_id', ids).limit(10_000),
        )
        : []
      const tickers = [...new Set(ops.map((o) => o.ticker).filter((t): t is string => !!t))]
      const cours = await derniersCours(db, tickers)
      const secs = tickers.length
        ? lignes<{ ticker: string; name: string; sector: string }[]>(
          await db.from('securities').select('ticker, name, sector').in('ticker', tickers),
        )
        : []
      const nom = Object.fromEntries(secs.map((x) => [x.ticker, x]))
      return sortie(ports.map((p) => {
        const r = positions(ops.filter((o) => o.portfolio_id === p.id), cours)
        return {
          ...p,
          mode: (p.note ?? '').toLowerCase().includes('concours') ? 'concours' : 'reel',
          valeur_totale: Math.round(r.total),
          liquidites: Math.round(r.liquidites),
          lignes: r.lignes.map((l) => ({ ...l, nom: nom[l.ticker]?.name ?? null, secteur: nom[l.ticker]?.sector ?? null })),
        }
      }))
    },
  )

  s.registerTool(
    'operations',
    {
      description: "Opérations d'un de mes portefeuilles (dépôts, achats, ventes, dividendes, frais).",
      inputSchema: z.object({ portefeuille_id: z.number().int(), depuis: date.optional() }),
      annotations: LECTURE,
    },
    async ({ portefeuille_id, depuis }) => {
      await portefeuille(db, portefeuille_id)
      let q = db.from('transactions').select('id, date, type, ticker, quantity, price, gross, fees, net, note').eq(
        'portfolio_id',
        portefeuille_id,
      )
      if (depuis) q = q.gte('date', depuis)
      return sortie(lignes(await q.order('date').order('id').limit(2000)))
    },
  )

  s.registerTool(
    'cours',
    {
      description:
        'Cours quotidiens (clôture, volume) de 1 à 30 titres ou indices (BRVMC, BRVM30) sur une période, et valeur moyenne échangée par jour sur la période.',
      inputSchema: z.object({ tickers: z.array(ticker).min(1).max(30), depuis: date, jusqu_a: date.optional() }),
      annotations: LECTURE,
    },
    async ({ tickers, depuis, jusqu_a }) => {
      let q = db.from('prices').select('ticker, date, close, volume').in('ticker', tickers).gte('date', depuis)
      if (jusqu_a) q = q.lte('date', jusqu_a)
      const rows = lignes<{ ticker: string; date: string; close: number; volume: number | null }[]>(
        await q.order('ticker').order('date').limit(8000),
      )
      const moy: Record<string, number> = {}
      for (const t of tickers) {
        const r = rows.filter((x) => x.ticker === t && x.volume !== null)
        moy[t] = r.length ? Math.round(r.reduce((s2, x) => s2 + x.close * (x.volume ?? 0), 0) / r.length) : 0
      }
      return sortie({ valeur_moyenne_echangee_par_jour: moy, cours: rows })
    },
  )

  s.registerTool(
    'bulletin_officiel',
    {
      description:
        "Bulletin officiel de la cote d'une séance (la dernière par défaut) : cours, variations, PER, rendement net, dernier dividende, suspension ; et indicateurs du marché (indices, PER moyen).",
      inputSchema: z.object({ date: date.optional(), tickers: z.array(ticker).max(60).optional() }),
      annotations: LECTURE,
    },
    async (a) => {
      const jour = a.date ??
        lignes<{ date: string }[]>(await db.from('boc_quotes').select('date').order('date', { ascending: false }).limit(1))[0]?.date
      if (!jour) return sortie({ message: 'aucun bulletin en base' })
      let q = db.from('boc_quotes').select(
        'ticker, close, change, change_ytd, volume, value, per, yield_net, div_net, div_date, suspended, sector',
      ).eq('date', jour)
      if (a.tickers?.length) q = q.in('ticker', a.tickers)
      const marche = lignes<unknown[]>(
        await db.from('boc_market').select('*').lte('date', jour).order('date', { ascending: false }).limit(1),
      )
      return sortie({ date: jour, marche: marche[0] ?? null, valeurs: lignes(await q.order('ticker')) })
    },
  )

  s.registerTool(
    'agenda',
    {
      description:
        'Agenda des sociétés cotées (assemblées, communiqués, rapports, dividendes annoncés) depuis N jours, et calendrier des dividendes (détachement, paiement, montant ; is_gross = 1 si brut, avant IRVM).',
      inputSchema: z.object({ jours: z.number().int().min(1).max(365).default(15), tickers: z.array(ticker).max(60).optional() }),
      annotations: LECTURE,
    },
    async ({ jours, tickers }) => {
      let ev = db.from('events').select('date, ticker, kind, title, source').gte('date', ilYa(jours))
      let dv = db.from('dividends').select('ticker, ex_date, pay_date, amount, is_gross').gte('ex_date', ilYa(jours))
      if (tickers?.length) {
        ev = ev.in('ticker', tickers)
        dv = dv.in('ticker', tickers)
      }
      return sortie({
        evenements: lignes(await ev.order('date', { ascending: false }).limit(300)),
        dividendes: lignes(await dv.order('ex_date').limit(300)),
      })
    },
  )

  s.registerTool(
    'rapports',
    {
      description: 'Rapports publiés (annuels, semestriels, trimestriels) et grands postes financiers extraits, pour 1 à 20 titres.',
      inputSchema: z.object({ tickers: z.array(ticker).min(1).max(20) }),
      annotations: LECTURE,
    },
    async ({ tickers }) => {
      const rep = lignes(
        await db.from('reports').select('ticker, title, kind, period, published, url').in('ticker', tickers).order('published', {
          ascending: false,
        }).limit(60),
      )
      const fin = lignes(
        await db.from('financials').select('ticker, period, metric, current, previous, confidence').in('ticker', tickers).order('period', {
          ascending: false,
        }).limit(300),
      )
      return sortie({ rapports: rep, chiffres: fin })
    },
  )

  s.registerTool(
    'veille',
    {
      description:
        "Articles de presse collectés depuis N jours, avec les titres auxquels ils sont rattachés et un score de −2 à +2. Les scores viennent de mots-clés et sont souvent bruités : vérifie que l'article parle vraiment de la société.",
      inputSchema: z.object({ jours: z.number().int().min(1).max(30).default(3), ticker: ticker.optional() }),
      annotations: LECTURE,
    },
    async ({ jours, ticker: t }) => {
      let ids: number[] | null = null
      if (t) {
        ids = lignes<{ news_id: number }[]>(await db.from('impacts').select('news_id').eq('ticker', t).limit(500)).map((x) => x.news_id)
      }
      let q = db.from('news').select('id, title, source, published, summary, url').gte('published', ilYa(jours))
      if (ids) q = q.in('id', ids.length ? ids : [-1])
      const news = lignes<{ id: number }[]>(await q.order('published', { ascending: false }).limit(40))
      const imp = news.length
        ? lignes(await db.from('impacts').select('news_id, ticker, score, rationale').in('news_id', news.map((n) => n.id)))
        : []
      return sortie({ articles: news, impacts: imp })
    },
  )

  s.registerTool('valeurs_cotees', {
    description: 'Liste des valeurs cotées : code, nom, pays, secteur.',
    inputSchema: z.object({}),
    annotations: LECTURE,
  }, async () => sortie(lignes(await db.from('securities').select('ticker, name, country, sector').order('ticker'))))

  s.registerTool(
    'objectifs',
    {
      description: "Mes objectifs d'une semaine (repérée par son lundi, AAAA-MM-JJ ; la semaine en cours par défaut).",
      inputSchema: z.object({ semaine: date.optional() }),
      annotations: LECTURE,
    },
    async ({ semaine }) => {
      const d = new Date()
      const lundi = semaine ?? new Date(d.getTime() - ((d.getUTCDay() + 6) % 7) * 86_400_000).toISOString().slice(0, 10)
      return sortie({
        semaine: lundi,
        objectifs: lignes(await db.from('goals').select('id, kind, title, target, unit, status').eq('week', lundi).order('id')),
      })
    },
  )

  s.registerTool(
    'notes_du_jour',
    {
      description: 'Mes dernières notes du jour.',
      inputSchema: z.object({ nombre: z.number().int().min(1).max(30).default(5) }),
      annotations: LECTURE,
    },
    async ({ nombre }) =>
      sortie(lignes(await db.from('daily_notes').select('date, headline, body, source').order('date', { ascending: false }).limit(nombre))),
  )

  s.registerTool(
    'journal',
    {
      description:
        "Mon journal de recommandations (ordres proposés par Claude, cours de référence, statut). Le résultat net à l'échéance se lit dans la page « Journal de l'analyste » de l'application.",
      inputSchema: z.object({ mode: z.enum(['reel', 'concours']).optional(), nombre: z.number().int().min(1).max(200).default(50) }),
      annotations: LECTURE,
    },
    async ({ mode, nombre }) => {
      let q = db.from('recommendations').select(
        'id, portfolio_id, date, mode, action, ticker, quantity, ref_price, horizon, rationale, sources, status',
      )
      if (mode) q = q.eq('mode', mode)
      return sortie(lignes(await q.order('date', { ascending: false }).order('id', { ascending: false }).limit(nombre)))
    },
  )

  s.registerTool(
    'frais_ordre',
    {
      description: "Frais d'un ordre (grille par défaut de l'application) : frais, montant débité à l'achat, montant crédité à la vente.",
      inputSchema: z.object({ quantite: z.number().positive(), cours: z.number().positive() }),
      annotations: LECTURE,
    },
    ({ quantite, cours }) => {
      const brut = quantite * cours
      const f = fraisOrdre(brut)
      return sortie({ brut, frais: Math.round(f), achat_total: Math.round(brut + f), vente_nette: Math.round(brut - f), taux: f / brut })
    },
  )

  const reco = z.object({
    portefeuille_id: z.number().int().optional(),
    action: z.enum(['ACHAT', 'VENTE', 'CONSERVER']),
    ticker,
    quantite: z.number().nonnegative().optional(),
    cours_reference: z.number().positive().describe('dernier cours de clôture connu'),
    horizon_jours: z.number().int().min(1).max(365).default(60),
    mode: z.enum(['reel', 'concours']).default('reel'),
    raison: z.string().trim().min(3).max(2000),
    sources: z.string().max(2000).default(''),
  })
  s.registerTool(
    'enregistrer_recommandations',
    {
      description:
        "Inscrit dans mon journal les ordres d'un plan (1 à 10), avec leur cours de référence, pour évaluer plus tard leur résultat net.",
      inputSchema: z.object({ date, recommandations: z.array(reco).min(1).max(10) }),
      annotations: ECRITURE,
    },
    async ({ date: jour, recommandations }) => {
      for (const r of recommandations) if (r.portefeuille_id !== undefined) await portefeuille(db, r.portefeuille_id)
      const rows = recommandations.map((r) => ({
        owner: uid,
        portfolio_id: r.portefeuille_id ?? null,
        date: jour,
        mode: r.mode,
        action: r.action,
        ticker: r.ticker,
        quantity: r.quantite ?? null,
        ref_price: r.cours_reference,
        horizon: r.horizon_jours,
        rationale: r.raison,
        sources: r.sources,
        author: 'Claude (connecteur)',
        status: 'proposee',
      }))
      return sortie({ enregistrees: lignes(await db.from('recommendations').insert(rows).select('id, ticker, action')) })
    },
  )

  s.registerTool(
    'statut_recommandation',
    {
      description: "Indique si j'ai exécuté ou ignoré une recommandation du journal.",
      inputSchema: z.object({ id: z.number().int(), statut: z.enum(['proposee', 'executee', 'ignoree']) }),
      annotations: ECRITURE,
    },
    async ({ id, statut }) => {
      const r = lignes<unknown[]>(await db.from('recommendations').update({ status: statut }).eq('id', id).select('id, status'))
      if (r.length !== 1) throw new Error(`recommandation ${id} introuvable dans ton compte`)
      return sortie(r[0])
    },
  )

  s.registerTool(
    'ajouter_operation',
    {
      description:
        "Enregistre une opération exécutée dans un de mes portefeuilles. À n'utiliser qu'après confirmation explicite de l'utilisateur (avis d'opéré). Achat/vente : quantité et cours, frais calculés par la grille si absents. Dépôt, retrait, dividende, coupon, frais : montant.",
      inputSchema: z.object({
        portefeuille_id: z.number().int(),
        date,
        type: z.enum(['DEPOT', 'RETRAIT', 'ACHAT', 'VENTE', 'DIVIDENDE', 'COUPON', 'FRAIS']),
        ticker: ticker.optional(),
        quantite: z.number().positive().optional(),
        cours: z.number().positive().optional(),
        montant: z.number().positive().optional(),
        frais: z.number().nonnegative().optional(),
        note: z.string().max(500).default(''),
      }),
      annotations: ECRITURE,
    },
    async (a) => {
      await portefeuille(db, a.portefeuille_id)
      let gross: number, fees: number, net: number
      if (a.type === 'ACHAT' || a.type === 'VENTE') {
        if (!a.ticker || !a.quantite || !a.cours) throw new Error('achat ou vente : titre, quantité et cours obligatoires')
        gross = a.quantite * a.cours
        fees = a.frais ?? fraisOrdre(gross)
        net = a.type === 'ACHAT' ? gross + fees : gross - fees
      } else {
        if (!a.montant) throw new Error('montant obligatoire')
        if ((a.type === 'DIVIDENDE' || a.type === 'COUPON') && !a.ticker) throw new Error('dividende ou coupon : titre obligatoire')
        gross = a.montant
        fees = 0
        net = a.montant
      }
      const row = {
        portfolio_id: a.portefeuille_id,
        date: a.date,
        type: a.type,
        ticker: a.ticker ?? null,
        quantity: a.quantite ?? 0,
        price: a.cours ?? 0,
        gross,
        fees,
        net,
        note: a.note || 'Ajoutée par Claude (connecteur)',
      }
      return sortie({
        enregistree: lignes<unknown[]>(
          await db.from('transactions').insert(row).select('id, date, type, ticker, quantity, price, gross, fees, net'),
        )[0],
      })
    },
  )

  s.registerTool(
    'enregistrer_note_du_jour',
    {
      description: 'Enregistre ma note du jour (une par date ; remplace celle de la même date).',
      inputSchema: z.object({ date, titre: z.string().trim().min(3).max(300), texte: z.string().trim().min(20).max(20_000) }),
      annotations: ECRITURE,
    },
    async ({ date: jour, titre, texte }) => {
      lignes(await db.from('daily_notes').delete().eq('date', jour))
      return sortie(
        lignes<unknown[]>(
          await db.from('daily_notes').insert({ owner: uid, date: jour, headline: titre, body: texte, source: 'Claude' }).select(
            'id, date',
          ),
        )[0],
      )
    },
  )

  return s
}

Deno.serve(
  pipeline([withOAuthProtectedResource(), withSupabase({ auth: 'user' })], (req: Request, contexte: object): Promise<Response> => {
    const ctx = contexte as { supabase: Client; userClaims: { id: string; email?: string } | null }
    const uid = ctx.userClaims?.id
    if (!uid) return Promise.resolve(new Response('Compte requis', { status: 401 }))
    const handler = createMcpHandler(() => serveur(ctx.supabase, uid, ctx.userClaims?.email ?? ''))
    return handler.fetch(req)
  }),
)
