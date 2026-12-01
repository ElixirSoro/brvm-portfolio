import { deepStrictEqual as assertEquals, ok, throws as assertThrows } from 'node:assert/strict'

/** Égalité à une tolérance près (les montants en francs sont des nombres à virgule). */
function assertAlmostEquals(a: number, b: number, eps: number): void {
  ok(Math.abs(a - b) <= eps, `${a} ≠ ${b} (tolérance ${eps})`)
}
import { fraisOrdre, liquidites, positions } from './calculs.ts'

const OPS = [
  { date: '2026-11-01', type: 'DEPOT', ticker: null, quantity: 0, net: 500_000 },
  { date: '2026-11-02', type: 'ACHAT', ticker: 'SNTS', quantity: 10, net: 42_500 },
  { date: '2026-11-03', type: 'ACHAT', ticker: 'SNTS', quantity: 10, net: 45_500 },
  { date: '2026-11-10', type: 'VENTE', ticker: 'SNTS', quantity: 5, net: 20_000 },
  { date: '2026-11-15', type: 'DIVIDENDE', ticker: 'SNTS', quantity: 0, net: 1_000 },
]

Deno.test('liquidités : entrées moins sorties', () => {
  assertEquals(liquidites(OPS), 500_000 - 42_500 - 45_500 + 20_000 + 1_000)
})

Deno.test('positions au prix de revient moyen et poids', () => {
  const p = positions(OPS, { SNTS: 4_000 })
  assertEquals(p.lignes.length, 1)
  const l = p.lignes[0]
  assertEquals(l.quantite, 15)
  assertAlmostEquals(l.prix_de_revient, 88_000 / 20, 1e-9) // la vente garde le prix de revient moyen
  assertEquals(l.valeur, 60_000)
  assertAlmostEquals(p.total, 433_000 + 60_000, 1e-6)
  assertAlmostEquals(l.poids ?? 0, 60_000 / p.total, 1e-12)
})

Deno.test('cours inconnu : ligne sans valeur', () => {
  const p = positions(OPS, {})
  assertEquals(p.lignes[0].valeur, null)
  assertEquals(p.lignes[0].poids, null)
})

Deno.test('frais : courtage minimum et commissions', () => {
  assertAlmostEquals(fraisOrdre(100_000), 2_000 * 1.18 + 350, 1e-9)
  assertAlmostEquals(fraisOrdre(1_000_000), 10_000 * 1.18 + 3_500, 1e-9)
  assertEquals(fraisOrdre(0), 0)
  assertThrows(() => fraisOrdre(-1))
})
