from tests.helpers import connect

PASSWORD = "careoverview-demo"


def signed_in(app, username="maya"):
    client = app.test_client()
    client.post("/login", data={"username": username, "password": PASSWORD})
    return client


def links(app, user_id):
    conn = connect(app)
    rows = conn.execute(
        "SELECT patient_id, relationship FROM family_profiles WHERE user_id = ? ORDER BY id", (user_id,)
    ).fetchall()
    conn.close()
    return [tuple(r) for r in rows]


def test_switcher_lists_you_and_your_family(app):
    html = signed_in(app).get("/dashboard/1").get_data(as_text=True)
    assert "Whose records" in html
    assert "Maya <span class=\"switcher-meta\">(you)</span>" in html
    assert "Lily <span class=\"switcher-meta\">(child)</span>" in html
    assert "Wei <span class=\"switcher-meta\">(grandparent)</span>" in html
    assert "You're viewing" not in html


def test_no_switcher_without_family(app):
    html = signed_in(app, "jordan").get("/dashboard/2").get_data(as_text=True)
    assert "Whose records" not in html
    assert 'href="/family"' in html


def test_open_family_members_records(app):
    client = signed_in(app)
    for path in ("/dashboard/7", "/appointments/7", "/tasks/7", "/messages/7", "/reminders/7", "/medications/8"):
        assert client.get(path).status_code == 200, path
    html = client.get("/dashboard/7").get_data(as_text=True)
    assert "You're viewing <strong>Lily Chen</strong>'s records (child)." in html
    assert "Back to your records" in html
    assert "Well-child checkup" in html
    assert "Lily has 1 task to do and 1 new message. Lily&#39;s next visit is" in html
    #your own dashboard still talks to you
    assert "You have 3 tasks to do" in client.get("/dashboard/1").get_data(as_text=True)


def test_act_on_family_members_records(app):
    client = signed_in(app)
    assert client.post("/messages/12/read").status_code == 302
    assert client.post("/reminders/13/done").status_code == 302
    assert client.get("/appointments/14/calendar.ics").status_code == 200
    conn = connect(app)
    assert conn.execute("SELECT status FROM messages WHERE id = 12").fetchone()[0] == "read"
    conn.close()


def test_other_accounts_cannot_open_family_profiles(app):
    client = signed_in(app, "elena")
    for path in ("/dashboard/7", "/medications/8", "/api/care-overview/7", "/appointments/14/calendar.ics"):
        assert client.get(path).status_code == 404, path
    assert client.post("/messages/12/read").status_code == 404
    #another account cannot remove Maya's family profiles either
    assert client.post("/family/1/remove").status_code == 404
    assert links(app, 1) == [(7, "child"), (8, "grandparent")]


def test_family_page_lists_profiles(app):
    html = signed_in(app).get("/family").get_data(as_text=True)
    assert "Lily Chen" in html and "Wei Chen" in html
    assert "Child ·" in html and "Grandparent ·" in html
    assert "Open Lily's records" in html


def test_add_family_member(app):
    client = signed_in(app, "jordan")
    response = client.post(
        "/family",
        data={"first_name": "Sam", "last_name": "Hale", "dob": "2016-08-30", "relationship": "sibling"},
    )
    assert response.status_code == 302
    [(patient_id, relationship)] = links(app, 2)
    assert relationship == "sibling"
    assert response.headers["Location"].endswith(f"/dashboard/{patient_id}")
    html = client.get(f"/dashboard/{patient_id}").get_data(as_text=True)
    assert "Sam was added to your family profiles." in html
    assert "You're viewing <strong>Sam Hale</strong>'s records (sibling)." in html
    #the new person starts with an empty record
    assert client.get(f"/tasks/{patient_id}").status_code == 200


def test_add_family_member_validation(app):
    client = signed_in(app, "jordan")
    response = client.post("/family", data={"first_name": "", "last_name": "", "dob": "2999-01-01", "relationship": "cousin"})
    text = response.get_data(as_text=True)
    assert response.status_code == 400
    for message in (
        "First name is required.",
        "Last name is required.",
        "Date of birth cannot be in the future.",
        "Choose how this person is related to you.",
    ):
        assert message in text
    bad_date = client.post("/family", data={"first_name": "A", "last_name": "B", "dob": "soon", "relationship": "child"})
    assert "Enter a valid date of birth." in bad_date.get_data(as_text=True)
    assert links(app, 2) == []


def test_remove_family_member_keeps_their_records(app):
    client = signed_in(app)
    response = client.post("/family/1/remove", follow_redirects=True)
    assert "Lily was removed from your family profiles." in response.get_data(as_text=True)
    assert links(app, 1) == [(8, "grandparent")]
    assert client.get("/dashboard/7").status_code == 404
    conn = connect(app)
    assert conn.execute("SELECT COUNT(*) FROM appointments WHERE patient_id = 7").fetchone()[0] == 1
    conn.close()


def test_unknown_profile_is_404(app):
    assert signed_in(app).post("/family/999/remove").status_code == 404


def test_family_page_needs_sign_in_when_sign_in_is_off(app):
    app.config["LOGIN_REQUIRED"] = False
    response = app.test_client().get("/family")
    assert response.status_code == 302 and response.headers["Location"].endswith("/login")
