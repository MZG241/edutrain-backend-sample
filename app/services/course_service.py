
from uuid import UUID

from slugify import slugify
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.course import Course
from app.repositories.course_repository import course_repository


class CourseService:

    def __init__(self):
        self.repository = course_repository

    async def generate_unique_slug(
        self,
        db: AsyncSession,
        title: str,
        exclude_id: UUID | None = None
    ) -> str:

        base_slug = slugify(title) or "course"
        slug = base_slug
        counter = 2

        while True:
            query = select(Course).where(Course.slug == slug)

            if exclude_id is not None:
                query = query.where(Course.id != exclude_id)

            result = await db.execute(query)

            if result.scalar_one_or_none() is None:
                return slug

            slug = f"{base_slug}-{counter}"
            counter += 1

    async def generate_unique_code(self, db: AsyncSession, title: str) -> str:
        base_code = (slugify(title).upper() or "COURSE")[:30].rstrip("-")
        code = base_code
        counter = 2

        while True:
            result = await db.execute(
                select(Course).where(Course.code == code)
            )
            if result.scalar_one_or_none() is None:
                return code

            suffix = f"-{counter}"
            code = f"{base_code[:30 - len(suffix)].rstrip('-')}{suffix}"
            counter += 1

    async def create_course(self, db: AsyncSession, data: dict):
        data = data.copy()
        data["slug"] = await self.generate_unique_slug(
            db, data["title"]
        )
        data["code"] = await self.generate_unique_code(db, data["title"])
        return await self.repository.create(db, data)

    async def update_course(self, db: AsyncSession, course, data: dict):
        data = data.copy()

        if "title" in data and data["title"] != course.title:
            data["slug"] = await self.generate_unique_slug(
                db, data["title"], exclude_id=course.id
            )

        return await self.repository.update(db, course, data)


course_service = CourseService()
