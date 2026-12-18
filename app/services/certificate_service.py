import secrets
import unicodedata
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import UPLOADS_DIR
from app.models.enrollment import Enrollment
from app.models.course import Course
from app.models.student import Student
from app.models.certificate import Certificate
from app.models.organization_profile import OrganizationProfile
from app.repositories.certificate_repository import certificate_repository


def _certificate_heading_category(text: str) -> str | None:
    normalized = (
        unicodedata.normalize("NFKD", text)
        .encode("ascii", "ignore")
        .decode("ascii")
        .strip()
        .casefold()
    )
    return next(
        (
            category
            for category in ("certificat", "attestation", "diplome")
            if normalized == category or normalized.startswith(f"{category} ")
        ),
        None,
    )


class CertificateService:

    def __init__(self):
        self.repository = certificate_repository

    async def generate_certificate(self, db: AsyncSession, enrollment_id: UUID):
        enrollment = await db.get(Enrollment, enrollment_id)

        if not enrollment:
            raise HTTPException(404, "Enrollment not found")

        if enrollment.status != "approved":
            raise HTTPException(400, "Enrollment must be approved")

        existing = await db.execute(
            select(Certificate).where(
                Certificate.enrollment_id == enrollment_id
            )
        )

        if existing.scalar_one_or_none():
            raise HTTPException(409, "Certificate already exists")

        year = datetime.now(timezone.utc).year

        result = await db.execute(
            select(func.count()).select_from(Certificate).where(
                Certificate.certificate_number.like(f"EDT-{year}-%")
            )
        )
        sequence = result.scalar_one() + 1

        certificate_number = f"EDT-{year}-{sequence:04d}"
        verification_code = secrets.token_urlsafe(32)

        return await self.repository.create(db, {
            "enrollment_id": enrollment_id,
            "certificate_number": certificate_number,
            "verification_code": verification_code,
            "is_valid": True
        })

    async def verify_certificate(self, db: AsyncSession, identifier: str):
        identifier = identifier.strip()
        result = await db.execute(
            select(Certificate, Student, Course)
            .join(Enrollment, Certificate.enrollment_id == Enrollment.id)
            .join(Student, Enrollment.student_id == Student.id)
            .join(Course, Enrollment.course_id == Course.id)
            .where(
                or_(
                    Certificate.certificate_number == identifier.upper(),
                    Certificate.verification_code == identifier,
                )
            )
        )
        record = result.one_or_none()

        if not record:
            raise HTTPException(404, "Certificate not found")

        certificate, student, course = record

        return {
            "valid": certificate.is_valid,
            "certificate_number": certificate.certificate_number,
            "issue_date": certificate.issue_date,
            "beneficiary": f"{student.first_name} {student.last_name}",
            "course_title": course.title,
            "message": "Ce certificat est valide."
            if certificate.is_valid
            else "Ce certificat a été révoqué."
        }

    async def generate_pdf(
        self,
        db: AsyncSession,
        certificate_id: UUID | None = None,
        verification_code: str | None = None,
    ) -> BytesIO:
        filters = (
            Certificate.id == certificate_id
            if certificate_id is not None
            else Certificate.verification_code == verification_code
        )
        result = await db.execute(
            select(Certificate, Student, Course)
            .join(Enrollment, Certificate.enrollment_id == Enrollment.id)
            .join(Student, Enrollment.student_id == Student.id)
            .join(Course, Enrollment.course_id == Course.id)
            .where(filters)
        )
        record = result.one_or_none()
        if not record:
            raise HTTPException(404, "Certificate not found")

        certificate, student, course = record
        organization = await db.scalar(
            select(OrganizationProfile).order_by(OrganizationProfile.id).limit(1)
        )
        try:
            from reportlab.lib import colors
            from reportlab.lib.pagesizes import A4, landscape
            from reportlab.lib.utils import ImageReader, simpleSplit
            from reportlab.pdfgen import canvas
        except ImportError as error:
            raise HTTPException(503, "PDF service dependencies are not installed") from error

        output = BytesIO()
        page_width, page_height = landscape(A4)
        pdf = canvas.Canvas(output, pagesize=(page_width, page_height))
        green = colors.HexColor("#214c3e")
        orange = colors.HexColor(
            organization.certificate_accent_color if organization else "#df704b"
        )
        muted = colors.HexColor("#6f7c73")

        pdf.setFillColor(colors.HexColor("#f8f7f3"))
        pdf.rect(0, 0, page_width, page_height, fill=1, stroke=0)
        pdf.setStrokeColor(green)
        pdf.setLineWidth(2)
        pdf.rect(22, 22, page_width - 44, page_height - 44, fill=0, stroke=1)
        pdf.setFillColor(orange)
        pdf.rect(22, page_height - 31, page_width - 44, 9, fill=1, stroke=0)

        center_x = page_width / 2
        logo_drawn = False
        if organization and organization.logo_filename:
            logo_filename = organization.logo_filename
            if Path(logo_filename).name == logo_filename:
                logo_path = UPLOADS_DIR / logo_filename
                if logo_path.is_file():
                    logo_size = organization.certificate_logo_size
                    pdf.drawImage(
                        ImageReader(str(logo_path)),
                        center_x - logo_size / 2,
                        page_height - 55 - logo_size,
                        width=logo_size,
                        height=logo_size,
                        preserveAspectRatio=True,
                        anchor="c",
                        mask="auto",
                    )
                    logo_drawn = True

        pdf.setFillColor(green)
        pdf.setFont("Helvetica-Bold", 15)
        company_name = organization.company_name if organization else "EduTrain"
        company_lines = simpleSplit(company_name, "Helvetica-Bold", 15, page_width - 150)[:2]
        cursor_y = (
            page_height - (organization.certificate_logo_size + 77)
            if logo_drawn and organization
            else page_height - 83
        )
        for line in company_lines:
            pdf.drawCentredString(center_x, cursor_y, line)
            cursor_y -= 18

        cursor_y -= 10
        if organization and organization.description:
            description_lines = simpleSplit(
                organization.description,
                "Helvetica",
                9,
                page_width - 150,
            )[:2]
            pdf.setFillColor(muted)
            pdf.setFont("Helvetica", 9)
            for line in description_lines:
                pdf.drawCentredString(center_x, cursor_y, line)
                cursor_y -= 12
            cursor_y -= 8

        contact_details = []
        if organization:
            contact_details = [
                organization.address,
                organization.email,
                organization.phone,
                organization.website,
                (
                    f"N° d’enregistrement : {organization.registration_number}"
                    if organization.registration_number
                    else None
                ),
            ]
        contact_text = " · ".join(value for value in contact_details if value)
        if contact_text:
            contact_lines = simpleSplit(
                contact_text,
                "Helvetica",
                8,
                page_width - 120,
            )[:2]
            pdf.setFillColor(muted)
            pdf.setFont("Helvetica", 8)
            for line in contact_lines:
                pdf.drawCentredString(center_x, cursor_y, line)
                cursor_y -= 11

        certificate_label = (
            organization.certificate_label
            if organization
            else "CERTIFICAT DE RÉUSSITE"
        )
        certificate_title = (
            organization.certificate_title
            if organization
            else "Certificat de formation"
        )
        certificate_intro = (
            organization.certificate_intro
            if organization
            else "Ce certificat est délivré à"
        )
        completion_text = (
            organization.certificate_completion_text
            if organization
            else "pour avoir suivi et validé la formation"
        )
        beneficiary = f"{student.first_name} {student.last_name}"
        label_category = _certificate_heading_category(certificate_label)
        title_category = _certificate_heading_category(certificate_title)
        if label_category and label_category == title_category:
            main_heading = max(
                (certificate_label, certificate_title),
                key=lambda value: len(value.strip()),
            )
            body_blocks = [(main_heading, "Helvetica-Bold", 30, 36, 22, green)]
        else:
            body_blocks = [
                (certificate_label, "Helvetica-Bold", 9, 12, 14, orange),
                (certificate_title, "Helvetica-Bold", 30, 36, 22, green),
            ]
        body_blocks.extend([
            (certificate_intro, "Helvetica", 11, 14, 18, muted),
            (beneficiary, "Helvetica-Bold", 24, 28, 16, green),
            (completion_text, "Helvetica", 10, 13, 14, muted),
            (course.title, "Helvetica-Bold", 15, 20, 0, green),
        ])
        body_top = cursor_y - 16
        body_bottom = 128
        scale = 1.0
        body_layout = []
        available_height = body_top - body_bottom
        while scale >= 0.45:
            body_layout = []
            required_height = 0
            for text, font_name, base_size, base_leading, base_gap, color in body_blocks:
                font_size = base_size * scale
                leading = base_leading * scale
                lines = simpleSplit(text, font_name, font_size, page_width - 160)
                required_height += len(lines) * leading + base_gap * scale
                body_layout.append(
                    (lines, font_name, font_size, leading, base_gap * scale, color)
                )
            if required_height <= available_height:
                break
            scale -= 0.05

        if required_height > available_height:
            raise HTTPException(
                422,
                "Certificate content is too long to fit on the page",
            )

        cursor_y = body_top
        for lines, font_name, font_size, leading, gap, color in body_layout:
            pdf.setFillColor(color)
            pdf.setFont(font_name, font_size)
            for line in lines:
                pdf.drawCentredString(center_x, cursor_y, line)
                cursor_y -= leading
            cursor_y -= gap

        pdf.setStrokeColor(colors.HexColor("#d9ddd5"))
        pdf.line(78, 100, page_width - 78, 100)
        pdf.setFillColor(muted)
        pdf.setFont("Helvetica", 9)
        pdf.drawString(82, 79, f"Numéro du certificat : {certificate.certificate_number}")
        pdf.drawString(82, 62, f"Date d’émission : {certificate.issue_date:%d/%m/%Y}")
        if course.duration_months:
            if course.duration_months % 12 == 0:
                years = course.duration_months // 12
                duration_label = f"{years} an" if years == 1 else f"{years} ans"
            else:
                duration_label = f"{course.duration_months} mois"
        else:
            duration_label = f"{course.duration_hours} heures"
        pdf.drawString(82, 45, f"Durée : {duration_label}")
        if organization and organization.signature_filename:
            signature_filename = organization.signature_filename
            if Path(signature_filename).name == signature_filename:
                signature_path = UPLOADS_DIR / signature_filename
                if signature_path.is_file():
                    pdf.drawImage(
                        ImageReader(str(signature_path)),
                        page_width - 205,
                        70,
                        width=120,
                        height=32,
                        preserveAspectRatio=True,
                        anchor="c",
                        mask="auto",
                    )
                    pdf.setStrokeColor(colors.HexColor("#d9ddd5"))
                    pdf.line(page_width - 210, 66, page_width - 75, 66)
                    pdf.setFillColor(muted)
                    pdf.setFont("Helvetica", 8)
                    signatory_name = (
                        organization.certificate_signatory_name
                        if organization
                        else None
                    )
                    if signatory_name:
                        signatory_lines = simpleSplit(
                            signatory_name,
                            "Helvetica-Bold",
                            9,
                            135,
                        )[:2]
                        name_y = 52
                        pdf.setFont("Helvetica-Bold", 9)
                        for line in signatory_lines:
                            pdf.drawCentredString(page_width - 142, name_y, line)
                            name_y -= 11
                        pdf.setFont("Helvetica", 8)
                        pdf.drawCentredString(
                            page_width - 142,
                            34,
                            "Le responsable",
                        )
                    else:
                        pdf.drawCentredString(page_width - 142, 52, "Signature")
        pdf.save()
        output.seek(0)
        return output

    async def revoke_certificate(self, db: AsyncSession, certificate_id: UUID):
        certificate = await self.repository.get_by_id(db, certificate_id)

        if not certificate:
            raise HTTPException(404, "Certificate not found")

        return await self.repository.update(
            db, certificate, {"is_valid": False}
        )


certificate_service = CertificateService()
