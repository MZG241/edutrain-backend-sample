from app.models.student import Student
from app.repositories.base_repository import BaseRepository


class StudentRepository(BaseRepository):
    def __init__(self):
        super().__init__(Student)


student_repository = StudentRepository()
