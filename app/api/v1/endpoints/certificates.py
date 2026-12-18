from math import ceil
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from uuid import UUID

from app.db.session import get_db
from app.models.certificate import Certificate
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.student import Student
from app.repositories.certificate_repository import certificate_repository
from app.schemas.certificate import CertificateResponse
from app.services.certificate_service import certificate_service
from app.core.dependencies import require_staff

router = APIRouter()


@router.get("/", response_model=list[CertificateResponse])
async def get_certificates(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    return await certificate_repository.get_all(db, skip, limit)


@router.get("/page")
async def get_certificates_page(
    page: int = Query(1, ge=1),
    per_page: int = Query(5, ge=1, le=100),
    search: str | None = Query(None, max_length=100),
    is_valid: bool | None = None,
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    filters = []
    search_term = search.strip() if search and search.strip() else None
    if search_term:
        term = f"%{search_term}%"
        filters.append(
            or_(
                Certificate.certificate_number.ilike(term),
                Certificate.verification_code.ilike(term),
                Student.first_name.ilike(term),
                Student.last_name.ilike(term),
                Student.email.ilike(term),
                Course.title.ilike(term),
            )
        )
    if is_valid is not None:
        filters.append(Certificate.is_valid.is_(is_valid))
    result = await db.execute(
        select(
            Certificate,
            Student.first_name,
            Student.last_name,
            Course.title,
        )
        .join(Enrollment, Certificate.enrollment_id == Enrollment.id)
        .join(Student, Enrollment.student_id == Student.id)
        .join(Course, Enrollment.course_id == Course.id)
        .where(*filters)
        .order_by(Certificate.issue_date.desc(), Certificate.id.desc())
        .offset((page - 1) * per_page)
        .limit(per_page)
    )
    total_query = select(func.count()).select_from(Certificate)
    if search_term:
        total_query = total_query.join(
            Enrollment,
            Certificate.enrollment_id == Enrollment.id,
        ).join(
            Student,
            Enrollment.student_id == Student.id,
        ).join(
            Course,
            Enrollment.course_id == Course.id,
        )
    total = await db.scalar(total_query.where(*filters)) or 0
    items = [
        {
            **CertificateResponse.model_validate(certificate).model_dump(),
            "student_name": f"{first_name} {last_name}",
            "course_title": course_title,
        }
        for certificate, first_name, last_name, course_title in result.all()
    ]
    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": ceil(total / per_page) if total else 0,
    }


@router.post("/generate/{enrollment_id}", response_model=CertificateResponse, status_code=201)
async def generate_certificate(
    enrollment_id: UUID,
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    return await certificate_service.generate_certificate(db, enrollment_id)


@router.get("/verify/{identifier}")
async def verify_certificate(
    identifier: str,
    db: AsyncSession = Depends(get_db)
):
    return await certificate_service.verify_certificate(db, identifier)


@router.patch("/{certificate_id}/revoke", response_model=CertificateResponse)
async def revoke_certificate(
    certificate_id: UUID,
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    return await certificate_service.revoke_certificate(db, certificate_id)


@router.get("/{certificate_id}", response_model=CertificateResponse)
async def get_certificate(
    certificate_id: UUID,
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    certificate = await certificate_repository.get_by_id(db, certificate_id)

    if not certificate:
        raise HTTPException(404, "Certificate not found")

    return certificate


@router.get("/{certificate_id}/download")
async def download_certificate(
    certificate_id: UUID,
    db: AsyncSession = Depends(get_db),
    _staff=Depends(require_staff),
):
    pdf = await certificate_service.generate_pdf(db, certificate_id=certificate_id)
    return StreamingResponse(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="EduTrain-{certificate_id}.pdf"'},
    )


@router.get("/public/{code}/download")
async def download_public_certificate(code: str, db: AsyncSession = Depends(get_db)):
    pdf = await certificate_service.generate_pdf(db, verification_code=code)
    return StreamingResponse(
        pdf,
        media_type="application/pdf",
        headers={"Content-Disposition": 'attachment; filename="certificat-edutrain.pdf"'},
    )
