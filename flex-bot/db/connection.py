import aiomysql
import logging
from urllib.parse import urlparse
from config import DATABASE_URL

logger = logging.getLogger(__name__)

db_pool = None

async def init_pool():
    global db_pool
    if db_pool is not None:
        return db_pool

    parsed = urlparse(DATABASE_URL)
    user = parsed.username or "root"
    password = parsed.password or ""
    host = parsed.hostname or "localhost"
    port = parsed.port or 3306
    db = parsed.path.lstrip("/") if parsed.path else "flex_db"

    try:
        db_pool = await aiomysql.create_pool(
            host=host,
            port=port,
            user=user,
            password=password,
            db=db,
            minsize=1,
            maxsize=10,
            autocommit=True,
            charset="utf8mb4"
        )
        logger.info("Database connection pool initialized successfully.")
        return db_pool
    except Exception as e:
        logger.error(f"Failed to initialize database pool: {e}")
        raise e

async def close_pool():
    global db_pool
    if db_pool is not None:
        db_pool.close()
        await db_pool.wait_closed()
        db_pool = None
        logger.info("Database connection pool closed.")

async def execute_query(query, args=None, fetch="none"):
    """
    Executes a query and returns the result.
    fetch can be 'none', 'one', or 'all'.
    """
    global db_pool
    if db_pool is None:
        await init_pool()

    async with db_pool.acquire() as conn:
        async with conn.cursor(aiomysql.DictCursor) as cur:
            await cur.execute(query, args or ())
            if fetch == "one":
                return await cur.fetchone()
            elif fetch == "all":
                return await cur.fetchall()
            else:
                return cur.lastrowid or cur.rowcount
