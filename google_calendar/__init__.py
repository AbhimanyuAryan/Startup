"""Google Calendar integration module."""

from .client import (
    GoogleCalendarClient,
    GoogleCalendarError,
    AuthenticationError,
    CalendarNotFoundError,
    EventCreationError,
    QuotaExceededError,
    InvalidEventError,
    get_calendar_client,
)
from .models import (
    CalendarEventRequest,
    CalendarEventResponse,
    Recurrence,
    RecurrenceFrequency,
    Reminder,
    ReminderMethod,
)

__all__ = [
    "GoogleCalendarClient",
    "GoogleCalendarError",
    "AuthenticationError",
    "CalendarNotFoundError",
    "EventCreationError",
    "QuotaExceededError",
    "InvalidEventError",
    "get_calendar_client",
    "CalendarEventRequest",
    "CalendarEventResponse",
    "Recurrence",
    "RecurrenceFrequency",
    "Reminder",
    "ReminderMethod",
]
