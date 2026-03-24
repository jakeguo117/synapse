"""Apple Calendar writer — creates events via iCloud CalDAV."""

import json
import logging
from dataclasses import dataclass
from datetime import datetime

import caldav
from icalendar import Calendar, Event

from discord_brain.router import RoutingDecision

logger = logging.getLogger(__name__)


class CalendarError(Exception):
    """Calendar operation error."""


@dataclass(frozen=True)
class EventDetails:
    """Parsed event details from the routing decision."""

    summary: str
    start: datetime
    end: datetime
    location: str


def parse_event_details(decision: RoutingDecision) -> EventDetails:
    """Extract event details from the routing decision's processed_content JSON.

    Raises CalendarError if parsing fails.
    """
    try:
        data = json.loads(decision.processed_content)
    except (json.JSONDecodeError, TypeError) as e:
        raise CalendarError(f"Failed to parse event details: {e}")

    required = {"summary", "start", "end"}
    missing = required - data.keys()
    if missing:
        raise CalendarError(f"Missing event fields: {missing}")

    try:
        start = datetime.fromisoformat(data["start"])
        end = datetime.fromisoformat(data["end"])
    except ValueError as e:
        raise CalendarError(f"Invalid datetime format: {e}")

    return EventDetails(
        summary=data["summary"],
        start=start,
        end=end,
        location=data.get("location", ""),
    )


def _build_ics(details: EventDetails) -> str:
    """Build an ICS calendar string from event details."""
    cal = Calendar()
    cal.add("prodid", "-//Discord Brain//EN")
    cal.add("version", "2.0")

    event = Event()
    event.add("summary", details.summary)
    event.add("dtstart", details.start)
    event.add("dtend", details.end)
    if details.location:
        event.add("location", details.location)
    event.add("description", "Created via Discord Brain")

    cal.add_component(event)
    return cal.to_ical().decode("utf-8")


def create_event(
    decision: RoutingDecision,
    icloud_email: str,
    icloud_app_password: str,
    calendar_name: str = "Home",
) -> EventDetails:
    """Create a calendar event from a routing decision.

    Returns the EventDetails on success.
    Raises CalendarError on failure.
    """
    details = parse_event_details(decision)

    try:
        client = caldav.DAVClient(
            url="https://caldav.icloud.com",
            username=icloud_email,
            password=icloud_app_password,
        )
        principal = client.principal()

        # Find the target calendar by name
        calendars = principal.calendars()
        target = None
        for cal in calendars:
            if cal.name == calendar_name:
                target = cal
                break

        if target is None:
            available = [c.name for c in calendars]
            raise CalendarError(
                f"Calendar '{calendar_name}' not found. Available: {available}"
            )

        ics_data = _build_ics(details)
        target.save_event(ics_data)

    except caldav.error.AuthorizationError as e:
        raise CalendarError(f"iCloud auth failed: {e}. Check app-specific password.")
    except CalendarError:
        raise
    except Exception as e:
        raise CalendarError(f"CalDAV error: {e}")

    logger.info("Created calendar event: %s at %s", details.summary, details.start)
    return details
