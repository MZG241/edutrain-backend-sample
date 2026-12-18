from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.models.trainer import Trainer
from app.models.user import User
from app.repositories import user_repository


class EmailAlreadyInUse(ValueError):
    pass


class UserService:

    async def create_user(self, db: AsyncSession, data: dict):
        existing_user = await user_repository.get_by_field(
            db, "email", data["email"]
        )

        if existing_user:
            raise ValueError("A user with this email already exists.")

        user_data = data.copy()
        password = user_data.pop("password")
        user_data["password_hash"] = hash_password(password)

        return await user_repository.create(db, user_data)

    async def get_user(self, db: AsyncSession, user_id: UUID):
        return await user_repository.get_by_id(db, user_id)

    async def get_users(self, db: AsyncSession, skip: int = 0, limit: int = 100):
        return await user_repository.get_all(db, skip, limit)

    async def count_users(self, db: AsyncSession):
        return await user_repository.count(db)

    async def update_profile(self, db: AsyncSession, user, data: dict):
        changes = data.copy()
        current_password = changes.pop("current_password", None)
        new_password = changes.pop("new_password", None)

        if "full_name" in changes:
            if changes["full_name"] is None:
                raise ValueError("Le nom complet ne peut pas être vide.")
            changes["full_name"] = changes["full_name"].strip()
            if not changes["full_name"]:
                raise ValueError("Le nom complet ne peut pas être vide.")

        if "email" in changes:
            if changes["email"] is None:
                raise ValueError("L’adresse e-mail ne peut pas être vide.")
            email = str(changes["email"]).strip().lower()
            existing_user = await db.scalar(
                select(User).where(User.email == email)
            )
            if existing_user and existing_user.id != user.id:
                raise EmailAlreadyInUse("Cette adresse e-mail est déjà utilisée.")
            changes["email"] = email

        if new_password is not None:
            if not current_password or not verify_password(
                current_password,
                user.password_hash,
            ):
                raise ValueError("Le mot de passe actuel est incorrect.")
            changes["password_hash"] = hash_password(new_password)

        if not changes:
            raise ValueError("Aucune modification à enregistrer.")

        try:
            return await user_repository.update(db, user, changes)
        except IntegrityError as error:
            await db.rollback()
            raise EmailAlreadyInUse(
                "Cette adresse e-mail est déjà utilisée."
            ) from error

    async def delete_user(
        self,
        db: AsyncSession,
        user_id: UUID,
        current_user_id: UUID,
    ):
        if user_id == current_user_id:
            raise ValueError("Vous ne pouvez pas supprimer votre propre compte.")

        user = await user_repository.get_by_id(db, user_id)
        if not user:
            raise LookupError("User not found")

        if user.role == "admin":
            admin_count = await db.scalar(
                select(func.count()).select_from(user_repository.model).where(
                    user_repository.model.role == "admin",
                    user_repository.model.is_active.is_(True),
                )
            ) or 0
            if admin_count <= 1:
                raise ValueError("Le dernier compte administrateur ne peut pas être supprimé.")

        linked_trainer_id = await db.scalar(
            select(Trainer.id).where(Trainer.user_id == user_id).limit(1)
        )
        if linked_trainer_id:
            raise ValueError(
                "Ce compte est associé à un profil formateur. Supprimez ou dissociez ce profil avant de continuer."
            )

        await user_repository.delete(db, user)


user_service = UserService()
