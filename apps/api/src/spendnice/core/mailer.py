"""Send email over SMTP: Mailpit locally, any provider in production. Only the worker uses it."""

from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import format_datetime, make_msgid

import aiosmtplib

from spendnice.core.config import Settings, SmtpSecurity
from spendnice.core.dates import utc_now
from spendnice.core.email_template import EmailContent, render_html, render_text
from spendnice.core.errors import ExternalServiceError

TIMEOUT_SECONDS = 15


class Mailer:
    """Sends one message at a time, each on its own connection."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._domain = settings.mail_from.email.rpartition("@")[2]

    async def send(self, to: str, content: EmailContent) -> None:
        """Send an email, or raise `ExternalServiceError` so that the task is retried."""
        settings = self._settings
        password = settings.smtp_password
        try:
            await aiosmtplib.send(
                self._build(to, content),
                hostname=settings.smtp_host,
                port=settings.smtp_port,
                username=settings.smtp_username,
                password=password.get_secret_value() if password else None,
                use_tls=settings.smtp_security is SmtpSecurity.TLS,
                start_tls=settings.smtp_security is SmtpSecurity.STARTTLS,
                # Otherwise the greeting names this machine.
                local_hostname=self._domain,
                timeout=TIMEOUT_SECONDS,
            )
        except (aiosmtplib.SMTPException, OSError) as exc:
            # Only the type: the server's reply can quote the address.
            raise ExternalServiceError(f"email not sent: {type(exc).__name__}") from None

    def _build(self, to: str, content: EmailContent) -> EmailMessage:
        sender = self._settings.mail_from
        message = EmailMessage()
        message["From"] = Address(sender.name, addr_spec=sender.email)
        message["To"] = Address(addr_spec=to)
        message["Subject"] = content.subject
        message["Date"] = format_datetime(utc_now())
        message["Message-ID"] = make_msgid(domain=self._domain)
        # Asks mail servers not to send out-of-office replies.
        message["Auto-Submitted"] = "auto-generated"
        message.set_content(render_text(content))
        logo_url = f"{self._settings.app_origin}/brand/wordmark-light.png"
        message.add_alternative(render_html(content, logo_url=logo_url), subtype="html")
        return message
