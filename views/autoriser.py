"""Page Connecter Claude : mode d'emploi du connecteur, et écran d'autorisation demandé par Claude (OAuth)."""

# DÉROGATION règle 4 : page Streamlit exécutée de haut en bas à chaque interaction ;
# les appels au service de comptes sont dans brvm/consent.py, la page ne fait qu'afficher et demander.
import streamlit as st

from brvm import auth, consent, ui

CONNECTOR_URL = "https://qgacshdterhwnyhylazq.supabase.co/functions/v1/mr-investor-mcp"
FLOW = "consent_flow"  # {"id": authorization_id, "token": jeton} pendant la demande en cours, jamais affiché
CAN_DO = (
    "lire tes portefeuilles, tes opérations, tes objectifs, tes notes et ton journal de recommandations ;",
    "lire les données de marché communes (cours, bulletin officiel, agenda, dividendes, rapports, veille) ;",
    "inscrire des recommandations dans ton journal, ta note du jour, et une opération quand tu le lui demandes.",
)
CANNOT_DO = (
    "Il ne voit jamais les comptes des autres utilisateurs, ne passe aucun ordre en bourse et ne connaît pas ton mot de passe."
)


def how_to() -> None:
    """Mode d'emploi : ajouter le connecteur Mr investor dans son compte Claude."""
    ui.section("Mode d'emploi", "Utiliser Mr investor avec ton compte Claude")
    st.markdown(
        "1. Dans Claude (claude.ai ou l'application), ouvre **Réglages → Connecteurs → Ajouter un connecteur personnalisé**.\n"
        "2. Nom : **Mr investor**. Adresse :"
    )
    st.code(CONNECTOR_URL, language=None)
    st.markdown(
        "3. Clique sur **Se connecter** : Claude t'envoie sur cette page pour autoriser l'accès à ton compte Mr investor.\n"
        "4. Dans une conversation, active le connecteur et demande par exemple : *« Analyse mon portefeuille avec le "
        "dernier bulletin et propose un plan d'ordres »*. Claude cite ses sources, compte les frais et inscrit ses "
        "propositions dans ton **Journal de l'analyste**."
    )
    st.caption(f"Ce que Claude pourra faire : {' '.join(CAN_DO)} {CANNOT_DO}")


def sign_in_form() -> str | None:
    """Jeton d'accès obtenu par e-mail et mot de passe (None tant que le formulaire n'est pas validé)."""
    with st.form("autoriser_connexion"):
        st.markdown("Connecte-toi avec ton compte Mr investor pour continuer.")
        email = st.text_input("E-mail", autocomplete="email")
        password = st.text_input("Mot de passe", type="password", autocomplete="current-password")
        if not st.form_submit_button("Continuer", type="primary", icon=":material/login:"):
            return None
    try:
        return consent.password_session(email, password)
    except auth.AuthError as e:
        st.error(str(e))
        return None


def obtain_token(flow_id: str) -> str | None:
    """Jeton de la personne pour cette demande : session déjà ouverte, connexion de l'application, ou formulaire."""
    flow = st.session_state.get(FLOW)
    if isinstance(flow, dict) and flow.get("id") == flow_id:
        return str(flow["token"])
    user = ui.current_user()
    token = None
    if user is not None and consent.server_available():
        try:
            token = consent.server_session(user)
        except auth.AuthError as e:
            st.warning(str(e))
    if token is None:
        token = sign_in_form()
        if token is None and ui.google_enabled() and not ui.google_signed_in():
            st.caption(
                "Tu te connectes d'habitude avec Google ? Ouvre d'abord Mr investor et connecte-toi avec Google dans ce "
                "navigateur, puis relance la connexion depuis Claude."
            )
    if token is not None:
        st.session_state[FLOW] = {"id": flow_id, "token": token}
    return token


def show_request(flow_id: str, token: str) -> None:
    """Demande d'autorisation : qui demande, pour faire quoi ; boutons Autoriser et Refuser."""
    try:
        req = consent.details(flow_id, token)
    except auth.AuthError as e:
        st.session_state.pop(FLOW, None)
        st.error(f"{e} La demande a peut-être expiré : relance la connexion depuis Claude.")
        return
    if req.already:
        st.success("Accès déjà autorisé.", icon=":material/check_circle:")
        st.link_button("Revenir à Claude", req.already, type="primary", icon=":material/arrow_forward:")
        return
    with st.container(border=True):
        st.markdown(f"#### {ui.esc(req.client)} demande l'accès à ton compte Mr investor")
        st.markdown("Il pourra :\n" + "\n".join(f"- {line}" for line in CAN_DO))
        st.caption(CANNOT_DO + " Tu peux retirer cet accès à tout moment dans les réglages de Claude (Connecteurs).")
        if req.scopes:
            st.caption("Informations de compte demandées : " + ", ".join(consent.SCOPES.get(s, s) for s in req.scopes) + ".")
        yes, no = st.columns(2)
        approve = yes.button("Autoriser", type="primary", icon=":material/check:", width="stretch")
        deny = no.button("Refuser", icon=":material/close:", width="stretch")
    if approve or deny:
        try:
            url = consent.decide(flow_id, token, approve=bool(approve))
        except auth.AuthError as e:
            st.error(str(e))
            return
        st.session_state.pop(FLOW, None)
        if approve:
            st.success("C'est fait : Claude peut maintenant utiliser ton compte Mr investor.", icon=":material/check_circle:")
        else:
            st.info("Demande refusée : Claude n'a pas accès à ton compte.", icon=":material/block:")
        st.link_button("Revenir à Claude", url, type="primary", icon=":material/arrow_forward:")


ui.setup(
    "Connecter Claude",
    "Ton analyste Claude, avec ton propre compte",
    "Le connecteur Mr investor donne à Claude un accès limité à ton compte : tes portefeuilles et les données de "
    "marché, rien d'autre. Ton abonnement Claude, tes données.",
)
authorization_id = st.query_params.get("authorization_id", "")
if not authorization_id:
    how_to()
    st.stop()
try:
    consent.check_id(authorization_id)
except auth.AuthError as e:
    st.error(str(e))
    st.stop()
ui.section("Autorisation", "Claude demande à se connecter")
access = obtain_token(authorization_id)
if access is not None:
    show_request(authorization_id, access)
