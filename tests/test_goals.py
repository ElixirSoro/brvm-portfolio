"""Objectifs de la semaine et notes quotidiennes : règles de saisie, cloisonnement par propriétaire."""

from datetime import date

import pandas as pd
import pytest

from brvm import auth, db, goals

WEEK = "2026-11-16"  # un lundi


@pytest.fixture
def owner():
    """Propriétaire de test, nettoyé avant et après."""

    def clean() -> None:
        for who in ("u-objectifs", "u-autre"):
            db.execute("DELETE FROM goals WHERE owner = ?", (who,))
            db.execute("DELETE FROM daily_notes WHERE owner = ?", (who,))

    clean()
    auth.set_owner("u-objectifs")
    yield auth.set_owner
    clean()
    auth.set_owner(auth.LOCAL_OWNER)


def test_week_starts_on_monday():
    assert goals.week_start(date(2026, 11, 16)) == WEEK and goals.week_start(date(2026, 11, 22)) == WEEK
    with pytest.raises(ValueError, match="lundi"):
        goals.list_week("2026-11-17")


def test_goals_lifecycle_and_progress(owner):
    a = goals.add(WEEK, "action", "  Verser 20 000 F  ")
    b = goals.add(WEEK, "chiffre", "Valeur du portefeuille", 1_300_000, "F")
    c = goals.add(WEEK, "action", "Lire les résultats de Sonatel")
    week = goals.list_week(WEEK)
    assert list(week["title"]) == ["Verser 20 000 F", "Valeur du portefeuille", "Lire les résultats de Sonatel"]
    assert week.set_index("id").loc[b, "target"] == 1_300_000 and goals.progress(week) == (0, 3)
    goals.set_status(a, goals.DONE)
    goals.set_status(c, goals.DROPPED)
    assert goals.progress(goals.list_week(WEEK)) == (1, 2)  # l'abandonné ne compte plus
    goals.remove(b)
    assert len(goals.list_week(WEEK)) == 2


@pytest.mark.parametrize(
    ("kind", "title", "target"), [("autre", "Objectif valide", None), ("action", "ab", None), ("chiffre", "Sans valeur", None)]
)
def test_invalid_goals_are_rejected(owner, kind, title, target):
    with pytest.raises(ValueError):
        goals.add(WEEK, kind, title, target)


def test_weekly_limit(owner):
    for i in range(goals.MAX_PER_WEEK):
        goals.add(WEEK, "action", f"Objectif {i}")
    with pytest.raises(ValueError, match="au plus"):
        goals.add(WEEK, "action", "Un de trop")


def test_goals_and_notes_are_private(owner):
    mine = goals.add(WEEK, "action", "Objectif privé")
    goals.save_note("2026-11-16", "Marché calme", "Rien à signaler.")
    owner("u-autre")
    assert goals.list_week(WEEK).empty and goals.notes().empty
    with pytest.raises(PermissionError):
        goals.set_status(mine, goals.DONE)
    with pytest.raises(PermissionError):
        goals.remove(mine)


def test_one_note_per_day_latest_first(owner):
    goals.save_note("2026-11-16", "Première version", "Texte 1")
    goals.save_note("2026-11-16", "Version corrigée", "Texte 2")
    goals.save_note("2026-11-17", "Le lendemain", "Texte 3")
    out = goals.notes()
    assert list(out["headline"]) == ["Le lendemain", "Version corrigée"]
    with pytest.raises(ValueError):
        goals.save_note("16/11/2026", "Titre", "Texte")
    with pytest.raises(ValueError):
        goals.save_note("2026-11-18", "", "Texte")


EMPTY = pd.DataFrame(columns=["title", "week", "status", "kind"])
TODAY = date(2026, 11, 18)


def _titles(s, current=EMPTY, past=EMPTY):
    return [x.title for x in goals.suggestions(s, current, past, TODAY)]


def test_suggestions_follow_the_portfolio():
    s = goals.Situation({"Sonatel": 300_000.0, "SAPH": 100_000.0}, 500_000.0, 100_000.0, (5_000_000.0, 2036))
    out = goals.suggestions(s, EMPTY, EMPTY, TODAY)
    assert len(out) == goals.MAX_SUGGESTIONS
    assert "Sonatel" in out[0].title and "60\u00a0%" in out[0].reason
    assert out[1].title == "Faire mon versement du mois" and "37\u202f000 F" in out[1].reason  # 4,5 M F sur 122 mois
    assert "liquidités" in out[2].title


def test_suggestions_limits():
    assert _titles(goals.Situation({}, 0.0, 0.0)) == []
    assert _titles(goals.Situation({"SAPH": 10.0}, 100.0, 0.0)) == ["Lire le dernier rapport publié par SAPH"]
    reached = goals.Situation({}, 100.0, 0.0, (50.0, 2030))
    assert _titles(reached) == []  # cap déjà atteint
    with pytest.raises(ValueError):
        _titles(goals.Situation({}, -1.0, 0.0))


def test_suggestions_carry_over_and_never_repeat(owner):
    s = goals.Situation({"SAPH": 10.0}, 100.0, 50.0)
    goals.add("2026-11-09", "action", "Lire les résultats de Sonatel")
    done = goals.add("2026-11-09", "action", "Décider de l'emploi de mes liquidités")
    goals.set_status(done, goals.DONE)
    past = goals.recent(WEEK)
    assert _titles(s, past=past) == ["Lire les résultats de Sonatel", "Lire le dernier rapport publié par SAPH"]
    goals.set_status(goals.add(WEEK, "action", "Lire les résultats de Sonatel"), goals.DROPPED)
    assert _titles(s, goals.list_week(WEEK), past) == ["Lire le dernier rapport publié par SAPH"]
