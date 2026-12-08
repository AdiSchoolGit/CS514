# Testing

## How to Run Tests

Create and activate the virtual environment:

```text
python3 -m venv .venv
source .venv/bin/activate
```

Install the project and testing packages:

```text
python -m pip install -r requirements.txt -r requirements-test.txt
```

Run the test suite:

```text
python -m pytest
```

The current test suite contains 220 tests.

## What Is Tested

The automated tests cover:

- Database initialization and seed data
- Primary key, foreign key, unique, check, and NOT NULL constraints
- Patient and dashboard queries
- Appointment, task, message, and result actions
- Task completion and deletion
- Marking messages as read
- Reviewing test results
- Dashboard count updates
- Empty states and unknown record IDs
- Query ordering and filtering
- Transaction rollback behavior
- Yearly reminders: constraints, due date rollover, adding, pausing, and deleting
- Calendar files: event times, yearly repeats, reminder alerts, text escaping, and line folding
- Patients cannot read, download, or change another patient's reminders or calendar files
- Family profiles: constraints, the trigger that blocks adding yourself, the all-or-nothing save, adding, validating, switching, and removing
- Users can open and act on their family members' records, and other accounts cannot
- Accessibility display settings (`tests/test_accessibility.py`):
  - Text size and contrast controls appear on every page, including the error page
  - Controls are real buttons with `aria-pressed` and never submit a form
  - Font sizes use `rem` and colors come from variables, so the settings can change them
  - The high-contrast theme defines every color the standard theme does
  - Text color pairs meet WCAG contrast: 4.5:1 in the standard theme, 7:1 in high contrast

## Manual UI Checks

The frontend should also be checked manually for:

- Correct dashboard layout on desktop
- Usability at a smaller mobile width
- Readable empty states
- Visible error messages
- Buttons that fit correctly
- Working patient selection
- Working appointment, task, message, and result actions
- Usable keyboard tab order
- Text size and contrast controls: choose each option, reload, and move to another page to confirm the choice is kept
- Layout at Extra large text on desktop and phone width (no overlapping text, no sideways scrolling)
- High contrast on every page, including badges, buttons, and the focus outline
- Voice typing adds spoken words to the task details field
- Dashboard text-to-speech reads the summary and current next task aloud
- Text-to-speech can be stopped while it is speaking
- Speech features still allow regular typing when voice features are unavailable

The static frontend is not fully tested by pytest. In particular, pytest does not run `static/display.js` in a browser, so saving and applying the settings is a manual check.

## Limitations

The project uses fictional patient data and does not connect to real medical records. Authentication is simulated, and the application does not provide medical advice or interpret test results.