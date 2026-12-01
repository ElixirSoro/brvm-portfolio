"""Journal des recommandations : évaluation nette de frais et de dividendes, cycle de vie, cloisonnement."""

from datetime import date

import pandas as pd
import pytest

from brvm import auth, config, db, recos

GRID = dict(config.DEFAULT_FEES)
DAYS = pd.to_datetime(["2026-06-01", "2026-06-02", "2026-06-03", "2026-06-10", "2026-06-30"])
PANEL = pd.DataFrame({"AAA": [1000, 1005, 1010, 1100, 1100], "BBB": [2000, 1900, 1850, 1800, 1800]}, index=DAYS, dtype=float)
NO_DIV = pd.DataFrame(columns=["ticker", "ex_date", "net"])


def _recos(rows: list[dict]) -> pd.DataFrame:
    """Recommandations minimales au format de la table."""
    base = {"quantity": None, "ref_price": None, "horizon": 10, "mode": recos.REAL}
    return pd.DataFrame([{**base, **r} for r in rows])


def test_buy_counts_fees_both_ways():
    r = _recos([{"date": "2026-06-01", "action": recos.BUY, "ticker": "AAA", "quantity": 100, "ref_price": 1000}])
    ev = recos.evaluate(r, PANEL, NO_DIV, date(2026, 7, 1), GRID).iloc[0]
    assert ev["eval_price"] == 1100 and ev["verdict"] == recos.WON
    assert 0.03 < ev["result"] < 0.10  # +10 % de cours, moins un aller-retour de frais (courtage minimum compris)


def test_small_rise_is_eaten_by_fees():
    r = _recos([{"date": "2026-06-01", "action": recos.BUY, "ticker": "AAA", "quantity": 10, "ref_price": 1000, "horizon": 2}])
    ev = recos.evaluate(r, PANEL, NO_DIV, date(2026, 7, 1), GRID).iloc[0]
    assert ev["eval_price"] == 1010 and ev["result"] < 0 and ev["verdict"] == recos.LOST


def test_sell_scores_the_avoided_fall_net_of_dividends():
    divs = pd.DataFrame({"ticker": ["BBB"], "ex_date": ["2026-06-03"], "net": [100.0]})
    r = _recos([{"date": "2026-06-01", "action": recos.SELL, "ticker": "BBB", "ref_price": 2000}])
    ev = recos.evaluate(r, PANEL, divs, date(2026, 7, 1), GRID).iloc[0]
    assert ev["dividends"] == 100 and ev["result"] == pytest.approx(-((1800 + 100) / 2000 - 1))


def test_open_waiting_and_missing_reference():
    r = _recos([
        {"date": "2026-06-02", "action": recos.HOLD, "ticker": "AAA", "horizon": 30},
        {"date": "2026-06-30", "action": recos.BUY, "ticker": "AAA"},
        {"date": "2026-06-01", "action": recos.BUY, "ticker": "ZZZ"},
    ])  # fmt: skip
    ev = recos.evaluate(r, PANEL, NO_DIV, date(2026, 6, 15), GRID)
    assert ev.loc[0, "verdict"] == recos.OPEN and ev.loc[0, "result"] == pytest.approx(1100 / 1005 - 1)
    assert list(ev.loc[1:, "verdict"]) == [recos.WAITING, recos.WAITING]
    s = recos.summary(ev)
    assert s["n"] == 3 and s["closed"] == 0 and s["open"] == 1 and s["win_rate"] is None


@pytest.fixture
def owner():
    """Propriétaire de test, nettoyé avant et après."""

    def clean() -> None:
        db.execute("DELETE FROM recommendations WHERE owner IN (?, ?)", ("u-recos", "u-autre"))

    clean()
    auth.set_owner("u-recos")
    yield auth.set_owner
    clean()
    auth.set_owner(auth.LOCAL_OWNER)


def test_lifecycle_and_isolation(owner):
    rid = recos.add(recos.Reco("2026-06-02", recos.BUY, " onatel ", "Dividende annoncé", mode=recos.CONTEST, quantity=10))
    mine = recos.list_all()
    assert list(mine["ticker"]) == ["ONATEL"] and mine.iloc[0]["status"] == recos.PROPOSED
    assert recos.list_all(recos.REAL).empty and len(recos.list_all(recos.CONTEST)) == 1
    recos.set_status(rid, recos.DONE)
    assert recos.list_all().iloc[0]["status"] == recos.DONE
    owner("u-autre")
    with pytest.raises(PermissionError):
        recos.set_status(rid, recos.IGNORED)
    assert recos.list_all().empty
    owner("u-recos")
    recos.remove(rid)
    assert recos.list_all().empty


@pytest.mark.parametrize(
    "bad",
    [
        recos.Reco("2026-13-01", recos.BUY, "AAA", "x"),
        recos.Reco("2026-06-01", "PARIER", "AAA", "x"),
        recos.Reco("2026-06-01", recos.BUY, "AAA", "x", horizon=0),
        recos.Reco("2026-06-01", recos.BUY, "AAA", "  "),
        recos.Reco("2026-06-01", recos.BUY, "AAA", "x", ref_price=0),
    ],
)
def test_invalid_recommendations_are_refused(owner, bad):
    with pytest.raises(ValueError):
        recos.add(bad)
