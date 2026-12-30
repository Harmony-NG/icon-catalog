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
import unicodedata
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


def unique_ids(items: list[dict]) -> list[dict]:
    """The first entry of each id: the app tells entries apart by it."""
    first: dict[str, dict] = {}
    for item in items:
        first.setdefault(item.get("id") or item["slug"], item)
    return list(first.values())


def slugify_title(name: str) -> str:
    s = name.rsplit(".", 1)[0]
    s = re.sub(r"-(us|uk|gb|de|fr|es|it|nl|ca|au|in|jp|br|pl|se|no|dk|fi|pt|be|at|ch)$", "", s, flags=re.I)
    s = re.sub(r"[_-]+", " ", s).strip()
    return s.title() if s.islower() else s


def simple_icons_slug(title: str) -> str:
    """The file name Simple Icons gives a title (titleToSlug in its sdk.mjs)."""
    letters = str.maketrans({
        "+": "plus", ".": "dot", "&": "and", "đ": "d", "ħ": "h", "ı": "i", "ĸ": "k", "ŀ": "l", "ł": "l",
        "ß": "ss", "ŧ": "t", "ø": "o",
    })
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", title.lower().translate(letters)))


def build_simple_icons() -> list[dict]:
    pkg = fetch_json("https://raw.githubusercontent.com/simple-icons/simple-icons/develop/package.json")
    ver = pkg.get("version", "latest")
    # The list of the released version: develop also has icons that are not in the package yet.
    data = fetch_json(f"https://raw.githubusercontent.com/simple-icons/simple-icons/{ver}/data/simple-icons.json")
    items = []
    for entry in data:
        title = entry.get("title", "")
        slug = entry.get("slug") or simple_icons_slug(title)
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
    files = [
        path.removeprefix("build-source/logos/")
        for node in tree.get("tree", [])
        if (path := node.get("path", "")).startswith("build-source/logos/")
        and path.lower().endswith((".png", ".svg"))
    ]
    # One file per logo (unique_ids keeps the first): its .default variant, and SVG before PNG.
    files.sort(key=lambda f: (".default." not in f, not f.lower().endswith(".svg"), f))
    items = []
    for file in files:
        base = file.rsplit("/", 1)[-1].split(".")[0]
        items.append(
            {
                "id": base,
                "name": slugify_title(base),
                "url": f"https://raw.githubusercontent.com/picons/picons/master/build-source/logos/{file}",
            }
        )
    items.sort(key=lambda x: x["name"].lower())
    return items


def build_home_assistant() -> list[dict]:
    """Core brands and integrations only: the custom integrations' images are mostly noise."""
    tree = fetch_json("https://api.github.com/repos/home-assistant/brands/git/trees/master?recursive=1")
    known = fetch_json(
        "https://raw.githubusercontent.com/home-assistant/core/dev/homeassistant/generated/integrations.json"
    )["integration"]
    names = {domain: entry["name"] for domain, entry in known.items() if entry.get("name")}
    for entry in known.values():
        for domain, integration in entry.get("integrations", {}).items():
            if integration.get("name"):
                names.setdefault(domain, integration["name"])
    domains = {
        match[1]
        for node in tree.get("tree", [])
        if (match := re.fullmatch(r"core_(?:brands|integrations)/([^/]+)/icon\.png", node.get("path", "")))
    }
    # A domain without a name is mostly a part of Home Assistant itself or was removed from it. A few are
    # current integrations listed under translated_name only, such as nextbus: left out, no use on a remote.
    items = [
        {
            "id": domain,
            "name": names[domain],
            "url": f"https://brands.home-assistant.io/{domain}/icon.png",
        }
        for domain in domains
        if domain in names
    ]
    items.sort(key=lambda x: (x["name"].lower(), x["id"]))
    return items


def build_dashboard_icons() -> list[dict]:
    # metadata.json's aliases are left out: many are kinds ("Streaming Service"), not names.
    data = fetch_json("https://raw.githubusercontent.com/homarr-labs/dashboard-icons/main/metadata.json")
    items = []
    for slug, entry in data.items():
        ext = "svg" if entry.get("base") == "svg" else "png"
        items.append(
            {
                "id": slug,
                "name": slugify_title(slug),
                "url": f"https://cdn.jsdelivr.net/gh/homarr-labs/dashboard-icons/{ext}/{slug}.{ext}",
            }
        )
    items.sort(key=lambda x: x["id"])
    return items


def read_extra() -> list[dict]:
    """extra.json is written by hand and served as it is: only checked and counted here."""
    items = json.loads((ROOT / "extra.json").read_text(encoding="utf-8"))
    ids = [item["id"] for item in items]
    if len(set(ids)) != len(ids):
        raise ValueError("extra.json: duplicate id")
    if any(not item["name"] or not item["url"].startswith("https://") for item in items):
        raise ValueError("extra.json: every entry needs a name and an https url")
    return items


def write_json(name: str, data) -> None:
    out = ROOT / name
    out.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(f"wrote {out.name}: {out.stat().st_size} bytes")


def main() -> int:
    # Not caught: a mistake in the hand-written list must fail the build, before anything is written.
    extra = read_extra()
    if "--check-extra" in sys.argv[1:]:
        print(f"[ok] extra: {len(extra)} items")
        return 0

    now = dt.datetime.now(dt.timezone.utc)
    sources = {}

    for key, builder, out_name, license_name, attr_url in [
        ("simple-icons", build_simple_icons, "simple-icons.json", "CC0-1.0", "https://github.com/simple-icons/simple-icons"),
        ("tv-logos", build_tv_logos, "tv-logos.json", "Upstream trademarks", "https://github.com/tv-logo/tv-logos"),
        ("picons", build_picons_snp, "picons-snp.json", "Upstream trademarks", "https://github.com/picons/picons"),
        ("home-assistant", build_home_assistant, "home-assistant.json", "Upstream trademarks", "https://github.com/home-assistant/brands"),
        ("dashboard-icons", build_dashboard_icons, "dashboard-icons.json", "Apache-2.0", "https://github.com/homarr-labs/dashboard-icons"),
        ("extra", lambda: extra, "extra.json", "Upstream trademarks", "https://github.com/Harmony-NG/icon-catalog"),
    ]:
        try:
            items = unique_ids(builder())
            if key != "extra":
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
