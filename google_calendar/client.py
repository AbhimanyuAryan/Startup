"""Google Calendar API client wrapper."""

import json
import os
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import anyio
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError

from .models import CalendarEventRequest, CalendarEventResponse


class GoogleCalendarError(Exception):
    """Base exception for Google Calendar errors."""

    pass


class AuthenticationError(GoogleCalendarError):
    """Raised when authentication fails."""

    pass


class CalendarNotFoundError(GoogleCalendarError):
    """Raised when the specified calendar is not found."""

    pass


class EventCreationError(GoogleCalendarError):
    """Raised when event creation fails."""

    pass


class QuotaExceededError(GoogleCalendarError):
    """Raised when API quota is exceeded."""

    pass


class InvalidEventError(GoogleCalendarError):
    """Raised when event data is invalid."""

    pass


class GoogleCalendarClient:
    """Client for interacting with Google Calendar API."""

    SCOPES = [
        "https://www.googleapis.com/auth/calendar",
        "https://www.googleapis.com/auth/calendar.events",
    ]

    def __init__(
        self,
        oauth_credentials_file: Optional[str] = None,
        token_file: Optional[str] = None,
        default_calendar_id: str = "primary",
    ):
        """
        Initialize the Google Calendar client with OAuth 2.0.

        Args:
            oauth_credentials_file: Path to OAuth client credentials JSON file
            token_file: Path to store/load the user's access token
            default_calendar_id: Default calendar ID for operations
        """
        self.default_calendar_id = default_calendar_id
        self._service = None

        # Load credentials paths from environment or parameters
        self.oauth_file = oauth_credentials_file or os.getenv("GOOGLE_OAUTH_CREDENTIALS_FILE")
        self.token_file = token_file or os.getenv("GOOGLE_TOKEN_FILE", "./google_token.json")

        if not self.oauth_file or not os.path.exists(self.oauth_file):
            raise AuthenticationError(
                "No OAuth credentials file found. Set GOOGLE_OAUTH_CREDENTIALS_FILE "
                "environment variable to point to your OAuth client credentials JSON."
            )

        self.credentials = self._get_credentials()

    def _get_credentials(self) -> Credentials:
        """Get or refresh OAuth credentials."""
        creds = None

        # Load existing token if available
        if os.path.exists(self.token_file):
            creds = Credentials.from_authorized_user_file(self.token_file, self.SCOPES)

        # If no valid credentials, run OAuth flow
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.oauth_file, self.SCOPES
                )
                creds = flow.run_local_server(port=0)

            # Save credentials for next run
            with open(self.token_file, "w") as token:
                token.write(creds.to_json())

        return creds

    @property
    def service(self):
        """Lazy-load the Calendar API service."""
        if self._service is None:
            self._service = build("calendar", "v3", credentials=self.credentials)
        return self._service

    def _build_event_body(self, request: CalendarEventRequest) -> dict:
        """Build the event body for the Calendar API."""
        end_time = request.start_time + timedelta(minutes=request.duration_minutes)

        event = {
            "summary": request.title,
            "start": {
                "dateTime": request.start_time.isoformat(),
                "timeZone": request.timezone,
            },
            "end": {
                "dateTime": end_time.isoformat(),
                "timeZone": request.timezone,
            },
        }

        if request.description:
            event["description"] = request.description

        if request.location:
            event["location"] = request.location

        if request.attendees:
            event["attendees"] = [{"email": email} for email in request.attendees]

        if request.add_google_meet:
            event["conferenceData"] = {
                "createRequest": {
                    "requestId": str(uuid.uuid4()),
                    "conferenceSolutionKey": {"type": "hangoutsMeet"},
                }
            }

        if request.recurrence:
            event["recurrence"] = [request.recurrence.to_rrule()]

        if request.reminders:
            event["reminders"] = {
                "useDefault": False,
                "overrides": [
                    {"method": r.method.value, "minutes": r.minutes_before}
                    for r in request.reminders
                ],
            }

        return event

    async def create_event(
        self,
        request: CalendarEventRequest,
        calendar_id: Optional[str] = None,
        send_notifications: bool = True,
    ) -> CalendarEventResponse:
        """
        Create a calendar event.

        Args:
            request: The event creation request
            calendar_id: Target calendar ID (defaults to configured calendar)
            send_notifications: Whether to send email notifications to attendees

        Returns:
            CalendarEventResponse with created event details
        """
        calendar_id = calendar_id or self.default_calendar_id
        event_body = self._build_event_body(request)

        def _create():
            try:
                return self.service.events().insert(
                    calendarId=calendar_id,
                    body=event_body,
                    conferenceDataVersion=1 if request.add_google_meet else 0,
                    sendNotifications=send_notifications,
                ).execute()
            except HttpError as e:
                if e.resp.status == 404:
                    raise CalendarNotFoundError(f"Calendar not found: {calendar_id}")
                elif e.resp.status == 429:
                    raise QuotaExceededError("Google Calendar API quota exceeded")
                elif e.resp.status == 400:
                    raise InvalidEventError(f"Invalid event data: {e.reason}")
                else:
                    raise EventCreationError(f"Failed to create event: {e.reason}")

        result = await anyio.to_thread.run_sync(_create)

        # Extract Meet link if available
        meet_link = None
        if request.add_google_meet and "conferenceData" in result:
            entry_points = result.get("conferenceData", {}).get("entryPoints", [])
            for ep in entry_points:
                if ep.get("entryPointType") == "video":
                    meet_link = ep.get("uri")
                    break

        return CalendarEventResponse(
            event_id=result["id"],
            html_link=result["htmlLink"],
            summary=result.get("summary", request.title),
            start_time=result["start"].get("dateTime", result["start"].get("date")),
            end_time=result["end"].get("dateTime", result["end"].get("date")),
            meet_link=meet_link,
            attendees=[a["email"] for a in result.get("attendees", [])],
            status=result.get("status", "confirmed"),
        )

    async def list_events(
        self,
        calendar_id: Optional[str] = None,
        time_min: Optional[datetime] = None,
        time_max: Optional[datetime] = None,
        max_results: int = 10,
    ) -> list[dict]:
        """List upcoming events."""
        calendar_id = calendar_id or self.default_calendar_id
        time_min = time_min or datetime.utcnow()

        def _list():
            return self.service.events().list(
                calendarId=calendar_id,
                timeMin=time_min.isoformat() + "Z",
                timeMax=time_max.isoformat() + "Z" if time_max else None,
                maxResults=max_results,
                singleEvents=True,
                orderBy="startTime",
            ).execute()

        result = await anyio.to_thread.run_sync(_list)
        return result.get("items", [])


# Singleton instance for reuse
_client: Optional[GoogleCalendarClient] = None


def get_calendar_client() -> GoogleCalendarClient:
    """Get or create the Google Calendar client singleton."""
    global _client
    if _client is None:
        _client = GoogleCalendarClient(
            default_calendar_id=os.getenv("GOOGLE_CALENDAR_ID", "primary")
        )
    return _client
