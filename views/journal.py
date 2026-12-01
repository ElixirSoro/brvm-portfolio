"""Page Journal de l'analyste : recommandations de Claude, leur statut et ce qu'elles ont donné."""

# DÉROGATION règle 4 : page Streamlit exécutée de haut en bas à chaque interaction ;
# les règles sont dans brvm/recos.py, la page ne fait qu'afficher et enregistrer.
from datetime import date

import pandas as pd
import streamlit as st

from brvm import db, fees, market, recos, ui

ALL = "Tous"
VERDICT_LABEL = {recos.WON: "Gagnante", recos.LOST: "Perdante", recos.OPEN: "En cours", recos.WAITING: "En attente de cours"}
LABEL_TO_STATUS = {v: k for k, v in recos.STATUSES.items()}
STATUS_ERRORS: tuple[type[Exception], ...] = (PermissionError, *db.SAVE_ERRORS)
YEARS_OF_PRICES = 3

ui.setup(
    "Journal de l'analyste",
    "Ce que Claude a proposé, et ce que ça a donné",
    "Chaque ordre proposé par Claude, dans la note du jour ou dans la conversation du projet « Investissement », "
    "est noté ici avec son cours de référence. À l'échéance, le journal calcule le résultat net de frais et de "
    "dividendes : tu sais ce qui a vraiment marché.",
)

picked = st.segmented_control("Portefeuilles", [ALL, *recos.MODES.values()], default=ALL) or ALL
mode = next((k for k, v in recos.MODES.items() if v == picked), None)
mine = recos.list_all(mode)
if mine.empty:
    st.info(
        "Aucune recommandation pour l'instant. Demande une analyse à Claude dans le projet « Investissement » "
        "de claude.ai (par exemple : « Analyse mon portefeuille avec le dernier bulletin et propose un plan d'ordres ») : "
        "chaque ordre proposé s'inscrira ici. La note du jour y ajoute aussi ses pistes.",
        icon=":material/fact_check:",
    )
    st.stop()

panel = market.close_panel(years=YEARS_OF_PRICES, tickers=sorted(mine["ticker"].unique()))
ev = recos.evaluate(mine, panel, market.dividend_table(), date.today(), fees.current_fees())
s = recos.summary(ev)
ui.section("Bilan", "Les recommandations arrivées à échéance")
ui.metric_cards(
    [
        (ui.pct(s["win_rate"], 0) if s["win_rate"] is not None else "—", f"gagnantes ({s['won']} sur {s['closed']})", True),
        (ui.pct(s["mean"], 1, signed=True) if s["mean"] is not None else "—", "résultat moyen net", False),
        (str(s["open"]), "en cours", False),
        (str(s["n"]), "recommandations au total", False),
    ]
)
st.caption(
    "Achat : rendement d'un aller-retour, frais d'achat et de revente déduits. Vente : baisse évitée (positif) ou hausse "
    "manquée (négatif). Conserver : rendement du titre. Dividendes détachés compris dans les trois cas. Une recommandation "
    "ignorée est quand même évaluée : tu vois ce qu'elle aurait donné."
)

ui.section("Détail", "Recommandation par recommandation")
view = pd.DataFrame(
    {
        "id": ev["id"].astype(int),
        "Date": pd.to_datetime(ev["date"]),
        "Ordre": ev["action"].map(recos.ACTIONS),
        "Titre": ev["ticker"],
        "Statut": ev["status"].map(recos.STATUSES),
        "Résultat net": ev["result"].astype(float) * 100,
        "Verdict": ev["verdict"].map(VERDICT_LABEL),
        "Cours de réf.": ev["ref_price"].astype(float),
        "Cours évalué": ev["eval_price"].astype(float),
        "Quantité": [ui.nb(q) if pd.notna(q) else "" for q in ev["quantity"]],
        "Mode": ev["mode"].map(recos.MODES),
        "Raison": ev["rationale"],
        "Sources": ev["sources"],
    }
)
edited = st.data_editor(
    view,
    hide_index=True,
    width="stretch",
    disabled=[c for c in view.columns if c != "Statut"],
    column_config={
        "id": None,
        "Cours de réf.": st.column_config.NumberColumn(format="%.0f F"),
        "Cours évalué": st.column_config.NumberColumn(format="%.0f F", help="Cours à l'échéance, ou dernier cours connu."),
        "Date": st.column_config.DateColumn(format="DD/MM/YYYY"),
        "Résultat net": st.column_config.NumberColumn(format="%+.1f %%", help="Net de frais et de dividendes."),
        "Statut": st.column_config.SelectboxColumn(
            options=list(recos.STATUSES.values()), required=True, help="Indique si tu as passé l'ordre ou non."
        ),
        "Raison": st.column_config.TextColumn(width="large"),
    },
    key="journal",
)
changed = edited[edited["Statut"] != view["Statut"]]
if not changed.empty:
    try:
        for _, row in changed.iterrows():
            recos.set_status(int(row["id"]), LABEL_TO_STATUS[row["Statut"]])
        st.toast("Statut enregistré.", icon=":material/check:")
    except STATUS_ERRORS as e:
        st.error(db.redact(str(e)))
st.caption(
    "Aide à la décision, pas un conseil en investissement. Un bon résultat passé ne garantit pas les suivants : "
    "regarde le taux de réussite sur plusieurs dizaines de recommandations avant d'en tirer une conclusion."
)
