from math import ceil
from fastapi import APIRouter, Depends, HTTPException, Query
from uuid import UUID
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.dependencies import require_staff
from app.models.trainer import Trainer
from app.repositories.trainer_repository import trainer_repository
from app.schemas.trainer import TrainerCreate, TrainerUpdate, TrainerResponse
from app.services.trainer_service import trainer_service

router = APIRouter(dependencies=[Depends(require_staff)])


@router.get("/", response_model=list[TrainerResponse])
async def get_trainers(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db)
):
    return await trainer_repository.get_all(db, skip, limit)


@router.get("/count")
async def count_trainers(db: AsyncSession = Depends(get_db)):
    return {"total": await trainer_repository.count(db)}


@router.get("/page")
async def get_trainers_page(
    page: int = Query(1, ge=1),
    per_page: int = Query(5, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    is_active: bool | None = None,
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Trainer.first_name.ilike(term),
                Trainer.last_name.ilike(term),
                Trainer.email.ilike(term),
                Trainer.phone.ilike(term),
                Trainer.specialization.ilike(term),
            )
        )
    if is_active is not None:
        filters.append(Trainer.is_active.is_(is_active))
    result = await db.execute(
        select(Trainer)
        .where(*filters)
        .order_by(Trainer.created_at.desc(), Trainer.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    total = await db.scalar(
        select(func.count()).select_from(Trainer).where(*filters)
    ) or 0
    items = result.scalars().all()
    return {
        "items": [TrainerResponse.model_validate(item) for item in items],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": ceil(total / per_page) if total else 0,
    }


@router.post("/", response_model=TrainerResponse, status_code=201)
async def create_trainer(
    payload: TrainerCreate,
    db: AsyncSession = Depends(get_db)
):
    return await trainer_service.create_trainer(
        db, payload.model_dump(exclude_unset=True)
    )


@router.get("/{trainer_id}", response_model=TrainerResponse)
async def get_trainer(
    trainer_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    trainer = await trainer_repository.get_by_id(db, trainer_id)
    if not trainer:
        raise HTTPException(404, "Trainer not found")
    return trainer


@router.put("/{trainer_id}", response_model=TrainerResponse)
async def update_trainer(
    trainer_id: UUID,
    payload: TrainerUpdate,
    db: AsyncSession = Depends(get_db)
):
    trainer = await trainer_repository.get_by_id(db, trainer_id)
    if not trainer:
        raise HTTPException(404, "Trainer not found")

    return await trainer_service.update_trainer(
        db, trainer, payload.model_dump(exclude_unset=True)
    )


@router.delete("/{trainer_id}", status_code=204)
async def delete_trainer(
    trainer_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    trainer = await trainer_repository.get_by_id(db, trainer_id)
    if not trainer:
        raise HTTPException(404, "Trainer not found")

    await trainer_repository.delete(db, trainer)
    return None
