// Calculs purs du connecteur Mr investor : positions, liquidités, frais d'un ordre.
// Contrat : fonctions sans accès réseau ni base, testées par calculs_test.ts.

export type Operation = {
  date: string
  type: string
  ticker: string | null
  quantity: number | null
  net: number | null
}

export type Ligne = {
  ticker: string
  quantite: number
  prix_de_revient: number
  cours: number | null
  valeur: number | null
  poids: number | null
}

const ENTREES = new Set(['DEPOT', 'VENTE', 'DIVIDENDE', 'COUPON'])
const SORTIES = new Set(['RETRAIT', 'ACHAT', 'FRAIS'])
export const MAX_OPERATIONS = 10_000

/** Liquidités : entrées nettes (dépôts, ventes, dividendes, coupons) moins sorties nettes (retraits, achats, frais). */
export function liquidites(ops: Operation[]): number {
  if (ops.length > MAX_OPERATIONS) throw new Error(`${MAX_OPERATIONS} opérations au plus`)
  let cash = 0
  for (const op of ops) {
    const net = Number(op.net ?? 0)
    if (ENTREES.has(op.type)) cash += net
    else if (SORTIES.has(op.type)) cash -= net
  }
  return cash
}

/** Lignes détenues au prix de revient moyen (frais d'achat compris), valorisées au dernier cours connu. */
export function positions(ops: Operation[], cours: Record<string, number>): { lignes: Ligne[]; liquidites: number; total: number } {
  if (ops.length > MAX_OPERATIONS) throw new Error(`${MAX_OPERATIONS} opérations au plus`)
  const qte = new Map<string, number>()
  const cout = new Map<string, number>()
  for (const op of [...ops].sort((a, b) => a.date.localeCompare(b.date))) {
    if (!op.ticker || (op.type !== 'ACHAT' && op.type !== 'VENTE')) continue
    const q = Number(op.quantity ?? 0)
    const avant = qte.get(op.ticker) ?? 0
    if (op.type === 'ACHAT') {
      qte.set(op.ticker, avant + q)
      cout.set(op.ticker, (cout.get(op.ticker) ?? 0) + Number(op.net ?? 0))
    } else if (avant > 0) {
      const part = Math.min(q / avant, 1)
      cout.set(op.ticker, (cout.get(op.ticker) ?? 0) * (1 - part))
      qte.set(op.ticker, avant - Math.min(q, avant))
    }
  }
  const cash = liquidites(ops)
  const brutes = [...qte.entries()].filter(([, q]) => q > 1e-9).map(([t, q]) => {
    const c = cours[t] ?? null
    return { ticker: t, quantite: q, prix_de_revient: (cout.get(t) ?? 0) / q, cours: c, valeur: c === null ? null : c * q, poids: null }
  })
  const total = cash + brutes.reduce((s, l) => s + (l.valeur ?? 0), 0)
  const lignes = brutes
    .map((l) => ({ ...l, poids: l.valeur === null || total <= 0 ? null : l.valeur / total }))
    .sort((a, b) => (b.valeur ?? 0) - (a.valeur ?? 0))
  return { lignes, liquidites: cash, total }
}

export const GRILLE = { courtage_pct: 1.0, courtage_min: 2000, tva_courtage_pct: 18, brvm_pct: 0.15, dcbr_pct: 0.1, amf_pct: 0.1 }

/** Frais d'un ordre d'achat ou de vente d'un montant brut (quantité x cours), grille par défaut de l'application. */
export function fraisOrdre(brut: number, g = GRILLE): number {
  if (!Number.isFinite(brut) || brut < 0) throw new Error(`montant brut invalide : ${brut}`)
  if (brut === 0) return 0
  const courtage = Math.max((brut * g.courtage_pct) / 100, g.courtage_min)
  return courtage * (1 + g.tva_courtage_pct / 100) + (brut * (g.brvm_pct + g.dcbr_pct + g.amf_pct)) / 100
}
