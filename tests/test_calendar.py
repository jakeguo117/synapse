"""Tests for Apple Calendar writer."""

import json
from datetime import datetime
from unittest.mock import MagicMock, patch

import pytest

from discord_brain.calendar import (
    CalendarError,
    EventDetails,
    _build_ics,
    create_event,
    parse_event_details,
)
from discord_brain.router import RoutingDecision


@pytest.fixture
def event_json():
    return json.dumps(
        {
            "summary": "Meeting with Jake",
            "start": "2026-03-25T15:00:00",
            "end": "2026-03-25T16:00:00",
            "location": "Coffee Shop",
        }
    )


@pytest.fixture
def event_decision(event_json):
    return RoutingDecision(
        destination="calendar",
        content_type="event",
        title="Meeting with Jake",
        tags=["meeting"],
        processed_content=event_json,
        notebook_target="",
        provider_used="deepseek",
        timestamp="2026-03-24T10:00:00+00:00",
    )


@pytest.fixture
def event_details():
    return EventDetails(
        summary="Meeting with Jake",
        start=datetime(2026, 3, 25, 15, 0),
        end=datetime(2026, 3, 25, 16, 0),
        location="Coffee Shop",
    )


# --- parse_event_details tests ---


class TestParseEventDetails:
    def test_valid_event(self, event_decision):
        details = parse_event_details(event_decision)
        assert details.summary == "Meeting with Jake"
        assert details.start == datetime(2026, 3, 25, 15, 0)
        assert details.end == datetime(2026, 3, 25, 16, 0)
        assert details.location == "Coffee Shop"

    def test_missing_location_defaults_empty(self):
        data = json.dumps(
            {
                "summary": "Dentist",
                "start": "2026-03-25T10:00:00",
                "end": "2026-03-25T11:00:00",
            }
        )
        decision = RoutingDecision(
            destination="calendar",
            content_type="event",
            title="Dentist",
            tags=[],
            processed_content=data,
            notebook_target="",
        )
        details = parse_event_details(decision)
        assert details.location == ""

    def test_invalid_json_raises(self):
        decision = RoutingDecision(
            destination="calendar",
            content_type="event",
            title="Bad",
            tags=[],
            processed_content="not json",
            notebook_target="",
        )
        with pytest.raises(CalendarError, match="Failed to parse"):
            parse_event_details(decision)

    def test_missing_required_field_raises(self):
        data = json.dumps({"summary": "Test"})
        decision = RoutingDecision(
            destination="calendar",
            content_type="event",
            title="Test",
            tags=[],
            processed_content=data,
            notebook_target="",
        )
        with pytest.raises(CalendarError, match="Missing event fields"):
            parse_event_details(decision)

    def test_invalid_datetime_raises(self):
        data = json.dumps(
            {
                "summary": "Test",
                "start": "not-a-date",
                "end": "also-not-a-date",
            }
        )
        decision = RoutingDecision(
            destination="calendar",
            content_type="event",
            title="Test",
            tags=[],
            processed_content=data,
            notebook_target="",
        )
        with pytest.raises(CalendarError, match="Invalid datetime"):
            parse_event_details(decision)


# --- _build_ics tests ---


class TestBuildICS:
    def test_produces_valid_ics(self, event_details):
        ics = _build_ics(event_details)
        assert "BEGIN:VCALENDAR" in ics
        assert "BEGIN:VEVENT" in ics
        assert "END:VEVENT" in ics
        assert "END:VCALENDAR" in ics
        assert "Meeting with Jake" in ics

    def test_includes_location(self, event_details):
        ics = _build_ics(event_details)
        assert "Coffee Shop" in ics

    def test_no_location_when_empty(self):
        details = EventDetails(
            summary="Test",
            start=datetime(2026, 3, 25, 10, 0),
            end=datetime(2026, 3, 25, 11, 0),
            location="",
        )
        ics = _build_ics(details)
        assert "LOCATION" not in ics

    def test_includes_description(self, event_details):
        ics = _build_ics(event_details)
        assert "Discord Brain" in ics


# --- create_event tests ---


class TestCreateEvent:
    @patch("discord_brain.calendar.caldav.DAVClient")
    def test_creates_event_on_matching_calendar(self, mock_dav_cls, event_decision):
        mock_client = MagicMock()
        mock_dav_cls.return_value = mock_client
        mock_principal = MagicMock()
        mock_client.principal.return_value = mock_principal

        mock_calendar = MagicMock()
        mock_calendar.name = "Home"
        mock_principal.calendars.return_value = [mock_calendar]

        details = create_event(event_decision, "test@icloud.com", "app-pass", "Home")

        assert details.summary == "Meeting with Jake"
        mock_calendar.save_event.assert_called_once()

    @patch("discord_brain.calendar.caldav.DAVClient")
    def test_raises_when_calendar_not_found(self, mock_dav_cls, event_decision):
        mock_client = MagicMock()
        mock_dav_cls.return_value = mock_client
        mock_principal = MagicMock()
        mock_client.principal.return_value = mock_principal

        mock_calendar = MagicMock()
        mock_calendar.name = "Work"
        mock_principal.calendars.return_value = [mock_calendar]

        with pytest.raises(CalendarError, match="not found"):
            create_event(event_decision, "test@icloud.com", "app-pass", "Home")
