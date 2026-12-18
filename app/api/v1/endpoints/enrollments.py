from fastapi import APIRouter, Depends, HTTPException, Query
import secrets
from math import ceil
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.dependencies import require_staff
from app.repositories.enrollment_repository import enrollment_repository
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.student import Student
from app.schemas.enrollment import (
    EnrollmentCreate,
    EnrollmentUpdate,
    EnrollmentResponse,
    PublicEnrollmentRequest,
    PublicEnrollmentResponse,
)
from app.services.enrollment_service import enrollment_service

router = APIRouter(dependencies=[Depends(require_staff)])
public_router = APIRouter()


@public_router.post("/request", response_model=PublicEnrollmentResponse, status_code=201)
async def request_enrollment(
    payload: PublicEnrollmentRequest,
    db: AsyncSession = Depends(get_db),
):
    course_result = await db.execute(
        select(Course).where(
            Course.slug == payload.course_slug,
            Course.is_active.is_(True),
        )
    )
    course = course_result.scalar_one_or_none()
    if not course:
        raise HTTPException(404, "Cette formation n'est pas disponible.")

    email = str(payload.email).lower()
    student_result = await db.execute(select(Student).where(Student.email == email))
    student = student_result.scalar_one_or_none()
    if student and not student.is_active:
        raise HTTPException(409, "Contactez le centre pour mettre à jour votre dossier.")

    created_student = student is None
    if created_student:
        student = Student(
            student_number=f"ET-{secrets.token_hex(8).upper()}",
            first_name=payload.first_name.strip(),
            last_name=payload.last_name.strip(),
            email=email,
            phone=payload.phone.strip() if payload.phone else None,
            education_level=payload.education_level,
        )
        db.add(student)
        try:
            await db.flush()
        except IntegrityError as error:
            await db.rollback()
            raise HTTPException(409, "Un dossier existe déjà avec cette adresse e-mail.") from error
    else:
        student.education_level = payload.education_level

    existing = await db.execute(
        select(Enrollment).where(
            Enrollment.student_id == student.id,
            Enrollment.course_id == course.id,
        )
    )
    if existing.scalar_one_or_none():
        if created_student:
            await db.rollback()
        raise HTTPException(409, "Une demande existe déjà pour cette formation.")

    enrollment = Enrollment(student_id=student.id, course_id=course.id, status="pending")
    db.add(enrollment)
    try:
        await db.commit()
        await db.refresh(enrollment)
    except IntegrityError as error:
        await db.rollback()
        raise HTTPException(409, "Une demande existe déjà pour cette formation.") from error

    return {
        "request_number": enrollment.request_number,
        "status": enrollment.status,
        "message": "Votre demande a été transmise au centre de formation.",
    }


@router.get("/", response_model=list[EnrollmentResponse])
async def get_enrollments(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db)
):
    return await enrollment_repository.get_all(db, skip, limit)


@router.get("/count")
async def count_enrollments(db: AsyncSession = Depends(get_db)):
    return {"total": await enrollment_repository.count(db)}


@router.get("/manage")
async def get_enrollments_for_management(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Enrollment, Student, Course)
        .join(Student, Enrollment.student_id == Student.id)
        .join(Course, Enrollment.course_id == Course.id)
        .order_by(Enrollment.created_at.desc(), Enrollment.id.desc())
        .offset(skip)
        .limit(limit)
    )
    return [
        {
            "id": enrollment.id,
            "request_number": enrollment.request_number,
            "student_id": student.id,
            "student_name": f"{student.first_name} {student.last_name}",
            "student_email": student.email,
            "education_level": student.education_level,
            "course_id": course.id,
            "course_title": course.title,
            "enrollment_date": enrollment.enrollment_date,
            "created_at": enrollment.created_at,
            "status": enrollment.status,
        }
        for enrollment, student, course in result.all()
    ]


@router.get("/manage/page")
async def get_enrollments_management_page(
    page: int = Query(1, ge=1),
    per_page: int = Query(5, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    status: str | None = None,
    course_id: UUID | None = None,
    db: AsyncSession = Depends(get_db),
):
    filters = []
    search_term = search.strip() if search and search.strip() else None
    if search_term:
        term = f"%{search_term}%"
        filters.append(
            or_(
                Enrollment.request_number.ilike(term),
                Student.first_name.ilike(term),
                Student.last_name.ilike(term),
                Student.email.ilike(term),
                Course.title.ilike(term),
            )
        )
    if status:
        filters.append(Enrollment.status == status)
    if course_id:
        filters.append(Enrollment.course_id == course_id)
    query = (
        select(Enrollment, Student, Course)
        .join(Student, Enrollment.student_id == Student.id)
        .join(Course, Enrollment.course_id == Course.id)
        .where(*filters)
        .order_by(Enrollment.created_at.desc(), Enrollment.id.desc())
    )
    result = await db.execute(
        query.offset((page - 1) * per_page).limit(per_page)
    )
    total_query = select(func.count(Enrollment.id))
    if search_term:
        total_query = total_query.join(
            Student, Enrollment.student_id == Student.id
        ).join(Course, Enrollment.course_id == Course.id)
    total_query = total_query.where(*filters)
    total = await db.scalar(total_query) or 0
    items = [
        {
            "id": enrollment.id,
            "request_number": enrollment.request_number,
            "student_id": student.id,
            "student_name": f"{student.first_name} {student.last_name}",
            "student_email": student.email,
            "education_level": student.education_level,
            "course_id": course.id,
            "course_title": course.title,
            "enrollment_date": enrollment.enrollment_date,
            "created_at": enrollment.created_at,
            "status": enrollment.status,
        }
        for enrollment, student, course in result.all()
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": ceil(total / per_page) if total else 0,
    }


@router.get("/manage/{enrollment_id}")
async def get_enrollment_for_management(
    enrollment_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Enrollment, Student, Course)
        .join(Student, Enrollment.student_id == Student.id)
        .join(Course, Enrollment.course_id == Course.id)
        .where(Enrollment.id == enrollment_id)
    )
    record = result.one_or_none()
    if not record:
        raise HTTPException(404, "Enrollment not found")
    enrollment, student, course = record
    return {
        "request_number": enrollment.request_number,
        "student_name": f"{student.first_name} {student.last_name}",
        "student_email": student.email,
        "education_level": student.education_level,
        "course_title": course.title,
        "enrollment_date": enrollment.enrollment_date,
        "created_at": enrollment.created_at,
        "status": enrollment.status,
    }


@router.post("/", response_model=EnrollmentResponse, status_code=201)
async def create_enrollment(
    payload: EnrollmentCreate,
    db: AsyncSession = Depends(get_db)
):
    return await enrollment_service.create_enrollment(
        db, payload.model_dump(exclude_unset=True)
    )


@router.get("/{enrollment_id}", response_model=EnrollmentResponse)
async def get_enrollment(
    enrollment_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    enrollment = await enrollment_repository.get_by_id(db, enrollment_id)
    if not enrollment:
        raise HTTPException(404, "Enrollment not found")
    return enrollment


@router.patch("/{enrollment_id}/status", response_model=EnrollmentResponse)
async def update_enrollment_status(
    enrollment_id: UUID,
    payload: EnrollmentUpdate,
    db: AsyncSession = Depends(get_db)
):
    enrollment = await enrollment_repository.get_by_id(db, enrollment_id)
    if not enrollment:
        raise HTTPException(404, "Enrollment not found")

    if payload.status is None:
        raise HTTPException(400, "Status is required")

    return await enrollment_service.update_status(
        db, enrollment, payload.status
    )


@router.delete("/{enrollment_id}", status_code=204)
async def delete_enrollment(
    enrollment_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    enrollment = await enrollment_repository.get_by_id(db, enrollment_id)
    if not enrollment:
        raise HTTPException(404, "Enrollment not found")

    await enrollment_repository.delete(db, enrollment)
    return None
