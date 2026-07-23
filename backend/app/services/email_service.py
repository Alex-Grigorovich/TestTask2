"""
Outgoing e-mail: notifies the site owner about a new lead and sends the
visitor a confirmation copy, per the task's requirement of "an email to
the site owner + a copy to the user".

If SMTP is not configured (no host/credentials in `.env`) delivery is
skipped and merely logged - the contact form must keep working even
without a mail server, mirroring the AI graceful-fallback requirement.
"""
from __future__ import annotations

import logging
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.utils import formataddr

from app.core.config import Settings
from app.core.exceptions import EmailDeliveryError
from app.schemas.contact import AIInsights, ContactRequest

logger = logging.getLogger("app.email")


class EmailService:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enabled(self) -> bool:
        return self._settings.email_enabled

    def send_owner_notification(self, contact: ContactRequest, ai_insights: AIInsights, submission_id: str) -> bool:
        subject = f"[{self._settings.site_name}] New contact form submission ({ai_insights.category.value})"
        text_body = (
            f"You have a new message from your portfolio contact form.\n\n"
            f"Submission ID: {submission_id}\n"
            f"Name: {contact.name}\n"
            f"Email: {contact.email}\n"
            f"Phone: {contact.phone}\n\n"
            f"AI analysis:\n"
            f"  Sentiment: {ai_insights.sentiment.value}\n"
            f"  Category: {ai_insights.category.value}\n"
            f"  Confidence: {ai_insights.confidence:.2f}\n"
            f"  Summary: {ai_insights.summary or 'n/a'}\n\n"
            f"Message:\n{contact.comment}\n"
        )
        html_body = f"""
        <h2>New contact form submission</h2>
        <p><b>Submission ID:</b> {submission_id}</p>
        <table cellpadding="4" cellspacing="0">
          <tr><td><b>Name</b></td><td>{contact.name}</td></tr>
          <tr><td><b>Email</b></td><td>{contact.email}</td></tr>
          <tr><td><b>Phone</b></td><td>{contact.phone}</td></tr>
          <tr><td><b>Sentiment</b></td><td>{ai_insights.sentiment.value}</td></tr>
          <tr><td><b>Category</b></td><td>{ai_insights.category.value}</td></tr>
          <tr><td><b>AI confidence</b></td><td>{ai_insights.confidence:.2f}</td></tr>
        </table>
        <p><b>Message:</b></p>
        <p>{contact.comment}</p>
        """
        return self._send(
            to_email=self._settings.owner_email,
            to_name="Site Owner",
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )

    def send_user_confirmation(self, contact: ContactRequest) -> bool:
        subject = f"We received your message - {self._settings.site_name}"
        text_body = (
            f"Hi {contact.name},\n\n"
            f"Thank you for reaching out through {self._settings.site_name}. "
            f"We have received your message and will get back to you as soon as possible.\n\n"
            f"Here is a copy of what you sent us:\n"
            f"\"{contact.comment}\"\n\n"
            f"Best regards,\n{self._settings.site_name}"
        )
        html_body = f"""
        <p>Hi {contact.name},</p>
        <p>Thank you for reaching out through <b>{self._settings.site_name}</b>.
        We have received your message and will get back to you as soon as possible.</p>
        <p>Here is a copy of what you sent us:</p>
        <blockquote>{contact.comment}</blockquote>
        <p>Best regards,<br/>{self._settings.site_name}</p>
        """
        return self._send(
            to_email=str(contact.email),
            to_name=contact.name,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )

    def _send(self, *, to_email: str, to_name: str, subject: str, text_body: str, html_body: str) -> bool:
        if not self.enabled:
            logger.info(
                "SMTP not configured - skipping real delivery. Would have sent '%s' to %s.",
                subject,
                to_email,
            )
            return False

        message = MIMEMultipart("alternative")
        message["Subject"] = subject
        message["From"] = formataddr((self._settings.smtp_from_name, self._settings.smtp_from_email))
        message["To"] = formataddr((to_name, to_email))
        message.attach(MIMEText(text_body, "plain", "utf-8"))
        message.attach(MIMEText(html_body, "html", "utf-8"))

        try:
            with smtplib.SMTP(
                self._settings.smtp_host,
                self._settings.smtp_port,
                timeout=self._settings.smtp_timeout_seconds,
            ) as server:
                if self._settings.smtp_use_tls:
                    server.starttls()
                if self._settings.smtp_user and self._settings.smtp_password:
                    server.login(self._settings.smtp_user, self._settings.smtp_password)
                server.sendmail(self._settings.smtp_from_email, [to_email], message.as_string())
            logger.info("Email '%s' sent to %s.", subject, to_email)
            return True
        except (smtplib.SMTPException, OSError) as exc:
            logger.error("Failed to send email '%s' to %s: %s", subject, to_email, exc)
            raise EmailDeliveryError(
                f"Could not deliver email to {to_email}",
                details={"subject": subject, "reason": str(exc)},
            ) from exc
