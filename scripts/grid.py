#!/usr/bin/env python3
"""由基线推导网格：先定行距，再让页边距吸收余数，使每一行模块都是基线的整数倍。

例：
  grid.py A0 --cols 4 --rows 4 --baseline 36 --gutter 1
  grid.py 1080x1350px --cols 6 --rows 8 --baseline 15 --svg overlay.svg
  grid.py 1440x900px --cols 12 --rows 6 --baseline 8 --gutter 3 --css
尺寸：A0–A6、B0–B6、Letter、Tabloid，或 宽x高 加单位 mm / in / pt / px。加 --landscape 横放。
--gutter 是栏间距等于几行基线。印刷尺寸以 pt 输出，屏幕尺寸以 px 输出。
"""
import argparse
import json
import re
import sys
from pathlib import Path

PT = {"mm": 72 / 25.4, "in": 72.0, "pt": 1.0, "px": 1.0}
NAMED = {"A0": (841, 1189), "A1": (594, 841), "A2": (420, 594), "A3": (297, 420), "A4": (210, 297),
         "A5": (148, 210), "A6": (105, 148), "B0": (1000, 1414), "B1": (707, 1000), "B2": (500, 707),
         "B3": (353, 500), "B4": (250, 353), "B5": (176, 250), "B6": (125, 176),
         "LETTER": (215.9, 279.4), "TABLOID": (279.4, 431.8)}


def parse_size(text, landscape=False):
    if text.upper() in NAMED:
        w, h = (x * PT["mm"] for x in NAMED[text.upper()])
        unit = "pt"
    else:
        m = re.fullmatch(r"([\d.]+)\s*[x×]\s*([\d.]+)\s*(mm|in|pt|px)", text.strip(), re.I)
        if not m:
            raise ValueError(f"看不懂尺寸 {text!r}，请写成 A2 或 1080x1350px")
        u = m[3].lower()
        w, h, unit = float(m[1]) * PT[u], float(m[2]) * PT[u], "px" if u == "px" else "pt"
    if landscape and h > w:
        w, h = h, w
    return w, h, unit


def compute(w, h, cols, rows, baseline, gutter=1, margin_min=None):
    """返回网格。margin_min 默认一行基线；页边距四边相等。"""
    if min(cols, rows, gutter) < 1 or baseline <= 0:
        raise ValueError("栏数、行数、栏间距至少为 1，基线要大于 0")
    low = baseline if margin_min is None else margin_min
    n = int((h - 2 * low) / baseline + 1e-9)
    while n > 0 and (n - (rows - 1) * gutter) % rows:
        n -= 1
    lines = (n - (rows - 1) * gutter) // rows
    margin, g = (h - n * baseline) / 2, gutter * baseline
    col = (w - 2 * margin - (cols - 1) * g) / cols
    if lines < 1 or col <= 0:
        raise ValueError("放不下：减少栏数或行数，或把基线改小")
    r = lines * baseline
    return {"width": w, "height": h, "baseline": baseline, "gutter": g, "margin": margin,
            "lines_total": n, "lines_per_row": lines, "column": col, "row": r,
            "x": [margin + i * (col + g) for i in range(cols)],
            "y": [margin + i * (r + g) for i in range(rows)]}


def to_svg(g, baselines=False, color="#E5006D"):
    W, H, m = g["width"], g["height"], g["margin"]
    s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.3f} {H:.3f}" fill="none" stroke="{color}" stroke-width="{W / 1000:.3f}">']
    if baselines:
        s += [f'<path opacity=".3" d="M{m:.3f} {m + i * g["baseline"]:.3f}H{W - m:.3f}"/>' for i in range(g["lines_total"] + 1)]
    s += [f'<rect x="{x:.3f}" y="{y:.3f}" width="{g["column"]:.3f}" height="{g["row"]:.3f}"/>' for x in g["x"] for y in g["y"]]
    return "\n".join(s + ["</svg>"]) + "\n"


def to_css(g):
    return (f':root {{\n  --line: {g["baseline"]:g}px;\n  --gutter: {g["gutter"]:g}px;\n  --margin: {g["margin"]:.3f}px;\n}}\n'
            f'.grid {{\n  display: grid;\n  padding: var(--margin);\n  gap: var(--gutter);\n'
            f'  grid-template-columns: repeat({len(g["x"])}, minmax(0, 1fr));\n'
            f'  grid-auto-rows: calc(var(--line) * {g["lines_per_row"]});\n  line-height: var(--line);\n}}\n')


def main(argv=None):
    p = argparse.ArgumentParser(description="由基线推导网格")
    p.add_argument("size")
    p.add_argument("--cols", type=int, default=4)
    p.add_argument("--rows", type=int, default=4)
    p.add_argument("--baseline", type=float, required=True)
    p.add_argument("--gutter", type=int, default=1, help="等于几行基线")
    p.add_argument("--margin-min", type=float, help="页边距下限，默认一行基线")
    p.add_argument("--landscape", action="store_true")
    p.add_argument("--svg", help="把网格线存成 SVG，叠在成稿上检查")
    p.add_argument("--baselines", action="store_true", help="SVG 里同时画基线")
    p.add_argument("--css", action="store_true")
    p.add_argument("--json", action="store_true")
    a = p.parse_args(argv)
    try:
        w, h, unit = parse_size(a.size, a.landscape)
        g = compute(w, h, a.cols, a.rows, a.baseline, a.gutter, a.margin_min)
    except ValueError as e:
        print(f"输入有误：{e}", file=sys.stderr)
        return 2
    if a.svg:
        Path(a.svg).write_text(to_svg(g, a.baselines), encoding="utf-8")
    if a.json:
        print(json.dumps({**g, "unit": unit}, indent=1))
    elif a.css:
        print(to_css(g), end="")
    else:
        print(f"版面 {w:.3f} × {h:.3f} {unit}；{a.cols} 栏 × {a.rows} 行")
        print(f"页边距 {g['margin']:.3f}，栏宽 {g['column']:.3f}，栏间距 {g['gutter']:g}")
        print(f"行高 {g['row']:g}，即每格 {g['lines_per_row']} 行；版心共 {g['lines_total']} 行，基线 {a.baseline:g}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
