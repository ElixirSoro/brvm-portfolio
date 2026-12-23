"""Éléments d'interface à la charte Elixir (thème Nuit) : styles, formats, graphiques."""

from __future__ import annotations

import html
import time
from urllib.parse import urlparse

import numpy as np
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from pathlib import Path

from . import auth, db

APP_NAME = "Mr investor"
VERSION = "0.3"
ASSETS = Path(__file__).resolve().parent.parent / "assets"
LOGO = ASSETS / "logo-mr-investor.svg"

INK, SURFACE, SURFACE_ALT, LINE = "#0D141F", "#18263A", "#131E2C", "#243447"
PAPER, BODY, MUTED, ACCENT, AZUR = "#E8EDF3", "#C9D6E4", "#8CA0B8", "#F0B429", "#7AA6E2"
GOOD, BAD = "#5FB98A", "#E07A6B"
DISP, SANS, MONO = "Bricolage Grotesque", "Instrument Sans", "JetBrains Mono"

# Animations (motion design) : apparition en cascade, courbes qui se tracent, barres qui grandissent, survols.
# « backwards » : une fois l'animation finie, l'élément reprend son style normal (les survols restent actifs).
# Tout est coupé pour les personnes qui ont demandé moins d'animations (prefers-reduced-motion).
EASE = "cubic-bezier(.2,.7,.2,1)"
MOTION = f"""
@keyframes elx-rise {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: none; }} }}
@keyframes elx-fade {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}
@keyframes elx-draw {{ from {{ clip-path: inset(0 100% 0 0); }} to {{ clip-path: inset(0 0 0 0); }} }}
@keyframes elx-grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
@keyframes elx-pop {{ 0% {{ opacity: 0; transform: scale(.94); }} 60% {{ transform: scale(1.02); }}
                     100% {{ opacity: 1; transform: none; }} }}
@keyframes elx-float {{ 0%, 100% {{ transform: translateY(0) rotate(0); }} 50% {{ transform: translateY(-4px) rotate(-4deg); }} }}
@keyframes elx-sheen {{ from {{ background-position: 0% 0%; }} to {{ background-position: 100% 100%; }} }}
.elx-label, [data-testid="stHeading"] {{ animation: elx-rise .5s {EASE} backwards; }}
.elx-hello {{ animation: elx-rise .55s {EASE} backwards; }}
.elx-pill {{ animation: elx-pop .5s {EASE} .15s backwards; }}
.elx-card {{ animation: elx-rise .55s {EASE} .05s backwards; }}
.elx-stat {{ animation-delay: .14s; }}
.elx-list {{ animation-delay: .2s; }}
[data-testid="stColumn"]:nth-child(2) .elx-card {{ animation-delay: .12s; }}
[data-testid="stColumn"]:nth-child(3) .elx-card {{ animation-delay: .19s; }}
[data-testid="stColumn"]:nth-child(4) .elx-card {{ animation-delay: .26s; }}
[data-testid="stColumn"]:nth-child(5) .elx-card {{ animation-delay: .33s; }}
.elx-hero {{ background-size: 180% 180%;
    animation: elx-rise .55s {EASE} backwards, elx-sheen 9s ease-in-out 1s infinite alternate; }}
.elx-big, .elx-val, .elx-metric {{ animation: elx-pop .6s {EASE} .2s backwards; }}
.elx-spark {{ animation: elx-draw 1.3s {EASE} .3s backwards; }}
.elx-gauge div, .elx-track span {{ transform-origin: left center; animation: elx-grow .9s {EASE} .35s backwards; }}
.elx-chipbox {{ animation: elx-rise .45s {EASE} .45s backwards; }}
.elx-chipbox:nth-child(2) {{ animation-delay: .52s; }} .elx-chipbox:nth-child(3) {{ animation-delay: .59s; }}
.elx-chipbox:nth-child(4) {{ animation-delay: .66s; }}
.elx-mv, .elx-news {{ animation: elx-rise .45s {EASE} .3s backwards; }}
.elx-mv:nth-child(2), .elx-news:nth-child(2) {{ animation-delay: .36s; }}
.elx-mv:nth-child(3), .elx-news:nth-child(3) {{ animation-delay: .42s; }}
.elx-mv:nth-child(4), .elx-news:nth-child(4) {{ animation-delay: .48s; }}
.elx-mv:nth-child(5), .elx-news:nth-child(5) {{ animation-delay: .54s; }}
.elx-mv:nth-child(n+6), .elx-news:nth-child(n+6) {{ animation-delay: .6s; }}
.elx-mv {{ transition: background .15s ease, padding .15s ease; border-radius: 8px; }}
.elx-mv:hover {{ background: rgba(122,166,226,.07); padding-left: 6px; padding-right: 6px; }}
.elx-chip {{ transition: transform .15s ease; display: inline-block; }}
.elx-chip:hover {{ transform: translateY(-1px) scale(1.04); }}
.st-key-raccourcis [data-testid="stColumn"] {{ animation: elx-rise .5s {EASE} .25s backwards; }}
.st-key-raccourcis [data-testid="stColumn"]:nth-child(2) {{ animation-delay: .32s; }}
.st-key-raccourcis [data-testid="stColumn"]:nth-child(3) {{ animation-delay: .39s; }}
.st-key-raccourcis [data-testid="stColumn"]:nth-child(4) {{ animation-delay: .46s; }}
.st-key-raccourcis [data-testid="stPageLink"] a span[data-testid="stIconMaterial"] {{ transition: transform .2s {EASE}; }}
.st-key-raccourcis [data-testid="stPageLink"] a:hover span[data-testid="stIconMaterial"] {{
    transform: scale(1.18) rotate(-6deg); }}
.st-key-parcours {{ animation: elx-rise .6s {EASE} .4s backwards; }}
.elx-quest svg {{ animation: elx-float 3.2s ease-in-out infinite; }}
[data-testid="stPlotlyChart"], [data-testid="stDataFrame"], [data-testid="stExpander"], [data-testid="stForm"],
[data-testid="stAlert"], [data-testid="stVideo"] {{ animation: elx-rise .55s {EASE} .1s backwards; }}
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{
    transition: transform .15s {EASE}, box-shadow .15s ease, border-color .15s ease; }}
.stButton > button:hover, .stDownloadButton > button:hover, .stFormSubmitButton > button:hover {{
    transform: translateY(-1px); box-shadow: 0 6px 18px rgba(0,0,0,.28); }}
.stButton > button:active, .stDownloadButton > button:active, .stFormSubmitButton > button:active {{ transform: scale(.97); }}
[data-testid="stSidebarNavLink"] {{ transition: padding-left .18s {EASE}, background .18s ease; }}
[data-testid="stSidebarNavLink"]:hover {{ padding-left: 14px; }}
[data-testid="stSidebarNavLink"] span[data-testid="stIconMaterial"] {{ transition: transform .2s {EASE}; }}
[data-testid="stSidebarNavLink"]:hover span[data-testid="stIconMaterial"] {{ transform: scale(1.15); }}
@media (prefers-reduced-motion: reduce) {{
    *, *::before, *::after {{ animation: none !important; transition: none !important; }} }}
"""

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,800&family=Instrument+Sans:wght@400;500;600&family=JetBrains+Mono:wght@400;500;700&display=swap');
html, body, [class*="css"], .stMarkdown p, .stMarkdown li {{ font-family: '{SANS}', sans-serif; }}
h1, h2, h3, h4 {{ font-family: '{DISP}', sans-serif !important; letter-spacing: -.02em; color: {PAPER}; }}
h1 {{ font-weight: 800 !important; }}
p.elx-label, .stMarkdown p.elx-label {{ font-family: '{MONO}', monospace; font-size: 12px; letter-spacing: .16em;
             text-transform: uppercase;
             color: {ACCENT}; margin: 0 0 -6px 0; }}
.elx-card {{ background: {SURFACE}; border: 1px solid {LINE}; border-radius: 16px; padding: 18px 20px; height: 100%; }}
.elx-card.hl {{ border-color: {ACCENT}; }}
.elx-metric {{ font-family: '{MONO}', monospace; font-size: 28px; font-weight: 700; color: {PAPER}; line-height: 1.15; }}
.elx-card.hl .elx-metric {{ color: {ACCENT}; }}
.elx-sub {{ font-size: 14px; color: {MUTED}; margin-top: 4px; }}
.elx-num {{ font-family: '{MONO}', monospace; }}
.elx-pos {{ color: {GOOD}; font-family: '{MONO}', monospace; }}
.elx-neg {{ color: {BAD}; font-family: '{MONO}', monospace; }}
.elx-logo {{ font-family: '{DISP}', sans-serif; font-weight: 800; font-size: 22px; color: {PAPER}; }}
.elx-logo span {{ color: {ACCENT}; }}
.elx-foot {{ margin-top: 72px; padding-top: 16px; border-top: 1px solid {LINE}; font-size: 14px; color: {MUTED}; }}
.elx-foot .elx-logo {{ font-size: 16px; }}
[data-testid="stSidebarLogo"], [data-testid="stHeaderLogo"] {{ height: 2rem; max-width: 220px; }}
[data-testid="stMetricValue"], [data-testid="stDataFrame"] {{ font-family: '{MONO}', monospace; }}
.stButton > button, .stDownloadButton > button, .stFormSubmitButton > button {{ border-radius: 999px; }}
.elx-news {{ border-bottom: 1px solid {LINE}; padding: 10px 0; }}
.elx-news .meta {{ font-family: '{MONO}', monospace; font-size: 12px; color: {MUTED}; }}
.elx-chip {{ font-family: '{MONO}', monospace; font-size: 12px; padding: 2px 8px; border-radius: 6px;
            background: rgba(240,180,41,.12); color: {PAPER}; margin-right: 4px; }}
.elx-metric {{ font-size: clamp(20px, 2.1vw + 12px, 28px); overflow-wrap: anywhere; }}
.elx-card {{ transition: transform .18s ease, border-color .18s ease, box-shadow .18s ease; }}
.elx-card:hover {{ transform: translateY(-2px); border-color: #35506e; box-shadow: 0 10px 28px rgba(0,0,0,.28); }}
.elx-hello {{ display: flex; justify-content: space-between; align-items: flex-end; gap: 14px; flex-wrap: wrap;
             margin-bottom: 8px; }}
.elx-hello h1 {{ font-size: clamp(28px, 2.4vw + 14px, 40px); margin: 0; padding: 4px 0 0; }}
.elx-hello .elx-label {{ margin: 0; }}
.elx-pill {{ display: inline-flex; align-items: center; gap: 9px; border: 1px solid {LINE}; background: {SURFACE_ALT};
            border-radius: 999px; padding: 8px 14px; font-size: 13px; color: {BODY}; }}
.elx-dot {{ width: 8px; height: 8px; border-radius: 50%; background: {GOOD}; animation: elx-pulse 2s infinite; }}
.elx-dot.off {{ background: {MUTED}; animation: none; }}
@keyframes elx-pulse {{ 0% {{ box-shadow: 0 0 0 0 rgba(95,185,138,.55); }} 70% {{ box-shadow: 0 0 0 9px rgba(95,185,138,0); }}
                       100% {{ box-shadow: 0 0 0 0 rgba(95,185,138,0); }} }}
.elx-hero {{ background: linear-gradient(140deg, #1f3352 0%, {SURFACE} 60%); height: auto; }}
.elx-ttl {{ display: flex; align-items: center; gap: 7px; font-size: 13px; color: {MUTED}; }}
.elx-big {{ font-family: '{MONO}', monospace; font-weight: 700; font-size: clamp(30px, 3vw + 14px, 46px); color: {PAPER};
           line-height: 1.15; margin-top: 6px; }}
.elx-spark {{ display: block; margin-top: 12px; }}
.elx-chips {{ display: flex; flex-wrap: wrap; gap: 10px; margin-top: 14px; }}
.elx-chipbox {{ background: {SURFACE_ALT}; border: 1px solid {LINE}; border-radius: 12px; padding: 8px 12px; font-size: 12px;
               color: {MUTED}; }}
.elx-chipbox b {{ display: block; font-family: '{MONO}', monospace; font-size: 14px; color: {PAPER}; margin-top: 2px; }}
.elx-stat {{ height: auto; }}
.elx-val {{ font-family: '{MONO}', monospace; font-weight: 700; font-size: 28px; color: {PAPER}; margin-top: 4px; }}
.elx-val small {{ font-size: 15px; margin-left: 8px; }}
.elx-note {{ font-size: 12px; color: {MUTED}; margin-top: 8px; }}
.elx-gauge {{ height: 10px; background: {LINE}; border-radius: 999px; overflow: hidden; margin-top: 10px; }}
.elx-gauge div {{ height: 100%; background: {ACCENT}; border-radius: 999px; transition: width .6s ease; }}
.elx-mv {{ display: flex; align-items: center; gap: 12px; padding: 10px 0; border-bottom: 1px solid {LINE}; }}
.elx-mv:last-child {{ border-bottom: 0; }}
.elx-tk {{ flex: 0 0 62px; text-align: center; font-family: '{MONO}', monospace; font-size: 13px; font-weight: 700;
          color: {PAPER}; background: {SURFACE_ALT}; border: 1px solid {LINE}; border-radius: 8px; padding: 4px 0; }}
.elx-nm {{ flex: 1; min-width: 0; font-size: 14px; color: {BODY}; overflow: hidden; text-overflow: ellipsis;
          white-space: nowrap; }}
.elx-nm small {{ display: block; font-family: '{MONO}', monospace; font-size: 12px; color: {MUTED}; }}
.elx-track {{ flex: 0 0 22%; height: 6px; border-radius: 999px; background: {SURFACE_ALT}; overflow: hidden; }}
.elx-track span {{ display: block; height: 100%; border-radius: 999px; }}
.elx-pc {{ flex: 0 0 74px; text-align: right; font-family: '{MONO}', monospace; font-size: 14px; font-weight: 700; }}
.st-key-raccourcis [data-testid="stPageLink"] a {{ background: {SURFACE_ALT}; border: 1px solid {LINE}; border-radius: 16px;
    padding: 14px 16px; width: 100%; transition: transform .18s ease, border-color .18s ease, background .18s ease; }}
.st-key-raccourcis [data-testid="stPageLink"] a:hover {{ transform: translateY(-2px); border-color: {ACCENT};
    background: {SURFACE}; }}
.st-key-raccourcis .stButton > button {{ background: {SURFACE_ALT}; border: 1px solid {LINE}; border-radius: 16px;
    padding: 14px 16px; min-height: 0; justify-content: flex-start; transition: transform .18s ease, border-color .18s ease; }}
.st-key-raccourcis .stButton > button > div, .st-key-raccourcis .stButton > button [data-testid="stMarkdownContainer"] {{
    justify-content: flex-start; text-align: left; width: auto; }}
.st-key-raccourcis .stButton > button, .st-key-raccourcis [data-testid="stPageLink"] a {{ min-height: 64px; height: 100%; }}
.st-key-raccourcis .stButton > button:hover {{ transform: translateY(-2px); border-color: {ACCENT}; background: {SURFACE}; }}
.st-key-raccourcis .stButton > button p, .st-key-raccourcis [data-testid="stPageLink"] a p {{ font-weight: 600;
    color: {PAPER}; font-size: 15px; white-space: normal; overflow: visible; text-overflow: clip; text-align: left; }}
.st-key-raccourcis .stButton > button span[data-testid="stIconMaterial"] {{ color: {ACCENT}; font-size: 22px; }}
.st-key-raccourcis [data-testid="stPageLink"] a p {{ font-weight: 600; color: {PAPER}; font-size: 15px; }}
.st-key-raccourcis [data-testid="stPageLink"] a span[data-testid="stIconMaterial"] {{ color: {ACCENT}; font-size: 22px; }}
.st-key-parcours {{ background: linear-gradient(120deg, rgba(240,180,41,.16), rgba(122,166,226,.08));
    border: 1px solid rgba(240,180,41,.45); border-radius: 18px; padding: 16px 22px; }}
.elx-list {{ height: auto; padding: 8px 20px; }}
.elx-list .elx-news:last-child {{ border-bottom: 0; }}
.elx-news a {{ color: {PAPER}; text-decoration: none; font-weight: 600; line-height: 1.35; }}
.elx-news a:hover {{ color: {ACCENT}; }}
@media (max-width: 640px) {{ .st-key-objectifs [data-testid="stHorizontalBlock"] {{ flex-wrap: wrap; }}
    .st-key-objectifs [data-testid="stColumn"]:first-child {{ flex: 1 1 100%; min-width: 100%; }}
    .st-key-objectifs [data-testid="stColumn"]:not(:first-child) {{ flex: 1 1 0; min-width: 0; width: auto; }} }}
.elx-step {{ display: flex; gap: 14px; align-items: flex-start; background: {SURFACE}; border: 1px solid {LINE};
    border-radius: 16px; padding: 16px; min-height: 176px; }}
.elx-step.now {{ border-color: {ACCENT}; background: linear-gradient(140deg, rgba(240,180,41,.14), {SURFACE} 70%); }}
.elx-step b {{ display: block; font-family: '{DISP}', sans-serif; font-size: 18px; color: {PAPER}; line-height: 1.25; }}
.elx-step small {{ font-size: 12px; color: {MUTED}; }}
.elx-step.now small {{ color: {ACCENT}; }}
.elx-step span {{ display: block; font-size: 14px; color: {BODY}; margin-top: 4px; }}
.elx-stepno {{ flex: 0 0 34px; height: 34px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
    border: 1px solid {LINE}; font-family: '{MONO}', monospace; font-weight: 700; color: {PAPER}; }}
.elx-step.now .elx-stepno {{ background: {ACCENT}; border-color: {ACCENT}; color: {INK}; }}
@media (max-width: 1000px) {{ .elx-step {{ min-height: 0; }} }}
.elx-quest {{ display: flex; align-items: center; gap: 16px; }}
.elx-quest svg {{ flex: 0 0 auto; }}
.st-key-parcours [data-testid="stColumn"]:last-child {{ flex: 0 0 auto; width: auto; min-width: 150px; }}
.st-key-parcours [data-testid="stPageLink"] a,
.st-key-depart [data-testid="stPageLink"] a {{ background: {ACCENT}; border-radius: 999px; padding: 9px 18px;
    justify-content: center; width: 100%; transition: transform .15s ease, box-shadow .15s ease; }}
.st-key-parcours [data-testid="stPageLink"] a:hover,
.st-key-depart [data-testid="stPageLink"] a:hover {{ transform: translateY(-1px); box-shadow: 0 6px 18px rgba(0,0,0,.3); }}
.st-key-parcours [data-testid="stPageLink"] a p,
.st-key-depart [data-testid="stPageLink"] a p {{ color: {INK}; font-weight: 600; white-space: nowrap; overflow: visible; }}
.st-key-parcours [data-testid="stPageLink"] a span[data-testid="stIconMaterial"],
.st-key-depart [data-testid="stPageLink"] a span[data-testid="stIconMaterial"] {{ color: {INK}; }}
.elx-quest b {{ font-family: '{DISP}', sans-serif; font-size: 19px; color: {PAPER}; display: block; }}
.elx-quest span {{ font-size: 14px; color: {BODY}; }}
/* Mise en page : 8 px dans un groupe, 16 entre objets, 48 entre sections ; l'espace appartient au conteneur */
[data-testid="stMainBlockContainer"] {{ padding-top: 72px; padding-bottom: 72px; }}
[data-testid="stMarkdownContainer"]:has(> .elx-card, > .elx-metrics, > .elx-step, > .elx-quest, > .elx-hello) {{
    margin-bottom: 0; }}
.st-key-cap, .st-key-note, .st-key-vigilance {{ background: {SURFACE}; border-color: {LINE}; border-radius: 16px; }}
.st-key-cap [data-testid="stHorizontalBlock"] {{ flex-wrap: nowrap; }}
.st-key-cap [data-testid="stColumn"]:first-child {{ flex: 1 1 0; min-width: 0; }}
.st-key-cap [data-testid="stColumn"]:last-child {{ flex: 0 0 auto; width: auto; min-width: 0; }}
.st-key-cap .stButton > button {{ white-space: nowrap; }}
.st-key-cap .stButton > button p {{ overflow: visible; text-overflow: clip; }}
/* Streamlit décale les liens de 4 px vers le haut : remis sur la même ligne que les boutons */
.st-key-raccourcis [data-testid="stElementContainer"], .st-key-raccourcis [data-testid="stPageLink"] a {{ margin: 0; }}
.st-key-raccourcis .stButton > button, .st-key-raccourcis [data-testid="stPageLink"] a {{ height: 64px; padding: 8px 16px; }}
.st-key-raccourcis .stButton > button p, .st-key-raccourcis [data-testid="stPageLink"] a p {{ line-height: 1.4; }}
.st-key-cap [data-testid="stProgress"] [role="progressbar"] > div {{ background-color: {LINE}; }}
[data-testid="stPageLink"] a {{ min-height: 32px; }}
.elx-metrics {{ display: grid; grid-template-columns: repeat(var(--n), minmax(0, 1fr)); gap: 16px; }}
[data-testid="stBaseButton-primary"] p, [data-testid="stBaseButton-primaryFormSubmit"] p,
[data-testid="stBaseButton-primary"] span, [data-testid="stBaseButton-primaryFormSubmit"] span {{ color: {INK}; }}
/* Tablette, menu ouvert : la zone utile fait environ 500 px, les blocs de l'accueil s'empilent */
@media (max-width: 1000px) {{
    .elx-metrics {{ grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }}
    .elx-metrics .elx-card:last-child:nth-child(odd) {{ grid-column: 1 / -1; }}
    .st-key-raccourcis [data-testid="stHorizontalBlock"] {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
        gap: 8px; }}
    .st-key-raccourcis [data-testid="stColumn"] {{ width: auto; min-width: 0; }}
    [data-testid="stHorizontalBlock"]:has(.elx-hero, .elx-list, .elx-step, .st-key-cap, .st-key-vigilance) {{ flex-wrap: wrap; }}
    [data-testid="stHorizontalBlock"]:has(.elx-hero, .elx-list, .elx-step, .st-key-cap, .st-key-vigilance)
        > [data-testid="stColumn"] {{ flex: 1 1 100%; }}
}}
@media (pointer: coarse) {{
    [data-testid="stPageLink"] a, .stButton > button, .stFormSubmitButton > button, [data-testid="stPopover"] button {{
        min-height: 44px; }} }}
@media (max-width: 640px) {{
    .elx-card {{ padding: 16px; }}
    [data-testid="stHeading"] h1 {{ font-size: 32px; line-height: 1.15; }}
    .elx-chips {{ display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }}
    .elx-track {{ display: none; }}
}}
{MOTION}
</style>
"""

pio.templates["elixir"] = go.layout.Template(
    layout={
        "paper_bgcolor": "rgba(0,0,0,0)",
        "plot_bgcolor": "rgba(0,0,0,0)",
        "font": {"family": f"{SANS}, sans-serif", "color": BODY, "size": 13},
        "colorway": [AZUR, ACCENT, "#4F7FBF", "#A9C6EE", "#2F5E9E", "#C9D8EC", MUTED],
        "xaxis": {
            "gridcolor": LINE,
            "linecolor": LINE,
            "zeroline": False,
            "tickfont": {"family": MONO, "color": MUTED, "size": 11},
        },
        "yaxis": {
            "gridcolor": LINE,
            "linecolor": LINE,
            "zeroline": False,
            "tickfont": {"family": MONO, "color": MUTED, "size": 11},
        },
        "legend": {"bgcolor": "rgba(0,0,0,0)", "font": {"color": BODY}},
        "margin": {"l": 10, "r": 10, "t": 40, "b": 10},
        "hoverlabel": {"font": {"family": MONO}},
        "title": {"font": {"family": DISP, "color": PAPER, "size": 17}},
    }
)
pio.templates.default = "elixir"


def with_legend(fig: go.Figure, y: float = -0.18) -> go.Figure:
    """Légende toujours visible (même pour une seule courbe), horizontale sous le graphique (au-dessus si y >= 1)."""
    anchor = "bottom" if y >= 1 else "top"
    fig.update_layout(showlegend=True, legend={"orientation": "h", "x": 0, "y": y, "yanchor": anchor})
    return fig


@st.cache_resource(show_spinner=False)
def _init_db() -> bool:
    """Initialise la base une seule fois par serveur et charge les dividendes si la table est vide.

    En cas d'échec de connexion, affiche la cause (mot de passe masqué) et arrête la page.
    """
    try:
        db.init()
    except db.DB_ERRORS as e:
        st.error(
            f"Connexion à la base {db.engine()} impossible : {db.redact(str(e)).splitlines()[0]}\n\n"
            "Vérifie la ligne DATABASE_URL dans les Secrets de l'application (mot de passe Supabase)."
        )
        st.stop()
    from .data import loader

    if db.df("SELECT 1 FROM dividends LIMIT 1").empty:
        loader.load_dividends()
    return True


def styles() -> None:
    """Prépare la page (base, feuille de style) sans en-tête : pour les pages qui composent le leur."""
    _init_db()
    st.markdown(CSS, unsafe_allow_html=True)


def setup(label: str, title: str, intro: str | None = None) -> None:
    """En-tête de page à la charte (surtitre, titre, introduction) et barre latérale."""
    styles()
    st.markdown(f'<p class="elx-label">{label}</p>', unsafe_allow_html=True)
    st.title(title)
    if intro:
        st.markdown(intro)


def section(label: str, title: str) -> None:
    """Titre de section à la charte."""
    st.markdown(f'<p class="elx-label" style="margin-top:32px">{label}</p>', unsafe_allow_html=True)
    st.subheader(title)


def nb(x: float, dec: int = 0) -> str:
    """Nombre au format français avec espaces insécables."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    s = f"{x:,.{dec}f}".replace(",", " ").replace(".", ",")
    return s


def fcfa(x: float, dec: int = 0) -> str:
    """Montant formaté en francs CFA ; « — » si la valeur manque."""
    return "—" if x is None or (isinstance(x, float) and np.isnan(x)) else f"{nb(x, dec)} F"


def mfcfa(x: float) -> str:
    """Montant en millions de francs CFA."""
    return f"{nb(x / 1e6, 2)} M F"


def pct(x: float, dec: int = 1, signed: bool = False) -> str:
    """Pourcentage au format français, signé si demandé."""
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return "—"
    s = f"{x * 100:+.{dec}f}" if signed else f"{x * 100:.{dec}f}"
    return s.replace(".", ",") + " %"


def metric_cards(items: list[tuple[str, str, bool]]) -> None:
    """Rangée de cartes de même hauteur (2 par ligne sur mobile). items : (valeur, libellé, mise en avant)."""
    if not items:
        raise ValueError("au moins une carte attendue")
    cards = "".join(
        f'<div class="elx-card{" hl" if hl else ""}"><div class="elx-metric">{value}</div><div class="elx-sub">{sub}</div></div>'
        for value, sub, hl in items
    )
    st.markdown(f'<div class="elx-metrics" style="--n:{len(items)}">{cards}</div>', unsafe_allow_html=True)


def colored(x: float, text: str | None = None) -> str:
    """Texte HTML dont la classe dépend du signe de `x` (elx-pos, elx-neg ou neutre)."""
    cls = "elx-pos" if x > 0 else "elx-neg" if x < 0 else "elx-num"
    return f'<span class="{cls}">{text or pct(x, signed=True)}</span>'


def esc(text: object) -> str:
    """Texte venu de l'extérieur (flux RSS, sites) rendu inoffensif avant insertion dans du HTML."""
    return html.escape(str(text if text is not None else ""), quote=True)


def safe_url(url: object) -> str:
    """Adresse http(s) échappée pour un attribut href ; « # » pour toute autre forme (javascript:, data:…)."""
    raw = str(url or "").strip()
    return esc(raw) if urlparse(raw).scheme in ("http", "https") else "#"


def news_card(meta: str, url: object, title: object, detail: object, extra: str = "") -> None:
    """Article de veille : ligne d'informations (HTML sûr fourni par l'appelant), titre cliquable, résumé.

    Le titre, le résumé et l'adresse viennent de sites tiers : ils sont échappés ici.
    """
    st.markdown(
        f'<div class="elx-news"><div class="meta">{meta}</div>'
        f'<a href="{safe_url(url)}" target="_blank" rel="noopener noreferrer">{esc(title)}</a><br>'
        f'<span class="elx-sub">{esc(detail)}</span>{extra}</div>',
        unsafe_allow_html=True,
    )


SESSION_USER = "user"
GOOGLE_ERROR = "google_error"
ACTIVE_CHECK_S = 60.0  # un compte suspendu ou supprimé est déconnecté au plus tard après ce délai


def google_enabled() -> bool:
    """Vrai si la connexion Google est configurée (section [auth] des Secrets Streamlit)."""
    try:
        return "auth" in st.secrets
    except FileNotFoundError:  # aucun fichier de secrets (tests, poste local)
        return False


def google_signed_in() -> bool:
    """Vrai si la personne s'est identifiée auprès de Google dans ce navigateur (cookie Streamlit, 30 jours)."""
    return google_enabled() and bool(st.user.is_logged_in)


def _from_google() -> auth.User | None:
    """Compte de l'application lié à l'identité Google du navigateur ; None (erreur notée) en cas de refus."""
    email, verified = str(st.user.get("email") or ""), bool(st.user.get("email_verified"))
    try:
        user = auth.google_user(email, verified)
    except auth.AuthError as e:
        st.session_state[GOOGLE_ERROR] = str(e)
        return None
    st.session_state.pop(GOOGLE_ERROR, None)
    remember(user)
    return user


def current_user() -> auth.User | None:
    """Utilisateur connecté dans cette session du navigateur (e-mail et mot de passe, ou Google), ou None."""
    data = st.session_state.get(SESSION_USER)
    if not isinstance(data, dict):
        return _from_google() if auth.enabled() and google_signed_in() else None
    user = auth.User(str(data["id"]), str(data["email"]))
    checked = data.get("checked")
    if (
        isinstance(checked, float) and time.monotonic() - checked < ACTIVE_CHECK_S
    ):  # déjà vérifié à l'instant : pas de nouvelle requête
        return user
    if not auth.is_active(user.id):  # compte supprimé ou suspendu depuis la connexion : session fermée
        st.session_state.pop(SESSION_USER, None)
        return None
    data["checked"] = time.monotonic()
    return user


def remember(user: auth.User) -> None:
    """Ouvre la session de l'utilisateur dans ce navigateur."""
    st.session_state[SESSION_USER] = {"id": user.id, "email": user.email}


def locked() -> bool:
    """Vrai si l'utilisateur ne peut pas modifier les données communes (cours, BOC, veille, IA)."""
    if not auth.enabled():
        return False
    user = current_user()
    return user is None or not user.is_admin


def locked_note() -> None:
    """Explique pourquoi certains boutons sont grisés."""
    if locked():
        st.caption("Ces données se mettent à jour automatiquement plusieurs fois par jour : il n'y a rien à faire.")


def account_box() -> None:
    """Compte connecté et bouton de déconnexion, dans la barre latérale."""
    user = current_user()
    if user is None:
        return
    with st.sidebar:
        role = " · administrateur" if user.is_admin else ""
        st.markdown(f'<p class="elx-sub">Connecté : {esc(user.email)}{role}</p>', unsafe_allow_html=True)
        if st.button("Se déconnecter", icon=":material/logout:"):
            st.session_state.pop(SESSION_USER, None)
            st.cache_data.clear()
            if google_signed_in():
                st.logout()  # efface aussi le cookie Google, sinon la session se rouvrirait aussitôt
            st.rerun()


def sidebar() -> None:
    """Barre latérale : logotype « Elixir. », fraîcheur des cours et de la veille."""
    with st.sidebar:
        st.markdown('<div class="elx-logo">Elixir<span>.</span></div>', unsafe_allow_html=True)
        q = db.last_update("quotes") or db.last_update("prices")
        n = db.last_update("news")
        src = db.get_setting("quotes_source", "—")
        st.markdown(
            f'<p class="elx-sub">Cours : <span class="elx-num">{q or "jamais"}</span><br>'
            f'Source : {src}<br>Veille : <span class="elx-num">{n or "jamais"}</span> (UTC)</p>',
            unsafe_allow_html=True,
        )


def brand() -> None:
    """Nom de l'application « Mr investor. » en haut de chaque page, barre latérale ouverte ou repliée."""
    if not LOGO.exists():
        raise FileNotFoundError(f"logotype introuvable : {LOGO}")
    st.logo(str(LOGO), size="large")


def footer() -> None:
    """Pied de page à la charte : logotype et version du logiciel."""
    st.markdown(
        f'<div class="elx-foot"><span class="elx-logo">Elixir<span>.</span></span>'
        f' · <span class="elx-num">{APP_NAME} v{VERSION}</span></div>',
        unsafe_allow_html=True,
    )


def no_data_warning() -> bool:
    """Affiche un message et renvoie True si la base ne contient aucun cours."""
    from . import market

    if market.has_data():
        return False
    st.warning(
        "Aucun cours en base. Va dans **Réglages** pour importer ton historique BRVM_DATA_SCRAP "
        "ou télécharger les cours depuis Sika Finance."
    )
    return True
