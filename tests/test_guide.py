"""The setup guide and its popup."""

import pytest

from src import guide


def test_guide_numbers_the_steps_and_asks_to_pass_them_on():
    text = guide.guide("Something is off.", ["Do this.", "Then that."])
    assert text.startswith("Something is off.")
    assert "1. Do this.\n2. Then that." in text
    assert "show these steps to the user" in text


@pytest.mark.parametrize(
    ("system", "program"),
    [("Darwin", "osascript"), ("Windows", "powershell")],
)
def test_popup_command_per_system(monkeypatch, system, program):
    monkeypatch.setattr(guide.platform, "system", lambda: system)
    command = guide.popup_command("Title", "1. Step")
    assert command is not None and command[0] == program
    assert any("Step" in part for part in command)


def test_popup_command_on_linux_uses_what_is_installed(monkeypatch):
    monkeypatch.setattr(guide.platform, "system", lambda: "Linux")
    monkeypatch.setattr(
        guide.shutil,
        "which",
        lambda name: name if name == "notify-send" else None,
    )
    command = guide.popup_command("T", "x")
    assert command is not None and command[0] == "notify-send"
    monkeypatch.setattr(guide.shutil, "which", lambda name: None)
    assert guide.popup_command("T", "x") is None


def test_popups_are_spaced_and_can_be_turned_off(monkeypatch):
    started = []
    monkeypatch.setattr(guide, "_last_popup", 0.0)
    monkeypatch.setattr(guide, "popup_command", lambda t, x: ["true"])
    monkeypatch.setattr(
        guide.subprocess, "Popen", lambda cmd, **kw: started.append(cmd)
    )
    monkeypatch.setenv("MUSESCORE_MCP_POPUP", "0")
    assert guide.show_popup("T", ["a"]) is False
    monkeypatch.setenv("MUSESCORE_MCP_POPUP", "1")
    assert guide.show_popup("T", ["a"]) is True
    assert guide.show_popup("T", ["a"]) is False  # within POPUP_GAP
    assert started == [["true"]]
