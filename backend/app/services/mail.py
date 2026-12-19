"""Envoi des emails transactionnels (vérification de compte, réinitialisation du mot de passe)."""

import logging
import smtplib
import ssl
from datetime import UTC, datetime
from email.message import EmailMessage
from urllib.parse import quote

import anyio

from app.core.config import get_settings

logger = logging.getLogger(__name__)


class EmailDeliveryError(Exception):
    pass


def _send_sync(to: str, subject: str, html: str) -> None:
    settings = get_settings()
    message = EmailMessage()
    message["From"] = settings.SMTP_FROM
    message["To"] = to
    message["Subject"] = subject
    message.set_content("Ouvrez cet email dans un client compatible HTML.")
    message.add_alternative(html, subtype="html")

    if settings.SMTP_PORT == 465:
        with smtplib.SMTP_SSL(
            settings.SMTP_HOST, settings.SMTP_PORT, context=ssl.create_default_context(), timeout=15
        ) as smtp:
            smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            smtp.send_message(message)
        return
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        smtp.ehlo()
        if smtp.has_extn("starttls"):
            smtp.starttls(context=ssl.create_default_context())
            smtp.ehlo()
        smtp.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        smtp.send_message(message)


async def _send(to: str, subject: str, html: str) -> None:
    try:
        await anyio.to_thread.run_sync(_send_sync, to, subject, html)
    except (smtplib.SMTPException, OSError) as exc:
        logger.error("Échec de l'envoi de l'email « %s » : %s", subject, exc)
        raise EmailDeliveryError(str(exc)) from exc


def verification_url(email: str, token: str) -> str:
    base = get_settings().FRONTEND_URL.rstrip("/")
    return f"{base}/auth/verify?token={quote(token, safe='')}&email={quote(email, safe='')}"


def reset_password_url(email: str, token: str) -> str:
    base = get_settings().FRONTEND_URL.rstrip("/")
    return f"{base}/auth/reset-password?token={quote(token, safe='')}&email={quote(email, safe='')}"


async def send_verification_email(email: str, token: str) -> None:
    url = verification_url(email, token)
    if not get_settings().smtp_configured:
        logger.warning("SMTP non configuré : email de vérification non envoyé. Lien de test : %s", url)
        return
    year = datetime.now(UTC).year
    html = f"""
    <div style="font-family: Arial, sans-serif; max-width: 600px; margin: 0 auto; padding: 20px; color: #333;">
      <div style="text-align: center; margin-bottom: 20px;"><h1 style="color: #10b981; margin: 0;">KINETIC</h1></div>
      <div style="background-color: #f9f9f9; padding: 30px; border-radius: 8px;">
        <h2 style="margin-top: 0; color: #111;">Confirmez votre adresse email</h2>
        <p style="font-size: 16px; line-height: 1.5; color: #555;">
          Bienvenue sur KINETIC ! Avant de pouvoir commencer votre entraînement et accéder à votre tableau
          de bord, veuillez confirmer votre adresse email en cliquant sur le bouton ci-dessous.
        </p>
        <div style="text-align: center; margin: 30px 0;">
          <a href="{url}" style="background-color: #10b981; color: white; padding: 14px 28px;
             text-decoration: none; border-radius: 6px; font-weight: bold; font-size: 16px;
             display: inline-block;">Vérifier mon compte</a>
        </div>
        <p style="font-size: 14px; color: #888; margin-bottom: 0;">
          Si le bouton ne fonctionne pas, copiez ce lien dans votre navigateur : <br/>
          <a href="{url}" style="color: #10b981;">{url}</a>
        </p>
      </div>
      <div style="text-align: center; margin-top: 20px; font-size: 12px; color: #999;">
        <p>Ce lien expirera dans 24 heures.</p>
        <p>&copy; {year} KINETIC Fitness. Tous droits réservés.</p>
      </div>
    </div>
    """
    await _send(email, "Action requise : Vérifiez votre compte KINETIC", html)


async def send_password_reset_email(email: str, token: str) -> None:
    url = reset_password_url(email, token)
    if not get_settings().smtp_configured:
        logger.warning("SMTP non configuré : email de réinitialisation non envoyé.")
        return
    html = (
        "<p>Réinitialisez votre mot de passe KINETIC en cliquant ici :</p>"
        f'<p><a href="{url}">{url}</a></p><p>Ce lien expire dans une heure.</p>'
    )
    await _send(email, "Réinitialisez votre mot de passe KINETIC", html)
