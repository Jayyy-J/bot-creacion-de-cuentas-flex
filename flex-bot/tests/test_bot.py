import sys
import os
import pytest
from unittest.mock import AsyncMock, patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from bot import post_init, post_stop, main

@pytest.mark.asyncio
async def test_post_init():
    with patch("bot.init_pool", AsyncMock()) as mock_init:
        app = MagicMock()
        await post_init(app)
        mock_init.assert_called_once()

@pytest.mark.asyncio
async def test_post_stop():
    with patch("bot.close_pool", AsyncMock()) as mock_close:
        app = MagicMock()
        await post_stop(app)
        mock_close.assert_called_once()

def test_main_missing_token():
    with patch("bot.TELEGRAM_BOT_TOKEN", ""), patch("logging.Logger.error") as mock_log:
        with pytest.raises(SystemExit):
            main()
        mock_log.assert_called_with("TELEGRAM_BOT_TOKEN is not configured. Please set it in your environment variables.")

def test_main_successful_build():
    mock_app = MagicMock()
    mock_builder = MagicMock()
    mock_builder.token.return_value = mock_builder
    mock_builder.post_init.return_value = mock_builder
    mock_builder.post_stop.return_value = mock_builder
    mock_builder.build.return_value = mock_app

    with patch("bot.TELEGRAM_BOT_TOKEN", "12345:dummy_token"):
        with patch("bot.ApplicationBuilder", return_value=mock_builder):
            main()
            mock_builder.token.assert_called_with("12345:dummy_token")
            mock_app.add_handler.assert_called()
            mock_app.run_polling.assert_called_once()
