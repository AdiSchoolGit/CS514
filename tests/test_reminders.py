from tests.helpers import connect


def reminder_rows(app, patient_id):
    conn = connect(app)
    rows = conn.execute(
        "SELECT * FROM yearly_reminders WHERE patient_id = ? ORDER BY id", (patient_id,)
    ).fetchall()
    conn.close()
    return rows


def test_reminders_page_lists_vaccines_and_refills(client):
    html = client.get("/reminders/3").get_data(as_text=True)
    assert "Yearly reminders" in html
    assert "Flu shot" in html and "Overdue" in html
    assert "COVID-19 booster" in html
    assert "Renew Metformin prescription" in html and "Due soon" in html


def test_reminders_page_empty_state(client):
    assert "No yearly reminders yet." in client.get("/reminders/2").get_data(as_text=True)


def test_dashboard_shows_due_reminder_tile(client):
    html = client.get("/dashboard/3").get_data(as_text=True)
    assert "Yearly reminders due" in html
    assert "Yearly reminders due" not in client.get("/dashboard/2").get_data(as_text=True)


def test_add_vaccine_reminder(client, app):
    response = client.post("/reminders", data={
        "patient_id": "2", "kind": "vaccine", "title": "Flu shot",
        "next_due_at": "2027-10-01", "details": "Campus clinic",
    })
    assert response.status_code == 302
    rows = reminder_rows(app, 2)
    assert len(rows) == 1
    assert rows[0]["kind"] == "vaccine" and rows[0]["status"] == "active"
    assert rows[0]["next_due_at"] == "2027-10-01"


def test_refill_reminder_uses_medication_name_when_title_blank(client, app):
    client.post("/reminders", data={
        "patient_id": "1", "kind": "medication_refill", "medication_id": "2", "next_due_at": "2027-03-01",
    })
    newest = reminder_rows(app, 1)[-1]
    assert newest["title"] == "Renew Atorvastatin prescription"
    assert newest["medication_id"] == 2


def test_refill_reminder_rejects_another_patients_medication(client, app):
    before = len(reminder_rows(app, 1))
    response = client.post("/reminders", data={
        "patient_id": "1", "kind": "medication_refill", "medication_id": "5", "next_due_at": "2027-03-01",
    })
    assert response.status_code == 400
    assert "Choose one of your medications." in response.get_data(as_text=True)
    assert len(reminder_rows(app, 1)) == before


def test_add_reminder_validation(client):
    response = client.post("/reminders", data={"patient_id": "1", "kind": "vaccine", "title": "", "next_due_at": "nope"})
    text = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Vaccine name is required." in text
    assert "Enter a valid due date." in text
    bad_kind = client.post("/reminders", data={"patient_id": "1", "kind": "checkup", "title": "X", "next_due_at": "2027-01-01"})
    assert "Choose a reminder type." in bad_kind.get_data(as_text=True)


def test_mark_done_pause_resume_delete(client, app):
    response = client.post("/reminders/1/done", follow_redirects=True)
    assert "Marked done. Next due" in response.get_data(as_text=True)
    assert reminder_rows(app, 1)[0]["last_done_at"] is not None

    client.post("/reminders/1/pause")
    assert reminder_rows(app, 1)[0]["status"] == "paused"
    paused = client.post("/reminders/1/done", follow_redirects=True)
    assert "Resume this reminder" in paused.get_data(as_text=True)

    client.post("/reminders/1/resume")
    assert reminder_rows(app, 1)[0]["status"] == "active"

    client.post("/reminders/1/delete")
    assert [row["id"] for row in reminder_rows(app, 1)] == [2]


def test_unknown_reminder_is_404(client):
    for action in ("done", "pause", "resume", "delete"):
        response = client.post(f"/reminders/999/{action}")
        assert response.status_code == 404
        assert "Reminder not found." in response.get_data(as_text=True)
