"""Build iCalendar (.ics) files so appointments and reminders can be added to any calendar app"""

from datetime import date, datetime, timedelta, timezone

PRODID = "-//Care Overview//CS 514//EN"
APPOINTMENT_MINUTES = 30

#reminder choices offered for appointments, in minutes before the visit
REMINDER_CHOICES = [
    ("", "No reminder"),
    ("60", "1 hour before"),
    ("1440", "1 day before"),
    ("1440,60", "1 day and 1 hour before"),
    ("10080", "1 week before"),
]
DEFAULT_REMINDER = "1440"
YEARLY_REMINDER_ALERTS = [10080]


#read a reminder choice like "1440,60"; anything not offered is refused
def parse_reminder(value):
    allowed = {choice for choice, _label in REMINDER_CHOICES}
    if value is None:
        value = DEFAULT_REMINDER
    if value not in allowed:
        return None
    return [int(part) for part in value.split(",") if part]


#commas, semicolons, backslashes, and newlines have special meaning in .ics text
def escape(text):
    return (
        str(text or "")
        .replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\r\n", "\\n")
        .replace("\n", "\\n")
    )


#lines longer than 75 bytes are split, and each extra piece starts with a space
def fold(line):
    data = line.encode("utf-8")
    if len(data) <= 75:
        return line
    pieces = []
    limit = 75
    while data:
        cut = min(limit, len(data))
        #never split a multi-byte character in half
        while cut < len(data) and (data[cut] & 0xC0) == 0x80:
            cut -= 1
        pieces.append(data[:cut].decode("utf-8"))
        data = data[cut:]
        limit = 74
    return "\r\n ".join(pieces)


def stamp(value):
    return value.strftime("%Y%m%dT%H%M%S")


def event_lines(event, now):
    lines = [
        "BEGIN:VEVENT",
        f"UID:{event['uid']}",
        f"DTSTAMP:{stamp(now)}Z",
    ]
    start = event["start"]
    if isinstance(start, datetime):
        #times have no time zone, so the calendar app shows them in the user's local time
        end = start + timedelta(minutes=event.get("minutes", APPOINTMENT_MINUTES))
        lines.append(f"DTSTART:{stamp(start)}")
        lines.append(f"DTEND:{stamp(end)}")
    else:
        lines.append(f"DTSTART;VALUE=DATE:{start.strftime('%Y%m%d')}")
        lines.append(f"DTEND;VALUE=DATE:{(start + timedelta(days=1)).strftime('%Y%m%d')}")
    if event.get("yearly"):
        lines.append("RRULE:FREQ=YEARLY")
    lines.append(f"SUMMARY:{escape(event['summary'])}")
    if event.get("location"):
        lines.append(f"LOCATION:{escape(event['location'])}")
    if event.get("description"):
        lines.append(f"DESCRIPTION:{escape(event['description'])}")
    for minutes in event.get("alerts", []):
        lines.extend([
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{escape('Reminder: ' + event['summary'])}",
            f"TRIGGER:{trigger(minutes)}",
            "END:VALARM",
        ])
    lines.append("END:VEVENT")
    return lines


#a positive number of minutes means "this long before the event starts"
def trigger(minutes):
    if minutes % 1440 == 0:
        return f"-P{minutes // 1440}D"
    return f"-PT{minutes}M"


def build_calendar(events, name="Care Overview"):
    now = datetime.now(timezone.utc)
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        f"PRODID:{PRODID}",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        f"X-WR-CALNAME:{escape(name)}",
    ]
    for event in events:
        lines.extend(event_lines(event, now))
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold(line) for line in lines) + "\r\n"


def appointment_event(appointment, alerts=()):
    details = [
        f"With {appointment['provider_name']}, {appointment['provider_role']} ({appointment['department_name']})",
        f"Reason: {appointment['reason']}",
    ]
    if appointment.get("prep_notes"):
        details.append(f"Preparation: {appointment['prep_notes']}")
    details.append("Fictional record from the Care Overview demo.")
    return {
        "uid": f"appointment-{appointment['id']}@care-overview",
        "start": datetime.strptime(appointment["starts_at"], "%Y-%m-%d %H:%M:%S"),
        "summary": appointment["reason"],
        "location": appointment["location"],
        "description": "\n".join(details),
        "alerts": list(alerts),
    }


def reminder_event(reminder):
    details = []
    if reminder.get("medication_name"):
        details.append(f"Medication: {reminder['medication_name']}")
    if reminder.get("details"):
        details.append(reminder["details"])
    details.append("Repeats every year. Fictional record from the Care Overview demo.")
    return {
        "uid": f"reminder-{reminder['id']}@care-overview",
        "start": date.fromisoformat(reminder["next_due_at"]),
        "yearly": True,
        "alerts": YEARLY_REMINDER_ALERTS,
        "summary": reminder["title"],
        "description": "\n".join(details),
    }
