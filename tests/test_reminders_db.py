import sqlite3
from datetime import date

import pytest

from tests.helpers import connect


def test_reminders_table_and_seed(app):
    conn = connect(app)
    rows = conn.execute("SELECT kind, COUNT(*) AS n FROM yearly_reminders GROUP BY kind").fetchall()
    conn.close()
    counts = {row["kind"]: row["n"] for row in rows}
    assert counts == {"vaccine": 8, "medication_refill": 5}


def test_view_counts_reminders_due_within_30_days(app):
    conn = connect(app)
    counts = {
        row["patient_id"]: row["due_reminder_count"]
        for row in conn.execute("SELECT patient_id, due_reminder_count FROM care_overview_view")
    }
    conn.close()
    #paused reminders and ones more than 30 days away are not counted
    assert counts == {1: 1, 2: 0, 3: 2, 4: 1, 5: 1, 6: 0, 7: 1, 8: 1}


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO yearly_reminders (patient_id, kind, title, next_due_at, status) VALUES (1, 'checkup', 'X', '2027-01-01', 'active')",
        "INSERT INTO yearly_reminders (patient_id, kind, title, next_due_at, status) VALUES (1, 'vaccine', 'X', '2027-01-01', 'done')",
        "INSERT INTO yearly_reminders (patient_id, kind, title, next_due_at, status) VALUES (1, 'medication_refill', 'X', '2027-01-01', 'active')",
        "INSERT INTO yearly_reminders (patient_id, kind, title, next_due_at, status) VALUES (999, 'vaccine', 'X', '2027-01-01', 'active')",
        "INSERT INTO yearly_reminders (patient_id, kind, next_due_at, status) VALUES (1, 'vaccine', '2027-01-01', 'active')",
    ],
)
def test_reminder_constraints(app, sql):
    conn = connect(app)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(sql)
    conn.close()


def test_done_moves_due_date_forward_one_year(app):
    import db

    with app.test_request_context():
        db.connect(app.config["DB_PATH"])
        before = db.get_reminder(1)
        reminder, outcome = db.complete_reminder(1)
        assert outcome == "done"
        expected = db.fetch_one("SELECT date(?, '+1 year') AS d", (before["next_due_at"],))["d"]
        assert reminder["next_due_at"] == expected
        assert reminder["last_done_at"] == date.today().isoformat()

        #an overdue reminder done today is next due a year from today
        late, _ = db.complete_reminder(3)
        expected = db.fetch_one("SELECT date('now', 'localtime', '+1 year') AS d")["d"]
        assert late["next_due_at"] == expected

        #paused reminders do not move
        paused, outcome = db.complete_reminder(11)
        assert outcome == "paused"
        assert db.get_reminder(11)["next_due_at"] == paused["next_due_at"]
        db.close()
