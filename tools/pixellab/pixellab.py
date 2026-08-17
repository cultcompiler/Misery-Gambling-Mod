#!/usr/bin/env python3
"""Tiny PixelLab API client for build-time pixel-art generation.

Reads the account secret from the PIXELLAB_SECRET environment variable.
Transport is delegated to `curl` on purpose: in the Claude Code cloud
environment all outbound HTTPS goes through an egress proxy whose CA is
already trusted by curl, so this avoids per-language proxy/CA fiddling.

API contract (from the official pixellab-python SDK):
  base URL : https://api.pixellab.ai/v1
  auth     : Authorization: Bearer <secret>
  GET  /balance                 -> {"type":"usd","usd":<float>}          (free)
  POST /generate-image-pixflux  -> {"image":{"base64":...},"usage":{...}} (costs)

Usage:
  PIXELLAB_SECRET=... python3 tools/pixellab/pixellab.py balance
  PIXELLAB_SECRET=... python3 tools/pixellab/pixellab.py gen "cute red dragon" \
      --size 64x64 --no-background -o tools/pixellab/out/dragon.png
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import pathlib
import subprocess
import sys

BASE_URL = "https://api.pixellab.ai/v1"


def _secret() -> str:
    s = os.environ.get("PIXELLAB_SECRET", "").strip()
    if not s:
        sys.exit(
            "ERROR: PIXELLAB_SECRET is not set.\n"
            "  Copy the 'Secret' from your PixelLab account page and either set it\n"
            "  in this environment, or run inline:\n"
            "    PIXELLAB_SECRET=xxxx python3 tools/pixellab/pixellab.py balance"
        )
    return s


def _request(method: str, path: str, body: dict | None = None) -> tuple[int, str]:
    """Return (http_status, response_text). Exits on transport failure."""
    args = [
        "curl", "-sS", "-X", method, f"{BASE_URL}{path}",
        "-H", f"Authorization: Bearer {_secret()}",
        "-H", "Content-Type: application/json",
        "-H", "Accept: application/json",
        "-w", "\n%{http_code}",
        "--max-time", "180",
    ]
    if body is not None:
        args += ["--data-binary", json.dumps(body)]

    proc = subprocess.run(args, capture_output=True, text=True)
    if proc.returncode != 0:
        hint = ""
        if proc.returncode in (7, 28, 35, 56):  # connect / timeout / TLS / recv
            hint = (
                "\n\nThis looks like the egress proxy blocking api.pixellab.ai.\n"
                "In claude.ai/code, open this session's environment settings and set\n"
                "Network access to Custom + add 'api.pixellab.ai' (or set it to Full),\n"
                "then start a NEW session (the change only applies at session start)."
            )
        sys.exit(f"curl failed (exit {proc.returncode}): {proc.stderr.strip()}{hint}")

    out = proc.stdout
    split = out.rfind("\n")
    if split == -1:
        return 0, out
    return int(out[split + 1:].strip() or 0), out[:split]


def _extract_b64(image_field) -> str | None:
    """PixelLab returns image as {'base64': ...}; be defensive about the shape."""
    val = None
    if isinstance(image_field, str):
        val = image_field
    elif isinstance(image_field, dict):
        val = (
            image_field.get("base64")
            or image_field.get("base64_string")
            or image_field.get("data")
        )
    if not val:
        return None
    return val.split(",", 1)[1] if val.startswith("data:") else val


def cmd_balance(_args) -> None:
    code, text = _request("GET", "/balance")
    if code == 200:
        try:
            usd = json.loads(text).get("usd")
            print(f"OK  auth works. Balance: ${usd} (credits used only after the "
                  f"monthly generation quota is exhausted).")
        except json.JSONDecodeError:
            print(f"OK  HTTP 200: {text}")
        return
    if code in (401, 403):
        sys.exit(f"HTTP {code}: secret rejected. Check PIXELLAB_SECRET.\n{text}")
    sys.exit(f"HTTP {code}: {text}")


def cmd_gen(args) -> None:
    try:
        w, h = (int(x) for x in args.size.lower().split("x", 1))
    except ValueError:
        sys.exit(f"--size must look like 64x64, got {args.size!r}")

    body: dict = {"description": args.description, "image_size": {"width": w, "height": h}}
    if args.negative:
        body["negative_description"] = args.negative
    if args.no_background:
        body["no_background"] = True
    if args.seed is not None:
        body["seed"] = args.seed

    code, text = _request("POST", "/generate-image-pixflux", body)
    if code != 200:
        sys.exit(f"HTTP {code}: {text}")

    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        sys.exit(f"could not parse response as JSON: {text[:300]}")

    b64 = _extract_b64(data.get("image"))
    if not b64:
        sys.exit(f"no image found in response. Raw keys: {list(data)}\n{text[:300]}")

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(base64.b64decode(b64))
    cost = (data.get("usage") or {}).get("usd", "?")
    print(f"saved {out}  ({out.stat().st_size} bytes, {w}x{h}, cost ${cost})")


def main() -> None:
    p = argparse.ArgumentParser(description="PixelLab pixel-art generator")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("balance", help="free auth/connectivity check").set_defaults(
        func=cmd_balance
    )

    g = sub.add_parser("gen", help="generate pixel art from a text description")
    g.add_argument("description", help="what to draw, e.g. 'cute red dragon'")
    g.add_argument("--size", default="64x64", help="WxH, default 64x64")
    g.add_argument("--negative", default="", help="what to avoid")
    g.add_argument("--no-background", action="store_true", help="transparent bg")
    g.add_argument("--seed", type=int, default=None, help="reproducible seed")
    g.add_argument("-o", "--out", default="tools/pixellab/out/sprite.png",
                   help="output PNG path")
    g.set_defaults(func=cmd_gen)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
