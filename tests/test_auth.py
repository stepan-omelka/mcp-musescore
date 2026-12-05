"""Tests for the password shared by the server and the plugin."""

import asyncio

import pytest
from fastmcp.exceptions import ToolError
from websockets.asyncio.server import serve

from src.auth import load_token
from src.client import MuseScoreClient
from src.tools.app import plugin_reachable
from tests.mock_musescore import MockMuseScore


def test_a_new_password_is_private_and_kept(tmp_path):
    path = tmp_path / "home" / ".musescore-mcp" / "token"
    token = load_token(path)
    assert len(token) >= 40
    assert path.read_text().strip() == token
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    assert load_token(path) == token


def test_an_existing_password_is_used(tmp_path):
    path = tmp_path / "token"
    path.write_text("  my-password\n")
    assert load_token(path) == "my-password"


def test_an_empty_password_file_is_replaced(tmp_path, monkeypatch):
    monkeypatch.setattr("src.auth.time.sleep", lambda _: None)
    path = tmp_path / "token"
    path.write_text("")
    token = load_token(path)
    assert token and path.read_text().strip() == token


def run_against(mock, client_token):
    async def scenario():
        async with serve(mock.handler, "127.0.0.1", 0) as server:
            mock.port = next(iter(server.sockets)).getsockname()[1]
            client = MuseScoreClient(
                host="127.0.0.1", port=mock.port, timeout=5, token=client_token
            )
            try:
                return await plugin_reachable(client)
            finally:
                await client.close()

    return asyncio.run(scenario())


def test_the_plugin_accepts_the_right_password():
    mock = MockMuseScore(token="right")
    assert run_against(mock, "right") is True
    assert mock.commands == [{"action": "ping", "params": {}}]


def test_a_wrong_password_is_an_error_not_a_wait():
    mock = MockMuseScore(token="right")
    with pytest.raises(ToolError, match="password"):
        run_against(mock, "wrong")
    assert mock.commands == []
