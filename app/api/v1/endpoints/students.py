from math import ceil
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.dependencies import require_staff
from app.models.enrollment import Enrollment
from app.models.course import Course
from app.models.student import Student
from app.services.student_service import student_service
from app.schemas.student import (
    StudentCreate,
    StudentRegistrationCreate,
    StudentUpdate,
    StudentResponse,
)

router = APIRouter(dependencies=[Depends(require_staff)])


@router.post("/", response_model=StudentResponse, status_code=201)
async def create_student(data: StudentCreate, db: AsyncSession = Depends(get_db)):
    try:
        return await student_service.create_student(db, data.model_dump())
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.post("/register", response_model=StudentResponse, status_code=201)
async def register_student(
    data: StudentRegistrationCreate,
    db: AsyncSession = Depends(get_db),
):
    try:
        return await student_service.create_student_with_enrollment(
            db, data.model_dump()
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.get("/")
async def get_students(
    page: int = Query(1, ge=1),
    per_page: int = Query(10, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    is_active: bool | None = None,
    education_level: str | None = None,
    course_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    filters = []
    if search and search.strip():
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                Student.first_name.ilike(term),
                Student.last_name.ilike(term),
                Student.student_number.ilike(term),
                Student.email.ilike(term),
                Student.phone.ilike(term),
            )
        )
    if is_active is not None:
        filters.append(Student.is_active.is_(is_active))
    if education_level:
        filters.append(Student.education_level == education_level)
    if course_id:
        filters.append(
            exists(
                select(Enrollment.id).where(
                    Enrollment.student_id == Student.id,
                    Enrollment.course_id == course_id,
                )
            )
        )

    result = await db.execute(
        select(Student)
        .where(*filters)
        .order_by(Student.created_at.desc(), Student.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    total = await db.scalar(
        select(func.count()).select_from(Student).where(*filters)
    ) or 0
    students = result.scalars().all()

    return {
        "items": [StudentResponse.model_validate(student) for student in students],
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": ceil(total / per_page) if total else 0
    }


@router.get("/{student_id}", response_model=StudentResponse)
async def get_student(student_id: UUID, db: AsyncSession = Depends(get_db)):
    student = await student_service.get_student(db, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")
    return student


@router.get("/{student_id}/enrollments")
async def get_student_enrollments(
    student_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    student = await db.get(Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    result = await db.execute(
        select(
            Course.title,
            Course.code,
            Enrollment.status,
            Enrollment.enrollment_date,
        )
        .join(Enrollment, Enrollment.course_id == Course.id)
        .where(Enrollment.student_id == student_id)
        .order_by(Enrollment.created_at.desc(), Enrollment.id.desc())
    )
    return [
        {
            "course_title": title,
            "course_code": code,
            "status": status,
            "enrollment_date": enrollment_date,
        }
        for title, code, status, enrollment_date in result.all()
    ]


@router.patch("/{student_id}", response_model=StudentResponse)
async def update_student(
    student_id: UUID,
    data: StudentUpdate,
    db: AsyncSession = Depends(get_db)
):
    try:
        return await student_service.update_student(
            db, student_id, data.model_dump(exclude_unset=True)
        )
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))


@router.delete("/{student_id}")
async def delete_student(student_id: UUID, db: AsyncSession = Depends(get_db)):
    try:
        await student_service.delete_student(db, student_id)
        return {"message": "Student deleted successfully"}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
