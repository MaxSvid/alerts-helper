import pytest

pytestmark = pytest.mark.asyncio


async def test_pool_can_run_a_query(database):
    async with database.connection() as conn:
        cursor = await conn.execute("SELECT 1 AS one")
        row = await cursor.fetchone()
    assert row["one"] == 1
