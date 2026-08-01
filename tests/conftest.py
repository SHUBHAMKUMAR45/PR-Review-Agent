import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

TEST_DATABASE_URL = "postgresql+asyncpg://prreview:localdev@localhost:5432/prreview_test_db"

_TRUNCATE = (
    "TRUNCATE pr_review_records, finding_records, agent_events, "
    "hitl_reviews, hitl_feedback, code_chunks, repo_file_index CASCADE"
)


@pytest_asyncio.fixture
async def db_session():
    # Dedicated test DB, not the dev one -- truncated after every test so
    # tests don't leak state into each other. Real Postgres, not mocked;
    # that's the point of these particular tests.
    engine = create_async_engine(TEST_DATABASE_URL)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session
    async with engine.begin() as conn:
        await conn.execute(text(_TRUNCATE))
    await engine.dispose()
