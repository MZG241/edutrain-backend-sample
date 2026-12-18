import asyncio
import secrets
from decimal import Decimal
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.certificate import Certificate
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.student import Student
from app.models.trainer import Trainer
from app.services.course_service import course_service


COURSES = [
    ("Initiation à la bureautique", "DEMO-C01", 12, "Outils essentiels de bureautique."),
    ("Excel intermédiaire", "DEMO-C02", 16, "Tableaux, formules et visualisation de données."),
    ("Communication professionnelle", "DEMO-C03", 8, "Communication claire au travail."),
    ("Gestion de projet", "DEMO-C04", 20, "Planification et suivi de projets."),
    ("Marketing numérique", "DEMO-C05", 18, "Bases du marketing et des réseaux sociaux."),
    ("Comptabilité pour PME", "DEMO-C06", 24, "Principes de comptabilité pour petites entreprises."),
    ("Service à la clientèle", "DEMO-C07", 10, "Techniques d’accueil et de service."),
    ("Sécurité numérique", "DEMO-C08", 8, "Bonnes pratiques de sécurité numérique."),
    ("Entrepreneuriat", "DEMO-C09", 20, "Préparer et structurer une activité."),
    ("Introduction à l’analyse de données", "DEMO-C10", 16, "Découvrir les méthodes d’analyse de données."),
]

TRAINERS = [
    ("Amina", "Diallo", "formatrice01@example.com", "Bureautique"),
    ("David", "Mokoena", "formateur02@example.com", "Gestion de projet"),
    ("Nadia", "Mensah", "formatrice03@example.com", "Marketing numérique"),
    ("Samuel", "Khumalo", "formateur04@example.com", "Comptabilité"),
    ("Lina", "Okafor", "formatrice05@example.com", "Communication"),
]

STUDENTS = [
    ("Amira", "Ndlovu"), ("Benoît", "Diallo"), ("Chloé", "Mensah"),
    ("Daniel", "Mokoena"), ("Elena", "Okafor"), ("Farai", "Dube"),
    ("Grace", "Khumalo"), ("Hassan", "Traoré"), ("Imani", "Nkosi"),
    ("Jules", "Kamau"), ("Kea", "Molefe"), ("Laila", "Banda"),
    ("Moussa", "Sow"), ("Naledi", "Mthembu"), ("Omar", "Abebe"),
    ("Palesa", "Naidoo"), ("Quentin", "Tshabalala"), ("Rania", "Adebayo"),
    ("Sipho", "Moyo"), ("Thandi", "Mutiso"), ("Umar", "Suleiman"),
    ("Vusi", "Dlamini"), ("Wanjiku", "Otieno"), ("Xolani", "Zwane"),
    ("Yara", "Mansour"),
]


def _sync_fields(record: Any, values: dict[str, Any]) -> bool:
    changed = False
    for field, value in values.items():
        if getattr(record, field) != value:
            setattr(record, field, value)
            changed = True
    return changed


async def seed_demo_data() -> dict[str, dict[str, int]]:
    counts = {
        entity: {"added": 0, "updated": 0}
        for entity in ("courses", "trainers", "students", "enrollments", "certificates")
    }
    async with AsyncSessionLocal() as session:
        async with session.begin():
            courses_by_code = {}
            for title, code, duration, description in COURSES:
                course = await session.scalar(select(Course).where(Course.code == code))
                values = {
                    "title": title,
                    "description": description,
                    "duration_hours": duration,
                    "duration_months": None,
                    "price": Decimal("0.00"),
                    "is_active": True,
                }
                if course is None:
                    slug = await course_service.generate_unique_slug(session, title)
                    course = Course(code=code, slug=slug, **values)
                    session.add(course)
                    await session.flush()
                    counts["courses"]["added"] += 1
                else:
                    if course.title != title:
                        course.slug = await course_service.generate_unique_slug(
                            session, title, exclude_id=course.id
                        )
                    if _sync_fields(course, values):
                        counts["courses"]["updated"] += 1
                courses_by_code[code] = course

            for first_name, last_name, email, specialization in TRAINERS:
                trainer = await session.scalar(
                    select(Trainer).where(Trainer.email == email)
                )
                values = {
                    "first_name": first_name,
                    "last_name": last_name,
                    "specialization": specialization,
                    "bio": "Profil de démonstration EduTrain.",
                    "is_active": True,
                }
                if trainer is None:
                    session.add(Trainer(email=email, **values))
                    counts["trainers"]["added"] += 1
                elif _sync_fields(trainer, values):
                    counts["trainers"]["updated"] += 1

            students_by_number = {}
            for index, (first_name, last_name) in enumerate(STUDENTS, start=1):
                student_number = f"DEMO-2026-{index:03d}"
                student = await session.scalar(
                    select(Student).where(Student.student_number == student_number)
                )
                values = {
                    "first_name": first_name,
                    "last_name": last_name,
                    "email": f"apprenant{index:03d}@example.com",
                    "is_active": True,
                }
                if student is None:
                    student = Student(student_number=student_number, **values)
                    session.add(student)
                    await session.flush()
                    counts["students"]["added"] += 1
                elif _sync_fields(student, values):
                    counts["students"]["updated"] += 1
                students_by_number[student_number] = student

            approved_enrollments = []
            course_codes = list(courses_by_code)
            for index in range(10):
                student = students_by_number[f"DEMO-2026-{index + 1:03d}"]
                course = courses_by_code[course_codes[index]]
                status = "approved" if index % 2 else "pending"
                enrollment = await session.scalar(
                    select(Enrollment).where(
                        Enrollment.student_id == student.id,
                        Enrollment.course_id == course.id,
                    )
                )
                if enrollment is None:
                    enrollment = Enrollment(
                        student_id=student.id,
                        course_id=course.id,
                        status=status,
                    )
                    session.add(enrollment)
                    await session.flush()
                    counts["enrollments"]["added"] += 1
                elif _sync_fields(enrollment, {"status": status}):
                    counts["enrollments"]["updated"] += 1
                if enrollment.status == "approved":
                    approved_enrollments.append(enrollment)

            year = datetime.now(timezone.utc).year
            certificate_numbers = set(
                (
                    await session.scalars(
                        select(Certificate.certificate_number).where(
                            Certificate.certificate_number.like(f"EDT-{year}-%")
                        )
                    )
                ).all()
            )
            sequence = 1
            for enrollment in approved_enrollments:
                existing_certificate = await session.scalar(
                    select(Certificate.id).where(
                        Certificate.enrollment_id == enrollment.id
                    )
                )
                if existing_certificate:
                    continue
                certificate_number = f"EDT-{year}-{sequence:04d}"
                while certificate_number in certificate_numbers:
                    sequence += 1
                    certificate_number = f"EDT-{year}-{sequence:04d}"
                session.add(
                    Certificate(
                        enrollment_id=enrollment.id,
                        certificate_number=certificate_number,
                        verification_code=secrets.token_urlsafe(32),
                        is_valid=True,
                    )
                )
                certificate_numbers.add(certificate_number)
                counts["certificates"]["added"] += 1
                sequence += 1
    return counts


async def main() -> None:
    counts = await seed_demo_data()
    print("Données de démonstration synchronisées.")
    for entity, changes in counts.items():
        print(
            f"- {entity} : {changes['added']} ajoutée(s), "
            f"{changes['updated']} actualisée(s)"
        )


if __name__ == "__main__":
    asyncio.run(main())
