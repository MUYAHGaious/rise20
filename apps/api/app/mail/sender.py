"""Sending email. SMTP in every environment (Mailpit locally); an in-memory outbox for tests."""

import smtplib
from dataclasses import dataclass, field
from email.message import EmailMessage
from functools import lru_cache
from typing import Protocol

from app.config import get_settings


@dataclass(frozen=True)
class Email:
    to: str
    subject: str
    text: str


class Mailer(Protocol):
    def send(self, email: Email) -> None: ...


class SmtpMailer:
    def send(self, email: Email) -> None:
        s = get_settings()
        msg = EmailMessage()
        msg["From"] = s.mail_from
        msg["To"] = email.to
        msg["Subject"] = email.subject
        msg.set_content(email.text)
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            if s.smtp_starttls:
                smtp.starttls()
            if s.smtp_username and s.smtp_password:
                smtp.login(s.smtp_username, s.smtp_password)
            smtp.send_message(msg)


@dataclass
class MemoryMailer:
    """Keeps sent emails in a list. Used by tests."""

    outbox: list[Email] = field(default_factory=list[Email])

    def send(self, email: Email) -> None:
        self.outbox.append(email)


@lru_cache
def get_mailer() -> Mailer:
    return SmtpMailer()
