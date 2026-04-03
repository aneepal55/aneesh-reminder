import os
import smtplib
import subprocess
import sys
from email.message import EmailMessage
from typing import Callable

from reminder_app.models import Reminder

plyer_notification = None
if sys.platform != "darwin":
    try:
        from plyer import notification as plyer_notification
    except Exception:  # pragma: no cover - optional dependency can fail per platform
        plyer_notification = None


def _send_system_popup(title: str, message: str) -> None:
    if sys.platform == "darwin":
        safe_title = title.replace('"', '\\"')
        safe_message = message.replace('"', '\\"')
        script = f'display notification "{safe_message}" with title "{safe_title}"'
        subprocess.run(["osascript", "-e", script], check=True)
        return

    if not plyer_notification:
        raise RuntimeError("No system notification backend is available.")
    plyer_notification.notify(
        title=title,
        message=message,
        app_name="Reminder App",
        timeout=12,
    )


def _send_email(reminder: Reminder) -> None:
    smtp_host = os.getenv("REMINDER_SMTP_HOST")
    smtp_port = int(os.getenv("REMINDER_SMTP_PORT", "587"))
    smtp_user = os.getenv("REMINDER_SMTP_USER")
    smtp_password = os.getenv("REMINDER_SMTP_PASSWORD")
    smtp_from = os.getenv("REMINDER_SMTP_FROM") or smtp_user
    use_tls = os.getenv("REMINDER_SMTP_USE_TLS", "true").lower() == "true"

    if not reminder.email_to:
        raise ValueError("Email channel selected but recipient email is empty.")

    if not smtp_host or not smtp_user or not smtp_password or not smtp_from:
        raise RuntimeError(
            "Missing SMTP settings. Set REMINDER_SMTP_HOST/USER/PASSWORD/FROM in .env"
        )

    msg = EmailMessage()
    msg["Subject"] = f"Reminder: {reminder.title}"
    msg["From"] = smtp_from
    msg["To"] = reminder.email_to
    body = reminder.notes.strip() if reminder.notes.strip() else "No additional notes."
    msg.set_content(f"{reminder.title}\n\n{body}")

    with smtplib.SMTP(smtp_host, smtp_port, timeout=20) as smtp:
        if use_tls:
            smtp.starttls()
        smtp.login(smtp_user, smtp_password)
        smtp.send_message(msg)


def _send_sms(reminder: Reminder) -> None:
    if not reminder.phone_to:
        raise ValueError("SMS channel selected but phone number is empty.")

    account_sid = os.getenv("TWILIO_ACCOUNT_SID")
    auth_token = os.getenv("TWILIO_AUTH_TOKEN")
    from_number = os.getenv("TWILIO_FROM_NUMBER")

    if not account_sid or not auth_token or not from_number:
        raise RuntimeError(
            "Missing Twilio settings. Set TWILIO_ACCOUNT_SID/AUTH_TOKEN/FROM_NUMBER in .env"
        )

    try:
        from twilio.rest import Client
    except Exception as exc:  # pragma: no cover - import failure is environment-specific
        raise RuntimeError("Twilio package is not available. Run: pip install twilio") from exc

    client = Client(account_sid, auth_token)
    sms_body = f"Reminder: {reminder.title}"
    if reminder.notes.strip():
        sms_body += f" - {reminder.notes.strip()}"

    client.messages.create(
        body=sms_body,
        from_=from_number,
        to=reminder.phone_to,
    )


def send_reminder(
    reminder: Reminder,
    popup_callback: Callable[[str, str], None] | None = None,
) -> tuple[bool, str | None]:
    channels = {channel.strip().lower() for channel in reminder.channels if channel.strip()}
    if not channels:
        return False, "No notification channel configured."

    errors: list[str] = []
    popup_title = f"Reminder: {reminder.title}"
    popup_message = reminder.notes.strip() if reminder.notes.strip() else "It is time for this reminder."

    if "popup" in channels:
        popup_sent = False
        popup_error: Exception | None = None

        try:
            _send_system_popup(popup_title, popup_message)
            popup_sent = True
        except Exception as exc:
            popup_error = exc

        if not popup_sent and popup_callback:
            try:
                popup_callback(popup_title, popup_message)
                popup_sent = True
            except Exception as exc:
                popup_error = exc

        if not popup_sent:
            message = str(popup_error) if popup_error else "No popup mechanism available."
            errors.append(f"popup: {message}")

    if "email" in channels:
        try:
            _send_email(reminder)
        except Exception as exc:
            errors.append(f"email: {exc}")

    if "sms" in channels:
        try:
            _send_sms(reminder)
        except Exception as exc:
            errors.append(f"sms: {exc}")

    if errors:
        return False, "; ".join(errors)
    return True, None
