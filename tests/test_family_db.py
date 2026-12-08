import sqlite3

import pytest

import db
from tests.helpers import connect


def test_seeded_family_profiles(app):
    conn = connect(app)
    rows = conn.execute(
        """
        SELECT u.username, p.first_name, fp.relationship
        FROM family_profiles fp
        JOIN users u ON u.id = fp.user_id
        JOIN patients p ON p.id = fp.patient_id
        ORDER BY fp.id
        """
    ).fetchall()
    conn.close()
    assert [tuple(r) for r in rows] == [("maya", "Lily", "child"), ("maya", "Wei", "grandparent")]


@pytest.mark.parametrize(
    "sql, message",
    [
        ("INSERT INTO family_profiles (user_id, patient_id, relationship) VALUES (2, 7, 'cousin')", "CHECK"),
        ("INSERT INTO family_profiles (user_id, patient_id, relationship) VALUES (1, 7, 'child')", "UNIQUE"),
        ("INSERT INTO family_profiles (user_id, patient_id, relationship) VALUES (1, 1, 'other')", "own record"),
        ("INSERT INTO family_profiles (user_id, patient_id, relationship) VALUES (99, 7, 'child')", "FOREIGN KEY"),
        ("INSERT INTO family_profiles (user_id, patient_id, relationship) VALUES (2, 99, 'child')", "FOREIGN KEY"),
    ],
)
def test_family_profile_constraints(app, sql, message):
    conn = connect(app)
    with pytest.raises(sqlite3.IntegrityError) as error:
        conn.execute(sql)
    conn.close()
    assert message in str(error.value)


def test_patient_email_is_optional_but_unique(app):
    conn = connect(app)
    conn.execute("INSERT INTO patients (first_name, last_name, dob) VALUES ('Kid', 'One', '2020-01-01')")
    conn.execute("INSERT INTO patients (first_name, last_name, dob) VALUES ('Kid', 'Two', '2021-01-01')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO patients (first_name, last_name, dob, email) VALUES ('X', 'Y', '2000-01-01', 'maya.chen@example.com')"
        )
    conn.close()


def test_add_and_remove_family_profile(app):
    with app.test_request_context():
        db.connect(app.config["DB_PATH"])
        patient_id = db.add_family_profile(2, "Sam", "Hale", "2015-09-01", "sibling")
        jordan = db.get_user(2)
        assert db.allowed_patient_ids(jordan) == {2, patient_id}
        profiles = db.list_family_profiles(2)
        assert [(p["first_name"], p["relationship"], p["age"] >= 10) for p in profiles] == [("Sam", "sibling", True)]

        removed = db.remove_family_profile(profiles[0]["profile_id"])
        assert removed["patient_id"] == patient_id
        assert db.allowed_patient_ids(jordan) == {2}
        #the patient's record is kept; only the link is removed
        assert db.get_patient(patient_id)["first_name"] == "Sam"
        db.close()


def test_failed_add_saves_nothing(app):
    with app.test_request_context():
        db.connect(app.config["DB_PATH"])
        before = len(db.list_patients())
        with pytest.raises(sqlite3.IntegrityError):
            db.add_family_profile(2, "Sam", "Hale", "2015-09-01", "cousin")
        #the patient row was rolled back along with the failed link
        assert len(db.list_patients()) == before
        db.close()
