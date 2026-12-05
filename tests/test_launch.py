"""Finding and starting MuseScore."""

import pytest

from src import launch


def test_musescore_bin_wins_and_none_means_none(monkeypatch, tmp_path):
    monkeypatch.setenv("MUSESCORE_BIN", "/opt/ms/mscore")
    assert launch.find_musescore() == "/opt/ms/mscore"
    monkeypatch.setenv("MUSESCORE_BIN", "none")
    assert launch.find_musescore() is None


def test_launch_on_macos_uses_open_with_the_app(monkeypatch, tmp_path):
    bundle = tmp_path / "MuseScore 4.app"
    ran = []
    monkeypatch.setattr(launch, "system", lambda: "Darwin")
    monkeypatch.setattr(launch, "find_app_bundle", lambda: bundle)
    monkeypatch.setattr(
        launch.subprocess, "run", lambda cmd, **kw: ran.append(cmd)
    )
    assert launch.launch(tmp_path / "a.mscz") == "opened MuseScore 4.app"
    assert ran == [["open", "-a", str(bundle), str(tmp_path / "a.mscz")]]


def test_launch_elsewhere_starts_the_program(monkeypatch, tmp_path):
    started = []
    monkeypatch.setattr(launch, "system", lambda: "Linux")
    monkeypatch.setenv("MUSESCORE_BIN", "/opt/ms/mscore")
    monkeypatch.setattr(
        launch.subprocess, "Popen", lambda cmd, **kw: started.append(cmd)
    )
    launch.launch(None)
    assert started == [["/opt/ms/mscore"]]


def test_launch_without_musescore_raises(monkeypatch):
    monkeypatch.setattr(launch, "system", lambda: "Linux")
    monkeypatch.setenv("MUSESCORE_BIN", "none")
    with pytest.raises(FileNotFoundError):
        launch.launch(None)


def test_convert_runs_the_command_line(monkeypatch, tmp_path):
    source, target = tmp_path / "a.musicxml", tmp_path / "a.mscz"
    monkeypatch.setenv("MUSESCORE_BIN", "/opt/ms/mscore")

    def run(cmd, **kw):
        assert cmd == ["/opt/ms/mscore", "-o", str(target), str(source)]
        target.write_bytes(b"zip")

    monkeypatch.setattr(launch.subprocess, "run", run)
    assert launch.convert(source, target) is True


def test_convert_without_musescore_is_false(monkeypatch, tmp_path):
    monkeypatch.setenv("MUSESCORE_BIN", "none")
    assert launch.convert(tmp_path / "a.musicxml", tmp_path / "a.mscz") is False
