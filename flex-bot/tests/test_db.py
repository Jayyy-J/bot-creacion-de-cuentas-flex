import sys
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

# Ensure flex-bot is in Python path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import db.connection as connection

@pytest.mark.asyncio
async def test_init_pool_and_execute_query():
    # pool is a MagicMock so pool.acquire() returns a context manager
    mock_pool = MagicMock()
    mock_pool.wait_closed = AsyncMock()
    mock_conn = MagicMock()
    mock_cursor = MagicMock()

    # pool.acquire() is called, returns a context manager
    mock_context_manager = MagicMock()
    mock_pool.acquire.return_value = mock_context_manager
    mock_context_manager.__aenter__ = AsyncMock(return_value=mock_conn)
    mock_context_manager.__aexit__ = AsyncMock(return_value=False)

    # conn.cursor() is called, returns a context manager
    mock_cursor_manager = MagicMock()
    mock_conn.cursor.return_value = mock_cursor_manager
    mock_cursor_manager.__aenter__ = AsyncMock(return_value=mock_cursor)
    mock_cursor_manager.__aexit__ = AsyncMock(return_value=False)

    # Configure fetchone and fetchall on mock_cursor
    mock_cursor.fetchone = AsyncMock(return_value={"id": 1, "nombre": "Test User"})
    mock_cursor.fetchall = AsyncMock(return_value=[{"id": 1, "nombre": "Test User"}])
    mock_cursor.execute = AsyncMock()

    # create_pool is an async function, we can patch it with AsyncMock
    mock_create_pool = AsyncMock(return_value=mock_pool)

    with patch("aiomysql.create_pool", new=mock_create_pool):
        # Reset any existing pool
        connection.db_pool = None

        # Test init_pool
        pool = await connection.init_pool()
        assert pool == mock_pool
        mock_create_pool.assert_called_once()

        # Test execute_query fetch='one'
        res_one = await connection.execute_query("SELECT * FROM usuarios WHERE id = %s", (1,), fetch="one")
        assert res_one == {"id": 1, "nombre": "Test User"}
        mock_cursor.execute.assert_called_with("SELECT * FROM usuarios WHERE id = %s", (1,))

        # Test execute_query fetch='all'
        res_all = await connection.execute_query("SELECT * FROM usuarios", fetch="all")
        assert res_all == [{"id": 1, "nombre": "Test User"}]

        # Clean up
        await connection.close_pool()
        assert connection.db_pool is None
