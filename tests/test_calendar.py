from datetime import date, datetime

import calendar_ics
from tests.helpers import connect


def unfold(body):
    return body.replace("\r\n ", "")


def test_single_appointment_download(client):
    response = client.get("/appointments/2/calendar.ics")
    assert response.status_code == 200
    assert response.mimetype == "text/calendar"
    assert response.headers["Content-Disposition"] == 'attachment; filename="appointment-2.ics"'
    body = response.get_data(as_text=True)
    assert body.startswith("BEGIN:VCALENDAR\r\n") and body.endswith("END:VCALENDAR\r\n")
    assert body.count("BEGIN:VEVENT") == 1
    assert "UID:appointment-2@care-overview" in body
    assert "RRULE" not in body


def test_event_times_match_appointment(client, app):
    conn = connect(app)
    starts_at = conn.execute("SELECT starts_at FROM appointments WHERE id = 2").fetchone()["starts_at"]
    conn.close()
    start = datetime.strptime(starts_at, "%Y-%m-%d %H:%M:%S")
    body = client.get("/appointments/2/calendar.ics").get_data(as_text=True)
    assert f"DTSTART:{start.strftime('%Y%m%dT%H%M%S')}" in body
    assert "DTEND:" in body


def test_cancelled_appointment_cannot_be_added(client):
    client.post("/appointments/2/cancel")
    response = client.get("/appointments/2/calendar.ics", follow_redirects=True)
    assert "Only scheduled appointments can be added to a calendar." in response.get_data(as_text=True)


def test_unknown_appointment_calendar_is_404(client):
    assert client.get("/appointments/999/calendar.ics").status_code == 404


def test_all_upcoming_appointments_download(client, app):
    conn = connect(app)
    expected = conn.execute(
        """
        SELECT COUNT(*) FROM appointments
        WHERE patient_id = 3 AND status = 'scheduled' AND starts_at > datetime('now', 'localtime')
        """
    ).fetchone()[0]
    conn.close()
    body = client.get("/calendar/3/appointments.ics").get_data(as_text=True)
    assert body.count("BEGIN:VEVENT") == expected >= 1
    empty = client.get("/calendar/2/appointments.ics").get_data(as_text=True)
    assert "BEGIN:VEVENT" not in empty and "BEGIN:VCALENDAR" in empty


def test_reminder_download_repeats_yearly_as_all_day_event(client, app):
    body = client.get("/reminders/5/calendar.ics").get_data(as_text=True)
    conn = connect(app)
    due = conn.execute("SELECT next_due_at FROM yearly_reminders WHERE id = 5").fetchone()["next_due_at"]
    conn.close()
    assert f"DTSTART;VALUE=DATE:{due.replace('-', '')}" in body
    assert "RRULE:FREQ=YEARLY" in body
    assert "Medication: Metformin" in unfold(body)


def test_all_reminders_download_skips_paused(client):
    body = client.get("/calendar/6/reminders.ics").get_data(as_text=True)
    assert body.count("BEGIN:VEVENT") == 1
    assert client.get("/reminders/999/calendar.ics").status_code == 404


def test_pages_show_add_to_calendar(client):
    assert "/appointments/2/calendar.ics" in client.get("/appointments/1").get_data(as_text=True)
    assert "/appointments/2/calendar.ics" in client.get("/dashboard/1").get_data(as_text=True)
    assert "/calendar/1/appointments.ics" in client.get("/appointments/1").get_data(as_text=True)
    assert "/reminders/1/calendar.ics" in client.get("/reminders/1").get_data(as_text=True)


def test_text_is_escaped_and_long_lines_folded():
    body = calendar_ics.build_calendar([
        {
            "uid": "x@test",
            "start": date(2027, 1, 5),
            "summary": "Flu shot, clinic; room \\ 2",
            "description": "Line one\n" + "é" * 80,
        }
    ])
    assert "SUMMARY:Flu shot\\, clinic\; room \\\\ 2" in body
    for line in body.split("\r\n"):
        assert len(line.encode("utf-8")) <= 75
    assert "Line one\\n" + "é" * 80 in unfold(body)


def alarm_triggers(body):
    return [line.split(":", 1)[1] for line in body.split("\r\n") if line.startswith("TRIGGER:")]


def test_appointment_reminder_defaults_to_one_day_before(client):
    body = client.get("/appointments/2/calendar.ics").get_data(as_text=True)
    assert body.count("BEGIN:VALARM") == 1
    assert alarm_triggers(body) == ["-P1D"]
    assert "ACTION:DISPLAY" in body


def test_appointment_reminder_choices(client):
    def triggers(choice):
        return alarm_triggers(client.get(f"/appointments/2/calendar.ics?remind={choice}").get_data(as_text=True))

    assert triggers("") == []
    assert triggers("60") == ["-PT60M"]
    assert triggers("1440,60") == ["-P1D", "-PT60M"]
    assert triggers("10080") == ["-P7D"]


def test_unlisted_reminder_choice_is_refused(client):
    response = client.get("/appointments/2/calendar.ics?remind=5", follow_redirects=True)
    assert "Choose a reminder from the list." in response.get_data(as_text=True)
    response = client.get("/calendar/1/appointments.ics?remind=abc", follow_redirects=True)
    assert "Choose a reminder from the list." in response.get_data(as_text=True)


def test_all_appointments_download_uses_chosen_reminder(client):
    body = client.get("/calendar/3/appointments.ics?remind=60").get_data(as_text=True)
    assert body.count("BEGIN:VALARM") == body.count("BEGIN:VEVENT")
    assert set(alarm_triggers(body)) == {"-PT60M"}


def test_yearly_reminders_alert_a_week_before(client):
    body = client.get("/reminders/1/calendar.ics").get_data(as_text=True)
    assert alarm_triggers(body) == ["-P7D"]


def test_appointments_page_offers_reminder_choices(client):
    html = client.get("/appointments/1").get_data(as_text=True)
    assert "1 day and 1 hour before" in html
    assert 'name="remind"' in html
