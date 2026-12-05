"""Starting MuseScore, opening and creating scores (app.py)."""

import asyncio
import shutil

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError
from test_integration import JAZZ, jazz_copy, open_in_mock, run_with_mock

import server
from src import launch
from src.tools import app


@pytest.fixture
def fake_app(monkeypatch):
    """Record launches, menu clicks and conversions instead of running them."""
    calls = {"launch": [], "popups": [], "convert": []}

    def fake_launch(path=None):
        calls["launch"].append(path)
        return "opened MuseScore 4.app"

    def fake_popup(title, steps):
        calls["popups"].append(title)
        return True

    def fake_convert(source, target):
        calls["convert"].append((source, target))
        if calls.get("convert_works", True):
            shutil.copy(JAZZ, target)
            return True
        return False

    monkeypatch.setattr(launch, "launch", fake_launch)
    monkeypatch.setattr(app, "show_popup", fake_popup)
    monkeypatch.setattr(launch, "convert", fake_convert)
    monkeypatch.setattr(app, "POLL_SECONDS", 0.01)
    return calls


def run_without_plugin(scenario):
    """Run a scenario with the client pointed at a port nothing listens on."""

    async def runner():
        original = server.client.uri
        server.client.uri = "ws://127.0.0.1:9"
        server.client.websocket = None
        try:
            async with Client(server.mcp) as c:
                await scenario(c)
        finally:
            await server.client.close()
            server.client.uri = original

    asyncio.run(runner())


def test_launch_without_plugin_shows_the_steps(fake_app):
    async def scenario(c):
        result = (
            await c.call_tool("launch_musescore", {"wait_seconds": 0.05})
        ).data
        assert result["connected"] is False
        steps = result["next_step"]
        assert "Plugins → MuseScore API Server" in steps
        assert "1. Open MuseScore" in steps and "show these steps" in steps

    run_without_plugin(scenario)
    assert fake_app["launch"] == [None]
    assert fake_app["popups"] == ["Start the MuseScore API Server plugin"]


def test_launch_without_musescore_gives_the_install_steps(
    fake_app, monkeypatch
):
    def missing(path=None):
        raise FileNotFoundError("MuseScore was not found")

    monkeypatch.setattr(launch, "launch", missing)

    async def scenario(c):
        with pytest.raises(ToolError, match="Install MuseScore Studio"):
            await c.call_tool("launch_musescore", {"wait_seconds": 0.05})

    run_without_plugin(scenario)
    assert fake_app["popups"] == ["Install MuseScore"]


def test_any_tool_without_the_plugin_explains_how_to_start_it():
    async def scenario(c):
        with pytest.raises(ToolError) as error:
            await c.call_tool("get_score", {})
        assert "can't be reached" in str(error.value)
        assert "3. Choose Plugins → MuseScore API Server" in str(error.value)

    run_without_plugin(scenario)


def test_launch_with_the_plugin_running_starts_nothing(fake_app):
    async def scenario(c, mock):
        result = (await c.call_tool("launch_musescore", {})).data
        assert result["connected"] is True
        assert result["launched"] == "already running"

    run_with_mock(scenario)
    assert fake_app["launch"] == [] and fake_app["popups"] == []


def test_open_score_without_plugin_launches_musescore_with_it(
    fake_app, tmp_path
):
    path = tmp_path / "song.mscz"
    shutil.copy(JAZZ, path)

    async def scenario(c):
        result = (
            await c.call_tool(
                "open_score", {"path": str(path), "wait_seconds": 0.05}
            )
        ).data
        assert result["path"] == str(path.resolve())

    run_without_plugin(scenario)
    assert fake_app["launch"] == [path.resolve()]


def test_open_score_with_plugin_saves_and_reopens_in_place(
    fake_app, tmp_path, monkeypatch
):
    current = jazz_copy(tmp_path, monkeypatch)
    other = tmp_path / "other.mscz"
    shutil.copy(JAZZ, other)
    saved = []

    async def save_current(client):
        # Finding the open score's file is score_file's job, tested there
        await client.request("saveScore")
        saved.append(current)
        return current

    monkeypatch.setattr(app, "open_score_path", save_current)

    async def scenario(c, mock):
        result = (await c.call_tool("open_score", {"path": str(other)})).data
        assert result["connected"] is True
        actions = [cmd["action"] for cmd in mock.commands]
        assert actions.index("saveScore") < actions.index("reopenScore")
        # The opened score is laid out again, which spaces imported lyrics
        assert actions[-1] == "relayout"
        assert mock.opened == [str(other.resolve())]

    run_with_mock(scenario, open_in_mock(current))
    assert saved == [current] and fake_app["launch"] == []


def test_open_score_refuses_a_missing_or_foreign_file(fake_app, tmp_path):
    text = tmp_path / "notes.txt"
    text.write_text("hi")

    async def scenario(c):
        with pytest.raises(ToolError, match="There is no file"):
            await c.call_tool("open_score", {"path": str(tmp_path / "x.mscz")})
        with pytest.raises(ToolError, match="can't open .txt"):
            await c.call_tool("open_score", {"path": str(text)})

    run_without_plugin(scenario)


MELODY = [
    {
        "instrument": "flute",
        "measures": [
            [
                {
                    "pitch": "C5",
                    "duration": "1/4",
                    "articulations": ["staccato"],
                },
                {"pitch": 74, "duration": "1/4"},
                {"pitch": "E5", "duration": "half", "dynamic": "mf"},
            ]
        ],
    },
    {"instrument": "piano"},
]


def test_create_score_writes_converts_and_opens(fake_app, tmp_path):
    target = tmp_path / "new" / "Tune.mscz"

    async def scenario(c):
        result = (
            await c.call_tool(
                "create_score",
                {
                    "path": str(target),
                    "parts": MELODY,
                    "title": "Tune",
                    "measures": 4,
                    "wait_seconds": 0.05,
                },
            )
        ).data
        assert result["path"] == str(target)

    run_without_plugin(scenario)
    assert target.is_file()
    assert not target.with_suffix(".musicxml").exists()
    ((source, made),) = fake_app["convert"]
    assert made == target
    assert fake_app["launch"] == [target.resolve()]


def test_create_score_keeps_the_musicxml_when_it_cannot_convert(
    fake_app, tmp_path
):
    fake_app["convert_works"] = False
    target = tmp_path / "Tune.mscz"

    async def scenario(c):
        result = (
            await c.call_tool(
                "create_score",
                {
                    "path": str(target),
                    "parts": MELODY,
                    "open_in_musescore": False,
                },
            )
        ).data
        assert result["path"] == str(target.with_suffix(".musicxml"))
        assert "could not make the .mscz" in result["note"]

    run_without_plugin(scenario)
    xml = target.with_suffix(".musicxml").read_text()
    assert "<staccato" in xml and "<instrument-sound>wind.flutes.flute" in xml
    assert fake_app["launch"] == []


def test_create_score_never_touches_a_musicxml_of_the_same_name(
    fake_app, tmp_path
):
    mine = tmp_path / "Tune.musicxml"
    mine.write_text("mine")
    fake_app["convert_works"] = False

    async def scenario(c):
        result = (
            await c.call_tool(
                "create_score",
                {
                    "path": str(tmp_path / "Tune.mscz"),
                    "parts": MELODY,
                    "open_in_musescore": False,
                },
            )
        ).data
        assert result["path"] == str(tmp_path / "Tune (2).musicxml")

    run_without_plugin(scenario)
    assert mine.read_text() == "mine"
    ((source, _),) = fake_app["convert"]
    assert source.parent != tmp_path and not source.parent.exists()


def test_create_score_refuses_to_overwrite_and_bad_music(fake_app, tmp_path):
    existing = tmp_path / "Old.musicxml"
    existing.write_text("old")

    async def scenario(c):
        with pytest.raises(ToolError, match="already exists"):
            await c.call_tool(
                "create_score", {"path": str(existing), "parts": MELODY}
            )
        with pytest.raises(ToolError, match="unknown instrument"):
            await c.call_tool(
                "create_score",
                {
                    "path": str(tmp_path / "a.musicxml"),
                    "parts": [{"instrument": "kazoo"}],
                },
            )
        with pytest.raises(ToolError, match="more than the bar"):
            await c.call_tool(
                "create_score",
                {
                    "path": str(tmp_path / "b.musicxml"),
                    "parts": [
                        {
                            "instrument": "flute",
                            "measures": [
                                [
                                    {"pitch": 72, "duration": "1/1"},
                                    {"pitch": 72},
                                ]
                            ],
                        }
                    ],
                },
            )

    run_without_plugin(scenario)
    assert existing.read_text() == "old"


def test_restart_saves_quits_and_reopens_the_score(
    fake_app, tmp_path, monkeypatch
):
    current = jazz_copy(tmp_path, monkeypatch)

    async def save_current(client):
        await client.request("saveScore")
        return current

    monkeypatch.setattr(app, "open_score_path", save_current)
    state = {}

    def relaunch(path=None):
        fake_app["launch"].append(path)
        state["mock"].running = True  # MuseScore is back, plugin started
        return "opened MuseScore 4.app"

    monkeypatch.setattr(launch, "launch", relaunch)
    monkeypatch.setattr(launch, "is_running", lambda: state["mock"].running)

    async def scenario(c, mock):
        state["mock"] = mock
        result = (
            await c.call_tool("restart_musescore", {"wait_seconds": 1})
        ).data
        assert result["restarted"] is True and result["connected"] is True
        actions = [cmd["action"] for cmd in mock.commands]
        assert actions.index("saveScore") < actions.index("quitMuseScore")
        assert actions[-1] == "relayout"

    run_with_mock(scenario, open_in_mock(current))
    assert fake_app["launch"] == [current]


def test_restart_explains_when_musescore_does_not_quit(fake_app, monkeypatch):
    monkeypatch.setattr(app, "QUIT_SECONDS", 0.05)
    monkeypatch.setattr(launch, "is_running", lambda: True)

    async def scenario(c, mock):
        with pytest.raises(ToolError, match="did not quit"):
            await c.call_tool("restart_musescore", {})

    run_with_mock(scenario)
    assert "Close MuseScore" in fake_app["popups"]
