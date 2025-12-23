import os
from datetime import datetime, timedelta
from typing import Literal, Optional

from dotenv import load_dotenv
from fastmcp import FastMCP, Context
from fastmcp.exceptions import ToolError

from google_calendar import (
    CalendarEventRequest,
    GoogleCalendarError,
    Recurrence,
    RecurrenceFrequency,
    Reminder,
    ReminderMethod,
    get_calendar_client,
)

load_dotenv()

mcp = FastMCP(name="Calendar MCP")


# Linear Tools
@mcp.tool()
async def create_linear_issue(
    title: str,
    description: str,
    team_id: Optional[str] = None,
) -> dict:
    """Create a new issue in Linear."""
    # TODO: Implement Linear API integration
    return {
        "status": "success",
        "message": f"Created issue: {title}",
    }


@mcp.tool()
async def list_linear_issues(
    limit: int = 10,
) -> dict:
    """List issues from Linear."""
    # TODO: Implement Linear API integration
    return {
        "status": "success",
        "issues": [],
    }


# Email Tools
@mcp.tool()
async def send_email(
    to: str,
    subject: str,
    body: str,
) -> dict:
    """Send an email."""
    # TODO: Implement email sending
    return {
        "status": "success",
        "message": f"Email sent to {to}",
    }


@mcp.tool()
async def list_emails(
    limit: int = 10,
) -> dict:
    """List recent emails."""
    # TODO: Implement email listing
    return {
        "status": "success",
        "emails": [],
    }


# Google Calendar Tools
@mcp.tool()
async def create_calendar_meeting(
    title: str,
    start_time: str,
    duration_minutes: int = 60,
    attendees: list[str] | None = None,
    description: str | None = None,
    location: str | None = None,
    add_google_meet: bool = True,
    timezone: str = "America/Los_Angeles",
    ctx: Context = None,
) -> dict:
    """
    Create a new meeting in Google Calendar with optional Google Meet video conferencing.

    Args:
        title: Meeting title/summary
        start_time: Start time in ISO 8601 format (e.g., "2025-01-15T14:00:00")
        duration_minutes: Meeting duration in minutes (default: 60, min: 15, max: 1440)
        attendees: List of attendee email addresses
        description: Meeting description/agenda
        location: Physical location or address
        add_google_meet: Whether to add Google Meet video conferencing (default: True)
        timezone: Timezone for the meeting (default: America/Los_Angeles)

    Returns:
        Dictionary with event_id, html_link, meet_link (if enabled), and other details
    """
    try:
        if ctx:
            await ctx.info(f"Creating calendar meeting: {title}")

        # Parse the start time
        try:
            parsed_start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
        except ValueError as e:
            raise ToolError(
                f"Invalid start_time format. Use ISO 8601 (e.g., '2025-01-15T14:00:00'): {e}"
            )

        if duration_minutes < 15 or duration_minutes > 1440:
            raise ToolError("duration_minutes must be between 15 and 1440 (24 hours)")

        request = CalendarEventRequest(
            title=title,
            start_time=parsed_start,
            duration_minutes=duration_minutes,
            attendees=attendees or [],
            description=description,
            location=location,
            add_google_meet=add_google_meet,
            timezone=timezone,
        )

        client = get_calendar_client()
        response = await client.create_event(request)

        if ctx:
            await ctx.info(f"Meeting created successfully: {response.event_id}")

        return {
            "status": "success",
            "event_id": response.event_id,
            "html_link": response.html_link,
            "meet_link": response.meet_link,
            "summary": response.summary,
            "start_time": response.start_time,
            "end_time": response.end_time,
            "attendees": response.attendees,
        }

    except GoogleCalendarError as e:
        raise ToolError(f"Calendar error: {str(e)}")
    except Exception as e:
        raise ToolError(f"Unexpected error creating meeting: {str(e)}")


@mcp.tool()
async def create_recurring_meeting(
    title: str,
    start_time: str,
    duration_minutes: int = 60,
    recurrence_frequency: Literal["DAILY", "WEEKLY", "MONTHLY", "YEARLY"] = "WEEKLY",
    recurrence_interval: int = 1,
    recurrence_count: int | None = None,
    recurrence_until: str | None = None,
    attendees: list[str] | None = None,
    description: str | None = None,
    location: str | None = None,
    add_google_meet: bool = True,
    timezone: str = "America/Los_Angeles",
    ctx: Context = None,
) -> dict:
    """
    Create a recurring meeting in Google Calendar with Google Meet.

    Args:
        title: Meeting title/summary
        start_time: First occurrence start time in ISO 8601 format
        duration_minutes: Meeting duration in minutes (default: 60)
        recurrence_frequency: How often the meeting repeats (DAILY, WEEKLY, MONTHLY, YEARLY)
        recurrence_interval: Interval between occurrences (e.g., 2 for every 2 weeks)
        recurrence_count: Number of occurrences (mutually exclusive with recurrence_until)
        recurrence_until: End date for recurrence in ISO 8601 format
        attendees: List of attendee email addresses
        description: Meeting description/agenda
        location: Physical location or address
        add_google_meet: Whether to add Google Meet video conferencing (default: True)
        timezone: Timezone for the meeting

    Returns:
        Dictionary with event details including recurrence info
    """
    try:
        if ctx:
            await ctx.info(f"Creating recurring meeting: {title} ({recurrence_frequency})")

        try:
            parsed_start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
        except ValueError as e:
            raise ToolError(f"Invalid start_time format: {e}")

        parsed_until = None
        if recurrence_until:
            try:
                parsed_until = datetime.fromisoformat(
                    recurrence_until.replace("Z", "+00:00")
                )
            except ValueError as e:
                raise ToolError(f"Invalid recurrence_until format: {e}")

        if recurrence_count and recurrence_until:
            raise ToolError("Cannot specify both recurrence_count and recurrence_until")

        recurrence = Recurrence(
            frequency=RecurrenceFrequency(recurrence_frequency),
            interval=recurrence_interval,
            count=recurrence_count,
            until=parsed_until,
        )

        request = CalendarEventRequest(
            title=title,
            start_time=parsed_start,
            duration_minutes=duration_minutes,
            attendees=attendees or [],
            description=description,
            location=location,
            add_google_meet=add_google_meet,
            recurrence=recurrence,
            timezone=timezone,
        )

        client = get_calendar_client()
        response = await client.create_event(request)

        return {
            "status": "success",
            "event_id": response.event_id,
            "html_link": response.html_link,
            "meet_link": response.meet_link,
            "summary": response.summary,
            "start_time": response.start_time,
            "end_time": response.end_time,
            "attendees": response.attendees,
            "recurrence": {
                "frequency": recurrence_frequency,
                "interval": recurrence_interval,
                "count": recurrence_count,
                "until": recurrence_until,
            },
        }

    except GoogleCalendarError as e:
        raise ToolError(f"Calendar error: {str(e)}")
    except Exception as e:
        raise ToolError(f"Unexpected error: {str(e)}")


@mcp.tool()
async def create_meeting_with_reminders(
    title: str,
    start_time: str,
    duration_minutes: int = 60,
    email_reminder_minutes: int | None = 1440,
    popup_reminder_minutes: int | None = 10,
    attendees: list[str] | None = None,
    description: str | None = None,
    location: str | None = None,
    add_google_meet: bool = True,
    timezone: str = "America/Los_Angeles",
    ctx: Context = None,
) -> dict:
    """
    Create a meeting with custom reminder notifications.

    Args:
        title: Meeting title/summary
        start_time: Start time in ISO 8601 format
        duration_minutes: Meeting duration in minutes
        email_reminder_minutes: Minutes before meeting for email reminder (None to disable)
        popup_reminder_minutes: Minutes before meeting for popup reminder (None to disable)
        attendees: List of attendee email addresses
        description: Meeting description/agenda
        location: Physical location or address
        add_google_meet: Whether to add Google Meet video conferencing
        timezone: Timezone for the meeting

    Returns:
        Dictionary with event details including reminder settings
    """
    try:
        if ctx:
            await ctx.info(f"Creating meeting with custom reminders: {title}")

        try:
            parsed_start = datetime.fromisoformat(start_time.replace("Z", "+00:00"))
        except ValueError as e:
            raise ToolError(f"Invalid start_time format: {e}")

        reminders = []
        if email_reminder_minutes is not None:
            if email_reminder_minutes < 0 or email_reminder_minutes > 40320:
                raise ToolError(
                    "email_reminder_minutes must be between 0 and 40320 (4 weeks)"
                )
            reminders.append(
                Reminder(method=ReminderMethod.EMAIL, minutes_before=email_reminder_minutes)
            )
        if popup_reminder_minutes is not None:
            if popup_reminder_minutes < 0 or popup_reminder_minutes > 40320:
                raise ToolError(
                    "popup_reminder_minutes must be between 0 and 40320 (4 weeks)"
                )
            reminders.append(
                Reminder(method=ReminderMethod.POPUP, minutes_before=popup_reminder_minutes)
            )

        request = CalendarEventRequest(
            title=title,
            start_time=parsed_start,
            duration_minutes=duration_minutes,
            attendees=attendees or [],
            description=description,
            location=location,
            add_google_meet=add_google_meet,
            reminders=reminders if reminders else [],
            timezone=timezone,
        )

        client = get_calendar_client()
        response = await client.create_event(request)

        return {
            "status": "success",
            "event_id": response.event_id,
            "html_link": response.html_link,
            "meet_link": response.meet_link,
            "summary": response.summary,
            "start_time": response.start_time,
            "end_time": response.end_time,
            "attendees": response.attendees,
            "reminders": {
                "email_minutes": email_reminder_minutes,
                "popup_minutes": popup_reminder_minutes,
            },
        }

    except GoogleCalendarError as e:
        raise ToolError(f"Calendar error: {str(e)}")
    except Exception as e:
        raise ToolError(f"Unexpected error: {str(e)}")


@mcp.tool()
async def list_upcoming_meetings(
    max_results: int = 10,
    days_ahead: int = 7,
    ctx: Context = None,
) -> dict:
    """
    List upcoming calendar events.

    Args:
        max_results: Maximum number of events to return (default: 10, max: 100)
        days_ahead: Number of days to look ahead (default: 7, max: 365)

    Returns:
        Dictionary with list of upcoming events
    """
    try:
        if ctx:
            await ctx.info(f"Listing upcoming meetings (next {days_ahead} days)")

        if max_results < 1 or max_results > 100:
            raise ToolError("max_results must be between 1 and 100")
        if days_ahead < 1 or days_ahead > 365:
            raise ToolError("days_ahead must be between 1 and 365")

        client = get_calendar_client()
        time_min = datetime.utcnow()
        time_max = time_min + timedelta(days=days_ahead)

        events = await client.list_events(
            time_min=time_min,
            time_max=time_max,
            max_results=max_results,
        )

        return {
            "status": "success",
            "count": len(events),
            "events": [
                {
                    "id": e.get("id"),
                    "summary": e.get("summary", "No title"),
                    "start": e.get("start", {}).get(
                        "dateTime", e.get("start", {}).get("date")
                    ),
                    "end": e.get("end", {}).get(
                        "dateTime", e.get("end", {}).get("date")
                    ),
                    "html_link": e.get("htmlLink"),
                    "meet_link": next(
                        (
                            ep.get("uri")
                            for ep in e.get("conferenceData", {}).get("entryPoints", [])
                            if ep.get("entryPointType") == "video"
                        ),
                        None,
                    ),
                }
                for e in events
            ],
        }

    except GoogleCalendarError as e:
        raise ToolError(f"Calendar error: {str(e)}")
    except Exception as e:
        raise ToolError(f"Unexpected error: {str(e)}")


if __name__ == "__main__":
    mcp.run(transport="sse", host="0.0.0.0", port=8000)
