import os
from dataclasses import dataclass

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

from app.core.config import get_settings

settings = get_settings()

# Google expands short scope aliases ("email", "profile") to their full
# https://www.googleapis.com/auth/userinfo.* URIs in the token response.
# oauthlib's default strict scope-change check treats that expansion as a
# mismatch and raises Warning (subclass of Exception) instead of just
# warning, even though the granted permissions are identical. This must be
# set before any fetch_token() call.
os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")


def _build_flow(state: str | None = None) -> Flow:
    client_config = {
        "web": {
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
            "redirect_uris": [settings.google_redirect_uri],
        }
    }
    return Flow.from_client_config(
        client_config,
        scopes=settings.google_oauth_scopes,
        state=state,
        redirect_uri=settings.google_redirect_uri,
    )


def build_authorization_url() -> tuple[str, str]:
    """Returns (authorization_url, state). The state should be stashed in a
    short-lived cookie/session and verified on callback to prevent CSRF."""
    flow = _build_flow()
    authorization_url, state = flow.authorization_url(
        access_type="offline",  # required to receive a refresh_token
        include_granted_scopes="true",
        prompt="consent",  # forces refresh_token on every login, not just first
    )
    return authorization_url, state


@dataclass
class GoogleTokenBundle:
    access_token: str
    refresh_token: str | None
    expiry_iso: str | None
    google_id: str
    email: str
    name: str | None
    picture_url: str | None


def exchange_code_for_tokens(code: str, state: str) -> GoogleTokenBundle:
    flow = _build_flow(state=state)
    flow.fetch_token(code=code)
    credentials: Credentials = flow.credentials

    oauth2_service = build("oauth2", "v2", credentials=credentials)
    userinfo = oauth2_service.userinfo().get().execute()

    return GoogleTokenBundle(
        access_token=credentials.token,
        refresh_token=credentials.refresh_token,
        expiry_iso=credentials.expiry.isoformat() if credentials.expiry else None,
        google_id=userinfo["id"],
        email=userinfo["email"],
        name=userinfo.get("name"),
        picture_url=userinfo.get("picture"),
    )


def build_credentials(access_token: str, refresh_token: str | None) -> Credentials:
    return Credentials(
        token=access_token,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        scopes=settings.google_oauth_scopes,
    )
