"""Email notification service for sending workbook results after a run.

Sends the final .xlsx workbook as an email attachment via Gmail SMTP (TLS).
Reads recipient list from a config file (one email per line).
Gracefully fails without killing the run — logs errors and continues.

Setup requirements:
  - Gmail account with 2FA enabled
  - App Password generated at https://myaccount.google.com/apppasswords
  - Set SMTP_USER and SMTP_PASSWORD in .env
  - SMTP_FROM_EMAIL defaults to SMTP_USER if not set
"""
from __future__ import annotations

import logging
import smtplib
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from pathlib import Path

from app.config import BASE_DIR, Settings

logger = logging.getLogger(__name__)


def load_recipients(file_path: str) -> list[str]:
    """Load email recipients from a text file.

    One email per line. Lines starting with # are skipped.
    Returns an empty list if the file does not exist.
    """
    path = Path(file_path) if Path(file_path).is_absolute() else BASE_DIR / file_path
    if not path.exists():
        logger.warning("Recipient file not found: %s", path)
        return []

    recipients: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "@" in stripped:
            recipients.append(stripped)
    return recipients


def build_email_body(
    *,
    run_id: str,
    total_jobs: int,
    salary_jobs: int,
    top_companies: list[str],
    roles: list[str],
) -> str:
    """Build a plain-text email body summarizing the run results."""
    top_companies_text = ", ".join(top_companies[:10]) if top_companies else "N/A"
    return f"""\
CA Job Discovery Tool — Run Complete

Run ID: {run_id}
Roles searched: {', '.join(roles)}
Total jobs found: {total_jobs}
Jobs with salary info: {salary_jobs}
Top companies: {top_companies_text}

The full Excel workbook is attached to this email.

---
This is an automated notification from CA Job Discovery Tool.
"""


def send_workbook_email(
    *,
    settings: Settings,
    run_id: str,
    export_path: Path,
    total_jobs: int,
    salary_jobs: int,
    top_companies: list[str],
    roles: list[str],
) -> bool:
    """Send the workbook as an email attachment.

    Returns True if email was sent successfully, False otherwise.
    Never raises — all exceptions are caught and logged.
    """
    if not settings.email_enabled:
        logger.info("Email not configured (SMTP_USER/SMTP_PASSWORD missing). Skipping.")
        return False

    recipients = load_recipients(settings.notify_recipients_file)
    if not recipients:
        logger.warning("No valid recipients found. Skipping email.")
        return False

    if not export_path.exists():
        logger.error("Export file not found: %s", export_path)
        return False

    try:
        msg = MIMEMultipart()
        msg["From"] = settings.smtp_from_email
        msg["To"] = ", ".join(recipients)
        msg["Subject"] = f"CA Job Discovery — {total_jobs} jobs found — Run {run_id[:8]}"

        body = build_email_body(
            run_id=run_id,
            total_jobs=total_jobs,
            salary_jobs=salary_jobs,
            top_companies=top_companies,
            roles=roles,
        )
        msg.attach(MIMEText(body, "plain", "utf-8"))

        # Attach the workbook
        with open(export_path, "rb") as f:
            attachment = MIMEApplication(f.read(), _subtype="xlsx")
            attachment.add_header(
                "Content-Disposition",
                "attachment",
                filename=export_path.name,
            )
            msg.attach(attachment)

        # Send via SMTP with TLS
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(settings.smtp_from_email, recipients, msg.as_string())

        logger.info("Email sent successfully to %s", ", ".join(recipients))
        return True

    except smtplib.SMTPAuthenticationError:
        logger.error(
            "SMTP authentication failed. Check SMTP_USER and SMTP_PASSWORD. "
            "For Gmail, use an App Password (not your account password)."
        )
        return False
    except smtplib.SMTPException as exc:
        logger.error("SMTP error while sending email: %s", exc)
        return False
    except Exception as exc:  # pragma: no cover
        logger.error("Unexpected error sending email: %s", exc)
        return False
