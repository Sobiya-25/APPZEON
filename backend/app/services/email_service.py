import os
import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


def send_email(
    recipient: str,
    subject: str,
    body: str,
) -> None:
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "587"))
    smtp_email = os.getenv("SMTP_EMAIL")
    smtp_password = os.getenv("SMTP_PASSWORD")
    sender_name = os.getenv("SMTP_FROM_NAME", "APPZEON")

    if not smtp_email or not smtp_password:
        raise RuntimeError("SMTP credentials are not configured.")

    message = EmailMessage()
    message["From"] = formataddr((sender_name, smtp_email))
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    context = ssl.create_default_context()

    with smtplib.SMTP(
        smtp_host,
        smtp_port,
        timeout=15,
    ) as server:
        server.ehlo()
        server.starttls(context=context)
        server.ehlo()
        server.login(smtp_email, smtp_password)
        server.send_message(message)


def send_password_reset_otp(
    recipient: str,
    otp: str,
) -> None:
    body = f"""
Hello,

Your APPZEON password reset verification code is:

{otp}

This code expires in 5 minutes.

Do not share this code with anyone.

If you did not request a password reset,
you can safely ignore this email.

Regards,
APPZEON Security Team
"""

    send_email(
        recipient,
        "APPZEON - Password Reset Verification Code",
        body,
    )