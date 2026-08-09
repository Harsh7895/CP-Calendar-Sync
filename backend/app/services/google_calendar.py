import logging
from datetime import datetime, timedelta

from google.auth.transport.requests import Request as GoogleAuthRequest
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from app.core.security import decrypt_token, encrypt_token
from app.models.user import User
from app.services.google_oauth import build_credentials

logger = logging.getLogger(__name__)


class GoogleCalendarClient:
    """Thin wrapper around the Google Calendar API for a single user.

    Handles transparent access-token refresh and persists the refreshed
    token back onto the User row (encrypted) so subsequent calls reuse it
    instead of hitting Google's token endpoint every time.
    """

    def __init__(self, user: User):
        self.user = user
        refresh_token = decrypt_token(user.google_refresh_token_encrypted) if user.google_refresh_token_encrypted else None
        access_token = decrypt_token(user.google_access_token_encrypted) if user.google_access_token_encrypted else None
        self.credentials: Credentials = build_credentials(access_token, refresh_token)
        self._service = None

    def _ensure_fresh(self) -> None:
        if self.credentials.valid:
            return
        self.credentials.refresh(GoogleAuthRequest())
        self.user.google_access_token_encrypted = encrypt_token(self.credentials.token)
        if self.credentials.expiry:
            self.user.google_token_expiry = self.credentials.expiry.isoformat()

    @property
    def service(self):
        self._ensure_fresh()
        if self._service is None:
            self._service = build("calendar", "v3", credentials=self.credentials)
        return self._service

    def list_calendars(self) -> list[dict]:
        result = self.service.calendarList().list().execute()
        return [
            {"id": item["id"], "summary": item.get("summary", item["id"]), "primary": item.get("primary", False)}
            for item in result.get("items", [])
        ]

    def create_event(
        self,
        calendar_id: str,
        summary: str,
        description: str,
        start_time: datetime,
        end_time: datetime,
        reminder_minutes: list[int],
        color_id: str | None = None,
    ) -> str:
        body = {
            "summary": summary,
            "description": description,
            "start": {"dateTime": start_time.isoformat()},
            "end": {"dateTime": end_time.isoformat()},
            "reminders": {
                "useDefault": False,
                "overrides": [{"method": "popup", "minutes": m} for m in reminder_minutes],
            },
        }
        if color_id:
            body["colorId"] = color_id
        event = self.service.events().insert(calendarId=calendar_id, body=body).execute()
        return event["id"]

    def update_event(
        self,
        calendar_id: str,
        event_id: str,
        summary: str,
        description: str,
        start_time: datetime,
        end_time: datetime,
        reminder_minutes: list[int],
        color_id: str | None = None,
    ) -> None:
        body = {
            "summary": summary,
            "description": description,
            "start": {"dateTime": start_time.isoformat()},
            "end": {"dateTime": end_time.isoformat()},
            "reminders": {
                "useDefault": False,
                "overrides": [{"method": "popup", "minutes": m} for m in reminder_minutes],
            },
        }
        if color_id:
            body["colorId"] = color_id
        try:
            self.service.events().patch(calendarId=calendar_id, eventId=event_id, body=body).execute()
        except HttpError as exc:
            if exc.resp.status == 404:
                logger.warning("Google event %s not found on update; it may have been deleted manually.", event_id)
                raise
            raise

    def delete_event(self, calendar_id: str, event_id: str) -> None:
        try:
            self.service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
        except HttpError as exc:
            if exc.resp.status == 404 or exc.resp.status == 410:
                logger.info("Google event %s already gone; treating delete as success.", event_id)
                return
            raise


def build_event_description(contest_url: str | None, platform_name: str) -> str:
    lines = [f"Platform: {platform_name}"]
    if contest_url:
        lines.append(f"Link: {contest_url}")
    lines.append("Synced automatically by CP Calendar Sync.")
    return "\n".join(lines)
