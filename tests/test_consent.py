"""Consentement OAuth : appels au service de comptes (simulés), validation des identifiants et des réponses."""

from typing import Any

import pytest

from brvm import auth, config, consent

AID = "8f1c2d3e-4b5a-6978-a1b2-c3d4e5f60718"


class FakeResponse:
    """Réponse HTTP minimale."""

    def __init__(self, status: int, payload: Any) -> None:
        self.status_code, self._payload = status, payload

    def json(self) -> Any:
        """Corps JSON."""
        return self._payload


@pytest.fixture
def calls(monkeypatch):
    """Enregistre les appels et renvoie les réponses préparées par chemin."""
    answers: dict[str, FakeResponse] = {}
    seen: list[tuple[str, str, dict, dict | None]] = []

    def fake(method: str, url: str, json=None, headers=None, timeout=None):
        path = url.split("/auth/v1/", 1)[1]
        seen.append((method, path, headers or {}, json))
        return answers[path]

    monkeypatch.setattr(consent.requests, "request", fake)
    return answers, seen


def test_invalid_authorization_id_is_refused():
    for bad in ("", "abc", "../admin/users", "x" * 200):
        with pytest.raises(auth.AuthError):
            consent.check_id(bad)


def test_password_session_then_details_and_approval(calls):
    answers, seen = calls
    answers["token?grant_type=password"] = FakeResponse(200, {"access_token": "jeton-utilisateur"})
    answers[f"oauth/authorizations/{AID}"] = FakeResponse(
        200,
        {"authorization_id": AID, "client": {"name": "Claude"}, "redirect_uri": "https://claude.ai/cb", "scope": "openid email"},
    )
    answers[f"oauth/authorizations/{AID}/consent"] = FakeResponse(200, {"redirect_url": "https://claude.ai/cb?code=abc"})
    token = consent.password_session("Ami@Example.com", "motdepasse1")
    req = consent.details(AID, token)
    assert req.client == "Claude" and req.scopes == ("openid", "email") and req.already is None
    assert consent.decide(AID, token, approve=True) == "https://claude.ai/cb?code=abc"
    assert seen[0][3] == {"email": "ami@example.com", "password": "motdepasse1"}
    assert seen[1][2]["Authorization"] == "Bearer jeton-utilisateur"
    assert seen[2][3] == {"action": "approve"}


def test_already_consented_returns_redirect(calls):
    answers, _ = calls
    answers[f"oauth/authorizations/{AID}"] = FakeResponse(200, {"redirect_url": "https://claude.ai/cb?code=xyz"})
    assert consent.details(AID, "t").already == "https://claude.ai/cb?code=xyz"


def test_refusals_become_readable_errors(calls):
    answers, _ = calls
    answers["token?grant_type=password"] = FakeResponse(400, {"error_description": "Invalid login credentials"})
    with pytest.raises(auth.AuthError, match="incorrect"):
        consent.password_session("ami@example.com", "mauvais-mdp")
    answers[f"oauth/authorizations/{AID}/consent"] = FakeResponse(200, {"redirect_url": "javascript:alert(1)"})
    with pytest.raises(auth.AuthError, match="retour"):
        consent.decide(AID, "t", approve=False)


def test_server_session_needs_secret_key_and_uses_magic_link(calls, monkeypatch):
    answers, seen = calls
    user = auth.User("u1", "ami@example.com")
    monkeypatch.setattr(config, "SUPABASE_SECRET_KEY", "")
    with pytest.raises(auth.AuthError, match="mot de passe"):
        consent.server_session(user)
    monkeypatch.setattr(config, "SUPABASE_SECRET_KEY", "sb_secret_test")
    answers["admin/generate_link"] = FakeResponse(200, {"properties": {"hashed_token": "h4sh"}})
    answers["verify"] = FakeResponse(200, {"access_token": "jeton-serveur"})
    assert consent.server_session(user) == "jeton-serveur"
    assert seen[0][2]["apikey"] == "sb_secret_test" and seen[0][3] == {"type": "magiclink", "email": "ami@example.com"}
    assert seen[1][3] == {"type": "magiclink", "token_hash": "h4sh"} and seen[1][2]["apikey"] != "sb_secret_test"
