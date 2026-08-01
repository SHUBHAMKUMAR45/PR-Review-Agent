import os

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

DATABASE_URL = os.environ.get(
    "DATABASE_URL", "postgresql+asyncpg://prreview:localdev@localhost:5432/prreview_db"
)

_engine = create_async_engine(DATABASE_URL, pool_size=5, max_overflow=10)
async_session_factory = async_sessionmaker(_engine, expire_on_commit=False)


async def get_session():
    """FastAPI-dependency-style generator: `Depends(get_session)` in api/ routes."""
    async with async_session_factory() as session:
        yield session
