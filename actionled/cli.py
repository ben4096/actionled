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
  actionled serve [-v]                                       lancer le service
  actionled "texte" [-c couleur] [-i icone] [-s secondes]    afficher un message maintenant
  actionled image FICHIER [-s secondes]                      afficher une image ou un GIF
  actionled pause [minutes] | resume                         liberer / reprendre le Bluetooth
  actionled status                                           etat du service

Adresse du service : variable ACTIONLED_URL (defaut http://127.0.0.1:8770).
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
        sys.exit(f"erreur {error.code}: {error.read().decode(errors='replace')}")
    except urllib.error.URLError as error:
        sys.exit(f"service injoignable ({base}): {error.reason}")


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
        print(f"envoye ({r['kind']}, {r['bytes']} octets)")
    elif cmd == "pause":
        minutes = float(rest[0]) if rest else 10
        _call("POST", "/api/pause", {"minutes": minutes})
        print(f"Bluetooth libere pour {minutes:g} min")
    elif cmd == "resume":
        _call("POST", "/api/resume", {})
        print("ok")
    elif cmd == "status":
        print(json.dumps(_call("GET", "/api/status"), ensure_ascii=False, indent=2))
    else:
        p = argparse.ArgumentParser(prog="actionled", usage='actionled "texte" [-c couleur] [-i icone] [-s secondes]')
        p.add_argument("text", nargs="+")
        p.add_argument("-c", "--color", default="ffffff")
        p.add_argument("-i", "--icon")
        p.add_argument("-s", "--seconds", type=float)
        a = p.parse_args(argv)
        r = _call("POST", "/api/notify", {"text": " ".join(a.text), "color": a.color, "icon": a.icon,
                                          "seconds": a.seconds})
        print(f"envoye ({'defilant' if r['kind'] == 'gif' else 'fixe'}, {r['bytes']} octets)")
