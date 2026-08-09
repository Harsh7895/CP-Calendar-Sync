"""Google OAuth login/callback/logout and the current-user endpoint."""

import logging

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.security import create_access_token, create_refresh_token, encrypt_token
from app.db.session import get_db
from app.models.user import User
from app.models.user_settings import UserSettings
from app.schemas.user import UserRead
from app.services.google_oauth import build_authorization_url, exchange_code_for_tokens

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])
settings = get_settings()

OAUTH_STATE_COOKIE = "cpcal_oauth_state"


@router.get("/google/login")
async def google_login(response: Response):
    authorization_url, state = build_authorization_url()
    redirect = RedirectResponse(url=authorization_url)
    redirect.set_cookie(
        OAUTH_STATE_COOKIE, state, httponly=True, secure=not settings.debug, samesite="lax", max_age=600
    )
    return redirect


@router.get("/google/callback")
async def google_callback(
    code: str,
    state: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    oauth_state: str | None = Cookie(default=None, alias=OAUTH_STATE_COOKIE),
):
    if oauth_state is None or oauth_state != state:
        raise HTTPException(status_code=400, detail="Invalid OAuth state (possible CSRF)")

    token_bundle = exchange_code_for_tokens(code, state)

    result = await db.execute(select(User).where(User.google_id == token_bundle.google_id))
    user = result.scalar_one_or_none()

    if user is None:
        user = User(
            google_id=token_bundle.google_id,
            email=token_bundle.email,
            name=token_bundle.name,
            picture_url=token_bundle.picture_url,
        )
        db.add(user)
        await db.flush()
        db.add(UserSettings(user_id=user.id))
    else:
        user.email = token_bundle.email
        user.name = token_bundle.name
        user.picture_url = token_bundle.picture_url

    user.google_access_token_encrypted = encrypt_token(token_bundle.access_token)
    if token_bundle.refresh_token:
        # Google only returns a refresh_token on first consent; keep the
        # existing one if this is a re-login without a fresh grant.
        user.google_refresh_token_encrypted = encrypt_token(token_bundle.refresh_token)
    user.google_token_expiry = token_bundle.expiry_iso

    await db.commit()

    access_token = create_access_token(user.id)
    refresh_token = create_refresh_token(user.id)

    redirect = RedirectResponse(url=f"{settings.frontend_base_url}/dashboard")
    redirect.delete_cookie(OAUTH_STATE_COOKIE)
    redirect.set_cookie(
        settings.session_cookie_name,
        access_token,
        httponly=True,
        secure=not settings.debug,
        samesite="lax",
        max_age=settings.access_token_expire_minutes * 60,
    )
    redirect.set_cookie(
        settings.refresh_cookie_name,
        refresh_token,
        httponly=True,
        secure=not settings.debug,
        samesite="lax",
        max_age=settings.refresh_token_expire_minutes * 60,
    )
    return redirect


@router.post("/logout")
async def logout(response: Response):
    response.delete_cookie(settings.session_cookie_name)
    response.delete_cookie(settings.refresh_cookie_name)
    return {"detail": "logged out"}


@router.get("/me", response_model=UserRead)
async def me(current_user: User = Depends(get_current_user)):
    return current_user
