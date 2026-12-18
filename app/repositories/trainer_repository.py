from app.models.trainer import Trainer
from app.repositories.base_repository import BaseRepository

class TrainerRepository(BaseRepository):
    def __init__(self):
        super().__init__(Trainer)

trainer_repository = TrainerRepository()
