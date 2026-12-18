import asyncio
import hashlib
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from urllib.parse import quote

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import hash_password
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User


RESET_REQUEST_MESSAGE = (
    "Si un compte administrateur actif correspond à cette adresse, "
    "un lien de réinitialisation va être envoyé."
)


def _smtp_is_configured() -> bool:
    return bool(
        settings.SMTP_HOST
        and settings.SMTP_FROM_EMAIL
        and (not settings.SMTP_USERNAME or settings.SMTP_PASSWORD)
    )


def _send_reset_email(recipient: str, token: str) -> None:
    reset_url = (
        f"{settings.FRONTEND_BASE_URL.rstrip('/')}/reset-password?token="
        f"{quote(token)}"
    )
    message = EmailMessage()
    message["Subject"] = "Réinitialisation du mot de passe EduTrain"
    message["From"] = formataddr((settings.SMTP_FROM_NAME, settings.SMTP_FROM_EMAIL))
    message["To"] = recipient
    message.set_content(
        "Une demande de réinitialisation du mot de passe administrateur a été reçue.\n\n"
        f"Choisissez un nouveau mot de passe via ce lien (valable "
        f"{settings.PASSWORD_RESET_TOKEN_TTL_MINUTES} minutes) :\n{reset_url}\n\n"
        "Si vous n'êtes pas à l'origine de cette demande, ignorez ce message."
    )

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls(context=ssl.create_default_context())
        if settings.SMTP_USERNAME:
            smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
        smtp.send_message(message)


class PasswordResetService:
    async def request_reset(self, db: AsyncSession, email: str) -> None:
        if not _smtp_is_configured():
            raise HTTPException(
                status_code=503,
                detail="La réinitialisation par e-mail n’est pas configurée sur le serveur.",
            )

        user = await db.scalar(
            select(User).where(
                func.lower(User.email) == email.strip().lower(),
                User.role == "admin",
                User.is_active.is_(True),
            )
        )
        if user is None:
            return

        now = datetime.now(timezone.utc)
        recent_requests = await db.scalar(
            select(func.count())
            .select_from(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.created_at >= now - timedelta(minutes=15),
            )
        )
        if (recent_requests or 0) >= 3:
            return

        existing_tokens = await db.scalars(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
        )
        for existing_token in existing_tokens:
            existing_token.used_at = now

        raw_token = secrets.token_urlsafe(32)
        token_record = PasswordResetToken(
            user_id=user.id,
            token_hash=hashlib.sha256(raw_token.encode("utf-8")).hexdigest(),
            expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_TOKEN_TTL_MINUTES),
        )
        db.add(token_record)
        await db.commit()

        try:
            await asyncio.to_thread(_send_reset_email, user.email, raw_token)
        except (smtplib.SMTPException, OSError, TimeoutError) as error:
            token_record.used_at = datetime.now(timezone.utc)
            await db.commit()
            raise HTTPException(
                status_code=503,
                detail="L’e-mail de réinitialisation n’a pas pu être envoyé.",
            ) from error

    async def confirm_reset(
        self,
        db: AsyncSession,
        token: str,
        password: str,
    ) -> None:
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = datetime.now(timezone.utc)
        token_record = await db.scalar(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash,
                PasswordResetToken.used_at.is_(None),
                PasswordResetToken.expires_at > now,
            )
        )
        if token_record is None:
            raise HTTPException(
                status_code=400,
                detail="Ce lien de réinitialisation est invalide ou expiré.",
            )

        user = await db.get(User, token_record.user_id)
        if not user or not user.is_active or user.role != "admin":
            raise HTTPException(
                status_code=400,
                detail="Ce lien de réinitialisation est invalide ou expiré.",
            )

        user.password_hash = hash_password(password)
        user_tokens = await db.scalars(
            select(PasswordResetToken).where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
        )
        for user_token in user_tokens:
            user_token.used_at = now
        await db.commit()


password_reset_service = PasswordResetService()
