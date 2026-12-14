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
    assert json.loads(body) == {"version": "v7", "host": "task-abc", "revision": None}


def test_health_is_ok_even_when_broken():
    assert server.respond("/health", "*/*", {"BROKEN": "true"}, "v7", "h")[0] == 200


def test_broken_revision_answers_500_on_the_page():
    status, _, body = server.respond("/", "*/*", {"BROKEN": "true"}, "v7", "h")
    assert status == 500 and json.loads(body)["version"] == "v7"


def test_unknown_path_is_404():
    assert server.respond("/nope", "*/*", {}, "v7", "h")[0] == 404


def test_revision_comes_from_the_ecs_task_metadata():
    seen = []

    def fetch(url):
        seen.append(url)
        return json.dumps({"Family": "canary-lab-prod", "Revision": "7", "TaskARN": "arn:x"})

    env = {"ECS_CONTAINER_METADATA_URI_V4": "http://169.254.170.2/v4/abc"}
    assert server.task_revision(env, fetch) == "canary-lab-prod:7"
    assert seen == ["http://169.254.170.2/v4/abc/task"]


def test_revision_is_none_outside_ecs():
    assert server.task_revision({}, lambda url: "{}") is None


def test_revision_is_none_when_metadata_fails():
    def broken(url):
        raise OSError("no route")

    env = {"ECS_CONTAINER_METADATA_URI_V4": "http://169.254.170.2/v4/abc"}
    assert server.task_revision(env, broken) is None
    assert server.task_revision(env, lambda url: "not json") is None


def test_page_and_json_show_the_revision():
    _, _, page = server.respond("/", "text/html", {}, "v7", "h", revision="canary-lab-prod:7")
    assert "canary-lab-prod:7" in page
    _, _, body = server.respond("/", "*/*", {}, "v7", "h", revision="canary-lab-prod:7")
    assert json.loads(body)["revision"] == "canary-lab-prod:7"


def test_page_says_when_the_revision_is_unknown():
    _, _, page = server.respond("/", "text/html", {}, "v7", "h")
    assert "not on ECS" in page
