
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession
)
from sqlalchemy.engine import make_url

from app.core.config import settings


# Parse the Neon connection URL
url = make_url(settings.DATABASE_URL)

# Configure asyncpg driver
url = url.set(
    drivername="postgresql+asyncpg",
    query={
        key: value
        for key, value in url.query.items()
        if key not in ("sslmode", "channel_binding")
    }
)

engine = create_async_engine(
    url,
    echo=settings.DEBUG,
    pool_pre_ping=True,
    connect_args={"ssl": "require"}
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)


async def get_db():
    async with AsyncSessionLocal() as session:
        yield session
