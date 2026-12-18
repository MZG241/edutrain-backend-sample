from app.models.certificate import Certificate
from app.repositories.base_repository import BaseRepository

class CertificateRepository(BaseRepository):
    def __init__(self):
        super().__init__(Certificate)

certificate_repository = CertificateRepository()
