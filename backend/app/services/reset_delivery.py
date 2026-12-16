"""Deliver password-reset links outside the connected mailbox."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


async def deliver_password_reset(*, to_email: str, reset_url: str) -> dict[str, str | bool | None]:
    settings = get_settings()
    sent = False
    if settings.smtp_host and settings.smtp_from:
        try:
            msg = EmailMessage()
            msg["Subject"] = "Reset your Inbox Sentinel password"
            msg["From"] = settings.smtp_from
            msg["To"] = to_email
            msg.set_content(
                "Use this link to reset your Inbox Sentinel password. "
                "This message is not sent from a connected Gmail or Outlook mailbox.\n\n"
                f"{reset_url}\n\n"
                "If you did not request this, ignore this email."
            )
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=20) as smtp:
                if settings.smtp_use_tls:
                    smtp.starttls()
                if settings.smtp_user:
                    smtp.login(settings.smtp_user, settings.smtp_password)
                smtp.send_message(msg)
            sent = True
        except Exception:
            logger.exception("password_reset_smtp_failed")

    logger.info("password_reset_delivery", email=to_email, smtp_sent=sent, delivered_outside_mailbox=True)
    debug_url = reset_url if settings.app_env == "development" or settings.debug else None
    return {"smtp_sent": sent, "debug_reset_url": debug_url}
