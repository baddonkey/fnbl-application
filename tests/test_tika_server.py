import pytest

from fnbl_backend import content, tika_server
from fnbl_backend.content import extract_content


def test_package_must_not_start_a_shared_server():
    assert tika_server.tika.TikaClientOnly


def test_server_is_private(tmp_path, monkeypatch):
    server = tika_server.TikaServer(tmp_path)
    monkeypatch.setattr(server, "_provide_jar", lambda: tmp_path / "x.jar")
    commands = []

    def popen(command, **_):
        commands.append(command)
        raise FileNotFoundError("java")

    monkeypatch.setattr(tika_server.subprocess, "Popen", popen)
    with pytest.raises(FileNotFoundError):
        server.parse(tmp_path / "a.docx")
    command = commands[0]
    assert command[command.index("--host") + 1] == "127.0.0.1"
    assert command[command.index("--port") + 1] != "9998"


def test_filename_has_to_do_without_java(tmp_path, monkeypatch):
    def fail(path):
        raise FileNotFoundError("java")

    monkeypatch.setattr(content.tika_server, "parse", fail)
    assert extract_content(tmp_path / "a.docx") == content.Content()
