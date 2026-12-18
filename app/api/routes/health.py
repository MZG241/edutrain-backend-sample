
from fastapi import APIRouter, HTTPException
from sqlalchemy import text

from app.database.connection import engine

router = APIRouter(
    prefix="/health",
    tags=["Health"]
)


@router.get("/db")
async def check_database():

    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT 1"))

        return {
            "status": "success",
            "database": "connected",
            "message": "EduTrain database is working!"
        }

    except Exception as error:
        print(f"Database error: {error}")

        raise HTTPException(
            status_code=503,
            detail="Database connection failed"
        )
