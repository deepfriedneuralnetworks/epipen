#!/usr/bin/env python3
"""Build the report's data-derived figures from the committed live ledger."""

from __future__ import annotations

import argparse
import html
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
LEDGER = ROOT / "demo" / "live-results.json"
OUTPUT = Path(__file__).with_name("w3-context-contrast.svg")

SCENARIOS = (
    ("s1-correlated-independence", "S1", "Correlated evidence", "Null"),
    ("s2-omitted-undercutter", "S2", "Omitted undercutter", "Weak signal"),
    ("s3-transport-bridge-memory", "S3", "Existing equivalent claim", "Strong contrast"),
)

ARMS = (
    ("ordinary-live", "Ordinary review"),
    ("context-ablation", "No KB memory"),
    ("epr-live", "EPR + KB memory"),
)


def read_counts() -> dict[str, dict[str, int]]:
    payload = json.loads(LEDGER.read_text())
    matrices = {
        row["case_id"]: row
        for row in payload["matrix_status"]
        if row["case_id"] in {scenario[0] for scenario in SCENARIOS}
    }
    expected = {scenario[0] for scenario in SCENARIOS}
    if set(matrices) != expected:
        raise ValueError("the committed ledger must contain exactly the three W3 matrices")

    counts: dict[str, dict[str, int]] = {}
    for case_id, _short, _label, _reading in SCENARIOS:
        matrix = matrices[case_id]
        if not matrix["complete"] or matrix["effort_tier"] != "thorough":
            raise ValueError(f"{case_id} is not a complete Thorough matrix")
        observations = matrix["interpretation"]["arm_observations"]
        counts[case_id] = {}
        for method, _arm_label in ARMS:
            denominator = matrix["arm_counts"][method]
            numerator = observations[method]["caught_count"]
            if denominator != 3 or not 0 <= numerator <= denominator:
                raise ValueError(f"unexpected W3 count for {case_id}/{method}")
            counts[case_id][method] = numerator
    return counts


def build_svg(counts: dict[str, dict[str, int]]) -> str:
    width, height = 900, 510
    left, top = 240, 158
    col_width, row_height = 215, 96
    dot_gap, dot_radius = 27, 8

    description = "; ".join(
        f"{short} "
        + ", ".join(
            f"{label} {counts[case_id][method]} of 3"
            for method, label in ARMS
        )
        for case_id, short, _label, _reading in SCENARIOS
    )

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        '<title id="title">Precommitted target catches in the matched-input Thorough KB-context study</title>',
        f'<desc id="desc">{html.escape(description)}. Each cell contains three run dots.</desc>',
        "<style>",
        "  text { font-family: Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif; fill: #172033; }",
        "  .title { font-size: 25px; font-weight: 600; }",
        "  .subtitle, .note { font-size: 15px; fill: #536076; }",
        "  .arm { font-size: 16px; font-weight: 600; }",
        "  .scenario { font-size: 17px; font-weight: 600; }",
        "  .detail { font-size: 15px; fill: #536076; }",
        "  .value { font-size: 17px; font-weight: 600; }",
        "  .rule { stroke: #d7dce5; stroke-width: 1; }",
        "  .miss { fill: transparent; stroke: #8b95a7; stroke-width: 2; }",
        "  .catch { fill: #2563eb; stroke: #2563eb; stroke-width: 2; }",
        "  .catch-ring { fill: transparent; stroke: #172033; stroke-width: 1; }",
        "  @media (prefers-color-scheme: dark) {",
        "    text { fill: #edf2f7; }",
        "    .subtitle, .note, .detail { fill: #aeb8c7; }",
        "    .rule { stroke: #465166; }",
        "    .miss { stroke: #9aa6b8; }",
        "    .catch { fill: #60a5fa; stroke: #60a5fa; }",
        "    .catch-ring { stroke: #edf2f7; }",
        "  }",
        "</style>",
        '<text class="title" x="24" y="34">Target catches in the KB-context study</text>',
        '<text class="subtitle" x="24" y="59">Three constructed scenarios · Thorough effort · one configured model · each dot is one eligible run</text>',
        '<circle class="catch" cx="26" cy="91" r="7"/><text class="note" x="42" y="96">target caught</text>',
        '<circle class="miss" cx="149" cy="91" r="7"/><text class="note" x="165" y="96">target not caught</text>',
    ]

    for column, (_method, arm_label) in enumerate(ARMS):
        x = left + column * col_width + col_width / 2
        out.append(f'<text class="arm" x="{x:.1f}" y="128" text-anchor="middle">{html.escape(arm_label)}</text>')

    for row, (case_id, short, scenario_label, reading) in enumerate(SCENARIOS):
        y = top + row * row_height
        out.append(
            f'<line class="rule" x1="24" y1="{y - 24}" '
            f'x2="{width - 24}" y2="{y - 24}"/>'
        )
        out.append(f'<text class="scenario" x="24" y="{y + 1}">{short} · {html.escape(scenario_label)}</text>')
        out.append(f'<text class="detail" x="24" y="{y + 23}">{html.escape(reading)}</text>')
        for column, (method, _arm_label) in enumerate(ARMS):
            caught = counts[case_id][method]
            center = left + column * col_width + col_width / 2
            first_dot = center - dot_gap
            for dot in range(3):
                x = first_dot + dot * dot_gap
                css_class = "catch" if dot < caught else "miss"
                out.append(f'<circle class="{css_class}" cx="{x:.1f}" cy="{y}" r="{dot_radius}"/>')
                if dot < caught:
                    out.append(f'<circle class="catch-ring" cx="{x:.1f}" cy="{y}" r="{dot_radius + 3}"/>')
            out.append(f'<text class="value" x="{center:.1f}" y="{y + 33}" text-anchor="middle">{caught}/3</text>')

    out.extend(
        [
            f'<line class="rule" x1="24" y1="422" x2="{width - 24}" y2="422"/>',
            '<text class="note" x="24" y="452">S2 and S3 catches in the EPR arm were grounded through full_context.</text>',
            '<text class="note" x="24" y="476">Fixed-fixture counts, not effect sizes or a general causal-uplift estimate.</text>',
            "</svg>",
            "",
        ]
    )
    return "\n".join(out)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--check",
        action="store_true",
        help="fail if the committed SVG differs from the ledger-derived figure",
    )
    args = parser.parse_args()
    rendered = build_svg(read_counts())
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_text() != rendered:
            raise SystemExit(f"stale report figure: run {Path(__file__).relative_to(ROOT)}")
        return 0
    OUTPUT.write_text(rendered)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
