"""Journal des recommandations de l'analyste : enregistrement, suivi et évaluation a posteriori.

Contrat
- Une recommandation appartient au propriétaire courant (auth.owner()). Claude l'écrit par le connecteur Supabase
  (INSERT dans `recommendations`) ou l'application par add() ; seul le propriétaire en change le statut.
- Actions : ACHAT, VENTE, CONSERVER. Modes : « reel » (argent réel) et « concours » (portefeuille virtuel).
- evaluate() est une fonction pure : recommandations, cours ajustés, dividendes nets, grille de frais et date du jour
  → résultat net de chaque recommandation, à son échéance (date + horizon) ou au dernier cours si elle court encore.
  ACHAT : rendement d'un aller-retour (frais d'achat et de revente déduits), dividendes détachés compris.
  VENTE : ce que la vente a évité (> 0) ou fait manquer (< 0), dividendes compris ; les frais de vente ne comptent pas
  (ils auraient été payés tôt ou tard).
  CONSERVER : rendement du titre, dividendes compris, sans frais.
- Erreurs : ValueError si la saisie est invalide, PermissionError si la recommandation n'est pas au propriétaire.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

import pandas as pd

from . import auth, db, fees

BUY, SELL, HOLD = "ACHAT", "VENTE", "CONSERVER"
ACTIONS = {BUY: "Acheter", SELL: "Vendre", HOLD: "Conserver"}
REAL, CONTEST = "reel", "concours"
MODES = {REAL: "Argent réel", CONTEST: "Concours"}
PROPOSED, DONE, IGNORED = "proposee", "executee", "ignoree"
STATUSES = {PROPOSED: "Proposée", DONE: "Exécutée", IGNORED: "Ignorée"}
WON, LOST, OPEN, WAITING = "gagnante", "perdante", "en cours", "en attente"
MAX_HORIZON, MAX_TEXT, MAX_TICKER = 365, 2000, 12
MAX_RECOS = 2000
NOMINAL_ORDER = 1_000_000.0  # montant supposé pour les frais quand ni quantité ni montant ne sont donnés
OUT_COLS = ("eval_date", "eval_price", "dividends", "result", "state", "verdict")


@dataclass(frozen=True)
class Reco:
    """Une recommandation : jour de la décision, titre, ordre proposé, raison et sources."""

    day: str
    action: str
    ticker: str
    rationale: str
    mode: str = REAL
    quantity: float | None = None
    ref_price: float | None = None
    horizon: int = 20
    sources: str = ""
    portfolio_id: int | None = None
    author: str = "Claude"


def _check(r: Reco) -> None:
    """ValueError si la recommandation est incomplète ou incohérente."""
    try:
        date.fromisoformat(r.day)
    except ValueError as e:
        raise ValueError(f"date invalide : {r.day}") from e
    if r.action not in ACTIONS or r.mode not in MODES:
        raise ValueError(f"action ({r.action}) ou mode ({r.mode}) inconnu")
    if not r.ticker.strip() or len(r.ticker.strip()) > MAX_TICKER:
        raise ValueError(f"code valeur invalide : {r.ticker!r}")
    if not 1 <= r.horizon <= MAX_HORIZON:
        raise ValueError(f"horizon entre 1 et {MAX_HORIZON} jours (reçu {r.horizon})")
    if (r.quantity is not None and r.quantity < 0) or (r.ref_price is not None and r.ref_price <= 0):
        raise ValueError("quantité positive et cours de référence strictement positif attendus")
    if not r.rationale.strip() or len(r.rationale) > MAX_TEXT or len(r.sources) > MAX_TEXT:
        raise ValueError(f"raison obligatoire ; raison et sources limitées à {MAX_TEXT} caractères")


def add(r: Reco) -> int:
    """Enregistre une recommandation « proposée » pour le propriétaire courant ; renvoie son identifiant."""
    _check(r)
    return db.execute(
        "INSERT INTO recommendations (owner, portfolio_id, date, mode, action, ticker, quantity, ref_price, horizon, "
        "rationale, sources, author, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (auth.owner(), r.portfolio_id, r.day, r.mode, r.action, r.ticker.strip().upper(), r.quantity, r.ref_price,
         r.horizon, r.rationale.strip(), r.sources.strip(), r.author.strip() or "Claude", PROPOSED),
    )  # fmt: skip


def list_all(mode: str | None = None) -> pd.DataFrame:
    """Recommandations du propriétaire courant, les plus récentes d'abord (un mode, ou tous si None)."""
    if mode is not None and mode not in MODES:
        raise ValueError(f"mode inconnu : {mode}")
    q, params = "SELECT * FROM recommendations WHERE owner = ?", [auth.owner()]
    if mode:
        q, params = q + " AND mode = ?", [*params, mode]
    return db.df(q + " ORDER BY date DESC, id DESC", tuple(params)).head(MAX_RECOS)


def _check_owner(reco_id: int) -> None:
    """PermissionError si la recommandation n'existe pas ou n'est pas au propriétaire courant."""
    if db.df("SELECT 1 FROM recommendations WHERE id = ? AND owner = ?", (reco_id, auth.owner())).empty:
        raise PermissionError(f"recommandation {reco_id} introuvable dans ton compte")


def set_status(reco_id: int, status: str) -> None:
    """Marque une recommandation comme proposée, exécutée ou ignorée."""
    if status not in STATUSES:
        raise ValueError(f"statut inconnu : {status}")
    _check_owner(reco_id)
    db.execute("UPDATE recommendations SET status = ? WHERE id = ?", (status, reco_id))


def remove(reco_id: int) -> None:
    """Supprime une recommandation."""
    _check_owner(reco_id)
    db.execute("DELETE FROM recommendations WHERE id = ?", (reco_id,))


def _result(row: pd.Series, ref: float, price: float, divs: float, grid: dict[str, Any]) -> float:
    """Résultat net d'une recommandation entre le cours de référence et le cours d'évaluation."""
    gross_return = (price + divs) / ref - 1
    if row["action"] == SELL:
        return -gross_return
    if row["action"] == HOLD:
        return gross_return
    qty = row["quantity"] if pd.notna(row["quantity"]) and row["quantity"] > 0 else NOMINAL_ORDER / ref
    buy = fees.order_fees(qty * ref, grid).rate
    sell = fees.order_fees(qty * price, grid).rate
    return (price * (1 - sell) + divs) / (ref * (1 + buy)) - 1


def _one(row: pd.Series, panel: pd.DataFrame, dividends: pd.DataFrame, today: date, grid: dict[str, Any]) -> dict[str, Any]:
    """Évaluation d'une recommandation (colonnes OUT_COLS)."""
    start = pd.Timestamp(row["date"])
    due = start + timedelta(days=int(row["horizon"]))
    at = min(due, pd.Timestamp(today))
    state = OPEN if pd.Timestamp(today) < due else "échue"
    s = panel[row["ticker"]].dropna() if row["ticker"] in panel.columns else pd.Series(dtype=float, index=pd.DatetimeIndex([]))
    ref = float(row["ref_price"]) if pd.notna(row["ref_price"]) else None
    if ref is None and not s[s.index <= start].empty:
        ref = float(s[s.index <= start].iloc[-1])
    after = s[(s.index > start) & (s.index <= at)]
    if ref is None or after.empty:
        return dict(zip(OUT_COLS, (None, None, 0.0, None, state, WAITING), strict=True))
    d = dividends[(dividends["ticker"] == row["ticker"]) & (pd.to_datetime(dividends["ex_date"]) > start)]
    divs = float(d[pd.to_datetime(d["ex_date"]) <= after.index[-1]]["net"].sum())
    price = float(after.iloc[-1])
    res = _result(row, ref, price, divs, grid)
    verdict = OPEN if state == OPEN else (WON if res > 0 else LOST)
    return dict(zip(OUT_COLS, (after.index[-1].date(), price, divs, res, state, verdict), strict=True))


def evaluate(
    recos: pd.DataFrame, panel: pd.DataFrame, dividends: pd.DataFrame, today: date, grid: dict[str, Any]
) -> pd.DataFrame:
    """Ajoute aux recommandations leur évaluation (colonnes OUT_COLS).

    panel : cours de clôture ajustés (dates en index, tickers en colonnes) ; dividends : ticker, ex_date, net.
    """
    if recos.empty:
        return recos.assign(**{c: pd.Series(dtype=object) for c in OUT_COLS})
    if len(recos) > MAX_RECOS:
        raise ValueError(f"{MAX_RECOS} recommandations au plus à évaluer")
    divs = dividends if not dividends.empty else pd.DataFrame(columns=["ticker", "ex_date", "net"])
    rows = [_one(r, panel, divs, today, grid) for _, r in recos.iterrows()]
    return pd.concat([recos.reset_index(drop=True), pd.DataFrame(rows, columns=list(OUT_COLS))], axis=1)


def summary(evaluated: pd.DataFrame) -> dict[str, Any]:
    """Bilan : nombre, échues, gagnantes, taux de réussite et résultat moyen des recommandations échues."""
    if evaluated.empty:
        return {"n": 0, "closed": 0, "won": 0, "win_rate": None, "mean": None, "open": 0}
    closed = evaluated[evaluated["verdict"].isin([WON, LOST])]
    won = int((closed["verdict"] == WON).sum())
    return {
        "n": len(evaluated),
        "closed": len(closed),
        "won": won,
        "win_rate": won / len(closed) if len(closed) else None,
        "mean": float(closed["result"].astype(float).mean()) if len(closed) else None,
        "open": int((evaluated["verdict"] == OPEN).sum()),
    }
