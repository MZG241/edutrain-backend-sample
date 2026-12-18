import asyncio
import logging
import secrets
from math import ceil
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import func, or_, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import UPLOADS_DIR
from app.core.dependencies import require_staff
from app.db.session import get_db
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.repositories.course_repository import course_repository
from app.schemas.course import CourseCreate, CourseUpdate, CourseResponse
from app.services.image_service import normalize_uploaded_image
from app.services.course_service import course_service

router = APIRouter()
logger = logging.getLogger(__name__)
MAX_COURSE_IMAGE_SIZE = 4 * 1024 * 1024


@router.get("/")
async def get_courses(
    page: int = Query(1, ge=1),
    per_page: int = Query(9, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    db: AsyncSession = Depends(get_db)
):
    filters = [Course.is_active.is_(True)]
    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(or_(Course.title.ilike(term), Course.description.ilike(term), Course.code.ilike(term)))
    result = await db.execute(
        select(Course)
        .where(*filters)
        .order_by(Course.created_at.desc(), Course.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    total = await db.scalar(
        select(func.count()).select_from(Course).where(*filters)
    )
    items = result.scalars().all()
    return {
        "items": [CourseResponse.model_validate(item) for item in items],
        "total": total or 0,
        "page": page,
        "per_page": per_page,
        "total_pages": ceil(total / per_page) if total else 0,
    }


@router.get("/count")
async def count_courses(db: AsyncSession = Depends(get_db)):
    total = await db.scalar(
        select(func.count()).select_from(Course).where(Course.is_active.is_(True))
    )
    return {"total": total or 0}


@router.post("/", response_model=CourseResponse, status_code=201)
async def create_course(
    payload: CourseCreate,
    _staff=Depends(require_staff),
    db: AsyncSession = Depends(get_db)
):
    return await course_service.create_course(
        db, payload.model_dump(exclude_unset=True)
    )


@router.get("/manage", response_model=list[CourseResponse])
async def get_courses_for_management(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    return await course_repository.get_all(db, skip, limit)


@router.get("/manage/page")
async def get_courses_management_page(
    page: int = Query(1, ge=1),
    per_page: int = Query(5, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    is_active: bool | None = None,
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    filters = []
    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Course.title.ilike(term),
                Course.code.ilike(term),
                Course.description.ilike(term),
            )
        )
    if is_active is not None:
        filters.append(Course.is_active.is_(is_active))
    result = await db.execute(
        select(
            Course,
            select(func.count(Enrollment.id))
            .where(Enrollment.course_id == Course.id)
            .scalar_subquery()
            .label("enrollment_count"),
        )
        .where(*filters)
        .order_by(Course.created_at.desc(), Course.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    total = await db.scalar(
        select(func.count()).select_from(Course).where(*filters)
    ) or 0
    items = [
        {
            **CourseResponse.model_validate(course).model_dump(),
            "enrollment_count": enrollment_count,
        }
        for course, enrollment_count in result.all()
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": ceil(total / per_page) if total else 0,
    }


@router.get("/slug/{slug}", response_model=CourseResponse)
async def get_course_by_slug(slug: str, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        select(Course).where(Course.slug == slug, Course.is_active.is_(True))
    )
    course = result.scalar_one_or_none()
    if not course:
        raise HTTPException(404, "Course not found")
    return course


@router.get("/{course_id}", response_model=CourseResponse)
async def get_course(course_id: UUID, db: AsyncSession = Depends(get_db)):
    course = await course_repository.get_by_id(db, course_id)
    if not course:
        raise HTTPException(404, "Course not found")
    return course


@router.get("/{course_id}/stats")
async def get_course_stats(
    course_id: UUID,
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    course = await course_repository.get_by_id(db, course_id)
    if not course:
        raise HTTPException(404, "Course not found")

    result = await db.execute(
        select(Enrollment.status, func.count(Enrollment.id))
        .where(Enrollment.course_id == course_id)
        .group_by(Enrollment.status)
    )
    counts = {status: count for status, count in result.all()}
    return {
        "total_enrollments": sum(counts.values()),
        "pending_enrollments": counts.get("pending", 0),
        "approved_enrollments": counts.get("approved", 0),
        "rejected_enrollments": counts.get("rejected", 0),
        "cancelled_enrollments": counts.get("cancelled", 0),
    }


@router.put("/{course_id}", response_model=CourseResponse)
async def update_course(
    course_id: UUID,
    payload: CourseUpdate,
    _staff=Depends(require_staff),
    db: AsyncSession = Depends(get_db)
):
    course = await course_repository.get_by_id(db, course_id)
    if not course:
        raise HTTPException(404, "Course not found")

    return await course_service.update_course(
        db, course, payload.model_dump(exclude_unset=True)
    )


@router.post("/{course_id}/thumbnail", response_model=CourseResponse)
async def upload_course_thumbnail(
    course_id: UUID,
    file: UploadFile = File(...),
    _staff=Depends(require_staff),
    db: AsyncSession = Depends(get_db),
):
    course = await course_repository.get_by_id(db, course_id)
    if not course:
        raise HTTPException(404, "Formation introuvable.")

    contents = await file.read(MAX_COURSE_IMAGE_SIZE + 1)
    await file.close()
    normalized_contents = normalize_uploaded_image(
        contents,
        file.content_type,
        MAX_COURSE_IMAGE_SIZE,
    )
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"{secrets.token_urlsafe(24)}.png"
    destination = UPLOADS_DIR / filename
    await asyncio.to_thread(destination.write_bytes, normalized_contents)

    old_filename = course.thumbnail_filename
    course.thumbnail_filename = filename
    try:
        await db.commit()
        await db.refresh(course)
    except SQLAlchemyError:
        await db.rollback()
        await asyncio.to_thread(destination.unlink, missing_ok=True)
        raise

    if old_filename and old_filename != filename and Path(old_filename).name == old_filename:
        try:
            await asyncio.to_thread((UPLOADS_DIR / old_filename).unlink, missing_ok=True)
        except OSError:
            logger.warning("Could not remove a previous course thumbnail file.")
    return course


@router.delete("/{course_id}", status_code=204)
async def delete_course(course_id: UUID, db: AsyncSession = Depends(get_db), _staff=Depends(require_staff)):
    course = await course_repository.get_by_id(db, course_id)
    if not course:
        raise HTTPException(404, "Course not found")

    await course_repository.delete(db, course)
    return None
