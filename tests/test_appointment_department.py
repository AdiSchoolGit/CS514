import db
from tests.helpers import connect


def test_appointments_do_not_store_a_department(app):
    conn = connect(app)
    columns = [row["name"] for row in conn.execute("PRAGMA table_info(appointments)")]
    conn.close()
    assert "department_id" not in columns


def test_appointment_department_follows_the_provider(app):
    conn = connect(app)
    conn.execute("UPDATE providers SET department_id = 5 WHERE id = 1")
    conn.commit()
    conn.close()
    with app.app_context():
        db.connect(app.config["DB_PATH"])
        by_provider = {a["provider_id"]: a["department_name"] for a in db.list_appointments(1)}
        visit = db.recent_visit(1)
        db.close()
    assert by_provider[1] == "Laboratory"
    assert visit["department_name"] == "Laboratory"


def test_every_appointment_shows_its_providers_department(app):
    conn = connect(app)
    rows = conn.execute(
        """
        SELECT a.id, pr.department_id, d.name
        FROM appointments a
        JOIN providers pr ON pr.id = a.provider_id
        JOIN departments d ON d.id = pr.department_id
        """
    ).fetchall()
    total = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
    conn.close()
    assert len(rows) == total


def test_new_appointment_form_has_no_department_field(client):
    page = client.get("/appointments/1").get_data(as_text=True)
    assert 'name="provider_id"' in page
    assert 'name="department_id"' not in page


def test_new_appointment_needs_only_a_provider(client):
    response = client.post(
        "/appointments",
        data={
            "patient_id": "2",
            "provider_id": "2",
            "starts_at": "2026-12-01T09:00",
            "visit_type": "office",
            "location": "Heart Clinic",
            "reason": "Checkup",
        },
        follow_redirects=True,
    )
    page = response.get_data(as_text=True)
    assert response.status_code == 200
    assert "Checkup" in page
    assert "Cardiology" in page
