"""Page Accueil : salutation, portefeuille, indice, objectif, raccourcis, variations du jour, veille et parcours."""

# DÉROGATION règle 4 : page Streamlit exécutée de haut en bas à chaque interaction ;
# la logique est dans le paquet brvm (home, market, portfolio), la page ne fait qu'afficher.
from datetime import UTC, date, datetime
from typing import Any

import pandas as pd
import streamlit as st

from brvm import alerts, auth, db, ecole, fees, goals, home, market, portfolio, ui
from brvm.bots import signals
from brvm.data import quotes as quotes_src

MOVERS_EACH_SIDE = 3
NEWS_SHOWN = 3
MAX_TAGS = 4
NOTE_FRESH_DAYS = 4  # au-delà (week-end compris), la note du jour est signalée comme ancienne
NEWS_DAYS = 21
INDEX_MONTHS = 0.5  # années de la courbe miniature de l'indice
SUMMED = ("total", "net_invested", "gain", "dividends", "fees", "cash")

ui.styles()
if ui.no_data_warning():
    st.stop()


@st.cache_data(ttl=300, show_spinner="Chargement des cours…")
def quotes() -> pd.DataFrame:
    """Derniers cours (mis en cache)."""
    return market.latest_quotes()


@st.cache_data(ttl=300, show_spinner=False)
def index_curve() -> list[float]:
    """Clôtures du BRVM Composite sur six mois, pour la courbe miniature."""
    panel = market.close_panel(years=INDEX_MONTHS, tickers=["BRVMC"])
    return [float(v) for v in panel["BRVMC"].dropna()] if "BRVMC" in panel else []


@st.cache_data(ttl=600, show_spinner=False)
def wallet_curve(who: str, pids: tuple[int, ...], n_tx: int) -> list[float]:
    """Valeur quotidienne cumulée des portefeuilles (cache par propriétaire et nombre d'opérations)."""
    auth.set_owner(who)
    total: pd.Series | None = None
    for pid in pids:
        h = portfolio.history(pid)
        if h.empty:
            continue
        total = h["value"] if total is None else total.add(h["value"], fill_value=0.0)
    return [] if total is None else [float(v) for v in total.dropna() if v > 0]  # avant le premier dépôt : rien à tracer


def wallet_summary(ports: pd.DataFrame) -> dict[str, float]:
    """Somme des portefeuilles du compte : valeur, versé net, gain, dividendes, frais, liquidités."""
    out = dict.fromkeys(SUMMED, 0.0)
    for pid in ports["id"]:
        _pos, s = portfolio.valuation(int(pid))
        for k in SUMMED:
            out[k] += float(s[k])
    return out


def show_wallet(ports: pd.DataFrame) -> float:
    """Grande carte du portefeuille ; renvoie la valeur totale."""
    s = wallet_summary(ports)
    pids = tuple(int(i) for i in ports["id"])
    n_tx = sum(len(portfolio.transactions(i)) for i in pids)
    curve = wallet_curve(auth.owner(), pids, n_tx)
    gain_pct = s["gain"] / s["net_invested"] if s["net_invested"] else 0.0
    color = home.signed_color(s["gain"])
    sign = "+" if s["gain"] > 0 else ""
    sub = (
        f'<span class="elx-num" style="color:{color}">{sign}{ui.fcfa(s["gain"])} · {ui.pct(gain_pct, 1, True)}</span> '
        "depuis le début, versements déduits"
    )
    title = f"Mon portefeuille · {ports['name'].iloc[0]}" if len(ports) == 1 else f"Mes {len(ports)} portefeuilles"
    chips = [
        ("Versé net", ui.fcfa(s["net_invested"])),
        ("Dividendes nets", ui.fcfa(s["dividends"])),
        ("Frais payés", ui.fcfa(s["fees"])),
        ("Liquidités", ui.fcfa(s["cash"])),
    ]
    st.markdown(home.hero(title, ui.fcfa(s["total"]), sub, home.sparkline(curve, ui.ACCENT), chips), unsafe_allow_html=True)
    return s["total"]


def show_index(idx: dict[str, Any] | None, stocks: pd.DataFrame) -> None:
    """Carte de l'indice BRVM Composite avec sa courbe sur six mois."""
    if idx is None:
        st.markdown(home.stat_card("trend", "BRVM Composite", "—", "Indice indisponible."), unsafe_allow_html=True)
        return
    day = float(idx["change_day"])
    value = f'{ui.nb(idx["last"], 2)}<small style="color:{home.signed_color(day)}">{ui.pct(day, 2, True)}</small>'
    ups, downs = int((stocks["change_day"] > 0).sum()), int((stocks["change_day"] < 0).sum())
    note = f"{ui.pct(idx['change_ytd'], 1, True)} depuis le 1er janvier · {ups} hausses, {downs} baisses"
    spark = home.sparkline(index_curve(), ui.AZUR, 44, area=False)
    st.markdown(home.stat_card("trend", f"BRVM Composite · {idx['date']:%d/%m/%Y}", value, note, spark), unsafe_allow_html=True)


def show_goal(total: float) -> None:
    """Carte de l'objectif personnel (montant et année) et formulaire pour le fixer."""
    year = datetime.now(UTC).year
    goal = home.clean_goal(auth.get_user_setting(home.GOAL_SETTING), year)
    if goal is None:
        note = "Fixe un montant et une année : tu verras ta progression ici."
        st.markdown(home.stat_card("target", "Mon objectif", "À fixer", note), unsafe_allow_html=True)
    else:
        amount, target_year = goal
        share = total / amount
        left = max(amount - total, 0.0)
        value = f'{ui.pct(min(share, 9.99), 0)}<small style="color:{ui.MUTED};font-weight:400">du chemin</small>'
        note = f"Reste {ui.fcfa(left)} à atteindre" if left else "Objectif atteint, bravo !"
        title = f"Mon objectif · {ui.mfcfa(amount)} en {target_year}"
        st.markdown(home.stat_card("target", title, value, note, home.gauge(share)), unsafe_allow_html=True)
    with (
        st.popover("Fixer mon objectif" if goal is None else "Modifier mon objectif", icon=":material/flag:"),
        st.form("objectif"),
    ):
        amount_in = st.number_input("Montant visé (F)", 100_000, home.MAX_GOAL, int(goal[0]) if goal else 5_000_000, 250_000)
        year_in = st.number_input("Année visée", year, year + home.MAX_GOAL_YEARS, goal[1] if goal else year + 10)
        if st.form_submit_button("Enregistrer", type="primary"):
            try:
                auth.set_user_setting(home.GOAL_SETTING, {"amount": float(amount_in), "year": int(year_in)})
                st.rerun()
            except db.SAVE_ERRORS as e:
                st.error(f"Objectif non enregistré : {db.redact(str(e))}")


def show_movers(stocks: pd.DataFrame) -> None:
    """Plus fortes hausses et baisses de la séance, avec une barre proportionnelle à la variation."""
    ranked = stocks.dropna(subset=["change_day"]).sort_values("change_day", ascending=False)
    ranked = ranked[ranked["change_day"] != 0]
    picked = pd.concat([ranked.head(MOVERS_EACH_SIDE), ranked.tail(MOVERS_EACH_SIDE)])
    picked = picked[~picked.index.duplicated()]
    if picked.empty:
        st.info("Aucune variation sur la dernière séance.")
        return
    rows = [
        (str(t), str(r["name"]), ui.fcfa(r["last"]), float(r["change_day"]), ui.pct(r["change_day"], 1, True))
        for t, r in picked.iterrows()
    ]
    st.markdown(f'<div class="elx-card elx-list">{home.movers(rows)}</div>', unsafe_allow_html=True)


def show_news() -> None:
    """Derniers articles auxquels la veille attribue un impact, avec leurs étiquettes par action."""
    imp = signals.impacts(days=NEWS_DAYS)
    imp = imp[imp["score"] != 0] if not imp.empty else imp
    if imp.empty:
        st.info("Pas encore d'articles analysés. La veille tourne chaque jour ; reviens bientôt.")
        return
    recent = imp.sort_values("published", ascending=False)
    items = []
    for news_id in list(dict.fromkeys(recent["news_id"]))[:NEWS_SHOWN]:
        rows = recent[recent["news_id"] == news_id].head(MAX_TAGS)
        first = rows.iloc[0]
        when = (
            first["published"].strftime("%d/%m/%Y") if hasattr(first["published"], "strftime") else str(first["published"])[:10]
        )
        tags = list(zip(rows["ticker"].astype(str), rows["score"].astype(float), strict=True))
        items.append(home.news_item(f"{when} · {first['source']}", first["title"], first["url"], tags))
    st.markdown(f'<div class="elx-card elx-list">{"".join(items)}</div>', unsafe_allow_html=True)
    st.page_link("views/veille.py", label="Toute la veille", icon=":material/arrow_forward:")


KINDS = {"ACHAT": "Achat", "VENTE": "Vente", "DEPOT": "Dépôt d'argent", "DIVIDENDE": "Dividende reçu"}


@st.dialog("Ajouter une opération")
def quick_operation(ports: pd.DataFrame) -> None:
    """Saisie rapide des quatre opérations les plus courantes ; frais calculés avec la grille enregistrée."""
    if ports.empty:
        st.info("Crée d'abord ton portefeuille : c'est là que tes opérations seront rangées.")
        st.page_link("views/portefeuille.py", label="Créer mon portefeuille", icon=":material/add_circle:")
        return
    names = dict(zip(ports["id"].astype(int), ports["name"], strict=True))
    pid = int(st.selectbox("Portefeuille", list(names), format_func=names.__getitem__)) if len(names) > 1 else next(iter(names))
    kind = st.segmented_control("Ce que tu as fait", list(KINDS), format_func=KINDS.__getitem__, default="ACHAT") or "ACHAT"
    day = st.date_input("Date", date.today(), format="DD/MM/YYYY", max_value=date.today())
    secs = market.securities()
    ticker, qty, price, amount = None, 0.0, 0.0, None
    if kind in ("ACHAT", "VENTE", "DIVIDENDE"):
        ticker = st.selectbox("Action", list(secs.index), format_func=lambda t: f"{secs.loc[t, 'name']} ({t})")
    if kind in ("ACHAT", "VENTE"):
        last = quotes()["last"].get(ticker, 0.0) if ticker else 0.0
        c1, c2 = st.columns(2)
        qty = float(c1.number_input("Nombre d'actions", 1, 10_000_000, 10))
        price = float(c2.number_input("Prix d'une action (F)", 0.0, 10_000_000.0, float(last or 0.0), 5.0))
        if qty and price:
            of = fees.order_fees(qty * price)
            sign = 1 if kind == "ACHAT" else -1
            st.caption(f"Frais estimés avec ta grille : {ui.fcfa(of.total)} · total {'débité' if sign > 0 else 'reçu'} : "
                       f"{ui.fcfa(qty * price + sign * of.total)}")  # fmt: skip
    else:
        amount = float(st.number_input("Montant (F)", 0.0, 10_000_000_000.0, 0.0, 1000.0))
        if kind == "DIVIDENDE":
            st.caption("Indique le montant net reçu sur ton compte (après impôt).")
    if st.button("Enregistrer", type="primary", icon=":material/check:", width="stretch"):
        try:
            portfolio.add(pid, portfolio.Operation(day.isoformat(), kind, ticker, qty, price, amount))
            st.cache_data.clear()
            st.session_state["op_saved"] = KINDS[kind]
            st.rerun()
        except db.SAVE_ERRORS as e:
            st.error(db.redact(str(e)))
    st.caption("Retrait, frais de garde, coupon, ou frais lus sur l'avis d'opéré : page **Mon portefeuille**.")


def holdings(ports: pd.DataFrame) -> tuple[pd.DataFrame, float]:
    """Positions valorisées de tous les portefeuilles du compte (regroupées par titre) et valeur totale."""
    frames, total = [], 0.0
    for pid in ports["id"]:
        pos, s = portfolio.valuation(int(pid))
        total += float(s["total"])
        if not pos.empty:
            frames.append(pos[["ticker", "name", "sector", "quantity", "value"]])
    if not frames:
        return pd.DataFrame(columns=["ticker", "name", "sector", "quantity", "value"]), total
    merged = pd.concat(frames).groupby(["ticker", "name", "sector"], as_index=False)[["quantity", "value"]].sum()
    return merged, total


def show_alerts(found: list[alerts.Alert]) -> None:
    """Points à surveiller, regroupés dans une seule carte."""
    with st.container(border=True, key="vigilance"):
        for a in found:
            color = "orange" if a.level == alerts.WARNING else "blue"
            st.markdown(f":{color}[{a.icon}] {a.text}".replace(" %", "\u00a0%"))


def show_watch(pos: pd.DataFrame, total: float) -> None:
    """Points à surveiller (poids, données en retard, articles forts) et dividendes attendus sur 12 mois."""
    today = date.today()
    last = db.df("SELECT MAX(date) AS d FROM prices")["d"].iloc[0]
    last_boc = db.df("SELECT MAX(date) AS d FROM boc_market")["d"].iloc[0]
    late = (
        alerts.stale_prices(date.fromisoformat(str(last)[:10]) if last else None, today),
        alerts.stale_bulletin(date.fromisoformat(str(last_boc)[:10]) if last_boc else None, today),
    )
    found = [a for a in late if a is not None]
    held = set(pos["ticker"])
    found += alerts.concentration(pos, total)
    found += alerts.strong_news(signals.impacts(days=alerts.NEWS_DAYS + 1), held, today)
    shares = {str(t): float(q) for t, q in zip(pos["ticker"], pos["quantity"], strict=True)} if held else {}
    coming = alerts.expected_dividends(shares, market.dividend_table(), today)
    if not found and coming.empty:
        return
    ui.section("Vigilance", "À surveiller et dividendes attendus")
    left, right = st.columns([1.2, 1])
    with left:
        if not found:
            st.success("Rien de particulier à signaler aujourd'hui.", icon=":material/check_circle:")
        else:
            show_alerts(found)
    with right:
        if coming.empty:
            st.caption("Aucun dividende attendu sur tes actions dans les 12 prochains mois, d'après le calendrier.")
        else:
            table = coming.assign(
                Quand=[f"{d:%m/%Y}" for d in coming["date"]],
                Action=coming["ticker"],
                Montant=[ui.fcfa(v) for v in coming["total"]],
                Statut=coming["status"],
            )[["Quand", "Action", "Montant", "Statut"]]
            st.dataframe(table.rename(columns={"Montant": "Montant net estimé"}), hide_index=True, width="stretch")
            st.caption(
                f"Environ {ui.fcfa(coming['total'].sum())} nets sur 12 mois. « Estimé » : le dernier dividende versé, "
                "reconduit un an plus tard ; le montant réel dépend des résultats de chaque société."
            )


def show_shortcuts(ports: pd.DataFrame) -> None:
    """Quatre raccourcis vers les gestes les plus courants."""
    with st.container(key="raccourcis"):
        a1, a2, a3, a4 = st.columns(4)
        if a1.button("Nouvelle opération", icon=":material/add_circle:", width="stretch"):
            quick_operation(ports)
        a2.page_link("views/optimiseur.py", label="Portefeuille idéal", icon=":material/target:", width="stretch")
        a3.page_link("views/simulations.py", label="Simuler mon plan", icon=":material/insights:", width="stretch")
        a4.page_link("views/marche.py", label="Explorer le marché", icon=":material/candlestick_chart:", width="stretch")


def _add_goal(title: str) -> None:
    """Rappel de bouton : ajoute un objectif d'action à la semaine en cours."""
    try:
        goals.add(goals.week_start(date.today()), "action", title)
        st.session_state["goal_note"] = "Objectif ajouté à ta semaine."
    except db.SAVE_ERRORS as e:
        st.session_state["goal_note"] = f"Objectif non ajouté : {db.redact(str(e))}"


def _goal_done(goal_id: int) -> None:
    """Rappel de bouton : marque un objectif comme atteint."""
    goals.set_status(goal_id, goals.DONE)


def show_week(situation: goals.Situation) -> None:
    """Objectifs de la semaine : à cocher sur place, et suggestions à ajouter en un clic."""
    today = date.today()
    monday = goals.week_start(today)
    week = goals.list_week(monday)
    reached, kept = goals.progress(week)
    if kept:
        st.progress(reached / kept, f"{reached} sur {kept} atteints cette semaine")
    for _, g in week[week["status"] != goals.DROPPED].iterrows():
        text, tick = st.columns([6, 1.6], vertical_alignment="center")
        if g["status"] == goals.DONE:
            text.markdown(f":material/check_circle: ~~{alerts.plain(g['title'], goals.MAX_TITLE)}~~")
            continue
        text.markdown(f"**{alerts.plain(g['title'], goals.MAX_TITLE)}**")
        tick.button("Atteint", key=f"cap_ok{g['id']}", icon=":material/check:", on_click=_goal_done, args=(int(g["id"]),))
    ideas = goals.suggestions(situation, week, goals.recent(monday), today) if kept < goals.MAX_SUGGESTIONS else []
    if ideas:
        st.caption("Suggestions d'après ton portefeuille :" if kept else "Rien de fixé cette semaine. Choisis un ou deux caps :")
    for i, idea in enumerate(ideas):
        text, plus = st.columns([6, 1.6], vertical_alignment="center")
        text.markdown(f"{alerts.plain(idea.title, goals.MAX_TITLE)}  \n:gray[{alerts.plain(idea.reason, goals.MAX_TITLE)}]")
        plus.button("Ajouter", key=f"cap_add{i}", icon=":material/add:", on_click=_add_goal, args=(idea.title,))
    st.page_link("views/objectifs.py", label="Écrire mon propre objectif", icon=":material/edit:")


def show_coach(situation: goals.Situation) -> None:
    """Section « Cap » : objectifs de la semaine à gauche, dernière note de Claude à droite."""
    ui.section("Cap", "Ma semaine")
    message = st.session_state.pop("goal_note", None)
    if message:
        st.toast(message, icon=":material/flag:")
    left, right = st.columns([1.35, 1])
    with left, st.container(border=True, key="cap"):
        show_week(situation)
    latest = goals.notes(1)
    with right, st.container(border=True, key="note"):
        if latest.empty:
            st.markdown("**La note du jour**")
            st.caption("Connecte ton compte Claude : il analyse ton portefeuille et peut écrire sa note ici.")
            st.page_link("views/autoriser.py", label="Connecter Claude", icon=":material/link:")
            return
        written = date.fromisoformat(str(latest.iloc[0]["date"])[:10])
        st.markdown(f"**{latest.iloc[0]['headline']}**")
        old = (date.today() - written).days > NOTE_FRESH_DAYS
        st.caption(f"Note du {written:%d/%m/%Y}" + (" · aucune note plus récente, à lire avec prudence" if old else ""))
        st.page_link("views/objectifs.py", label="Lire la note complète", icon=":material/arrow_forward:")


def show_start(progress: dict[str, int]) -> None:
    """Point de départ d'un débutant : trois étapes, avec un seul bouton sur celle à faire maintenant."""
    has_goal = home.clean_goal(auth.get_user_setting(home.GOAL_SETTING), datetime.now(UTC).year) is not None
    cards, current = home.start_steps((bool(progress), has_goal, False))
    links = (
        ("views/premiers_pas.py", "Commencer le parcours"),
        ("views/simulations.py", "Simuler mon plan"),
        ("views/optimiseur.py", "Répondre aux 6 questions"),
    )
    ui.section("Départ", "Par où commencer")
    with st.container(key="depart"):
        for i, (col, card) in enumerate(zip(st.columns(len(cards)), cards, strict=True)):
            col.markdown(card, unsafe_allow_html=True)
            if i == current:
                col.page_link(links[i][0], label=links[i][1], icon=":material/play_arrow:")
    st.page_link("views/portefeuille.py", label="J'ai déjà des actions : recopier mon portefeuille", icon=":material/add_circle:")


def show_quest(progress: dict[str, int]) -> None:
    """Bandeau du parcours « Premiers pas » tant qu'il reste un niveau à terminer."""
    todo = [(i, lv) for i, lv in enumerate(ecole.LEVELS, 1) if lv.key not in progress]
    if not todo:
        return
    number, level = todo[0]
    stars, best = sum(progress.values()), len(ecole.LEVELS) * ecole.MAX_STARS
    verb = "Commence" if not progress else "Continue"
    with st.container(key="parcours"):
        left, right = st.columns([4, 1.3], vertical_alignment="center")
        left.markdown(
            f'<div class="elx-quest">{home.icon("rocket", 34)}<div><b>{verb} ton parcours : niveau {number} '
            f"« {home.esc(level.title)} »</b><span>{len(progress)} sur {len(ecole.LEVELS)} niveaux terminés · "
            f"{stars} sur {best} étoiles</span></div></div>",
            unsafe_allow_html=True,
        )
        right.page_link("views/premiers_pas.py", label="Reprendre" if progress else "Commencer", icon=":material/play_arrow:")


q = quotes()
# ligne de l'indice : valeurs scalaires (dict) plutôt que Series, pour un typage exact
index_row: dict[str, Any] | None = {str(k): v for k, v in q.loc["BRVMC"].items()} if "BRVMC" in q.index else None
stocks_now = q[q["sector"] != "Indice"]
user = ui.current_user()
now = datetime.now(UTC)
is_open, status = home.session_status(now)
given = str(st.user.get("given_name") or "") if ui.google_signed_in() else ""  # prénom du compte Google s'il est connu
greeting = given or (home.first_name(user.email) if user else "")
st.markdown(home.header(greeting, now.date(), is_open, status), unsafe_allow_html=True)

saved = st.session_state.pop("op_saved", None)
if saved:
    st.toast(f"{saved} enregistré dans ton portefeuille.", icon=":material/check_circle:")
my_ports = portfolio.list_all()
quest = ecole.clean_progress(auth.get_user_setting(ecole.PROGRESS_SETTING, {}))
beginner = my_ports.empty
if beginner:
    show_start(quest)
    ui.section("Repères", "Le marché et ton cap")
    left_card, right_card = st.columns(2)
    with left_card:
        show_index(index_row, stocks_now)
    with right_card:
        show_goal(0.0)
else:
    main_col, side_col = st.columns([1.7, 1])
    with main_col:
        wallet_total = show_wallet(my_ports)
    with side_col:
        show_index(index_row, stocks_now)
        show_goal(wallet_total)

if not beginner:
    show_shortcuts(my_ports)
    my_lines, my_total = holdings(my_ports)
    values = {str(n): float(v) for n, v in zip(my_lines["name"], my_lines["value"], strict=True) if v == v}  # sans cours : écarté
    cap = home.clean_goal(auth.get_user_setting(home.GOAL_SETTING), now.year)
    show_coach(goals.Situation(values, max(my_total, 0.0), my_total - sum(values.values()), cap))
    show_watch(my_lines, my_total)

left_col, right_col = st.columns(2)
with left_col:
    ui.section("Séance", "Ça bouge aujourd'hui")
    show_movers(stocks_now)
    if not ui.locked() and st.button("Mettre à jour les cours", icon=":material/refresh:"):
        bar = st.progress(0.0, "Cours Sika Finance…")
        try:
            done = quotes_src.refresh(progress=lambda p, t: bar.progress(p, f"Cours : {t}"))
            st.cache_data.clear()
            st.toast(f"{done['ok']} cours à jour · source {done['source']}")
            st.rerun()
        except quotes_src.QuotesUnavailable as e:
            st.error(f"Ni Sika Finance ni brvm.org n'ont répondu correctement : {e}")
with right_col:
    ui.section("Veille", "Ce que les bots ont repéré")
    show_news()

if not beginner:
    show_quest(quest)

if len(my_ports) > 1:
    ui.section("Portefeuilles", "Le détail de tes portefeuilles")
    table = []
    for _, p in my_ports.iterrows():
        _pos, s = portfolio.valuation(int(p["id"]))
        table.append({"Portefeuille": p["name"], "Valeur": s["total"], "Versé net": s["net_invested"], "Gain": s["gain"]})
    st.dataframe(
        pd.DataFrame(table),
        hide_index=True,
        width="stretch",
        column_config={k: st.column_config.NumberColumn(format="%.0f F") for k in ["Valeur", "Versé net", "Gain"]},
    )
