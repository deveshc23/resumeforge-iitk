"""Password reset email sender using Python stdlib SMTP (zero external deps).

Configure via environment variables (free with Gmail App Password, Brevo, or Resend SMTP):
  SMTP_HOST      e.g. smtp.gmail.com
  SMTP_PORT      e.g. 587 (STARTTLS) or 465 (SSL)
  SMTP_USER      e.g. your.sender@gmail.com
  SMTP_PASSWORD  e.g. 16-char Gmail App Password
  SMTP_FROM      optional display address (defaults to SMTP_USER)
  APP_BASE_URL   e.g. https://resumeforge-iitk.onrender.com
"""

from __future__ import annotations

import os
import smtplib
import ssl
from email.message import EmailMessage
from typing import Dict


def is_smtp_configured() -> bool:
    return bool(
        os.environ.get("SMTP_HOST", "").strip()
        and os.environ.get("SMTP_USER", "").strip()
        and os.environ.get("SMTP_PASSWORD", "").strip()
    )


def send_password_reset_email(to_email: str, reset_url: str, recipient_name: str = "") -> Dict:
    """Send a clean HTML + plain-text password reset email via configured SMTP."""
    if not is_smtp_configured():
        return {"sent": False, "reason": "smtp_not_configured"}

    host = os.environ["SMTP_HOST"].strip()
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ["SMTP_USER"].strip()
    password = os.environ["SMTP_PASSWORD"]
    from_addr = os.environ.get("SMTP_FROM", user).strip() or user

    greeting = f"Hi {recipient_name}," if recipient_name else "Hi,"
    msg = EmailMessage()
    msg["Subject"] = "Reset your ResumeForge IITK password"
    msg["From"] = f"ResumeForge IITK <{from_addr}>"
    msg["To"] = to_email

    msg.set_content(
        f"{greeting}\n\n"
        f"We received a request to reset your ResumeForge IITK password.\n"
        f"Click the link below to choose a new password (expires in 30 minutes):\n\n"
        f"{reset_url}\n\n"
        f"If you did not request this, you can safely ignore this email.\n"
    )
    msg.add_alternative(
        f"""
        <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;color:#0f172a;border:1px solid #e2e8f0;border-radius:12px;">
          <h2 style="margin:0 0 12px;font-size:18px;color:#4f46e5;">ResumeForge IITK</h2>
          <p style="font-size:14px;line-height:1.5;margin:0 0 14px;">{greeting}</p>
          <p style="font-size:14px;line-height:1.5;margin:0 0 20px;">
            We received a request to reset your password. Click the button below to set a new password.
            This link expires in <strong>30 minutes</strong> and can only be used once.
          </p>
          <a href="{reset_url}" style="display:inline-block;background:#4f46e5;color:#ffffff;text-decoration:none;font-weight:600;font-size:14px;padding:11px 22px;border-radius:8px;">
            Reset Password
          </a>
          <p style="font-size:12px;color:#64748b;margin:20px 0 0;line-height:1.5;">
            Or paste this link into your browser:<br/>
            <span style="word-break:break-all;color:#334155;">{reset_url}</span>
          </p>
          <p style="font-size:11px;color:#94a3b8;margin:18px 0 0;">
            If you didn’t request this reset, you can safely ignore this email.
          </p>
        </div>
        """,
        subtype="html",
    )

    context = ssl.create_default_context()
    try:
        if port == 465:
            with smtplib.SMTP_SSL(host, port, context=context, timeout=15) as server:
                server.login(user, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.starttls(context=context)
                server.login(user, password)
                server.send_message(msg)
        return {"sent": True}
    except Exception as exc:
        return {"sent": False, "reason": str(exc)}
