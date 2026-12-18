from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.student import Student
from app.repositories import student_repository


class StudentService:

    async def _prepare_student(self, db: AsyncSession, data: dict) -> dict:
        data = data.copy()
        data["identity_document_number"] = data["identity_document_number"].strip().upper()

        existing_number = await student_repository.get_by_field(
            db, "student_number", data["student_number"]
        )

        if existing_number:
            raise ValueError("This student number already exists.")

        email = data.get("email")

        if email:
            existing_email = await student_repository.get_by_field(
                db, "email", email
            )

            if existing_email:
                raise ValueError("A student with this email already exists.")

        existing_identity = await db.scalar(
            select(Student).where(
                Student.identity_document_type == data["identity_document_type"],
                Student.identity_document_number == data["identity_document_number"],
            )
        )
        if existing_identity:
            raise ValueError("Cette pièce d’identité est déjà associée à un apprenant.")

        return data

    async def create_student(self, db: AsyncSession, data: dict):
        data = await self._prepare_student(db, data)
        return await student_repository.create(db, data)

    async def create_student_with_enrollment(self, db: AsyncSession, data: dict):
        data = data.copy()
        course_id = data.pop("course_id")
        course = await db.get(Course, course_id)
        if not course or not course.is_active:
            raise LookupError("Cette formation n’est pas disponible.")

        data = await self._prepare_student(db, data)
        student = Student(**data)
        db.add(student)
        try:
            await db.flush()
            db.add(
                Enrollment(
                    student_id=student.id,
                    course_id=course.id,
                    status="pending",
                )
            )
            await db.commit()
            await db.refresh(student)
        except IntegrityError as error:
            await db.rollback()
            raise ValueError(
                "Un apprenant avec ces informations existe déjà."
            ) from error
        return student

    async def get_student(self, db: AsyncSession, student_id: UUID):
        return await student_repository.get_by_id(db, student_id)

    async def get_students(self, db: AsyncSession, skip: int = 0, limit: int = 100):
        return await student_repository.get_all(db, skip, limit)

    async def update_student(self, db: AsyncSession, student_id: UUID, data: dict):
        student = await self.get_student(db, student_id)

        if not student:
            raise LookupError("Student not found.")

        identity_type = data.get(
            "identity_document_type",
            student.identity_document_type,
        )
        identity_number = data.get(
            "identity_document_number",
            student.identity_document_number,
        )
        if identity_number is not None:
            identity_number = identity_number.strip().upper()
            data["identity_document_number"] = identity_number
        if bool(identity_type) != bool(identity_number):
            raise ValueError("Le type et le numéro de pièce doivent être fournis ensemble.")
        if identity_type and identity_number:
            existing_identity = await db.scalar(
                select(Student).where(
                    Student.id != student_id,
                    Student.identity_document_type == identity_type,
                    Student.identity_document_number == identity_number,
                )
            )
            if existing_identity:
                raise ValueError("Cette pièce d’identité est déjà associée à un apprenant.")

        if "student_number" in data and data["student_number"] != student.student_number:
            existing = await student_repository.get_by_field(
                db, "student_number", data["student_number"]
            )

            if existing:
                raise ValueError("This student number already exists.")

        if "email" in data and data["email"] and data["email"] != student.email:
            existing = await student_repository.get_by_field(
                db, "email", data["email"]
            )

            if existing:
                raise ValueError("A student with this email already exists.")

        return await student_repository.update(db, student, data)

    async def delete_student(self, db: AsyncSession, student_id: UUID):
        student = await self.get_student(db, student_id)

        if not student:
            raise LookupError("Student not found.")

        return await student_repository.update(
            db, student, {"is_active": False}
        )

    async def count_students(self, db: AsyncSession):
        return await student_repository.count(db)

student_service = StudentService()



