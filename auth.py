"""Sign-in, sign-out, and the rule that users only reach their own records and their family profiles"""

from flask import abort, flash, g, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash

import db

PUBLIC_ENDPOINTS = {"login", "privacy", "static"}

RECORD_LOOKUPS = {
    "appointment_id": db.get_appointment,
    "task_id": db.get_task,
    "message_id": db.get_message,
    "result_id": db.get_result,
    "reminder_id": db.get_reminder,
}


#collect every patient the current request is trying to read or change
def requested_patients():
    args = request.view_args or {}
    found = set()
    if "patient_id" in args:
        found.add(args["patient_id"])
    for key, lookup in RECORD_LOOKUPS.items():
        if key in args:
            record = lookup(args[key])
            if record is not None:
                found.add(record["patient_id"])
    if "patient_id" in request.form:
        found.add(request.form.get("patient_id", type=int))
    return found


def register(app):
    @app.before_request
    def require_login():
        user_id = session.get("user_id")
        g.user = db.get_user(user_id) if user_id else None
        if not app.config["LOGIN_REQUIRED"]:
            return None
        if request.endpoint is None or request.endpoint in PUBLIC_ENDPOINTS:
            return None
        if g.user is None:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Sign in required."}), 401
            return redirect(url_for("login"))
        if request.endpoint in ("home", "patients"):
            return redirect(url_for("dashboard", patient_id=g.user["patient_id"]))
        #users may open their own records and the family profiles on their account
        if requested_patients() - db.allowed_patient_ids(g.user):
            abort(404)
        profile_id = (request.view_args or {}).get("profile_id")
        if profile_id is not None:
            profile = db.get_family_profile(profile_id)
            if profile is None or profile["user_id"] != g.user["id"]:
                abort(404)
        return None

    @app.route("/login", methods=["GET", "POST"])
    def login():
        username = request.form.get("username", "").strip().lower()
        if request.method == "GET":
            return render_template("login.html", username="", error=None)
        user = db.get_user_by_username(username)
        if user is None or not check_password_hash(user["password_hash"], request.form.get("password", "")):
            return render_template("login.html", username=username, error="That username and password do not match."), 401
        session.clear()
        session["user_id"] = user["id"]
        return redirect(url_for("dashboard", patient_id=user["patient_id"]))

    @app.post("/logout")
    def logout():
        session.clear()
        flash("You are signed out.", "success")
        return redirect(url_for("login"))

    @app.get("/privacy")
    def privacy():
        return render_template("privacy.html")
