"""Consentement OAuth : autoriser un client (Claude) à utiliser le connecteur Mr investor au nom d'un compte.

Contrat
- Supabase Auth (serveur OAuth 2.1) redirige vers la page « Autoriser » avec un `authorization_id`.
- Pour lire la demande puis l'approuver, il faut une session Supabase de la personne :
  - par son e-mail et son mot de passe (password_session) ;
  - ou, si elle est déjà connectée à l'application (par exemple avec Google), par une session ouverte côté serveur
    avec la clé secrète du projet (server_session, nécessite SUPABASE_SECRET_KEY dans les Secrets).
- details() renvoie le client demandeur et les droits ; decide() approuve ou refuse et renvoie l'adresse de retour.
- Les jetons ne sont jamais affichés ni journalisés ; AuthError (message en français) en cas de refus.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

import requests

from . import auth, config

TIMEOUT_S = 15
AUTH_ID = re.compile(r"^[A-Za-z0-9_-]{8,128}$")
SECRET_ENV = "SUPABASE_SECRET_KEY"  # lue à chaque appel : facultative, ajoutée dans les Secrets Streamlit
SCOPES = {
    "openid": "confirmer ton identité",
    "email": "connaître ton adresse e-mail",
    "profile": "connaître ton nom",
}


@dataclass(frozen=True)
class Request:
    """Demande d'autorisation : client, adresse de retour, droits demandés (ou déjà accordée)."""

    client: str
    redirect_uri: str
    scopes: tuple[str, ...]
    already: str | None = None  # adresse de retour si la personne a déjà consenti


def check_id(authorization_id: str) -> str:
    """Identifiant de demande valide ; AuthError sinon."""
    if not AUTH_ID.match(authorization_id or ""):
        raise auth.AuthError("Lien d'autorisation invalide : relance la connexion depuis Claude.")
    return authorization_id


def _secret() -> str:
    """Clé secrète du projet (Secrets Streamlit), ou chaîne vide si elle n'est pas configurée."""
    return os.getenv(SECRET_ENV, "").strip()


def _call(
    method: str, path: str, token: str | None = None, body: dict[str, Any] | None = None, secret: bool = False
) -> dict[str, Any]:
    """Appel à l'API Supabase Auth ; AuthError lisible si le service refuse ou ne répond pas."""
    key = _secret() if secret else config.SUPABASE_PUBLISHABLE_KEY
    headers = {"apikey": key, "Content-Type": "application/json"}
    if token or secret:
        headers["Authorization"] = f"Bearer {token or key}"
    try:
        r = requests.request(method, f"{config.SUPABASE_URL}/auth/v1/{path}", json=body, headers=headers, timeout=TIMEOUT_S)
    except requests.RequestException as e:
        raise auth.AuthError("Service de comptes injoignable : réessaie dans un instant.") from e
    try:
        payload = r.json()
    except ValueError:
        payload = {}
    if r.status_code >= 400:
        raise auth.AuthError(auth._message(payload if isinstance(payload, dict) else {}))
    if not isinstance(payload, dict):
        raise auth.AuthError("Réponse inattendue du service de comptes.")
    return payload


def _token(payload: dict[str, Any]) -> str:
    """Jeton d'accès d'une réponse de session ; AuthError s'il manque."""
    token = payload.get("access_token")
    if not isinstance(token, str) or not token:
        raise auth.AuthError("Session refusée par le service de comptes.")
    return token


def password_session(email: str, password: str) -> str:
    """Jeton d'accès de la personne, par e-mail et mot de passe."""
    address = auth._check_credentials(email, password)
    return _token(_call("POST", "token?grant_type=password", body={"email": address, "password": password}))


def server_available() -> bool:
    """Vrai si la clé secrète du projet est configurée (session ouverte pour une personne déjà connectée)."""
    return bool(_secret())


def server_session(user: auth.User) -> str:
    """Jeton d'accès d'une personne déjà connectée à l'application, ouvert côté serveur (lien magique non envoyé)."""
    if not server_available():
        raise auth.AuthError("Connexion par l'application indisponible : saisis ton e-mail et ton mot de passe.")
    link = _call("POST", "admin/generate_link", body={"type": "magiclink", "email": user.email}, secret=True)
    hashed = link.get("hashed_token") or (link.get("properties") or {}).get("hashed_token")
    if not isinstance(hashed, str) or not hashed:
        raise auth.AuthError("Ouverture de session impossible pour le moment.")
    return _token(_call("POST", "verify", body={"type": "magiclink", "token_hash": hashed}))


def details(authorization_id: str, token: str) -> Request:
    """Client demandeur et droits demandés ; `already` renseigné si la personne avait déjà consenti."""
    data = _call("GET", f"oauth/authorizations/{check_id(authorization_id)}", token=token)
    if "authorization_id" not in data and data.get("redirect_url"):
        return Request("", "", (), already=str(data["redirect_url"]))
    client = data.get("client") or {}
    name = str(client.get("name") or client.get("client_name") or "Application inconnue")
    scopes = tuple(s for s in str(data.get("scope") or "").split() if s)
    return Request(name, str(data.get("redirect_uri") or ""), scopes)


def decide(authorization_id: str, token: str, approve: bool) -> str:
    """Approuve ou refuse la demande ; renvoie l'adresse où renvoyer la personne (vers Claude)."""
    data = _call("POST", f"oauth/authorizations/{check_id(authorization_id)}/consent", token=token,
                 body={"action": "approve" if approve else "deny"})  # fmt: skip
    url = data.get("redirect_url")
    if not isinstance(url, str) or not url.startswith("https://"):
        raise auth.AuthError("Adresse de retour invalide : relance la connexion depuis Claude.")
    return url
