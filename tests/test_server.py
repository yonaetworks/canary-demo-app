import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import server  # noqa: E402


def write(tmp_path, text):
    p = tmp_path / "CHANGEME.md"
    p.write_text(text, encoding="utf-8")
    return p


def test_version_is_the_first_non_empty_line_without_markdown(tmp_path):
    assert server.read_version(write(tmp_path, "\n# v2 - blue banner\n\nnotes\n")) == "v2 - blue banner"


def test_version_file_must_name_a_version(tmp_path):
    import pytest
    with pytest.raises(ValueError):
        server.read_version(write(tmp_path, "\n#\n   \n"))


def test_repository_changeme_has_a_version():
    assert server.read_version(ROOT / "CHANGEME.md")


def test_browser_gets_a_page_with_version_and_host():
    status, ctype, body = server.respond("/", "text/html,application/xhtml+xml", {}, "v7", "task-abc")
    assert status == 200 and ctype.startswith("text/html")
    assert "v7" in body and "task-abc" in body


def test_page_escapes_the_version():
    _, _, body = server.respond("/", "text/html", {}, "<script>x</script>", "h")
    assert "<script>x</script>" not in body and "&lt;script&gt;" in body


def test_scripts_get_json():
    status, ctype, body = server.respond("/", "*/*", {}, "v7", "task-abc")
    assert status == 200 and ctype == "application/json"
    assert json.loads(body) == {"version": "v7", "host": "task-abc"}


def test_health_is_ok_even_when_broken():
    assert server.respond("/health", "*/*", {"BROKEN": "true"}, "v7", "h")[0] == 200


def test_broken_revision_answers_500_on_the_page():
    status, _, body = server.respond("/", "*/*", {"BROKEN": "true"}, "v7", "h")
    assert status == 500 and json.loads(body)["version"] == "v7"


def test_unknown_path_is_404():
    assert server.respond("/nope", "*/*", {}, "v7", "h")[0] == 404
