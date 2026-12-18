from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.db.session import get_db
from app.repositories.base_repository import BaseRepository


def create_crud_router(model, create_schema, update_schema, response_schema, tag):
    router = APIRouter()
    repository = BaseRepository(model)

    @router.get("/", response_model=list[response_schema])
    async def get_all(
        skip: int = Query(0, ge=0),
        limit: int = Query(100, ge=1, le=500),
        db: AsyncSession = Depends(get_db)
    ):
        return await repository.get_all(db, skip, limit)

    @router.get("/count")
    async def count(db: AsyncSession = Depends(get_db)):
        return {"total": await repository.count(db)}

    @router.post("/", response_model=response_schema, status_code=201)
    async def create(
        payload: create_schema,
        db: AsyncSession = Depends(get_db)
    ):
        return await repository.create(
            db, payload.model_dump(exclude_unset=True)
        )

    @router.get("/{record_id}", response_model=response_schema)
    async def get_by_id(
        record_id: UUID,
        db: AsyncSession = Depends(get_db)
    ):
        record = await repository.get_by_id(db, record_id)
        if not record:
            raise HTTPException(status_code=404, detail="Record not found")
        return record

    @router.put("/{record_id}", response_model=response_schema)
    async def update(
        record_id: UUID,
        payload: update_schema,
        db: AsyncSession = Depends(get_db)
    ):
        record = await repository.get_by_id(db, record_id)
        if not record:
            raise HTTPException(status_code=404, detail="Record not found")

        return await repository.update(
            db, record, payload.model_dump(exclude_unset=True)
        )

    @router.delete("/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
    async def delete(
        record_id: UUID,
        db: AsyncSession = Depends(get_db)
    ):
        record = await repository.get_by_id(db, record_id)
        if not record:
            raise HTTPException(status_code=404, detail="Record not found")

        await repository.delete(db, record)
        return None

    return router
