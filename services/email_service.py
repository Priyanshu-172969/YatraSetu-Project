"""
services/email_service.py - Transactional SMTP Email Service for YatraSetu V3
Never fabricates delivery or logs secrets/tokens. If SMTP is not configured,
honestly returns {'sent': False, 'configured': False, ...}.
"""

import html as html_lib
import smtplib
import ssl
import threading
from email.message import EmailMessage
from flask import current_app
from services.security import mask_email


def send_email_async(app_obj, sender_fn, *args, **kwargs):
    """Dispatches transactional email outside the HTTP request thread so response timing does not leak account state."""
    def _runner():
        with app_obj.app_context():
            try:
                sender_fn(*args, **kwargs)
            except Exception as exc:
                app_obj.logger.error("Background email dispatch failed: %s", type(exc).__name__)

    t = threading.Thread(target=_runner, name='yatrasetu-email', daemon=True)
    t.start()
    return t


def _email_backend():
    backend = (current_app.config.get('EMAIL_BACKEND') or 'smtp').strip().lower()
    if backend == 'console' and not current_app.config.get('IS_PRODUCTION'):
        return 'console'
    return 'smtp'


def is_email_configured():
    if _email_backend() == 'console':
        return True
    host = (current_app.config.get('SMTP_HOST') or '').strip()
    from_addr = (current_app.config.get('SMTP_FROM_EMAIL') or '').strip()
    return bool(host and from_addr)


def _send_smtp(to_email, subject, text_body, html_body):
    if _email_backend() == 'console':
        # Explicit opt-in development backend only (refused in production by Config.validate_production_config)
        border = "=" * 60
        print(f"\n{border}\n[DEV CONSOLE EMAIL] To: {to_email}\nSubject: {subject}\n{border}\n{text_body}\n{border}\n", flush=True)
        current_app.logger.info("Console email emitted (%s) to %s", subject, mask_email(to_email))
        return {
            'sent': True,
            'configured': True,
            'backend': 'console',
            'message': 'Email written to development console.',
        }
    if not is_email_configured():
        current_app.logger.warning("Transactional email skipped: SMTP_HOST or SMTP_FROM_EMAIL is not configured.")
        return {
            'sent': False,
            'configured': False,
            'message': "Email delivery is currently unavailable on this server. No email was sent.",
        }

    host = current_app.config['SMTP_HOST']
    port = int(current_app.config.get('SMTP_PORT', 587))
    username = current_app.config.get('SMTP_USERNAME', '')
    password = current_app.config.get('SMTP_PASSWORD', '')
    from_email = current_app.config['SMTP_FROM_EMAIL']
    from_name = current_app.config.get('SMTP_FROM_NAME', 'YatraSetu')
    use_tls = bool(current_app.config.get('SMTP_USE_TLS', True))
    use_ssl = bool(current_app.config.get('SMTP_USE_SSL', False))
    timeout = int(current_app.config.get('SMTP_TIMEOUT_SECONDS', 10))

    msg = EmailMessage()
    msg['Subject'] = subject
    msg['From'] = f"{from_name} <{from_email}>"
    msg['To'] = to_email
    msg.set_content(text_body)
    msg.add_alternative(html_body, subtype='html')

    try:
        context = ssl.create_default_context()
        if use_ssl:
            with smtplib.SMTP_SSL(host, port, timeout=timeout, context=context) as server:
                if username and password:
                    server.login(username, password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(host, port, timeout=timeout) as server:
                server.ehlo()
                if use_tls:
                    server.starttls(context=context)
                    server.ehlo()
                if username and password:
                    server.login(username, password)
                server.send_message(msg)

        current_app.logger.info("Transactional email sent (%s) to %s", subject, mask_email(to_email))
        return {'sent': True, 'configured': True, 'message': 'Email sent.'}
    except Exception as exc:
        current_app.logger.error(
            "Transactional email failed (%s) to %s: %s",
            subject, mask_email(to_email), type(exc).__name__
        )
        return {
            'sent': False,
            'configured': True,
            'message': 'Email delivery failed due to an SMTP server error. Please try again later.',
        }


def _brand_html(title, greeting, intro, button_label, action_url, footnote):
    safe_title = html_lib.escape(title)
    safe_greeting = html_lib.escape(greeting)
    safe_intro = html_lib.escape(intro)
    safe_label = html_lib.escape(button_label)
    safe_url = html_lib.escape(action_url, quote=True)
    safe_footnote = html_lib.escape(footnote)
    return f"""<!DOCTYPE html>
<html lang="en">
<body style="margin:0;padding:24px;background:#faf7f2;font-family:Segoe UI,Arial,sans-serif;color:#1f1c18;">
  <div style="max-width:560px;margin:0 auto;background:#ffffff;border:1px solid #e4dcd0;border-radius:12px;overflow:hidden;">
    <div style="background:#162844;padding:20px 28px;color:#ffffff;">
      <strong style="font-family:Georgia,serif;font-size:20px;letter-spacing:0.01em;">Yatra<span style="color:#fda22e;">Setu</span></strong>
      <div style="font-size:12px;color:#d6deeb;margin-top:4px;">Explore India. Plan Better. Travel Further.</div>
    </div>
    <div style="padding:28px;">
      <h1 style="font-family:Georgia,serif;font-size:22px;color:#162844;margin:0 0 12px;">{safe_title}</h1>
      <p style="margin:0 0 12px;line-height:1.55;">{safe_greeting}</p>
      <p style="margin:0 0 22px;line-height:1.55;color:#4a4339;">{safe_intro}</p>
      <p style="margin:0 0 24px;">
        <a href="{safe_url}" style="display:inline-block;background:#bd3e0a;color:#ffffff;text-decoration:none;font-weight:600;padding:12px 24px;border-radius:999px;">{safe_label}</a>
      </p>
      <p style="font-size:13px;color:#5c5347;line-height:1.5;word-break:break-all;">
        Or paste this link into your browser:<br>{safe_url}
      </p>
      <hr style="border:none;border-top:1px solid #e4dcd0;margin:20px 0;">
      <p style="font-size:12px;color:#62594c;margin:0;line-height:1.5;">{safe_footnote}</p>
    </div>
  </div>
</body>
</html>"""


def send_verification_email(to_email, display_name, verify_url, expires_hours=24):
    subject = "Verify your YatraSetu email address"
    text = (
        f"Hello {display_name},\n\n"
        f"Please verify your email address to activate your YatraSetu account:\n"
        f"{verify_url}\n\n"
        f"This single-use link expires in {expires_hours} hours. "
        f"If you did not create a YatraSetu account, you can safely ignore this email."
    )
    html = _brand_html(
        title="Verify Your Email Address",
        greeting=f"Hello {display_name},",
        intro=f"Thank you for joining YatraSetu. Confirm your email address below to activate private trip planning and saved places. This single-use link expires in {expires_hours} hours.",
        button_label="Verify Email Address",
        action_url=verify_url,
        footnote="If you did not create a YatraSetu account, no action is needed and you can safely ignore this email.",
    )
    return _send_smtp(to_email, subject, text, html)


def send_password_reset_email(to_email, display_name, reset_url, expires_minutes=30):
    subject = "Reset your YatraSetu password"
    text = (
        f"Hello {display_name},\n\n"
        f"We received a request to reset your YatraSetu password. Use this single-use link:\n"
        f"{reset_url}\n\n"
        f"This link expires in {expires_minutes} minutes. "
        f"If you did not request a reset, please ignore this email — your password remains unchanged."
    )
    html = _brand_html(
        title="Reset Your Password",
        greeting=f"Hello {display_name},",
        intro=f"We received a request to reset your YatraSetu password. Use the button below within {expires_minutes} minutes to choose a new password. All existing sessions will be signed out after the change.",
        button_label="Choose New Password",
        action_url=reset_url,
        footnote="If you did not request a password reset, you can safely ignore this message. Your password has not been changed.",
    )
    return _send_smtp(to_email, subject, text, html)


def send_existing_account_notice(to_email, display_name, login_url, reset_url):
    subject = "You already have a YatraSetu account"
    text = (
        f"Hello {display_name},\n\n"
        f"Someone tried to register a new YatraSetu account using this email address, "
        f"but an account already exists.\n\n"
        f"Sign in here: {login_url}\n"
        f"Forgot your password? Reset it here: {reset_url}\n\n"
        f"If this wasn't you, no action is needed and your account remains safe."
    )
    html = _brand_html(
        title="You Already Have an Account",
        greeting=f"Hello {display_name},",
        intro="A registration attempt was made using this email address, which is already linked to a YatraSetu account. You can sign in directly or reset your password if needed.",
        button_label="Sign In to YatraSetu",
        action_url=login_url,
        footnote=f"Forgot your password? Reset it at {reset_url}. If this wasn't you, no action is required.",
    )
    return _send_smtp(to_email, subject, text, html)


def send_email_change_verification(to_email, display_name, verify_url, expires_hours=24):
    subject = "Confirm your new YatraSetu email address"
    text = (
        f"Hello {display_name},\n\n"
        f"Confirm that you want to change your YatraSetu account email to this address:\n"
        f"{verify_url}\n\n"
        f"This single-use link expires in {expires_hours} hours. "
        f"If you did not request this change, ignore this email."
    )
    html = _brand_html(
        title="Confirm Email Change",
        greeting=f"Hello {display_name},",
        intro=f"Confirm that you want to switch your YatraSetu sign-in email to this address. This single-use link expires in {expires_hours} hours.",
        button_label="Confirm New Email",
        action_url=verify_url,
        footnote="If you did not request an email change, ignore this message. Your current account email remains active.",
    )
    return _send_smtp(to_email, subject, text, html)


def send_security_notice_email(to_email, display_name, event_title, event_summary, action_url):
    """Notifies the account owner after email change, password change, or password reset."""
    subject = f"YatraSetu security notice: {event_title}"
    text = (
        f"Hello {display_name},\n\n"
        f"{event_summary}\n\n"
        f"Review your account security here: {action_url}\n\n"
        f"If you did not perform this change, reset your password immediately."
    )
    html = _brand_html(
        title=event_title,
        greeting=f"Hello {display_name},",
        intro=event_summary,
        button_label="Review Security Settings",
        action_url=action_url,
        footnote="If you did not perform this change, reset your password immediately and contact the site administrator.",
    )
    return _send_smtp(to_email, subject, text, html)
