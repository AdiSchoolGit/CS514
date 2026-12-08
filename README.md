# Care Overview

Care Overview is a CS 514 database project built around a fictional patient portal. It organizes appointments, messages, test results, medications, and follow-up tasks in one dashboard.

The project uses fictional patients, providers, and medical records. It does not connect to MyChart or any real healthcare system.

## Quick start

You need Python 3 installed. The first run also needs internet.

- **Mac:** double-click `run.command`
- **Windows:** double-click `run.bat`

The app opens at http://127.0.0.1:5001.
Sign in with a patient's first name, such as `graham`.
The password is in the [Signing in](#signing-in) section.

To stop it, press Ctrl+C in the window that opened.

Note: every start resets the sample data.

## Features

- Sign in as a fictional patient
- Family profiles: add children, grandparents, and others whose care you help with, and switch between their records and yours
- View recent visits and upcoming appointments
- View and manage follow-up tasks
- View messages and mark them as read
- View test results and mark them as reviewed
- View current medications
- Yearly reminders for vaccines and medication refills, with mark done, pause, and delete
- Add to Calendar: download an appointment or yearly reminder as a calendar file (.ics)
- Appointment reminders: choose an alert (1 hour, 1 day, 1 day and 1 hour, or 1 week before) for the calendar file
- Add and cancel appointments
- Add, complete, and delete tasks
- Update dashboard counts after changes
- Display settings: choose larger text and a high-contrast theme, remembered in the browser
- Voice typing for task details using the browser microphone
- Read the dashboard summary and next task aloud using browser text-to-speech

## Technology

- Python and Flask
- SQLite
- Jinja templates
- HTML, CSS, and JavaScript
- pytest for automated testing

## Setup

Create and activate a virtual environment:

```text
python3 -m venv .venv
source .venv/bin/activate
```

Install the required packages:

```text
python -m pip install -r requirements.txt -r requirements-test.txt
```

Initialize the database:

```text
python db.py --init
```

Start the application:

```text
python app.py
```

Open the application at:

```text
http://127.0.0.1:5000
```

The database uses sample data for eight fictional patients, including two family members (a child and a grandparent) linked to Maya's account. Running `python db.py --init` again resets the database to the original sample data.

## Run the Tests

```text
python -m pytest
```

The current test suite contains 220 tests. The tests check database constraints, queries, CRUD operations, dashboard counts, yearly reminders, calendar files, family profiles, transaction behavior, and the text size and contrast settings.

## Project Structure

- `app.py` contains the Flask routes and application logic.
- `db.py` contains the database connection and helper functions.
- `calendar_ics.py` builds the calendar (.ics) files for appointments and yearly reminders.
- `schema.sql` creates the tables, relationships, constraints, indexes, and dashboard view.
- `seed.sql` inserts fictional patients and sample records.
- `queries.sql` contains example SQL queries.
- `templates/` contains the Flask HTML templates.
- `static/` contains the CSS and JavaScript used by the Flask application, including `display.js` for the text size and contrast settings.
- `frontend/` contains the separate static frontend prototype.
- `tests/` contains the automated tests.
- `DESIGN.md` describes the interface design.
- `TESTING.md` describes the testing process.
- `docs/` contains the ER diagrams and related database files.

## Database Features

The project demonstrates:

- Primary keys and foreign keys
- Required fields and unique constraints
- Check constraints
- Indexes
- Joins and aggregate queries
- A database view named `care_overview_view`
- Insert, select, update, and delete operations
- A transaction for reviewing test results

## Limitations

This project uses fictional data and is intended for demonstration purposes only. Sign-in uses demo accounts with a shared password, and the application does not provide medical advice, interpret test results, or connect to real patient records 

Speech features depend on browser support and microphone permissions. Google Chrome is recommended for voice typing.

## Signing in

The six adult patients each have a demo account. The usernames are `maya`, `jordan`, `elena`, `priya`, `marcus`, and `graham`, and they all use the password `careoverview-demo`. A user only sees their own records and the records of their family profiles.

Sign in as `maya` to see family profiles: her daughter Lily (7) and her grandfather Wei (85) are already on her account.

If you already had a database from before, rebuild it with `python db.py --init` so the accounts exist.

Set the `SECRET_KEY` environment variable to keep people signed in across restarts. Debug mode is off unless `FLASK_DEBUG=1`.

## Yearly Reminders and Calendar Files

The Reminders page keeps vaccines (such as a yearly flu shot) and prescription renewals that come around every year. Marking a reminder done records today's date and moves the next due date forward one year. If it was done late, the next one is due one year from today. Reminders due within 30 days are counted on the dashboard.

Calendar files work with Apple Calendar, Google Calendar, and Outlook. Opening the downloaded `.ics` file adds the event:

- Each scheduled appointment has an **Add to calendar** button with a reminder choice. The default is 1 day before.
- **Download .ics** on the Appointments page adds every upcoming appointment at once.
- Yearly reminders download as all-day events that repeat every year, with an alert one week before.

Appointment times have no time zone, so the calendar app shows them in the user's local time. Each event lasts 30 minutes because the database stores only a start time.

## Family Profiles

The Family page lets a signed-in user add the people whose care they help with, such as a child or a grandparent. Each family member gets their own patient record, linked to the user's account through the `family_profiles` table with a relationship (child, grandchild, parent, grandparent, spouse or partner, sibling, or other).

- **Switching:** the "Whose records" list in the menu switches between your records and each family member's. Every page works the same for a family member, and a banner shows whose records are open.
- **Adding:** enter a name, date of birth, and relationship. The new patient record and the link to your account are saved in one transaction, so a failure saves neither. Email is optional because young children may not have one.
- **Removing:** removes the profile from your account only. The family member's records are kept.
- **Privacy:** a user can open only their own records and their own family profiles. Records of anyone else return "That page does not exist." A trigger stops a user from adding their own record as a family profile.

## Text Size and Contrast

The "Text size & contrast" menu in the sidebar makes the pages easier to read. The choice applies to every page, including the sign-in and privacy pages.

- **Text size:** Default, Large (125%), or Extra large (150%). All text scales together, including headings, buttons, and the sidebar.
- **Contrast:** Standard or High contrast. High contrast uses black text on white, darker accent colors, and outlines around tiles and badges, so meaning never depends on color alone. Text in the high-contrast theme meets WCAG AAA contrast (7:1), and the standard theme meets AA (4.5:1).
- **Remembered:** The choice is saved in the browser's local storage on that device. It is not tied to an account, so it does not follow a user to another browser or device. If the browser blocks storage, the setting still works until the page is closed.
- **How it works:** `static/display.js` sets `data-text-size` and `data-contrast` on the page, and `static/styles.css` responds by changing its font size and color variables. Font sizes use `rem` and colors use CSS variables, so new styles should do the same for the settings to apply.
- **Keyboard and screen readers:** The options are buttons that report which one is selected, and the menu opens and closes from the keyboard. The menu appears only when JavaScript is turned on.
