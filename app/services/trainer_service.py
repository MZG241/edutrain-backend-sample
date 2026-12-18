from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.trainer import Trainer
from app.models.user import User
from app.repositories.trainer_repository import trainer_repository


class TrainerService:

    def __init__(self):
        self.repository = trainer_repository

    async def create_trainer(self, db: AsyncSession, data: dict):
        data = data.copy()

        if data.get("user_id") is not None:
            user = await db.get(User, data["user_id"])
            if not user:
                raise HTTPException(404, "User not found")

        if data.get("email"):
            result = await db.execute(
                select(Trainer).where(Trainer.email == data["email"])
            )
            if result.scalar_one_or_none():
                raise HTTPException(409, "Trainer email already exists")

        return await self.repository.create(db, data)

    async def update_trainer(self, db: AsyncSession, trainer, data: dict):
        data = data.copy()

        if data.get("email"):
            result = await db.execute(
                select(Trainer).where(
                    Trainer.email == data["email"],
                    Trainer.id != trainer.id
                )
            )
            if result.scalar_one_or_none():
                raise HTTPException(409, "Trainer email already exists")

        return await self.repository.update(db, trainer, data)


trainer_service = TrainerService()
