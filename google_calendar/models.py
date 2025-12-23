"""Pydantic models for Google Calendar events."""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field, field_validator


class RecurrenceFrequency(str, Enum):
    """Supported recurrence frequencies."""

    DAILY = "DAILY"
    WEEKLY = "WEEKLY"
    MONTHLY = "MONTHLY"
    YEARLY = "YEARLY"


class ReminderMethod(str, Enum):
    """Reminder notification methods."""

    EMAIL = "email"
    POPUP = "popup"


class Reminder(BaseModel):
    """Event reminder configuration."""

    method: ReminderMethod = ReminderMethod.POPUP
    minutes_before: int = Field(default=30, ge=0, le=40320)  # Max 4 weeks


class Recurrence(BaseModel):
    """Recurring event configuration."""

    frequency: RecurrenceFrequency
    interval: int = Field(default=1, ge=1, le=99)
    count: Optional[int] = Field(default=None, ge=1, le=999)
    until: Optional[datetime] = None

    def to_rrule(self) -> str:
        """Convert to iCalendar RRULE format."""
        rule = f"RRULE:FREQ={self.frequency.value};INTERVAL={self.interval}"
        if self.count:
            rule += f";COUNT={self.count}"
        elif self.until:
            rule += f";UNTIL={self.until.strftime('%Y%m%dT%H%M%SZ')}"
        return rule


class CalendarEventRequest(BaseModel):
    """Request model for creating a calendar event."""

    title: str = Field(..., min_length=1, max_length=1024)
    start_time: datetime
    duration_minutes: int = Field(default=60, ge=15, le=1440)
    attendees: list[str] = Field(default_factory=list)
    description: Optional[str] = Field(default=None, max_length=8192)
    location: Optional[str] = Field(default=None, max_length=1024)
    add_google_meet: bool = True
    recurrence: Optional[Recurrence] = None
    reminders: list[Reminder] = Field(
        default_factory=lambda: [
            Reminder(method=ReminderMethod.POPUP, minutes_before=10),
            Reminder(method=ReminderMethod.EMAIL, minutes_before=1440),
        ]
    )
    timezone: str = Field(default="America/Los_Angeles")

    @field_validator("attendees")
    @classmethod
    def validate_attendees(cls, v: list[str]) -> list[str]:
        """Validate attendee email format."""
        import re

        email_pattern = re.compile(
            r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
        )
        for email in v:
            if not email_pattern.match(email):
                raise ValueError(f"Invalid email format: {email}")
        return v


class CalendarEventResponse(BaseModel):
    """Response model for created calendar event."""

    event_id: str
    html_link: str
    summary: str
    start_time: str
    end_time: str
    meet_link: Optional[str] = None
    attendees: list[str] = Field(default_factory=list)
    status: str = "confirmed"
