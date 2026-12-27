from __future__ import annotations

import asyncio
import json
import logging
import smtplib
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from email.message import EmailMessage as StdEmailMessage
from pathlib import Path
from typing import Literal

from app.core.config import Settings

logger = logging.getLogger(__name__)

EmailDeliveryMode = Literal["smtp", "local_outbox", "unconfigured"]


@dataclass(frozen=True, slots=True)
class CapturedEmail:
    """Safe representation of an outbound email recorded in the local dev outbox."""

    id: str
    recipient: str
    subject: str
    category: Literal["email_verification", "password_reset"]
    action_url: str
    token: str
    text_body: str
    created_at: str


@dataclass(frozen=True, slots=True)
class EmailDeliveryResult:
    """Explicit, honest result describing whether an email was actually transmitted."""

    email_sent: bool
    delivery_mode: EmailDeliveryMode
    notice: str
    outbox_id: str | None = None


class LocalDevEmailOutbox:
    """In-memory + optional JSONL file outbox for safe local development email inspection."""

    def __init__(self, max_items: int = 50) -> None:
        self._items: list[CapturedEmail] = []
        self._max_items = max_items

    def record(self, item: CapturedEmail, file_path: str | None = None) -> None:
        self._items.insert(0, item)
        if len(self._items) > self._max_items:
            self._items = self._items[: self._max_items]
        if file_path:
            try:
                path = Path(file_path)
                with path.open("a", encoding="utf-8") as handle:
                    handle.write(json.dumps(asdict(item)) + "\n")
            except OSError:
                logger.warning("Could not write to dev outbox file %s", file_path)

    def list_messages(self, *, recipient: str | None = None) -> list[CapturedEmail]:
        if recipient:
            normalized = recipient.strip().lower()
            return [m for m in self._items if m.recipient.lower() == normalized]
        return list(self._items)

    def clear(self) -> None:
        self._items.clear()


dev_email_outbox = LocalDevEmailOutbox()


class EmailService:
    """Honest email dispatcher: uses SMTP when configured, local outbox in dev, or reports unset."""

    def __init__(
        self,
        app_settings: Settings,
        outbox: LocalDevEmailOutbox | None = None,
    ) -> None:
        self._settings = app_settings
        self._outbox = outbox or dev_email_outbox

    async def send_verification_email(
        self,
        *,
        recipient: str,
        full_name: str,
        raw_token: str,
    ) -> EmailDeliveryResult:
        action_url = f"{self._settings.FRONTEND_APP_URL.rstrip('/')}/verify-email?token={raw_token}"
        subject = "Verify your TRADEWISE email address"
        text_body = (
            f"Hello {full_name},\n\n"
            f"Verify your TRADEWISE email address by visiting:\n{action_url}\n\n"
            f"This link expires in {self._settings.EMAIL_VERIFICATION_TTL_HOURS} hours."
        )
        return await self._dispatch(
            recipient=recipient,
            subject=subject,
            category="email_verification",
            action_url=action_url,
            raw_token=raw_token,
            text_body=text_body,
        )

    async def send_password_reset_email(
        self,
        *,
        recipient: str,
        full_name: str,
        raw_token: str,
    ) -> EmailDeliveryResult:
        action_url = (
            f"{self._settings.FRONTEND_APP_URL.rstrip('/')}/reset-password?token={raw_token}"
        )
        subject = "Reset your TRADEWISE password"
        text_body = (
            f"Hello {full_name},\n\n"
            f"Reset your TRADEWISE password by visiting:\n{action_url}\n\n"
            f"This link expires in {self._settings.PASSWORD_RESET_TTL_MINUTES} minutes. "
            "If you did not request this, you can safely ignore this message."
        )
        return await self._dispatch(
            recipient=recipient,
            subject=subject,
            category="password_reset",
            action_url=action_url,
            raw_token=raw_token,
            text_body=text_body,
        )

    async def _dispatch(
        self,
        *,
        recipient: str,
        subject: str,
        category: Literal["email_verification", "password_reset"],
        action_url: str,
        raw_token: str,
        text_body: str,
    ) -> EmailDeliveryResult:
        mode = self._settings.EMAIL_MODE

        if mode == "local_outbox" and self._settings.dev_outbox_enabled:
            captured = CapturedEmail(
                id=str(uuid.uuid4()),
                recipient=recipient,
                subject=subject,
                category=category,
                action_url=action_url,
                token=raw_token,
                text_body=text_body,
                created_at=datetime.now(UTC).isoformat(),
            )
            file_path = (
                self._settings.EMAIL_DEV_OUTBOX_PATH
                if self._settings.ENVIRONMENT == "development"
                else None
            )
            self._outbox.record(captured, file_path=file_path)
            logger.info(
                "[DEV EMAIL OUTBOX - NOT SENT OVER SMTP] category=%s recipient=%s url=%s",
                category,
                recipient,
                action_url,
            )
            return EmailDeliveryResult(
                email_sent=False,
                delivery_mode="local_outbox",
                notice=(
                    "No external email provider is configured. In local development mode, "
                    "the link was captured in the local dev outbox instead of being emailed."
                ),
                outbox_id=captured.id,
            )

        if mode == "smtp":
            if not self._settings.SMTP_HOST or not self._settings.SMTP_FROM_EMAIL:
                logger.error("EMAIL_MODE=smtp selected but SMTP_HOST or SMTP_FROM_EMAIL is unset.")
                return EmailDeliveryResult(
                    email_sent=False,
                    delivery_mode="unconfigured",
                    notice="Email delivery is not properly configured on the server.",
                )
            try:
                await asyncio.to_thread(
                    self._send_via_smtp,
                    recipient=recipient,
                    subject=subject,
                    text_body=text_body,
                )
                return EmailDeliveryResult(
                    email_sent=True,
                    delivery_mode="smtp",
                    notice="Email dispatched via configured SMTP provider.",
                )
            except Exception:
                logger.exception("SMTP email delivery failed for recipient=%s", recipient)
                return EmailDeliveryResult(
                    email_sent=False,
                    delivery_mode="smtp",
                    notice="The email could not be delivered right now. Please try again later.",
                )

        logger.warning(
            "Email provider is unconfigured (EMAIL_MODE=%s); refusing to pretend %s was sent.",
            mode,
            category,
        )
        return EmailDeliveryResult(
            email_sent=False,
            delivery_mode="unconfigured",
            notice="No email provider is configured on this server; no email was sent.",
        )

    def _send_via_smtp(self, *, recipient: str, subject: str, text_body: str) -> None:
        assert self._settings.SMTP_HOST is not None
        assert self._settings.SMTP_FROM_EMAIL is not None

        msg = StdEmailMessage()
        msg["Subject"] = subject
        msg["From"] = self._settings.SMTP_FROM_EMAIL
        msg["To"] = recipient
        msg.set_content(text_body)

        with smtplib.SMTP(self._settings.SMTP_HOST, self._settings.SMTP_PORT, timeout=10) as smtp:
            if self._settings.SMTP_USE_TLS:
                smtp.starttls()
            if self._settings.SMTP_USERNAME and self._settings.SMTP_PASSWORD:
                smtp.login(self._settings.SMTP_USERNAME, self._settings.SMTP_PASSWORD)
            smtp.send_message(msg)
