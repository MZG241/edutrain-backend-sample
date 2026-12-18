from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import require_staff
from app.db.session import get_db
from app.models.certificate import Certificate
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.student import Student

router = APIRouter(dependencies=[Depends(require_staff)])


@router.get("/summary")
async def get_dashboard_summary(db: AsyncSession = Depends(get_db)):
    stats_result = await db.execute(
        select(
            select(func.count())
            .select_from(Student)
            .where(Student.is_active.is_(True))
            .scalar_subquery()
            .label("students"),
            select(func.count())
            .select_from(Course)
            .where(Course.is_active.is_(True))
            .scalar_subquery()
            .label("courses"),
            select(func.count())
            .select_from(Certificate)
            .scalar_subquery()
            .label("certificates"),
            select(func.count())
            .select_from(Certificate)
            .where(Certificate.is_valid.is_(True))
            .scalar_subquery()
            .label("valid_certificates"),
        )
    )
    stats = stats_result.one()

    now = datetime.now(timezone.utc)
    month_starts = []
    for offset in range(-5, 1):
        month_index = now.year * 12 + now.month - 1 + offset
        year, month = divmod(month_index, 12)
        month_starts.append(datetime(year, month + 1, 1, tzinfo=timezone.utc))
    next_month_index = now.year * 12 + now.month
    next_year, next_month = divmod(next_month_index, 12)
    period_end = datetime(next_year, next_month + 1, 1, tzinfo=timezone.utc)
    month_bucket = func.date_trunc("month", Enrollment.created_at)
    activity_result = await db.execute(
        select(month_bucket, func.count(Enrollment.id))
        .where(
            Enrollment.created_at >= month_starts[0],
            Enrollment.created_at < period_end,
        )
        .group_by(month_bucket)
    )
    activity_counts = {
        month.strftime("%Y-%m"): 0 for month in month_starts
    }
    for month, count in activity_result.all():
        key = month.strftime("%Y-%m")
        if key in activity_counts:
            activity_counts[key] = count

    status_result = await db.execute(
        select(Enrollment.status, func.count())
        .group_by(Enrollment.status)
    )
    status_counts = {
        status: count for status, count in status_result.all()
    }

    recent_result = await db.execute(
        select(Enrollment, Student, Course)
        .join(Student, Enrollment.student_id == Student.id)
        .join(Course, Enrollment.course_id == Course.id)
        .order_by(Enrollment.created_at.desc(), Enrollment.id.desc())
        .limit(6)
    )
    recent = [
        {
            "id": enrollment.id,
            "request_number": enrollment.request_number,
            "student_id": student.id,
            "student_name": f"{student.first_name} {student.last_name}",
            "student_email": student.email,
            "education_level": student.education_level,
            "course_id": course.id,
            "course_title": course.title,
            "status": enrollment.status,
            "created_at": enrollment.created_at,
        }
        for enrollment, student, course in recent_result.all()
    ]

    return {
        "stats": {
            "students": stats.students,
            "courses": stats.courses,
            "pending_enrollments": status_counts.get("pending", 0),
            "certificates": stats.certificates,
            "valid_certificates": stats.valid_certificates,
        },
        "charts": {
            "enrollments_by_month": [
                {"key": key, "count": count}
                for key, count in activity_counts.items()
            ],
            "enrollments_by_status": status_counts,
        },
        "recent_enrollments": recent,
    }
