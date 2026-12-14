"""Tiny web server that shows which version of the app answered.

The version is the first line of CHANGEME.md: editing that file is the
"code change" that goes through the canary pipeline.

  /        an HTML page for browsers, JSON {"version", "host", "revision"} for scripts
  /health  200 for the load balancer (also while BROKEN=true)

BROKEN=true makes "/" answer 500 while /health stays 200: the revision looks
healthy to the load balancer and only a reviewer catches it.
"""

import datetime
import html
import json
import os
import pathlib
import socket
import string
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = pathlib.Path(__file__).resolve().parent
PAGE = string.Template((HERE / "templates" / "index.html").read_text(encoding="utf-8"))


def read_version(path: pathlib.Path) -> str:
    """First non-empty line of the file, without leading markdown '#'."""
    for line in path.read_text(encoding="utf-8").splitlines():
        text = line.strip().lstrip("#").strip()
        if text:
            return text
    raise ValueError(f"{path} does not name a version")


def task_revision(env: dict, fetch=None) -> str | None:
    """Task definition family:revision from the ECS task metadata endpoint (v4).

    ECS sets ECS_CONTAINER_METADATA_URI_V4 in every container; /task returns
    the task's Family and Revision. None outside ECS or if the call fails.
    """
    base = env.get("ECS_CONTAINER_METADATA_URI_V4")
    if not base:
        return None
    fetch = fetch or _fetch
    try:
        task = json.loads(fetch(f"{base}/task"))
        return f"{task['Family']}:{task['Revision']}"
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _fetch(url: str) -> str:
    with urllib.request.urlopen(url, timeout=2) as response:
        return response.read().decode("utf-8")


def respond(
    path: str, accept: str, env: dict, version: str, host: str, revision: str | None = None
) -> tuple[int, str, str]:
    """(status, content type, body) for one request."""
    if path == "/health":
        return 200, "text/plain", "ok\n"
    if path != "/":
        return 404, "text/plain", "not found\n"
    status = 500 if env.get("BROKEN", "").lower() == "true" else 200
    if "text/html" in accept:
        body = PAGE.substitute(
            version=html.escape(version),
            host=html.escape(host),
            revision=html.escape(revision or "unknown (not on ECS)"),
            time=datetime.datetime.now(datetime.timezone.utc).strftime("%H:%M:%S UTC"),
            status=status,
        )
        return status, "text/html; charset=utf-8", body
    return status, "application/json", json.dumps({"version": version, "host": host, "revision": revision})


class Handler(BaseHTTPRequestHandler):
    version = read_version(HERE / "CHANGEME.md")
    host = socket.gethostname()
    revision = None  # set at startup from the ECS task metadata

    def do_GET(self):  # noqa: N802 (http.server API)
        status, ctype, body = respond(
            self.path.split("?")[0], self.headers.get("Accept", ""), os.environ, self.version, self.host,
            self.revision,
        )
        data = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        if not self.path.startswith("/health"):
            super().log_message(fmt, *args)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "80"))
    # A task's revision never changes during its life: read it once.
    Handler.revision = task_revision(os.environ)
    print(f"serving version {Handler.version!r} (task revision {Handler.revision}) on port {port}", flush=True)
    ThreadingHTTPServer(("", port), Handler).serve_forever()
