#!/usr/bin/env python3
"""Build Ganjoor-LetterPrecedenceAnalysis: python3 build.py --output-dir dist."""

from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

from analyze import DEFAULT_RESULTS_DIR, FEATURED_POETS, FONT_FILES, POET_NAMES, catalog_entry, render_analysis

PROJECT_DIR = Path(__file__).resolve().parent
SITE_ASSETS = (*FONT_FILES, "OFL.txt", "Sora-OFL.txt", "Ubuntu-UFL.txt", "theme.css")


def featured_catalog(catalog: dict) -> dict:
    """Offer the whole corpus and ten poets with Latin display names."""
    available = {scope["poet_slug"]: scope for scope in catalog["scopes"]}
    scopes = [{**available[None], "scope_name": "All"}] if None in available else []
    scopes.extend({**available[slug], "scope_name": POET_NAMES[slug]} for slug in FEATURED_POETS if slug in available)
    return {**catalog, "scopes": scopes}


def build_site(results_dir: Path = DEFAULT_RESULTS_DIR, output_dir: Path = PROJECT_DIR / "dist") -> Path:
    if output_dir.is_symlink():
        raise ValueError("The build destination must not be a symlink")
    results_dir = results_dir.resolve()
    output_dir = output_dir.resolve()
    if output_dir == PROJECT_DIR or output_dir in PROJECT_DIR.parents or output_dir == results_dir or output_dir in results_dir.parents or results_dir in output_dir.parents:
        raise ValueError("The build destination must be separate from the project root and source results")
    if output_dir.exists() and (not output_dir.is_dir() or output_dir.is_symlink()):
        raise ValueError("The build destination must be a directory, not a file or symlink")
    if output_dir.exists() and any(output_dir.iterdir()) and not (output_dir / ".nojekyll").is_file():
        raise ValueError("Choose an empty destination or a previous site build")

    analyses: dict[str | None, dict] = {}
    for slug in (None, *FEATURED_POETS):
        path = results_dir / "analysis.json" if slug is None else results_dir / "poets" / slug / "analysis.json"
        analysis = json.loads(path.read_text(encoding="utf-8"))
        if analysis["summary"]["poet_slug"] != slug:
            raise ValueError(f"Incorrect poet scope in {path}")
        analyses[slug] = analysis
    assets = [PROJECT_DIR / "assets" / name for name in SITE_ASSETS]
    for asset in assets:
        if not asset.is_file():
            raise FileNotFoundError(f"Missing required asset: {asset}")
    if output_dir.exists():
        shutil.rmtree(output_dir)
    (output_dir / "graphs").mkdir(parents=True)
    (output_dir / "data").mkdir()
    (output_dir / "assets").mkdir()
    (output_dir / ".nojekyll").touch()
    shutil.copyfile(PROJECT_DIR / "index.html", output_dir / "index.html")
    for asset in assets:
        shutil.copyfile(asset, output_dir / "assets" / asset.name)
    for slug, analysis in analyses.items():
        render_analysis(analysis, output_dir / "graphs" / f"{slug or 'all'}.svg", compact=True, font_url_prefix="../assets/")
        render_analysis(analysis, output_dir / "graphs" / f"{slug or 'all'}-absolute.svg", compact=True, font_url_prefix="../assets/", metric="absolute")
    catalog = featured_catalog({
        "schema_version": 1,
        "snapshot_date": analyses[None]["summary"].get("manifest_generated_at_utc"),
        "scopes": [catalog_entry(analysis) for analysis in analyses.values()],
    })
    (output_dir / "data" / "catalog.json").write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return output_dir


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--output-dir", type=Path, default=PROJECT_DIR / "dist")
    args = parser.parse_args()
    try:
        destination = build_site(args.results_dir, args.output_dir)
    except (OSError, ValueError, KeyError) as error:
        parser.error(str(error))
    print(f"Built All and ten poet graphs in {destination}")
    print(f"Preview: python3 -m http.server 8000 --directory {destination}")


if __name__ == "__main__":
    main()
