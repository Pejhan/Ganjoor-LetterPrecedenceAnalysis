#!/usr/bin/env python3
"""Ganjoor-LetterPrecedenceAnalysis: count adjacent Persian letters in a local export."""

from __future__ import annotations

import argparse
import base64
import html
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Iterable


PROJECT_TITLE = "Ganjoor-LetterPrecedenceAnalysis"
ALPHABET = list("ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهی")
ALPHABET_INDEX = {letter: index for index, letter in enumerate(ALPHABET)}
TRANSLATION = str.maketrans({
    "ي": "ی", "ى": "ی", "ك": "ک", "آ": "ا", "أ": "ا", "إ": "ا", "ٱ": "ا",
    "ۀ": "ه", "ة": "ه", "ؤ": "و", "ئ": "ی", "ء": "", "ـ": "", "\u200c": "", "\u200d": "",
})
DIACRITICS = re.compile("[\\u064b-\\u065f\\u0670\\u06d6-\\u06ed]")
WORD = re.compile(f"[{''.join(ALPHABET)}]+")
EDGE_WIDTHS = (2, 4, 6, 8, 10)
FIXED_EDGE_COLOR = "#147a72"
FONT_FILES = ("Sora-Medium.ttf", "Ubuntu-Regular.ttf", "Ubuntu-Bold.ttf", "Vazirmatn-Regular.ttf", "Vazirmatn-SemiBold.ttf")
FEATURED_POETS = (
    "hafez", "saadi", "moulavi", "ferdousi", "khayyam",
    "nezami", "attar", "sanaee", "naserkhosro", "parvin",
)
POET_NAMES = {
    "hafez": "Hafez", "saadi": "Saadi", "moulavi": "Rumi", "ferdousi": "Ferdowsi",
    "khayyam": "Khayyam", "nezami": "Nezami", "attar": "Attar", "sanaee": "Sanai",
    "naserkhosro": "Naser Khosrow", "parvin": "Parvin Etesami",
}
DEFAULT_RESULTS_DIR = Path(__file__).resolve().parent / "results" / "ganjoor-2026-11-20"


def strength_band(value: float, minimum: float, maximum: float) -> int:
    """Map the displayed metric range to five equal intervals."""
    if maximum <= minimum:
        return 2
    relative = (value - minimum) / (maximum - minimum)
    return max(0, min(4, math.floor(relative * 5)))


def vazirmatn_css(font_url_prefix: str | None = None) -> str:
    """Embed the shared theme, or reference it from a static graph."""
    font_dir = Path(__file__).with_name("assets")
    if font_url_prefix is not None:
        return f'@import url("{font_url_prefix}theme.css");'
    css = (font_dir / "theme.css").read_text(encoding="utf-8")
    for filename in FONT_FILES:
        encoded = base64.b64encode((font_dir / filename).read_bytes()).decode("ascii")
        css = css.replace(f"url('{filename}')", f'url("data:font/ttf;base64,{encoded}")')
    return css


def normalized_words(text: str) -> list[str]:
    """Return normalized Persian words, keeping ordinary word boundaries intact."""
    text = DIACRITICS.sub("", text.translate(TRANSLATION))
    return WORD.findall(text)


def read_json_object(path: Path, *, optional: bool = False) -> dict:
    """Read an object, retaining the input path in validation errors."""
    try:
        with path.open(encoding="utf-8") as handle:
            value = json.load(handle)
    except FileNotFoundError as error:
        if optional:
            return {}
        raise ValueError(f"Cannot read {path}: {error}") from error
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise ValueError(f"Cannot read {path}: {error}") from error
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return value


def verse_texts(path: Path) -> Iterable[str]:
    poem = read_json_object(path)
    if "Verses" not in poem and path.name in {"poet.json", "_cat.json"}:
        return
    verses = poem.get("Verses")
    if not isinstance(verses, list):
        raise ValueError(f"Expected a Verses list in {path}")
    for index, verse in enumerate(verses, 1):
        if not isinstance(verse, dict) or not isinstance(verse.get("Text"), str):
            raise ValueError(f"Expected a Text string in verse {index} of {path}")
        yield verse["Text"]


def poem_files(data_dir: Path, poet: str | None) -> Iterable[Path]:
    roots = [data_dir / "poets" / poet] if poet else [data_dir / "poets"]
    for root in roots:
        if not root.is_dir():
            raise FileNotFoundError(f"Poem data directory not found: {root}")
        yield from root.rglob("*.json")


def cycles(edges: dict[str, str]) -> list[list[str]]:
    found: list[list[str]] = []
    finished: set[str] = set()
    for start in ALPHABET:
        if start in finished or start not in edges:
            continue
        path: list[str] = []
        positions: dict[str, int] = {}
        node = start
        while node in edges and node not in finished and node not in positions:
            positions[node] = len(path)
            path.append(node)
            node = edges[node]
        if node in positions:
            found.append(path[positions[node]:])
        finished.update(path)
    return found


def make_svg(
    output_path: Path | None,
    counts: list[list[int]],
    totals: list[int],
    edges: dict[str, str],
    top_words: dict[str, list[tuple[str, int]]],
    snapshot_date: str | None,
    verses_read: int,
    scope_name: str | None = None,
    compact: bool = False,
    font_url_prefix: str | None = None,
    metric: str = "relative",
) -> str:
    """Draw cycles on a central orbit, with incoming trees in separate sectors."""
    if metric not in {"relative", "absolute"}:
        raise ValueError(f"Unknown relation metric: {metric}")
    width = height = 1800
    cx, cy = 900, 920
    cycle_groups = cycles(edges)
    cycle_nodes = {letter for cycle in cycle_groups for letter in cycle}
    graph_nodes = set(edges) | set(edges.values())
    terminal_nodes = graph_nodes - set(edges)
    root_nodes = cycle_nodes | terminal_nodes
    central_cycle = {"د", "ر", "ا", "ن"}
    has_central_cycle = cycle_nodes == central_cycle and not terminal_nodes and all(
        edges.get(source) == target for source, target in {"د": "ر", "ر": "ا", "ا": "ن", "ن": "د"}.items()
    )
    if has_central_cycle:
        # The letters themselves sit on the orbit. Gaps around them keep both
        # the circular arrows and the incoming branches clear of the glyphs.
        cycle_order = ["د", "ن", "ا", "ر"]
        cycle_angles = {
            "د": -math.pi / 2,
            "ن": 0,
            "ا": math.pi / 2,
            "ر": math.pi,
        }
        # Give ا more space for its thirteen direct children. Sectors remain
        # contiguous, so branches cannot interleave around the central cycle.
        root_sectors = {
            "د": (math.radians(225), math.radians(315)),
            "ن": (math.radians(315), math.radians(395)),
            "ا": (math.radians(395), math.radians(515)),
            "ر": (math.radians(515), math.radians(585)),
        }
    else:
        cycle_order = [letter for cycle in cycle_groups for letter in cycle] + sorted(terminal_nodes, key=ALPHABET_INDEX.__getitem__)
        cycle_angles = {}
        root_sectors = {}
    children: dict[str, list[str]] = {letter: [] for letter in graph_nodes}
    for source, target in edges.items():
        if source not in cycle_nodes:
            children[target].append(source)
    for siblings in children.values():
        siblings.sort(key=ALPHABET_INDEX.__getitem__)

    def leaves_below(letter: str) -> list[str]:
        if not children[letter]:
            return [letter]
        return [leaf for child in children[letter] for leaf in leaves_below(child)]

    root_leaves = {root: [leaf for child in children[root] for leaf in leaves_below(child)] for root in cycle_order}
    node_angles: dict[str, float] = {}

    def assign_angles(letter: str) -> list[float]:
        if not children[letter]:
            return [node_angles[letter]]
        descendant_angles = [angle for child in children[letter] for angle in assign_angles(child)]
        node_angles[letter] = sum(descendant_angles) / len(descendant_angles)
        return descendant_angles

    active_roots = [root for root in cycle_order if root_leaves[root]]
    if has_central_cycle:
        for root in active_roots:
            leaves = root_leaves[root]
            start, end = root_sectors[root]
            span = end - start
            for index, leaf in enumerate(leaves):
                node_angles[leaf] = start + span * (index + 0.5) / len(leaves)
            for child in children[root]:
                assign_angles(child)
    elif cycle_order:
        min_sector = min(math.pi / 3, math.pi / (len(cycle_order) * 1.5))
        remaining = 2 * math.pi - min_sector * len(cycle_order)
        leaf_total = sum(max(len(root_leaves[root]), 1) for root in cycle_order)
        cursor = -math.pi
        for root in cycle_order:
            leaves = root_leaves[root]
            span = min_sector + remaining * max(len(leaves), 1) / leaf_total
            cycle_angles[root] = cursor + span / 2
            for index, leaf in enumerate(leaves):
                node_angles[leaf] = cursor + span * (index + 0.5) / len(leaves)
            for child in children[root]:
                assign_angles(child)
            cursor += span
    else:
        # This is only a fallback for incomplete input with no incoming trees.
        for index, letter in enumerate(edges):
            node_angles[letter] = -math.pi / 2 + 2 * math.pi * index / len(edges)

    positions: dict[str, tuple[float, float]] = {}
    for index, letter in enumerate(cycle_order):
        angle = cycle_angles.get(letter, math.pi / 2 + 2 * math.pi * index / max(len(cycle_order), 1))
        cycle_radius = 180 if len(cycle_order) > 1 else 0
        if has_central_cycle:
            cycle_radius = 200
        positions[letter] = (cx + cycle_radius * math.cos(angle), cy + cycle_radius * math.sin(angle))

    def depth_to_cycle(letter: str) -> int:
        depth = 0
        while letter not in root_nodes:
            letter = edges[letter]
            depth += 1
        return depth

    maximum_depth = max((depth_to_cycle(letter) for letter in graph_nodes), default=0)
    radial_step = 175 if has_central_cycle else min(175, 270 / max(maximum_depth - 1, 1))
    node_roots: dict[str, str] = {}
    first_radii = {root: {"ا": 555, "د": 380, "ن": 435, "ر": 420}.get(root, 330) if has_central_cycle else 330 for root in root_nodes}
    root_steps = {root: radial_step for root in root_nodes}
    radius_limits: dict[str, float] = {}
    for letter in graph_nodes - root_nodes:
        root = letter
        while root not in root_nodes:
            root = edges[root]
        node_roots[letter] = root
        depth = depth_to_cycle(letter)
        if depth <= 1:
            continue
        # A poet can have a much deeper tree than the whole corpus. Fit that
        # branch between the header and legend rather than clipping letters.
        cosine, sine = math.cos(node_angles[letter]), math.sin(node_angles[letter])
        radius_limit = min(
            820 / max(abs(cosine), 1e-9),
            (600 if sine >= 0 else 740) / max(abs(sine), 1e-9),
        )
        radius_limits[letter] = radius_limit
        # Move the first level inward before compressing a deep branch. A
        # fixed 555-unit first ring otherwise leaves too little space below ا.
        first_radii[root] = min(first_radii[root], max(340 if has_central_cycle else 330, radius_limit - 75 * (depth - 1)))
    for letter, radius_limit in radius_limits.items():
        root = node_roots[letter]
        depth = depth_to_cycle(letter)
        root_steps[root] = min(root_steps[root], max(0, (radius_limit - first_radii[root]) / (depth - 1)))
    for letter in graph_nodes:
        if letter in root_nodes:
            continue
        angle = node_angles[letter]
        root = node_roots[letter]
        # A larger first ring for the crowded ا branch leaves enough room
        # between letters, without pushing the deeper trees off the canvas.
        first_radius = first_radii[root]
        radius = first_radius + (depth_to_cycle(letter) - 1) * root_steps[root]
        positions[letter] = (cx + radius * math.cos(angle), cy + radius * math.sin(angle))

    def probability(source: str, target: str) -> float:
        return counts[ALPHABET_INDEX[source]][ALPHABET_INDEX[target]] / totals[ALPHABET_INDEX[source]]

    def relation_value(source: str, target: str) -> float | int:
        if metric == "absolute":
            return counts[ALPHABET_INDEX[source]][ALPHABET_INDEX[target]]
        return probability(source, target)

    def format_value(value: float | int) -> str:
        return f"{value:,}" if metric == "absolute" else f"{value:.0%}"

    values = [relation_value(source, target) for source, target in edges.items()]
    minimum = min(values, default=0)
    maximum = max(values, default=0)

    def edge_style(pct: float) -> tuple[int, str]:
        return EDGE_WIDTHS[strength_band(pct, minimum, maximum)], FIXED_EDGE_COLOR

    def arrow_size(stroke_width: int) -> int:
        return 2 * stroke_width + 4

    def arrow_extension(source: str, target: str) -> float:
        # Place the tip beyond the shaft's round cap so thick arrows still
        # have a sharp point. Shorten paths by the same amount near letters.
        stroke_width, _ = edge_style(relation_value(source, target))
        return arrow_size(stroke_width) - 3

    def trimmed_line(source: str, target: str, source_padding: float, target_padding: float) -> tuple[float, float, float, float, float, float]:
        x1, y1 = positions[source]
        x2, y2 = positions[target]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        ux, uy = dx / length, dy / length
        # Sparse poets can produce long, compact chains. Padding must never
        # consume the whole segment and reverse the visible arrow direction.
        padding_scale = min(1, max(length - 12, length / 2) / (source_padding + target_padding))
        source_padding *= padding_scale
        target_padding *= padding_scale
        return (
            x1 + ux * source_padding,
            y1 + uy * source_padding,
            x2 - ux * target_padding,
            y2 - uy * target_padding,
            ux,
            uy,
        )

    tooltip_cards: list[str] = []

    def edge_markup(
        source: str,
        target: str,
        path_data: str,
    ) -> str:
        """Use wide hover targets and put all tooltip cards above the graph."""
        pct = probability(source, target)
        pair_count = counts[ALPHABET_INDEX[source]][ALPHABET_INDEX[target]]
        value = relation_value(source, target)
        band = strength_band(value, minimum, maximum)
        stroke_width, stroke = edge_style(value)
        index = len(tooltip_cards)
        words = top_words.get(source, [])[:10]
        heading = f"{source} → {target} · " + (f"{pair_count:,}" if metric == "absolute" else f"{pct:.1%}")
        tooltip = html.escape("\n".join([
            heading + (" occurrences" if metric == "absolute" else ""), "Top words · pair occurrences",
            *(f"{rank}. {word} ({count:,})" for rank, (word, count) in enumerate(words, 1)),
        ]))
        card_height = 90 + 30 * max(len(words), 1)
        card = [
            f'<g id="tooltip-{index}" class="tooltip" visibility="hidden" aria-hidden="true" data-height="{card_height}" pointer-events="none">',
            f'<rect class="tooltip-surface" width="350" height="{card_height}" rx="10" stroke-width="1.5"/>',
            f'<text x="175" y="34" text-anchor="middle" direction="ltr" unicode-bidi="bidi-override" class="tooltip-heading">{html.escape(heading)}</text>',
            '<text x="22" y="65" class="tooltip-caption">Top words · pair occurrences</text>',
        ]
        for rank, (word, count) in enumerate(words, 1):
            y = 97 + (rank - 1) * 30
            card.extend([
                f'<text x="22" y="{y}" class="tooltip-caption">{rank}</text>',
                f'<text x="213" y="{y}" text-anchor="end" class="tooltip-word">{html.escape(word)}</text>',
                f'<text x="328" y="{y}" text-anchor="end" class="tooltip-count">{count:,}</text>',
            ])
        if not words:
            card.append('<text x="22" y="97" class="tooltip-caption">No word examples available</text>')
        card.append('</g>')
        tooltip_cards.append("".join(card))
        return (
            f'<g class="edge" tabindex="0" role="group" aria-label="{tooltip}" data-tooltip="tooltip-{index}" data-source="{source}" data-target="{target}" data-probability="{pct:.12f}" data-count="{pair_count}" data-value="{value}" data-band="{band+1}"><title>{tooltip}</title>'
            f'<path d="{path_data}" fill="none" stroke="transparent" stroke-width="22" pointer-events="stroke"/>'
            f'<path class="edge-line" d="{path_data}" fill="none" stroke="{stroke}" '
            f'stroke-width="{stroke_width}" stroke-linecap="round" marker-end="url(#edge-arrow-{ALPHABET_INDEX[source]})" pointer-events="none"/></g>'
        )

    snapshot = snapshot_date[:10] if snapshot_date else "local snapshot"
    font_css = vazirmatn_css(font_url_prefix)
    measure = "occurrence count" if metric == "absolute" else "probability"
    encoding_description = f"All arrows have the same teal color. Five equal bands of the displayed {measure} range control line thickness and arrowhead size, from thin for the lowest to thick for the highest {measure}."
    footer = f"Five equal {measure} bands control line and arrowhead size. Hover an arrow for its {measure} and top ten words."
    marker_definitions: list[str] = []

    def define_marker(marker_id: str, stroke_width: int, color: str) -> None:
        size = arrow_size(stroke_width)
        marker_definitions.append(
            f'<marker id="{marker_id}" markerWidth="{size}" markerHeight="{size}" refX="3" refY="{size/2}" orient="auto" markerUnits="userSpaceOnUse"><path class="marker-arrow" d="M0,0 L{size},{size/2} L0,{size} z" fill="{color}"/></marker>'
        )

    for source, target in edges.items():
        define_marker(f"edge-arrow-{ALPHABET_INDEX[source]}", *edge_style(relation_value(source, target)))
    view_box = f"0 0 {width} {height}"
    if compact:
        left = min([330, *(x - 50 for x, y in positions.values())])
        right = max([1470, *(x + 50 for x, y in positions.values())])
        top = min([1500, *(y - 60 for x, y in positions.values())])
        view_box = f"{left:.1f} {top:.1f} {right-left:.1f} {1670-top:.1f}"
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="{view_box}" style="width:100%;height:100%;display:block;overflow:hidden" role="group" aria-labelledby="title description" data-encoding="thickness" data-metric="{metric}">',
        f'<title id="title">{PROJECT_TITLE}</title>',
        f'<desc id="description">For each Persian letter, an arrow points to its most common next letter in the Ganjoor poetry corpus. {encoding_description}</desc>',
        f'<rect width="{width}" height="{height}" fill="transparent"/>',
        f'<style>{font_css}text{{font-family:var(--body-font)}}.title{{font-family:var(--heading-font);font-size:38px;font-weight:500;fill:var(--ink)}}.subtitle{{font-size:20px;fill:var(--muted)}}.node{{font-family:var(--persian-font);font-size:39px;fill:var(--ink)}}.cycle-node{{font-family:var(--persian-font);font-size:57px;font-weight:600;fill:var(--ink)}}.footer{{font-size:18px;fill:var(--muted)}}.edge{{cursor:help;outline:none}}.edge-line{{stroke:var(--accent)}}.marker-arrow,.legend-arrow{{fill:var(--accent)}}.edge:hover .edge-line,.edge:focus .edge-line{{filter:drop-shadow(0 0 4px var(--accent-soft))}}.tooltip-surface{{fill:var(--paper);stroke:var(--line)}}.tooltip-heading{{font-family:var(--persian-font);font-size:24px;font-weight:600;fill:var(--accent)}}.tooltip-word{{font-family:var(--persian-font);font-size:23px;fill:var(--ink)}}.tooltip-caption,.tooltip-count{{font-size:17px;fill:var(--muted)}}</style>',
        '<defs>' + ''.join(marker_definitions) + '</defs>',
    ]
    if not compact:
        parts.extend([
            f'<text class="title" x="900" y="75" text-anchor="middle">{PROJECT_TITLE}{html.escape(" · " + scope_name) if scope_name else ""}</text>',
            f'<text class="subtitle" x="900" y="112" text-anchor="middle">{verses_read:,} verse lines · {sum(totals):,} within-word letter pairs · data snapshot {html.escape(snapshot)}</text>',
        ])

    parts.append('<g id="letter-diagram">')
    cycle_edges = {(source, target) for source, target in edges.items() if source in cycle_nodes and target in cycle_nodes}
    for source, target in edges.items():
        if (source, target) in cycle_edges:
            continue
        # Spread arrow tips around crowded central letters as the heads grow.
        target_padding = max(42, 6 * len(children[target])) if target in cycle_nodes else 26
        padding = target_padding + arrow_extension(source, target)
        sx, sy, ex, ey, ux, uy = trimmed_line(source, target, 26, padding)
        parts.append(edge_markup(source, target, f"M {sx:.1f},{sy:.1f} L {ex:.1f},{ey:.1f}"))

    for source, target in edges.items():
        if (source, target) not in cycle_edges:
            continue
        if has_central_cycle:
            source_angle = cycle_angles[source]
            target_angle = cycle_angles[target]
            angle_delta = (target_angle - source_angle) % (2 * math.pi)
            if angle_delta > math.pi:
                angle_delta -= 2 * math.pi
            direction = 1 if angle_delta > 0 else -1
            source_angle += direction * 0.26
            target_angle -= direction * (0.26 + arrow_extension(source, target) / 200)
            ring_radius = 200
            sx = cx + ring_radius * math.cos(source_angle)
            sy = cy + ring_radius * math.sin(source_angle)
            ex = cx + ring_radius * math.cos(target_angle)
            ey = cy + ring_radius * math.sin(target_angle)
            sweep = 1 if angle_delta > 0 else 0
            parts.append(edge_markup(source, target, f"M {sx:.1f},{sy:.1f} A {ring_radius},{ring_radius} 0 0 {sweep} {ex:.1f},{ey:.1f}"))
            continue
        if source == target:
            x, y = positions[source]
            extra = arrow_extension(source, target)
            path = f"M {x-25:.1f},{y-22:.1f} C {x-110:.1f},{y-135:.1f} {x+110:.1f},{y-135:.1f} {x+25+extra:.1f},{y-22-extra:.1f}"
            parts.append(edge_markup(source, target, path))
            continue
        sx, sy, ex, ey, ux, uy = trimmed_line(source, target, 46, 46 + arrow_extension(source, target))
        dx, dy = ex - sx, ey - sy
        length = math.hypot(dx, dy)
        normal_x, normal_y = -dy / length, dx / length
        midpoint_x, midpoint_y = (sx + ex) / 2, (sy + ey) / 2
        if normal_x * (midpoint_x - cx) + normal_y * (midpoint_y - cy) < 0:
            normal_x, normal_y = -normal_x, -normal_y
        bend = 16
        c1x, c1y = sx + dx / 3 + normal_x * bend, sy + dy / 3 + normal_y * bend
        c2x, c2y = sx + 2 * dx / 3 + normal_x * bend, sy + 2 * dy / 3 + normal_y * bend
        parts.append(edge_markup(source, target, f"M {sx:.1f},{sy:.1f} C {c1x:.1f},{c1y:.1f} {c2x:.1f},{c2y:.1f} {ex:.1f},{ey:.1f}"))

    for letter in ALPHABET:
        if letter not in positions:
            continue
        x, y = positions[letter]
        class_name = "cycle-node" if letter in cycle_nodes else "node"
        parts.append(f'<text class="{class_name}" x="{x:.1f}" y="{y:.1f}" text-anchor="middle" dominant-baseline="central">{html.escape(letter)}</text>')
    parts.append('</g>')
    legend_id = "frequency-legend" if metric == "absolute" else "probability-legend"
    parts.append(f'<g id="{legend_id}" role="group" aria-label="Transition {measure} legend">')
    if values:
        start_width, end_width = (EDGE_WIDTHS[0], EDGE_WIDTHS[-1]) if maximum > minimum else (EDGE_WIDTHS[2], EDGE_WIDTHS[2])
        start_x, tip_x, y = 400, 1400, 1605
        head_size = arrow_size(end_width)
        head_x = tip_x - head_size
        # One filled shape keeps the gradually widening shaft joined to its
        # arrowhead, without gaps or overlapping line segments.
        arrow_path = (
            f"M {start_x},{y-start_width/2} L {head_x},{y-end_width/2} "
            f"L {head_x},{y-head_size/2} L {tip_x},{y} "
            f"L {head_x},{y+head_size/2} L {head_x},{y+end_width/2} "
            f"L {start_x},{y+start_width/2} Z"
        )
        parts.extend([
            f'<path class="legend-arrow" d="{arrow_path}" fill="{FIXED_EDGE_COLOR}"/>',
            f'<text class="footer" x="{start_x}" y="1645" text-anchor="start">{format_value(minimum)}</text>',
            f'<text class="footer" x="{tip_x}" y="1645" text-anchor="end">{format_value(maximum)}</text>',
        ])
    parts.append('</g>')
    if not compact:
        parts.extend([
            f'<text class="footer" x="900" y="1725" text-anchor="middle">{footer}</text>',
            '<text class="footer" x="900" y="1758" text-anchor="middle">Poetry text: Ganjoor and contributors · ganjoor.net</text>',
        ])
    parts.extend(tooltip_cards)
    if compact:
        # Rotate the geometry, then counter-rotate each letter so it stays
        # upright. The legend and tooltip cards live outside that group.
        rotated_positions = [(cx - (y - cy), cy + (x - cx), letter) for letter, (x, y) in positions.items()]
        left = min((x - (160 if edges.get(letter) == letter else 60) for x, y, letter in rotated_positions), default=330)
        right = max((x + (160 if edges.get(letter) == letter else 60) for x, y, letter in rotated_positions), default=1470)
        top = min((y - (160 if edges.get(letter) == letter else 60) for x, y, letter in rotated_positions), default=130)
        bottom = max((y + (160 if edges.get(letter) == letter else 60) for x, y, letter in rotated_positions), default=1500)
        scene_width = max(1140, right - left)
        center = (left + right) / 2
        rotated_box = [center - scene_width / 2, top, scene_width, bottom - top + 155]
        base_box = list(map(float, view_box.split()))
        base_name = "vertical" if base_box[2] / base_box[3] <= rotated_box[2] / rotated_box[3] else "horizontal"
        layouts = {
            base_name: {"box": base_box, "rotation": 0, "legend": [0, 0]},
            "horizontal" if base_name == "vertical" else "vertical": {
                "box": rotated_box, "rotation": 90, "legend": [center - 900, bottom + 90 - 1605],
            },
        }
        parts.append('<script><![CDATA[\nwindow.graphLayouts = ' + json.dumps(layouts) + f''';
window.setGraphLayout = function(name) {{
    const layout = window.graphLayouts[name];
    if (!layout || document.documentElement.dataset.layout === name) return;
    const diagram = document.getElementById('letter-diagram');
    diagram.setAttribute('transform', `rotate(${{layout.rotation}} {cx} {cy})`);
    for (const letter of diagram.querySelectorAll('.node,.cycle-node')) {{
        letter.setAttribute('transform', `rotate(${{-layout.rotation}} ${{letter.getAttribute('x')}} ${{letter.getAttribute('y')}})`);
    }}
    const legend = document.getElementById('{legend_id}');
    legend.setAttribute('transform', `translate(${{layout.legend.join(' ')}})`);
    document.documentElement.setAttribute('viewBox', layout.box.join(' '));
    document.documentElement.dataset.layout = name;
    document.querySelectorAll('.tooltip').forEach(card => card.setAttribute('visibility', 'hidden'));
}};
document.documentElement.dataset.layout = '{base_name}';
]]></script>''')
    parts.append('''<script><![CDATA[
const svg = document.documentElement;
const initialTheme = new URLSearchParams(location.search).get('theme');
if (initialTheme === 'light' || initialTheme === 'dark') svg.dataset.theme = initialTheme;
let activeCard = null;
function hideTooltip() {
    if (activeCard) activeCard.setAttribute('visibility', 'hidden');
    activeCard = null;
}
function showTooltip(edge, clientX, clientY) {
    hideTooltip();
    const card = document.getElementById(edge.dataset.tooltip);
    const point = svg.createSVGPoint();
    point.x = clientX;
    point.y = clientY;
    const matrix = svg.getScreenCTM();
    const local = point.matrixTransform(matrix.inverse());
    const bounds = svg.viewBox.baseVal;
    const scale = Math.min(Math.max(1, 0.7 / matrix.a), (bounds.width - 32) / 350, (bounds.height - 32) / Number(card.dataset.height));
    const width = 350 * scale;
    const height = Number(card.dataset.height) * scale;
    const right = bounds.x + bounds.width - 16;
    const bottom = bounds.y + bounds.height - 16;
    let x = local.x + 24;
    let y = local.y + 24;
    if (x + width > right) x = local.x - width - 24;
    if (y + height > bottom) y = local.y - height - 24;
    x = Math.max(bounds.x + 16, Math.min(x, right - width));
    y = Math.max(bounds.y + 16, Math.min(y, bottom - height));
    card.setAttribute('transform', `translate(${x},${y}) scale(${scale})`);
    card.setAttribute('visibility', 'visible');
    activeCard = card;
}
for (const edge of document.querySelectorAll('.edge')) {
    // Native titles remain available in viewers that disable SVG scripts.
    edge.querySelector('title').remove();
    edge.addEventListener('pointermove', event => showTooltip(edge, event.clientX, event.clientY));
    edge.addEventListener('pointerleave', hideTooltip);
    edge.addEventListener('focus', () => {
        const rect = edge.getBoundingClientRect();
        showTooltip(edge, rect.x + rect.width / 2, rect.y + rect.height / 2);
    });
    edge.addEventListener('blur', hideTooltip);
}
svg.addEventListener('keydown', event => { if (event.key === 'Escape') hideTooltip(); });
]]></script></svg>''')
    svg_text = "\n".join(parts)
    if output_path is not None:
        output_path.write_text(svg_text, encoding="utf-8")
    return svg_text


def read_manifest(data_dir: Path) -> dict:
    return read_json_object(data_dir / "manifest.json", optional=True)


def analyze_scope(data_dir: Path, poet: str | None = None, progress: bool = False, source_revision: str | None = None) -> dict:
    """Calculate transitions and top words using only this scope's verses."""
    counts = [[0 for _ in ALPHABET] for _ in ALPHABET]
    verses = poems = 0
    word_frequencies: Counter[str] = Counter()
    for file_index, path in enumerate(poem_files(data_dir, poet), 1):
        poem_seen = False
        for verse in verse_texts(path):
            verses += 1
            for word in normalized_words(verse):
                if len(word) >= 2:
                    poem_seen = True
                    word_frequencies[word] += 1
        poems += int(poem_seen)
        if progress and file_index % 5000 == 0:
            print(f"Reading {poet or 'all poets'}: {file_index:,} JSON files; {verses:,} verse lines", flush=True)
    # Weight each distinct word by its frequency. This gives the same pair
    # counts as processing every token, without rereading the corpus.
    for word, frequency in word_frequencies.items():
        for a, b in zip(word, word[1:]):
            counts[ALPHABET_INDEX[a]][ALPHABET_INDEX[b]] += frequency
    totals = [sum(row) for row in counts]
    edges = {letter: ALPHABET[row.index(max(row))] for letter, row in zip(ALPHABET, counts) if sum(row)}
    word_counts: dict[str, Counter[str]] = {source: Counter() for source in edges}
    for word, frequency in word_frequencies.items():
        for source, target in zip(word, word[1:]):
            if edges.get(source) == target:
                word_counts[source][word] += frequency
    top_words = {source: counter.most_common(10) for source, counter in word_counts.items()}
    manifest = read_manifest(data_dir)
    scope_name = "All poets"
    if poet:
        metadata = read_json_object(data_dir / "poets" / poet / "poet.json", optional=True)
        scope_name = metadata.get("Nickname") or metadata.get("Name") or poet
    summary = {
        "source": "Ganjoor public data export (ganjoor/ganjoor-data)",
        "source_repository": "https://github.com/ganjoor/ganjoor-data",
        "source_revision": source_revision,
        "manifest_generated_at_utc": manifest.get("GeneratedAtUtc"),
        "poet_slug": poet,
        "scope_name": scope_name,
        "poems_with_counted_pairs": poems,
        "verses_read": verses,
        "letter_pair_count": sum(totals),
        "alphabet": ALPHABET,
        "normalization": "Arabic yeh/kaf normalized to Persian; alef variants normalized to alef; diacritics removed; counts are within words and never cross word or verse boundaries.",
        "most_likely_next": {source: {"letter": target, "probability": counts[ALPHABET_INDEX[source]][ALPHABET_INDEX[target]] / totals[ALPHABET_INDEX[source]]} for source, target in edges.items()},
        "cycles": cycles(edges),
        "top_words_method": "For each selected source/target pair, count its occurrences inside each normalized word in this scope's verses, then retain the ten most frequent distinct words. Repeated occurrences of the pair inside a word count separately.",
    }
    return {"schema_version": 1, "summary": summary, "counts": counts, "totals": totals, "edges": edges, "top_words": top_words}


def save_analysis(output_dir: Path, analysis: dict) -> None:
    """Persist enough data to render/filter without the original corpus."""
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "analysis.json").write_text(json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def render_analysis(analysis: dict, output_path: Path | None = None, compact: bool = False, font_url_prefix: str | None = None, metric: str = "relative") -> str:
    summary = analysis["summary"]
    return make_svg(
        output_path, analysis["counts"], analysis["totals"], analysis["edges"], analysis["top_words"],
        summary.get("manifest_generated_at_utc"), summary["verses_read"],
        summary.get("scope_name") if summary.get("poet_slug") else None, compact, font_url_prefix, metric,
    )


def catalog_entry(analysis: dict) -> dict:
    summary = analysis["summary"]
    return {key: summary[key] for key in ("poet_slug", "scope_name", "verses_read", "poems_with_counted_pairs", "letter_pair_count")}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True, help="Root of a local ganjoor-data export")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--poet", choices=FEATURED_POETS, help="Prepare one of the ten featured poets")
    selection.add_argument("--featured-poets", "--all-poets", dest="featured_poets", action="store_true", help="Prepare All plus the ten featured poets (--all-poets is a legacy alias)")
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_RESULTS_DIR)
    parser.add_argument("--source-revision", help="Exact upstream commit used for this export; recorded in the results")
    args = parser.parse_args()
    data_dir = args.data_dir.expanduser().resolve()
    output_dir = args.output_dir.expanduser().resolve()
    scope_output_dir = output_dir / "poets" / args.poet if args.poet else output_dir
    try:
        analysis = analyze_scope(data_dir, args.poet, progress=True, source_revision=args.source_revision)
        save_analysis(scope_output_dir, analysis)
        if args.featured_poets:
            poet_dirs = [data_dir / "poets" / slug for slug in FEATURED_POETS if (data_dir / "poets" / slug).is_dir()]
            for index, poet_dir in enumerate(poet_dirs, 1):
                poet_analysis = analyze_scope(data_dir, poet_dir.name, progress=True, source_revision=args.source_revision)
                save_analysis(output_dir / "poets" / poet_dir.name, poet_analysis)
                print(f"Prepared poet {index}/{len(poet_dirs)}: {poet_dir.name}", flush=True)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    summary = analysis["summary"]
    print(f"Read {summary['verses_read']:,} verses across {summary['poems_with_counted_pairs']:,} poems; counted {summary['letter_pair_count']:,} adjacent-letter pairs.")
    print(f"Cycle(s): {'; '.join(' → '.join(cycle + [cycle[0]]) for cycle in summary['cycles']) or 'none'}")
    print(f"Wrote results to {scope_output_dir}")


if __name__ == "__main__":
    main()
