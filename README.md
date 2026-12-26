# Harmony-NG Icon Catalog

Static JSON indexes used by the opt-in online icon search in Harmony-NG's web UI (`/app/`).

No third-party logos or trademarked images are stored in this repository. The indexes list names; `manifest.json`
gives each source's address pattern (`urlPattern`), which the app fills in with an entry's `{id}` or `{file}`. Only
`extra.json` has full addresses. Users fetch only the individual icons they choose in their browser.

## Sources

| Index | Source | Notes |
| --- | --- | --- |
| `simple-icons.json` | [simple-icons/simple-icons](https://github.com/simple-icons/simple-icons) | Brand & device SVGs with brand hex colours (CC0-1.0 code; trademarks belong to owners) |
| `tv-logos.json` | [tv-logo/tv-logos](https://github.com/tv-logo/tv-logos) | Country-organized TV & streaming channel PNGs |
| `picons-snp.json` | [picons/picons](https://github.com/picons/picons) | Individual SNP service-name logos (PNG/SVG) |
| `home-assistant.json` | [home-assistant/brands](https://github.com/home-assistant/brands) | Brands and core integrations (PNG); no open licence, so linked only |
| `dashboard-icons.json` | [homarr-labs/dashboard-icons](https://github.com/homarr-labs/dashboard-icons) | Apps, services and consoles (PNG, Apache-2.0) |
| `extra.json` | Wikimedia Commons, Home Assistant brands | Written by hand: audio, video and provider brands the other sources lack |

To add a brand no source has, add it to `extra.json`: `id`, `name`, a direct `https` image address (one that does not
redirect, and that allows cross-origin reads) and, when useful, `aliases`. The app prefers these entries.
Check the file with `python3 scripts/build_indexes.py --check-extra`, which needs no network; pull requests run it too.

`manifest.json` lists the current build version, timestamp, counts, and attribution links.

## Rebuilding

Indexes are rebuilt weekly by `.github/workflows/build-catalog.yml` and can also be generated locally:

```sh
python3 scripts/build_indexes.py
```

## Trademarks & Licensing

All brand names, logos, and trademarks remain the property of their respective owners. This repository provides metadata indexes only.
