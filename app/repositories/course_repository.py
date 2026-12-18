from app.models.course import Course
from app.repositories.base_repository import BaseRepository


class CourseRepository(BaseRepository):
    def __init__(self):
        super().__init__(Course)


course_repository = CourseRepository()
