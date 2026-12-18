from app.models.enrollment import Enrollment
from app.repositories.base_repository import BaseRepository


class EnrollmentRepository(BaseRepository):
    def __init__(self):
        super().__init__(Enrollment)


enrollment_repository = EnrollmentRepository()
