from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException

from app.models.student import Student
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.repositories.enrollment_repository import enrollment_repository


class EnrollmentService:

    def __init__(self):
        self.repository = enrollment_repository

    async def create_enrollment(self, db: AsyncSession, data: dict):
        student = await db.get(Student, data["student_id"])
        course = await db.get(Course, data["course_id"])

        if not student or not student.is_active:
            raise HTTPException(404, "Student not found or inactive")

        if not course or not course.is_active:
            raise HTTPException(404, "Course not found or inactive")

        existing = await db.execute(
            select(Enrollment).where(
                Enrollment.student_id == data["student_id"],
                Enrollment.course_id == data["course_id"]
            )
        )

        if existing.scalar_one_or_none():
            raise HTTPException(409, "Student already enrolled in this course")

        data["status"] = "pending"

        return await self.repository.create(db, data)

    async def update_status(self, db: AsyncSession, enrollment, status: str):
        allowed_statuses = ["pending", "approved", "rejected", "cancelled"]

        if status not in allowed_statuses:
            raise HTTPException(400, "Invalid enrollment status")

        if status == "approved":
            student = await db.get(Student, enrollment.student_id)
            if not student or not (
                student.identity_document_type and student.identity_document_number
            ):
                raise HTTPException(
                    409,
                    "Complétez la pièce d’identité de l’apprenant avant d’approuver l’inscription.",
                )

        return await self.repository.update(
            db, enrollment, {"status": status}
        )


enrollment_service = EnrollmentService()
