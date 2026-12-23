"""Pages : chacune s'exécute de bout en bout depuis app.py sans exception ; en ligne, la connexion est exigée."""

from datetime import date
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from brvm import db

ROOT = Path(__file__).resolve().parents[1]
PAGES = sorted(p.name for p in (ROOT / "views").glob("*.py") if p.name not in {"administration.py", "connexion.py"})
TIMEOUT_S = 120
LOCAL = db.engine() == "sqlite"


def _app() -> AppTest:
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=TIMEOUT_S)
    at.run()
    return at


@pytest.mark.skipif(not LOCAL, reason="en ligne, les pages exigent un compte (voir test suivant)")
@pytest.mark.parametrize("page", PAGES)
def test_page_runs_without_exception(page: str) -> None:
    at = _app()
    at.switch_page(f"views/{page}").run()
    assert not at.exception, f"{page} : {[e.value for e in at.exception]}"
    titled = bool(at.title) or any("<h1>" in m.value for m in at.markdown)  # l'accueil compose son propre en-tête
    assert titled, f"{page} : aucun titre affiché"


@pytest.mark.skipif(LOCAL, reason="comptes actifs seulement avec PostgreSQL")
def test_signed_out_visitor_only_sees_login() -> None:
    at = _app()
    assert not at.exception, [e.value for e in at.exception]
    assert [t.value for t in at.title] == ["Bienvenue sur Mr investor"]
    with pytest.raises(ValueError):
        at.switch_page("views/portefeuille.py")


@pytest.mark.skipif(not LOCAL, reason="en ligne, les pages exigent un compte")
def test_optimizer_with_signal_tilt() -> None:
    """Régression : déplacer « Poids donné aux signaux de veille » ne doit pas planter, avec ou sans signaux."""
    at = _app()
    at.switch_page("views/optimiseur.py").run()
    slider = next(s for s in at.slider if s.label == "Poids donné aux signaux de veille")
    slider.set_value(2.0).run()
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.skipif(not LOCAL, reason="en ligne, les pages exigent un compte")
def test_premiers_pas_level_saves_and_unlocks() -> None:
    """Niveau 1 réussi → 3 étoiles enregistrées et niveau 2 débloqué ; jeu de crise joué jusqu'au bout."""
    from brvm import auth, ecole

    auth.set_owner(auth.LOCAL_OWNER)
    db.set_setting(ecole.PROGRESS_SETTING, {})
    at = _app()
    at.switch_page("views/premiers_pas.py").run()
    assert not at.exception, [e.value for e in at.exception]
    radios = [r for r in at.radio if r.label in {item for item, _ in ecole.MONEY_ITEMS}]
    for r, (_, right) in zip(radios, ecole.MONEY_ITEMS, strict=True):
        r.set_value(right)
    next(b for b in at.button if b.label == "Valider").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert db.get_setting(ecole.PROGRESS_SETTING) == {"argent": 3}
    assert any("Parfait" in s.value for s in at.success)
    assert not any("Termine le niveau précédent" in c.value for c in at.caption[:1])
    db.set_setting(ecole.PROGRESS_SETTING, dict.fromkeys(ecole.LEVEL_KEYS[:-1], 3))
    at.run()
    for _ in ecole.YEARS:
        next(b for b in at.button if b.label == ecole.HOLD).click().run()
        assert not at.exception, [e.value for e in at.exception]
    assert db.get_setting(ecole.PROGRESS_SETTING)["crise"] == 3
    assert any("Investisseur averti" in m.value for m in at.markdown)
    db.set_setting(ecole.PROGRESS_SETTING, {})


@pytest.mark.parametrize("google", [False, True])
def test_login_page_offers_google_when_configured(google: bool) -> None:
    at = AppTest.from_file(str(ROOT / "views" / "connexion.py"), default_timeout=TIMEOUT_S)
    if google:
        at.secrets["auth"] = {"redirect_uri": "http://localhost:8501/oauth2callback", "cookie_secret": "x" * 32}
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    labels = [b.label for b in at.button]
    assert ("Se connecter avec Google" in labels) is google


@pytest.mark.skipif(not LOCAL, reason="en ligne, les pages exigent un compte")
def test_home_guides_a_beginner_then_offers_weekly_goals() -> None:
    """Sans portefeuille : trois étapes de départ ; avec : suggestions ajoutées puis cochées depuis l'accueil."""
    from brvm import auth, goals, portfolio

    auth.set_owner(auth.LOCAL_OWNER)
    before = portfolio.list_all()
    for pid in before["id"]:
        portfolio.delete(int(pid))
    at = _app()
    assert not at.exception and any("À faire maintenant" in m.value for m in at.markdown)
    pid = portfolio.create("Essai accueil")
    portfolio.add(pid, portfolio.Operation("2026-06-01", "DEPOT", amount=500_000))
    at.run()
    assert not at.exception and not any("À faire maintenant" in m.value for m in at.markdown)
    next(b for b in at.button if b.label == "Ajouter").click().run()
    assert not at.exception, [e.value for e in at.exception]
    week = goals.week_start(date.today())
    assert list(goals.list_week(week)["title"]) == ["Décider de l'emploi de mes liquidités"]
    next(b for b in at.button if b.label == "Atteint").click().run()
    assert not at.exception and goals.progress(goals.list_week(week)) == (1, 1)
    for gid in goals.list_week(week)["id"]:
        goals.remove(int(gid))
    portfolio.delete(pid)
