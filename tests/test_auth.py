import pytest

from tests.helpers import connect

PASSWORD = "careoverview-demo"


@pytest.fixture
def visitor(app):
    return app.test_client()


def sign_in(client, username="maya", password=PASSWORD):
    return client.post("/login", data={"username": username, "password": password})


def test_every_private_page_requires_sign_in(app, visitor):
    for rule in app.url_map.iter_rules():
        if rule.endpoint in ("login", "privacy", "static"):
            continue
        path = rule.rule
        for name in ("patient_id", "appointment_id", "task_id", "message_id", "result_id", "reminder_id", "profile_id"):
            path = path.replace(f"<int:{name}>", "1")
        method = "GET" if "GET" in rule.methods else "POST"
        response = visitor.open(path, method=method)
        if path.startswith("/api/"):
            assert response.status_code == 401, path
        else:
            assert response.status_code == 302 and response.headers["Location"].endswith("/login"), path


def test_sign_in_opens_your_own_dashboard(visitor):
    response = sign_in(visitor)
    assert response.headers["Location"].endswith("/dashboard/1")
    assert "Maya Chen" in visitor.get("/dashboard/1").get_data(as_text=True)
    assert visitor.get("/patients").headers["Location"].endswith("/dashboard/1")


@pytest.mark.parametrize("username,password", [("maya", "wrong"), ("nobody", PASSWORD), ("maya", "")])
def test_wrong_details_are_refused(visitor, username, password):
    response = sign_in(visitor, username, password)
    assert response.status_code == 401
    assert visitor.get("/dashboard/1").status_code == 302


@pytest.mark.parametrize("path", [
    "/dashboard/3", "/appointments/3", "/tasks/3", "/messages/3",
    "/results/3", "/medications/3", "/reminders/3", "/api/care-overview/3",
])
def test_cannot_read_another_patient(visitor, path):
    sign_in(visitor)
    assert visitor.get(path).status_code == 404


def test_cannot_change_another_patients_records(app, visitor):
    sign_in(visitor)
    for path in (
        "/tasks/5/complete", "/tasks/5/delete", "/messages/3/read", "/results/3/review", "/appointments/5/cancel",
        "/reminders/3/done", "/reminders/3/pause", "/reminders/3/resume", "/reminders/3/delete",
    ):
        assert visitor.post(path).status_code == 404, path
    forged = visitor.post("/tasks", data={"patient_id": "3", "title": "Not mine", "task_type": "general", "due_at": "2027-01-01", "priority": "low"})
    assert forged.status_code == 404
    conn = connect(app)
    assert conn.execute("SELECT status FROM follow_up_tasks WHERE id = 5").fetchone()[0] == "open"
    assert conn.execute("SELECT status FROM messages WHERE id = 3").fetchone()[0] == "unread"
    assert conn.execute("SELECT COUNT(*) FROM follow_up_tasks WHERE title = 'Not mine'").fetchone()[0] == 0
    conn.close()


def test_can_change_your_own_records(app, visitor):
    sign_in(visitor)
    assert visitor.post("/tasks/1/complete").status_code == 302
    conn = connect(app)
    assert conn.execute("SELECT status FROM follow_up_tasks WHERE id = 1").fetchone()[0] == "complete"
    conn.close()


def test_sign_out_ends_the_session(visitor):
    sign_in(visitor)
    visitor.post("/logout")
    assert visitor.get("/dashboard/1").headers["Location"].endswith("/login")


def test_passwords_are_not_stored_as_text(app):
    conn = connect(app)
    hashes = [row[0] for row in conn.execute("SELECT password_hash FROM users")]
    conn.close()
    assert len(hashes) == 6
    assert all(value.startswith("pbkdf2:sha256") and PASSWORD not in value for value in hashes)


def test_privacy_page_is_public(visitor):
    page = visitor.get("/privacy").get_data(as_text=True)
    assert "synthetic" in page
