"""`actionled` command line: `serve` runs the service; the other commands call its HTTP API."""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

HELP = """\
Usage:
  actionled serve [-v]                                     run the service
  actionled "text" [-c colour] [-i icon] [-s seconds]      show a message now
  actionled image FILE [-s seconds]                        show an image or a GIF
  actionled pause [minutes] | resume                       release / take back the Bluetooth link
  actionled status                                         service status

Service address: ACTIONLED_URL (default http://127.0.0.1:8770).
"""


def _call(method: str, path: str, payload=None, raw: bytes | None = None, ctype: str | None = None) -> dict:
    base = os.environ.get("ACTIONLED_URL", "http://127.0.0.1:8770").rstrip("/")
    data, headers = None, {}
    if raw is not None:
        data, headers["Content-Type"] = raw, ctype or "application/octet-stream"
    elif payload is not None:
        data, headers["Content-Type"] = json.dumps(payload).encode(), "application/json"
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = resp.read()
            return json.loads(body) if body else {}
    except urllib.error.HTTPError as error:
        sys.exit(f"error {error.code}: {error.read().decode(errors='replace')}")
    except urllib.error.URLError as error:
        sys.exit(f"service unreachable ({base}): {error.reason}")


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(HELP)
        return
    cmd, rest = argv[0], argv[1:]
    if cmd == "serve":
        from .web import main as serve_main
        serve_main(verbose="-v" in rest)
    elif cmd == "image":
        p = argparse.ArgumentParser(prog="actionled image")
        p.add_argument("file")
        p.add_argument("-s", "--seconds", type=float, default=30)
        a = p.parse_args(rest)
        ctype = mimetypes.guess_type(a.file)[0] or "image/png"
        r = _call("POST", f"/api/image?seconds={a.seconds}", raw=Path(a.file).read_bytes(), ctype=ctype)
        print(f"sent ({r['kind']}, {r['bytes']} bytes)")
    elif cmd == "pause":
        minutes = float(rest[0]) if rest else 10
        _call("POST", "/api/pause", {"minutes": minutes})
        print(f"Bluetooth released for {minutes:g} min")
    elif cmd == "resume":
        _call("POST", "/api/resume", {})
        print("ok")
    elif cmd == "status":
        print(json.dumps(_call("GET", "/api/status"), ensure_ascii=False, indent=2))
    else:
        p = argparse.ArgumentParser(prog="actionled", usage='actionled "text" [-c colour] [-i icon] [-s seconds]')
        p.add_argument("text", nargs="+")
        p.add_argument("-c", "--color", default="ffffff")
        p.add_argument("-i", "--icon")
        p.add_argument("-s", "--seconds", type=float)
        a = p.parse_args(argv)
        r = _call("POST", "/api/notify", {"text": " ".join(a.text), "color": a.color, "icon": a.icon,
                                          "seconds": a.seconds})
        print(f"sent ({'scrolling' if r['kind'] == 'gif' else 'still'}, {r['bytes']} bytes)")
