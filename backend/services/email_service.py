"""
backend/services/email_service.py
Sends verification codes by email using Python's standard library (SMTP + STARTTLS).

Settings come from environment variables or a local .env file (see .env.example):
MAIL_USERNAME, MAIL_PASSWORD, and optionally MAIL_SERVER, MAIL_PORT.
"""

import os
import smtplib
import ssl
from email.message import EmailMessage


def is_enabled() -> bool:
    """Verification is on when mail is configured, unless EMAIL_VERIFICATION=off."""
    if os.environ.get("EMAIL_VERIFICATION", "").strip().lower() == "off":
        return False
    return bool(os.environ.get("MAIL_USERNAME") and os.environ.get("MAIL_PASSWORD"))


def send_code(to_address: str, code: str, minutes: int) -> None:
    """Sends one verification code. Raises on any delivery problem."""
    sender = os.environ["MAIL_USERNAME"].strip()
    server = os.environ.get("MAIL_SERVER") or "smtp.gmail.com"
    password = os.environ["MAIL_PASSWORD"]
    if server == "smtp.gmail.com":
        password = password.replace(" ", "")   # Google shows app passwords in groups of four

    msg = EmailMessage()
    msg["Subject"] = f"{code} is your Pickr verification code"
    msg["From"] = f"Pickr <{sender}>"
    msg["To"] = to_address
    msg.set_content(
        f"Your Pickr verification code is {code}\n\n"
        f"It expires in {minutes} minutes. If you did not request it, you can ignore this email."
    )

    with smtplib.SMTP(server, int(os.environ.get("MAIL_PORT") or 587), timeout=20) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(sender, password)
        smtp.send_message(msg)
