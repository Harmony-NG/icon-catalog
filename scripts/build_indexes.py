#!/usr/bin/env python3
"""Build static JSON icon/logo indexes for Harmony-NG/icon-catalog.

No third-party logos are committed to this repository; the generated JSON files
point directly to upstream open-source repositories / CDNs so browsers fetch only
the individual icons a user chooses.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
USER_AGENT = "Harmony-NG-icon-catalog-builder/1.0"


def fetch_json(url: str):
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if GITHUB_TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_text(url: str) -> str:
    headers = {"User-Agent": USER_AGENT}
    if GITHUB_TOKEN and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {GITHUB_TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read().decode("utf-8", errors="replace")


def slugify_title(name: str) -> str:
    s = name.rsplit(".", 1)[0]
    s = re.sub(r"-(us|uk|gb|de|fr|es|it|nl|ca|au|in|jp|br|pl|se|no|dk|fi|pt|be|at|ch)$", "", s, flags=re.I)
    s = re.sub(r"[_-]+", " ", s).strip()
    return s.title() if s.islower() else s


def build_simple_icons() -> list[dict]:
    pkg = fetch_json("https://raw.githubusercontent.com/simple-icons/simple-icons/develop/package.json")
    ver = pkg.get("version", "latest")
    data = fetch_json("https://raw.githubusercontent.com/simple-icons/simple-icons/develop/data/simple-icons.json")
    items = []
    for entry in data:
        title = entry.get("title", "")
        slug = entry.get("slug") or re.sub(r"[^a-z0-9]+", "", title.lower())
        hex_color = (entry.get("hex") or "").lstrip("#").upper()
        if not slug or not title:
            continue
        item = {
            "slug": slug,
            "title": title,
            "hex": hex_color,
            "url": f"https://cdn.jsdelivr.net/npm/simple-icons@{ver}/icons/{slug}.svg",
        }
        aliases = entry.get("aliases", {})
        aka = []
        if isinstance(aliases, dict):
            aka.extend(aliases.get("aka", []) or [])
            aka.extend(aliases.get("dup", []) or [])
        if aka:
            item["aliases"] = aka[:5]
        items.append(item)
    items.sort(key=lambda x: x["title"].lower())
    return items


def build_tv_logos() -> list[dict]:
    tree = fetch_json("https://api.github.com/repos/tv-logo/tv-logos/git/trees/main?recursive=1")
    items = []
    for node in tree.get("tree", []):
        path = node.get("path", "")
        if not path.startswith("countries/") or not path.lower().endswith(".png"):
            continue
        parts = path.split("/")
        if len(parts) < 3:
            continue
        country = parts[1]
        filename = parts[-1]
        stem = filename.rsplit(".", 1)[0]
        items.append(
            {
                "id": f"{country}/{stem}",
                "name": slugify_title(filename),
                "country": country,
                "url": f"https://raw.githubusercontent.com/tv-logo/tv-logos/main/{path}",
            }
        )
    items.sort(key=lambda x: (x["country"], x["name"].lower()))
    return items


def build_picons_snp() -> list[dict]:
    # picons/picons stores individual SVG/PNG logo sources under build-source/logos/
    tree = fetch_json("https://api.github.com/repos/picons/picons/git/trees/master?recursive=1")
    items = []
    seen = set()
    for node in tree.get("tree", []):
        path = node.get("path", "")
        if not path.startswith("build-source/logos/"):
            continue
        if not path.lower().endswith((".png", ".svg")):
            continue
        filename = path.rsplit("/", 1)[-1]
        stem = filename.rsplit(".", 1)[0]
        # Prefer .default variant or unique stem
        base = stem.split(".")[0]
        if base in seen and ".default." not in filename:
            continue
        seen.add(base)
        items.append(
            {
                "id": base,
                "name": slugify_title(base),
                "url": f"https://raw.githubusercontent.com/picons/picons/master/{path}",
            }
        )
    items.sort(key=lambda x: x["name"].lower())
    return items


def write_json(name: str, data) -> None:
    out = ROOT / name
    out.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out.name}: {out.stat().st_size} bytes")


def main() -> int:
    now = dt.datetime.now(dt.timezone.utc)
    sources = {}

    for key, builder, out_name, license_name, attr_url in [
        ("simple-icons", build_simple_icons, "simple-icons.json", "CC0-1.0", "https://github.com/simple-icons/simple-icons"),
        ("tv-logos", build_tv_logos, "tv-logos.json", "Upstream trademarks", "https://github.com/tv-logo/tv-logos"),
        ("picons", build_picons_snp, "picons-snp.json", "Upstream trademarks", "https://github.com/picons/picons"),
    ]:
        try:
            items = builder()
            write_json(out_name, items)
            sources[key] = {
                "count": len(items),
                "indexUrl": out_name,
                "license": license_name,
                "attributionUrl": attr_url,
            }
            print(f"[ok] {key}: {len(items)} items")
        except (urllib.error.URLError, TimeoutError, ValueError, KeyError) as exc:
            print(f"[warn] failed to build {key}: {exc}", file=sys.stderr)

    manifest = {
        "version": now.strftime("%Y-%m-%d"),
        "generatedAt": now.isoformat().replace("+00:00", "Z"),
        "sources": sources,
    }
    write_json("manifest.json", manifest)
    return 0 if sources else 1


if __name__ == "__main__":
    raise SystemExit(main())
