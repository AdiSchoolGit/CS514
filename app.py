"""Flask routes and helper functions for the care overview app"""

import os
import secrets
import sqlite3
from datetime import date, datetime

from flask import Flask, Response, abort, flash, g, jsonify, redirect, render_template, request, url_for

import auth
import calendar_ics
import db

#shown to users for database status values
LABELS = {
    "child": "Child",
    "grandchild": "Grandchild",
    "parent": "Parent",
    "grandparent": "Grandparent",
    "spouse": "Spouse or partner",
    "sibling": "Sibling",
    "other": "Other",
    "scheduled": "Scheduled",
    "completed": "Completed",
    "cancelled": "Cancelled",
    "missed": "Missed",
    "not_started": "Not started",
    "available": "Available",
    "complete": "Complete",
    "not_required": "Not required",
    "open": "Open",
    "dismissed": "Dismissed",
    "unread": "Unread",
    "read": "Read",
    "archived": "Archived",
    "new": "New",
    "reviewed": "Reviewed",
    "active": "Active",
    "paused": "Paused",
    "stopped": "Stopped",
    "refill_due": "Refill due",
    "expired": "Expired",
    "pending": "Pending",
    "low": "Low",
    "normal": "Normal",
    "high": "High",
    "office": "Office visit",
    "telehealth": "Telehealth",
    "lab": "Lab",
    "info": "Info",
    "warning": "Warning",
    "appointment": "Appointment",
    "medication": "Medication",
    "referral": "Referral",
    "general": "General",
    "result_follow_up": "Result follow-up",
    "imaging": "Imaging",
    "vaccine": "Vaccine",
    "medication_refill": "Medication refill",
}

KNOWN_MISSING = {
    "Patient not found.",
    "Appointment not found.",
    "Task not found.",
    "Message not found.",
    "Result not found.",
    "Reminder not found.",
}

#small helpers for cleaning and checking form input
def clean(value):
    return (value or "").strip()


def parse_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def normalize_datetime(value):
    text = clean(value).replace("T", " ")
    if len(text) == 16:
        text += ":00"
    try:
        datetime.strptime(text, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return None
    return text


def normalize_date(value):
    text = clean(value)
    try:
        datetime.strptime(text, "%Y-%m-%d")
    except ValueError:
        return None
    return text


def format_when(value):
    if not value:
        return ""
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            parsed = datetime.strptime(value, fmt)
        except ValueError:
            continue
        if fmt == "%Y-%m-%d":
            return f"{parsed.strftime('%b')} {parsed.day}, {parsed.year}"
        hour = parsed.strftime("%I").lstrip("0") or "0"
        return (
            f"{parsed.strftime('%b')} {parsed.day}, {parsed.year}"
            f" · {hour}:{parsed.strftime('%M')} {parsed.strftime('%p')}"
        )
    return value


def label_text(value):
    if value is None or value == "":
        return ""
    return LABELS.get(value, str(value).replace("_", " ").capitalize())


def visit_label(value):
    if value == "lab":
        return "Lab visit"
    return label_text(value)


PRIORITY_RANK = {"high": 0, "normal": 1, "low": 2}


def plural(count, word):
    return f"{count} {word}" if count == 1 else f"{count} {word}s"

#put overdue and high-priority tasks first on the dashboard
def rank_tasks(tasks):
    return sorted(
        tasks,
        key=lambda task: (
            not task["is_overdue"],
            PRIORITY_RANK.get(task["priority"], 1),
            task["due_at"] or "",
        ),
    )

#choose the most important item to show as the patient's focus on the dashboard
def pick_focus(patient_id, ranked_tasks):
    top = ranked_tasks[0] if ranked_tasks else None
    if top and (top["is_overdue"] or top["priority"] == "high"):
        return task_focus(top)
    unread = [m for m in db.list_messages(patient_id) if m["status"] == "unread"]
    if unread:
        return {
            "title": unread[0]["subject"],
            "detail": f"From {unread[0]['provider_name']}",
            "button": "Read message",
            "url": url_for("messages", patient_id=patient_id),
        }
    new_results = [r for r in db.list_results(patient_id) if r["status"] == "new"]
    if new_results:
        return {
            "title": new_results[0]["test_name"],
            "detail": "A new result is ready",
            "button": "View result",
            "url": url_for("results", patient_id=patient_id),
        }
    return task_focus(top) if top else None


def task_focus(task):
    due = format_when(task["due_at"])
    if not due:
        detail = "No due date"
    elif task["is_overdue"]:
        detail = f"Overdue, was due {due}"
    else:
        detail = f"Due {due}"
    return {
        "task_id": task["id"],
        "title": task["title"],
        "detail": detail,
        "button": "Mark done",
        "url": url_for("complete_task", task_id=task["id"]),
    }

#turn the dashboard counts into a short summary sentence
#on a family member's dashboard the sentence talks about them ("Lily has") instead of "You have"
def attention_sentence(overview, name=None):
    parts = []
    if overview["open_task_count"]:
        text = plural(overview["open_task_count"], "task") + " to do"
        if overview["overdue_task_count"]:
            text += f" ({overview['overdue_task_count']} overdue)"
        parts.append(text)
    if overview["unread_message_count"]:
        parts.append(plural(overview["unread_message_count"], "new message"))
    if overview["new_result_count"]:
        parts.append(plural(overview["new_result_count"], "new result"))
    if not parts:
        return f"{name} is all caught up." if name else "You're all caught up."
    subject = f"{name} has" if name else "You have"
    if len(parts) == 1:
        return f"{subject} {parts[0]}."
    return f"{subject} {', '.join(parts[:-1])} and {parts[-1]}."


def back_to(default_url):
    target = request.form.get("next", "")
    if target.startswith("/") and not target.startswith("//"):
        return redirect(target)
    return redirect(default_url)


def require_patient(patient_id):
    patient = db.get_patient(patient_id)
    if patient is None:
        abort(404, description="Patient not found.")
    return patient


def show_appointments(patient, errors=None, form=None, status_code=200):
    return (
        render_template(
            "appointments.html",
            patient=patient,
            appointments=db.list_appointments(patient["id"]),
            providers=db.list_providers(),
            reminder_choices=calendar_ics.REMINDER_CHOICES,
            default_reminder=calendar_ics.DEFAULT_REMINDER,
            errors=errors or [],
            form=form or {},
        ),
        status_code,
    )


def show_tasks(patient, errors=None, form=None, status_code=200):
    return (
        render_template(
            "tasks.html",
            patient=patient,
            tasks=db.list_tasks(patient["id"]),
            summaries=db.list_visit_summaries(patient["id"]),
            errors=errors or [],
            form=form or {},
        ),
        status_code,
    )

def show_reminders(patient, errors=None, form=None, status_code=200):
    return (
        render_template(
            "reminders.html",
            patient=patient,
            reminders=db.list_reminders(patient["id"]),
            medications=[m for m in db.list_medications(patient["id"]) if m["status"] != "stopped"],
            errors=errors or [],
            form=form or {},
        ),
        status_code,
    )

#send a calendar file the browser downloads and the calendar app can open
def calendar_download(events, filename, name):
    body = calendar_ics.build_calendar(events, name)
    return Response(
        body,
        mimetype="text/calendar",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )

#build the Flask app and register routes and filters  
def create_app(db_path=None):
    path = str(db_path or db.DEFAULT_DB)
    if not os.path.exists(path):
        db.init_db(path, quiet=True)

    app = Flask(__name__)
    app.config["DB_PATH"] = path
    app.config["LOGIN_REQUIRED"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
    #without SECRET_KEY set, a new random key is made at startup and everyone signs in again
    app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    app.template_filter("when")(format_when)
    app.template_filter("label")(label_text)
    app.template_filter("visit_label")(visit_label)

    #every page can show whose records are open and switch between family profiles
    @app.context_processor
    def family_context():
        user = getattr(g, "user", None)
        if user is None:
            return {"me": None, "family": []}
        return {"me": db.get_patient(user["patient_id"]), "family": db.list_family_profiles(user["id"])}

    @app.before_request
    def open_connection():
        db.connect(app.config["DB_PATH"])

    @app.teardown_appcontext
    def close_connection(exc):
        db.close(exc)

    auth.register(app)

    @app.errorhandler(404)
    def not_found(error):
        description = getattr(error, "description", "") or ""
        if description in KNOWN_MISSING:
            message = description
        else:
            message = "That page does not exist."
        return render_template("error.html", message=message), 404

    #patient selection and dashboard pages
    @app.get("/")
    def home():
        return render_template("patients.html", patients=db.list_patients())

    @app.get("/patients")
    def patients():
        return render_template("patients.html", patients=db.list_patients())

    @app.get("/dashboard/<int:patient_id>")
    def dashboard(patient_id):
        patient = require_patient(patient_id)
        overview = db.care_overview(patient_id)
        ranked = rank_tasks(db.list_tasks(patient_id, open_only=True))
        focus = pick_focus(patient_id, ranked)
        focus_task_id = focus.get("task_id") if focus else None
        user = getattr(g, "user", None)
        viewing_family = user is not None and user["patient_id"] != patient_id
        name = patient["first_name"] if viewing_family else None
        return render_template(
            "dashboard.html",
            patient=patient,
            overview=overview,
            summary=attention_sentence(overview, name),
            subject_name=name,
            focus=focus,
            later_tasks=[task for task in ranked if task["id"] != focus_task_id],
            recent_visit=db.recent_visit(patient_id),
            upcoming=db.upcoming_appointment(patient_id),
            referrals=db.active_referrals(patient_id),
        )

    #appointments and tasks pages
    @app.get("/appointments/<int:patient_id>")
    def appointments(patient_id):
        patient = require_patient(patient_id)
        return show_appointments(patient)

    @app.post("/appointments")
    def create_appointment():
        form = {
            "patient_id": clean(request.form.get("patient_id")),
            "provider_id": clean(request.form.get("provider_id")),
            "starts_at": clean(request.form.get("starts_at")),
            "visit_type": clean(request.form.get("visit_type")),
            "location": clean(request.form.get("location")),
            "reason": clean(request.form.get("reason")),
            "prep_notes": clean(request.form.get("prep_notes")),
        }
        patient_id = parse_int(form["patient_id"])
        if patient_id is None:
            abort(404, description="Patient not found.")
        patient = require_patient(patient_id)

        errors = []
        provider_id = parse_int(form["provider_id"])
        starts_at = normalize_datetime(form["starts_at"])
        if provider_id is None or db.get_provider(provider_id) is None:
            errors.append("Choose a provider.")
        if not form["starts_at"]:
            errors.append("Date and time are required.")
        elif starts_at is None:
            errors.append("Enter a valid date and time.")
        if not form["visit_type"]:
            errors.append("Visit type is required.")
        if not form["location"]:
            errors.append("Location is required.")
        if not form["reason"]:
            errors.append("Reason is required.")
        if errors:
            return show_appointments(patient, errors, form, 400)

        try:
            db.create_appointment(
                patient_id,
                provider_id,
                starts_at,
                form["visit_type"],
                form["location"],
                form["reason"],
                form["prep_notes"] or None,
            )
        except sqlite3.IntegrityError:
            errors.append("That appointment could not be saved.")
            return show_appointments(patient, errors, form, 400)

        flash("Appointment added.", "success")
        return redirect(url_for("appointments", patient_id=patient_id))

    @app.post("/appointments/<int:appointment_id>/cancel")
    def cancel_appointment(appointment_id):
        appointment, outcome = db.cancel_appointment(appointment_id)
        if appointment is None:
            abort(404, description="Appointment not found.")
        if outcome == "not_scheduled":
            flash("Only scheduled appointments can be cancelled.", "error")
        else:
            flash("Appointment cancelled.", "success")
        return redirect(url_for("appointments", patient_id=appointment["patient_id"]))

    #follow-up tasks and messages pages
    @app.get("/tasks/<int:patient_id>")
    def tasks(patient_id):
        patient = require_patient(patient_id)
        return show_tasks(patient)

    @app.post("/tasks")
    def create_task():
        form = {
            "patient_id": clean(request.form.get("patient_id")),
            "title": clean(request.form.get("title")),
            "details": clean(request.form.get("details")),
            "task_type": clean(request.form.get("task_type")),
            "due_at": clean(request.form.get("due_at")),
            "priority": clean(request.form.get("priority")),
            "visit_summary_id": clean(request.form.get("visit_summary_id")),
        }
        patient_id = parse_int(form["patient_id"])
        if patient_id is None:
            abort(404, description="Patient not found.")
        patient = require_patient(patient_id)

        errors = []
        due_at = normalize_date(form["due_at"])
        summary_id = None
        if not form["title"]:
            errors.append("Title is required.")
        if not form["task_type"]:
            errors.append("Task type is required.")
        if not form["due_at"]:
            errors.append("Due date is required.")
        elif due_at is None:
            errors.append("Enter a valid due date.")
        if form["priority"] not in ("low", "normal", "high"):
            errors.append("Choose a priority.")
        if form["visit_summary_id"]:
            summary_id = parse_int(form["visit_summary_id"])
            if summary_id is None or db.visit_summary_for_patient(summary_id, patient_id) is None:
                errors.append("That visit summary does not belong to this patient.")
        if errors:
            return show_tasks(patient, errors, form, 400)

        try:
            db.create_task(
                patient_id,
                form["title"],
                form["details"] or None,
                form["task_type"],
                due_at,
                form["priority"],
                summary_id,
            )
        except sqlite3.IntegrityError:
            errors.append("That task could not be saved.")
            return show_tasks(patient, errors, form, 400)

        flash("Task added.", "success")
        return redirect(url_for("tasks", patient_id=patient_id))

    @app.post("/tasks/<int:task_id>/complete")
    def complete_task(task_id):
        task, outcome = db.complete_task(task_id)
        if task is None:
            abort(404, description="Task not found.")
        if outcome == "already":
            flash("Task is already complete.", "error")
        else:
            flash("Task marked complete.", "success")
        return back_to(url_for("tasks", patient_id=task["patient_id"]))

    @app.post("/tasks/<int:task_id>/delete")
    def delete_task(task_id):
        task = db.delete_task(task_id)
        if task is None:
            abort(404, description="Task not found.")
        flash("Task deleted.", "success")
        return redirect(url_for("tasks", patient_id=task["patient_id"]))

    #message pages and message actions
    @app.get("/messages/<int:patient_id>")
    def messages(patient_id):
        patient = require_patient(patient_id)
        return render_template(
            "messages.html",
            patient=patient,
            messages=db.list_messages(patient_id),
        )

    @app.post("/messages/<int:message_id>/read")
    def read_message(message_id):
        message, outcome = db.mark_message_read(message_id)
        if message is None:
            abort(404, description="Message not found.")
        if outcome == "already":
            flash("Message is already read.", "error")
        else:
            flash("Message marked read.", "success")
        return redirect(url_for("messages", patient_id=message["patient_id"]))

    #result pages and review actions
    @app.get("/results/<int:patient_id>")
    def results(patient_id):
        patient = require_patient(patient_id)
        return render_template(
            "results.html",
            patient=patient,
            results=db.list_results(patient_id),
        )

    @app.post("/results/<int:result_id>/review")
    def review_result(result_id):
        existing = db.get_result(result_id)
        if existing is None:
            abort(404, description="Result not found.")
        try:
            outcome = db.review_result(result_id)
        except sqlite3.IntegrityError:
            flash("The result could not be reviewed.", "error")
            return redirect(url_for("results", patient_id=existing["patient_id"]))
        if outcome["outcome"] == "already":
            flash("Result is already reviewed.", "error")
        elif outcome["task_created"]:
            flash("Result marked reviewed. A follow-up task was added.", "success")
        else:
            flash("Result marked reviewed.", "success")
        return redirect(url_for("results", patient_id=outcome["patient_id"]))

    #medications page
    @app.get("/medications/<int:patient_id>")
    def medications(patient_id):
        patient = require_patient(patient_id)
        return render_template(
            "medications.html",
            patient=patient,
            medications=db.list_medications(patient_id),
        )

    #yearly reminders for vaccines and medication refills
    @app.get("/reminders/<int:patient_id>")
    def reminders(patient_id):
        patient = require_patient(patient_id)
        return show_reminders(patient)

    @app.post("/reminders")
    def create_reminder():
        form = {
            "patient_id": clean(request.form.get("patient_id")),
            "kind": clean(request.form.get("kind")),
            "title": clean(request.form.get("title")),
            "details": clean(request.form.get("details")),
            "next_due_at": clean(request.form.get("next_due_at")),
            "medication_id": clean(request.form.get("medication_id")),
        }
        patient_id = parse_int(form["patient_id"])
        if patient_id is None:
            abort(404, description="Patient not found.")
        patient = require_patient(patient_id)

        errors = []
        medication = None
        next_due_at = normalize_date(form["next_due_at"])
        if form["kind"] not in ("vaccine", "medication_refill"):
            errors.append("Choose a reminder type.")
        if form["kind"] == "medication_refill":
            medication_id = parse_int(form["medication_id"])
            if medication_id is not None:
                medication = db.medication_for_patient(medication_id, patient_id)
            if medication is None:
                errors.append("Choose one of your medications.")
        if form["kind"] == "vaccine" and not form["title"]:
            errors.append("Vaccine name is required.")
        if not form["next_due_at"]:
            errors.append("Due date is required.")
        elif next_due_at is None:
            errors.append("Enter a valid due date.")
        if errors:
            return show_reminders(patient, errors, form, 400)

        title = form["title"]
        if medication is not None and not title:
            title = f"Renew {medication['name']} prescription"
        try:
            db.create_reminder(
                patient_id,
                form["kind"],
                title,
                form["details"] or None,
                next_due_at,
                medication["id"] if medication else None,
            )
        except sqlite3.IntegrityError:
            errors.append("That reminder could not be saved.")
            return show_reminders(patient, errors, form, 400)

        flash("Yearly reminder added.", "success")
        return redirect(url_for("reminders", patient_id=patient_id))

    @app.post("/reminders/<int:reminder_id>/done")
    def complete_reminder(reminder_id):
        reminder, outcome = db.complete_reminder(reminder_id)
        if reminder is None:
            abort(404, description="Reminder not found.")
        if outcome == "paused":
            flash("Resume this reminder before marking it done.", "error")
        else:
            flash(f"Marked done. Next due {format_when(reminder['next_due_at'])}.", "success")
        return back_to(url_for("reminders", patient_id=reminder["patient_id"]))

    @app.post("/reminders/<int:reminder_id>/pause")
    def pause_reminder(reminder_id):
        reminder = db.set_reminder_status(reminder_id, "paused")
        if reminder is None:
            abort(404, description="Reminder not found.")
        flash("Reminder paused.", "success")
        return redirect(url_for("reminders", patient_id=reminder["patient_id"]))

    @app.post("/reminders/<int:reminder_id>/resume")
    def resume_reminder(reminder_id):
        reminder = db.set_reminder_status(reminder_id, "active")
        if reminder is None:
            abort(404, description="Reminder not found.")
        flash("Reminder turned back on.", "success")
        return redirect(url_for("reminders", patient_id=reminder["patient_id"]))

    @app.post("/reminders/<int:reminder_id>/delete")
    def delete_reminder(reminder_id):
        reminder = db.delete_reminder(reminder_id)
        if reminder is None:
            abort(404, description="Reminder not found.")
        flash("Reminder deleted.", "success")
        return redirect(url_for("reminders", patient_id=reminder["patient_id"]))

    #"Add to Calendar" downloads (.ics files)
    @app.get("/appointments/<int:appointment_id>/calendar.ics")
    def appointment_calendar(appointment_id):
        appointment = db.appointment_detail(appointment_id)
        if appointment is None:
            abort(404, description="Appointment not found.")
        if appointment["status"] != "scheduled":
            flash("Only scheduled appointments can be added to a calendar.", "error")
            return redirect(url_for("appointments", patient_id=appointment["patient_id"]))
        alerts = calendar_ics.parse_reminder(request.args.get("remind"))
        if alerts is None:
            flash("Choose a reminder from the list.", "error")
            return redirect(url_for("appointments", patient_id=appointment["patient_id"]))
        return calendar_download(
            [calendar_ics.appointment_event(appointment, alerts)],
            f"appointment-{appointment_id}.ics",
            "Care Overview appointment",
        )

    @app.get("/calendar/<int:patient_id>/appointments.ics")
    def appointments_calendar(patient_id):
        require_patient(patient_id)
        alerts = calendar_ics.parse_reminder(request.args.get("remind"))
        if alerts is None:
            flash("Choose a reminder from the list.", "error")
            return redirect(url_for("appointments", patient_id=patient_id))
        events = [calendar_ics.appointment_event(a, alerts) for a in db.upcoming_appointments(patient_id)]
        return calendar_download(events, "care-overview-appointments.ics", "Care Overview appointments")

    @app.get("/reminders/<int:reminder_id>/calendar.ics")
    def reminder_calendar(reminder_id):
        reminder = db.reminder_detail(reminder_id)
        if reminder is None:
            abort(404, description="Reminder not found.")
        return calendar_download(
            [calendar_ics.reminder_event(reminder)],
            f"reminder-{reminder_id}.ics",
            "Care Overview reminder",
        )

    @app.get("/calendar/<int:patient_id>/reminders.ics")
    def reminders_calendar(patient_id):
        require_patient(patient_id)
        events = [
            calendar_ics.reminder_event(r)
            for r in db.list_reminders(patient_id)
            if r["status"] == "active"
        ]
        return calendar_download(events, "care-overview-yearly-reminders.ics", "Care Overview yearly reminders")

    #family profiles: children, grandparents, and others whose care this user helps manage
    def show_family(errors=None, form=None, status_code=200):
        return (
            render_template(
                "family.html",
                patient=db.get_patient(g.user["patient_id"]),
                relationships=db.RELATIONSHIPS,
                errors=errors or [],
                form=form or {},
            ),
            status_code,
        )

    def require_user():
        if getattr(g, "user", None) is None:
            flash("Sign in to manage family profiles.", "error")
            return False
        return True

    @app.get("/family")
    def family():
        if not require_user():
            return redirect(url_for("login"))
        return show_family()

    @app.post("/family")
    def add_family_member():
        if not require_user():
            return redirect(url_for("login"))
        form = {
            "first_name": clean(request.form.get("first_name")),
            "last_name": clean(request.form.get("last_name")),
            "dob": clean(request.form.get("dob")),
            "relationship": clean(request.form.get("relationship")),
        }
        errors = []
        dob = normalize_date(form["dob"])
        if not form["first_name"]:
            errors.append("First name is required.")
        if not form["last_name"]:
            errors.append("Last name is required.")
        if not form["dob"]:
            errors.append("Date of birth is required.")
        elif dob is None:
            errors.append("Enter a valid date of birth.")
        elif dob > date.today().isoformat():
            errors.append("Date of birth cannot be in the future.")
        if form["relationship"] not in db.RELATIONSHIPS:
            errors.append("Choose how this person is related to you.")
        if errors:
            return show_family(errors, form, 400)
        try:
            patient_id = db.add_family_profile(
                g.user["id"], form["first_name"], form["last_name"], dob, form["relationship"]
            )
        except sqlite3.IntegrityError:
            return show_family(["That family profile could not be saved."], form, 400)
        flash(f"{form['first_name']} was added to your family profiles.", "success")
        return redirect(url_for("dashboard", patient_id=patient_id))

    @app.post("/family/<int:profile_id>/remove")
    def remove_family_member(profile_id):
        if not require_user():
            return redirect(url_for("login"))
        profile = db.remove_family_profile(profile_id)
        if profile is None:
            abort(404)
        person = db.get_patient(profile["patient_id"])
        flash(f"{person['first_name']} was removed from your family profiles.", "success")
        return redirect(url_for("family"))

    #JSON endpoint used to return dashboard data
    @app.get("/api/care-overview/<int:patient_id>")
    def care_overview_api(patient_id):
        if db.get_patient(patient_id) is None:
            return jsonify({"error": "Patient not found."}), 404
        return jsonify(
            {
                "overview": db.care_overview(patient_id),
                "recent_visit": db.recent_visit(patient_id),
                "upcoming_appointment": db.upcoming_appointment(patient_id),
                "tasks_by_priority": db.task_counts_by_priority(patient_id),
            }
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
