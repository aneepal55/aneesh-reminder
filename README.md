# Python Reminder App

A desktop reminder app built with Python + Tkinter.

You can:
- Add reminders with title, notes, and due time.
- Choose one or more notification channels: `popup`, `email`, `sms`.
- Search reminders instantly with the filter bar.
- Manage reminders from row actions (`edit`, `delete`, `snooze`).
- Persist reminders in SQLite so they survive restarts.
- Get desktop popups and optionally send email/SMS when due.

## 1) Setup

```bash
cd /Users/aneeshpallapolu/Downloads/Repositories/aneesh-reminder
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## 2) Configure email/SMS (optional)

Copy `.env.example` to `.env` and fill values:

```bash
cp .env.example .env
```

- Email requires SMTP settings (`REMINDER_SMTP_*`).
- SMS requires Twilio settings (`TWILIO_*`).
- If you only want on-screen popups, keep channel as `popup`; no `.env` needed.

## 3) Run

```bash
python app.py
```

## 4) Due date/time picker

The app uses a single interactive picker popup for due date/time:

- Calendar view for day selection
- Clock controls for hour, minute, and AM/PM

Due and last-updated values are shown in:

`YYYY-MM-DD HH:MM AM/PM`

## 5) Turn into an application (macOS)

Install PyInstaller:

```bash
pip install pyinstaller
```

Build app bundle:

```bash
pyinstaller --noconfirm --windowed --name ReminderApp app.py
```

Output app path:

`dist/ReminderApp.app`

You can move this app into `Applications` and launch it like a normal desktop app.

## Notes

- Database file is created at `data/reminders.db`.
- Reminders are checked every 5 seconds while the app is running.
- Statuses are shown as visual labels: `queued`, `sent`, and `error`.
- Use row-level actions in the `Actions` column: `edit`, `delete`, and `snooze`.
- Keyboard `Delete` removes the currently selected reminder row.
- If email/SMS credentials are missing and those channels are selected, the reminder is marked `error` with an error message.
