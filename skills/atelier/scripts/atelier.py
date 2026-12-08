#!/usr/bin/env python3
"""Atelier evidence tools: measured captures, design fingerprints, direction boards and comparison sheets.

Python 3.9+, standard library only. Playwright is needed only for commands that open a browser
(`capture`, `board`, `sheet`) and is imported when one of them runs.

    python scripts/atelier.py capture <url-or-file> --out review/pass1 [--compare review/pass0/evidence.json]
    python scripts/atelier.py report <measure-1440.json> [...] --out review/pass1   # JSON saved by another browser tool
    python scripts/atelier.py ledger check --project NAME (--evidence FILE | --ground HEX --ink HEX [--accent HEX] [--display F] [--body F])
    python scripts/atelier.py ledger add --project NAME --evidence FILE [--init]
    python scripts/atelier.py capture <url> --out review/pass2 --direction review/directions.json --references review/references/*/evidence.json
    python scripts/atelier.py survey <url> --out review/survey --routes /pricing /docs [--discover] [--direction review/directions.json]
    python scripts/atelier.py capture <url> --out review/pass2-dark --scheme dark [--dark-class dark] [--storage-state auth.json]
    python scripts/atelier.py infer review/survey --out review/inferred   # the contract the product already keeps
    python scripts/atelier.py dossier review   # writes review/dossier.html
    python scripts/atelier.py contrast "#141714" "#ff7a29" ["#6b726b" "#ffffff" ...]
    python scripts/atelier.py vision ok=#30a46c danger=#e5484d [...]
    python scripts/atelier.py board directions.json --out review/directions
    python scripts/atelier.py sheet a.png b.png --labels "Build,Reference" --out review/compare.png [--crop 900]

Everything reported is a fact about the rendered page or a clearly labelled heuristic. Nothing here
judges taste; the Direction Brief and the reviewer do that.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import difflib
import html
import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

HERE = Path(__file__).resolve().parent
MEASURE_JS = HERE / "measure.js"
DEFAULT_HEIGHTS = {1440: 900, 1280: 800, 1024: 768, 768: 1024, 390: 844, 375: 812}
DEFAULT_FONTS = {
    "inter", "roboto", "open sans", "arial", "helvetica", "helvetica neue", "system-ui", "-apple-system",
    "blinkmacsystemfont", "segoe ui", "poppins", "montserrat", "lato", "geist", "sans-serif", "ui-sans-serif",
}
# Generic families and fonts that ship with operating systems (never fetched as web fonts).
SYSTEM_FONTS = {
    "serif", "sans-serif", "monospace", "cursive", "system-ui", "ui-serif", "ui-sans-serif", "ui-monospace",
    "-apple-system", "blinkmacsystemfont", "segoe ui", "arial", "helvetica", "helvetica neue", "times new roman",
    "times", "georgia", "courier new", "menlo", "monaco", "sf pro text", "sf pro display", "sf mono", "verdana",
    "tahoma", "trebuchet ms", "consolas",
}
MAX_ROWS = 40
# User-agent defaults: a rendered colour equal to one of these was never styled.
UA_DEFAULTS = {"#0000ee": "default link blue", "#551a8b": "default visited purple"}
# Authored values often coincide with these; say so without claiming they were never styled.
UA_LOOKALIKES = {"#efefef": "button grey", "#e9e9ed": "button grey", "#767676": "input border"}  # findings table cap; the JSON keeps everything

RGB = Tuple[int, int, int]


# --------------------------------------------------------------------------- colour maths

def hex_to_rgb(value: str) -> RGB:
    v = value.strip().lstrip("#")
    if len(v) == 3:
        v = "".join(c * 2 for c in v)
    if not re.fullmatch(r"[0-9a-fA-F]{6}", v):
        raise ValueError(f"not a hex colour: {value!r}")
    return int(v[0:2], 16), int(v[2:4], 16), int(v[4:6], 16)


def rgb_to_hex(rgb: Sequence[int]) -> str:
    return "#" + "".join(f"{max(0, min(255, int(round(c)))):02x}" for c in rgb[:3])


def _lin(c: float) -> float:
    c /= 255
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def relative_luminance(rgb: Sequence[int]) -> float:
    r, g, b = (_lin(c) for c in rgb[:3])
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast_ratio(a: Sequence[int], b: Sequence[int]) -> float:
    la, lb = relative_luminance(a), relative_luminance(b)
    # Truncated, never rounded up: 4.496 must not pass as 4.5.
    return math.floor((max(la, lb) + 0.05) / (min(la, lb) + 0.05) * 100) / 100


def rgb_to_oklab(rgb: Sequence[int]) -> Tuple[float, float, float]:
    r, g, b = (_lin(c) for c in rgb[:3])
    l = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    m = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    s = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l, m, s = (math.copysign(abs(x) ** (1 / 3), x) for x in (l, m, s))
    return (0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s,
            1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s,
            0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s)


def oklch(rgb: Sequence[int]) -> Tuple[float, float, float]:
    """(lightness 0-1, chroma, hue degrees)."""
    L, a, b = rgb_to_oklab(rgb)
    return L, math.hypot(a, b), (math.degrees(math.atan2(b, a)) + 360) % 360


def delta_e(a: Sequence[int], b: Sequence[int]) -> float:
    """Euclidean distance in OKLab; about 0.02 is a just-noticeable difference."""
    return math.dist(rgb_to_oklab(a), rgb_to_oklab(b))


def oklch_text(hex_value: str) -> str:
    L, C, H = oklch(hex_to_rgb(hex_value))
    return f"oklch({L * 100:.0f}% {C:.3f} {H:.0f})"


def _enc(v: float) -> float:
    """Linear light 0-1 -> sRGB 0-255 (clamped)."""
    v = min(1.0, max(0.0, v))
    return 255 * (12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055)


def oklab_to_linear(L: float, a: float, b: float) -> Tuple[float, float, float]:
    """OKLab -> linear sRGB; components fall outside 0-1 when the colour is out of gamut."""
    l_ = L + 0.3963377774 * a + 0.2158037573 * b
    m_ = L - 0.1055613458 * a - 0.0638541728 * b
    s_ = L - 0.0894841775 * a - 1.2914855480 * b
    l, m, s = l_ ** 3, m_ ** 3, s_ ** 3
    return (4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
            -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
            -0.0041960863 * l - 0.7034186147 * m + 1.7076147010 * s)


def oklch_to_hex(L: float, C: float, H: float) -> str:
    """The sRGB colour at this lightness and hue; chroma is reduced only as far as the gamut requires."""
    h = math.radians(H)

    def lin(c: float) -> Tuple[float, float, float]:
        return oklab_to_linear(L, c * math.cos(h), c * math.sin(h))

    def fits(v: Sequence[float]) -> bool:
        return all(-1e-4 <= x <= 1 + 1e-4 for x in v)

    if not fits(lin(C)):
        lo, hi = 0.0, C
        for _ in range(24):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if fits(lin(mid)) else (lo, mid)
        C = lo
    return rgb_to_hex([_enc(x) for x in lin(C)])


def nearest_passing(fg: str, bg: str, need: float) -> Optional[Tuple[str, float]]:
    """The colour closest to fg in lightness (hue and chroma kept where the gamut allows) that meets `need` on bg."""
    L, C, H = oklch(hex_to_rgb(fg))
    bg_rgb = hex_to_rgb(bg)
    best: Optional[Tuple[str, float, int]] = None
    for direction in (-1, 1):
        for step in range(1, 1001):
            if best and step >= best[2]:
                break
            lightness = L + direction * step / 1000
            if not 0 <= lightness <= 1:
                break
            cand = oklch_to_hex(lightness, C, H)
            ratio = contrast_ratio(hex_to_rgb(cand), bg_rgb)
            if ratio >= need:
                best = (cand, ratio, step)
                break
    return (best[0], best[1]) if best else None


def contrast_fix(fg: str, bg: str, need: float, tokens: Optional[Dict[str, Sequence[int]]] = None) -> str:
    """'nearest passing #5c635c (4.53:1); or token --ink-2 #3d423d (8.1:1)'; empty when nothing passes."""
    parts = []
    near = nearest_passing(fg, bg, need)
    if near:
        parts.append(f"nearest passing {near[0]} ({near[1]}:1)")
    bg_rgb, fg_rgb = hex_to_rgb(bg), hex_to_rgb(fg)
    _, fa, fb = rgb_to_oklab(fg_rgb)

    def same_family(rgb: Sequence[int]) -> bool:  # same hue and colourfulness, any lightness
        _, ta, tb = rgb_to_oklab(rgb)
        return math.hypot(ta - fa, tb - fb) <= 0.05

    passing = [(n, tuple(v[:3])) for n, v in (tokens or {}).items()
               if contrast_ratio(tuple(v[:3]), bg_rgb) >= need and same_family(tuple(v[:3]))]
    if passing:
        name, rgb = min(passing, key=lambda t: delta_e(t[1], fg_rgb))
        parts.append(f"or token {name} {rgb_to_hex(rgb)} ({contrast_ratio(rgb, bg_rgb)}:1)")
    return "; ".join(parts)


# Machado, Oliveira and Fernandes (2009), severity 1.0, applied in linear sRGB.
CVD_MATRICES = {
    "protanopia": ((0.152286, 1.052583, -0.204868), (0.114503, 0.786281, 0.099216), (-0.003882, -0.048116, 1.051998)),
    "deuteranopia": ((0.367322, 0.860646, -0.227968), (0.280085, 0.672501, 0.047413), (-0.011820, 0.042940, 0.968881)),
    "tritanopia": ((1.255528, -0.076749, -0.178779), (-0.078411, 0.930809, 0.147602), (0.004733, 0.691367, 0.303900)),
}


def simulate_cvd(rgb: Sequence[int], kind: str) -> RGB:
    lin = [_lin(c) for c in rgb[:3]]
    m = CVD_MATRICES[kind]
    r, g, b = (int(round(_enc(sum(m[i][j] * lin[j] for j in range(3))))) for i in range(3))
    return r, g, b


def vision_collisions(colours: Sequence[Tuple[str, str]], distinct: float = 0.10, collide: float = 0.04) -> List[Dict]:
    """Pairs that are clearly different with typical vision but nearly the same under a simulated dichromacy.

    `colours` is [(hex, label)]. Each pair is reported once, with the deficiency that brings it closest.
    """
    out = []
    for i, (a, la) in enumerate(colours):
        ra = hex_to_rgb(a)
        for b, lb in colours[i + 1:]:
            rb = hex_to_rgb(b)
            normal = delta_e(ra, rb)
            if normal < distinct:
                continue
            kind, sim = min(((k, delta_e(simulate_cvd(ra, k), simulate_cvd(rb, k))) for k in CVD_MATRICES), key=lambda ks: ks[1])
            if sim < collide:
                out.append({"a": a, "a_label": la, "b": b, "b_label": lb, "kind": kind,
                            "normal": round(normal, 3), "simulated": round(sim, 3)})
    return out


def cluster_colours(weighted: Iterable[Tuple[str, float]], threshold: float = 0.03) -> List[Dict]:
    """Merge perceptually near colours; heaviest first. Each cluster keeps its heaviest member as the name."""
    clusters: List[Dict] = []
    for colour, weight in sorted(weighted, key=lambda cw: -cw[1]):
        rgb = hex_to_rgb(colour)
        for c in clusters:
            if delta_e(rgb, c["rgb"]) <= threshold:
                c["weight"] += weight
                c["members"].append(colour)
                break
        else:
            clusters.append({"colour": colour, "rgb": rgb, "weight": weight, "members": [colour]})
    total = sum(c["weight"] for c in clusters) or 1
    out = []
    for c in sorted(clusters, key=lambda c: -c["weight"]):
        out.append({"colour": c["colour"], "share": round(c["weight"] / total, 3), "members": c["members"]})
    return out


def split_shadows(value: str) -> List[str]:
    parts, depth, cur = [], 0, ""
    for ch in value:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        parts.append(cur.strip())
    return parts


def glow_shadows(shadow: Dict) -> int:
    """Count coloured, blurred, non-inset shadows in one computed box-shadow (a 'glow')."""
    count = 0
    colours = shadow.get("normalized") or []
    for i, part in enumerate(split_shadows(shadow.get("value", ""))):
        if "inset" in part or i >= len(colours) or not colours[i]:
            continue
        hex_value, alpha = colours[i]
        lengths = [float(x) for x in re.findall(r"(-?[\d.]+)px", re.sub(r"\([^)]*\)", "", part))]
        blur = lengths[2] if len(lengths) >= 3 else 0
        if blur >= 12 and alpha >= 0.2 and oklch(hex_to_rgb(hex_value))[1] >= 0.08:
            count += 1
    return count


# --------------------------------------------------------------------------- findings

def _finding(check: str, confidence: str, width: Optional[int], what: str, where: str = "", key: str = "") -> Dict:
    return {"check": check, "confidence": confidence, "width": width, "what": what, "where": where,
            "key": key or f"{check}|{where}|{what}"}


def target_findings(targets: List[Dict], width: int, minimum: float = 24) -> List[Dict]:
    """WCAG 2.5.8: under 24x24 fails unless a 24px square on its centre overlaps no other target."""
    out = []
    for i, t in enumerate(targets):
        if t["w"] >= minimum and t["h"] >= minimum:
            continue
        cx, cy = t["x"] + t["w"] / 2, t["y"] + t["h"] / 2
        box = (cx - minimum / 2, cy - minimum / 2, cx + minimum / 2, cy + minimum / 2)
        crowded = False
        for j, o in enumerate(targets):
            if i == j:
                continue
            inside = o["x"] <= t["x"] and o["y"] <= t["y"] and o["x"] + o["w"] >= t["x"] + t["w"] and o["y"] + o["h"] >= t["y"] + t["h"]
            if inside or (t["x"] <= o["x"] and t["y"] <= o["y"] and t["x"] + t["w"] >= o["x"] + o["w"] and t["y"] + t["h"] >= o["y"] + o["h"]):
                continue  # nested targets (a link wrapping a button) are one target
            if box[0] < o["x"] + o["w"] and box[2] > o["x"] and box[1] < o["y"] + o["h"] and box[3] > o["y"]:
                crowded = True
                break
        if crowded:
            out.append(_finding("target-size", "measured", width,
                                f"{t['w']:g}x{t['h']:g}px, under 24x24 and crowded by a neighbour", t["selector"],
                                key=f"target-size|{t['selector']}"))
    return out


def analyse_viewport(m: Dict, width: int, prefix: str = "") -> List[Dict]:
    """Turn one atelierMeasure() result into findings. Only facts with a clear threshold become 'measured'."""
    f: List[Dict] = []
    tag = prefix
    tokens = (m.get("tokens") or {}).get("colours") or {}
    for g in ([] if prefix else m.get("text", [])):
        if g["ratio"] < g["required"]:
            fix = contrast_fix(g["fg"], g["bg"], g["required"], tokens)
            f.append(trace_hint(_finding(tag + "contrast", "measured", width,
                              f"{g['ratio']}:1 (needs {g['required']}:1) {g['fg']} on {g['bg']}, {g['size']:g}px/{g['weight']}, {g['count']} element(s), \"{g['text']}\""
                              + (f"; fix: {fix}" if fix else ""),
                              g["selector"], key=f"{tag}contrast|{g['fg']}|{g['bg']}|{g['large']}"), g.get("ref"), "color"))
    for p in ([] if prefix else m.get("placeholders", [])):
        if p["ratio"] < p["required"]:
            fix = contrast_fix(p["fg"], p["bg"], 4.5, tokens)
            f.append(_finding(tag + "placeholder-contrast", "measured", width,
                              f"{p['ratio']}:1 (needs 4.5:1) {p['fg']} on {p['bg']}" + (f"; fix: {fix}" if fix else ""), p["selector"],
                              key=f"{tag}placeholder|{p['selector']}"))
    ov = m.get("overflow")
    if ov:
        culprits = ", ".join(c["selector"] for c in ov.get("culprits", [])[:3]) or "unknown element"
        f.append(_finding(tag + "overflow", "measured", width,
                          f"page scrolls sideways: {ov['scrollWidth']}px wide in a {m['viewport']['width']}px viewport", culprits,
                          key=f"{tag}overflow|{width}"))
    for c in m.get("clipped", []):
        cue = "ellipsis" if c["ellipsis"] else "cut off"
        f.append(_finding(tag + "clipped-text", "uncertain", width,
                          f"text {cue}: needs {c['needed']}px, has {c['shown']}px{'' if c['title'] else ', no title/tooltip'} \"{c['text']}\"",
                          c["selector"], key=f"{tag}clipped|{c['selector']}"))
    if prefix:
        return f  # the pseudo-locale pass only adds layout findings
    f.extend(target_findings(m.get("targets", []), width))
    for n in m.get("names", []):
        if n["how"] == "placeholder only":
            f.append(_finding("name", "uncertain", width, f"{n['tag']} is labelled only by its placeholder", n["selector"],
                              key=f"name|{n['selector']}"))
        else:
            f.append(_finding("name", "measured", width, f"{n['tag']} has no accessible name", n["selector"],
                              key=f"name|{n['selector']}"))
    for i in m.get("images", []):
        f.append(_finding("image", "measured", width, f"{i['issue']} ({i['src']})", i["selector"], key=f"image|{i['selector']}|{i['issue'].split()[0]}"))
    for h in m.get("hiddenText", [])[:5]:
        f.append(_finding("hidden-after-load", "uncertain", width, f"text still invisible after load and scroll: \"{h['text']}\" (a reveal that never ran?)",
                          h["selector"], key=f"hidden|{h['selector']}"))
    for lm in m.get("longMeasure", []):
        if lm["chars"] > 90:
            f.append(_finding("measure", "uncertain", width, f"about {lm['chars']} characters per line (comfortable: 45-85)", lm["selector"],
                              key=f"measure|{lm['selector']}"))
    for o in m.get("overlays", []):
        f.append(_finding("overlay", "uncertain", width, f"{o['position']} element covers {int(o['share'] * 100)}% of the viewport (banner or sticky bar?)",
                          o["selector"], key=f"overlay|{o['selector']}"))
    if not prefix:
        f += order_findings(m.get("reorders") or [], width) + primary_findings(m.get("primary"), width)
    return f


def _ordinal(n: int) -> str:
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def order_findings(reorders: Sequence[Dict], width: int) -> List[Dict]:
    """A container whose children are seen in a different order than keyboard focus and screen readers meet them.
    With links, buttons or fields among the moved children it is measured (WCAG 2.4.3: Tab moves against what is
    seen); with content only it is uncertain, since whether the order changes the meaning (WCAG 1.3.2) is a judgment."""
    out: List[Dict] = []
    repeats: Dict[str, int] = {}
    for ro in reorders:
        repeats[ro["selector"]] = repeats.get(ro["selector"], 0) + 1
    seen: set = set()
    for ro in reorders:
        if ro["selector"] in seen:
            continue
        seen.add(ro["selector"])
        what = ((f"in {repeats[ro['selector']]} containers alike, " if repeats[ro["selector"]] > 1 else "") + f"{ro['moved']} of {ro['children']} items are seen in a different order than they are read ({ro['why']}): "
                f"\"{ro['item']}\" is seen {_ordinal(ro['seenAt'])} and read {_ordinal(ro['readAt'])}")
        if ro.get("focusables"):
            out.append(_finding("focus-order", "measured", width, what + f"; {ro['focusables']} link(s), button(s) or field(s) among them, "
                                "so Tab moves against what is seen", ro["selector"], key=f"focus-order|{ro['selector']}"))
        else:
            out.append(_finding("reading-order", "uncertain", width, what + "; a screen reader reads them in the source order",
                                ro["selector"], key=f"reading-order|{ro['selector']}"))
    return out


def primary_findings(pr: Optional[Dict], width: int) -> List[Dict]:
    """The declared primary action (`capture --primary`): found and shown, inside the first view, not covered, and,
    uncertain, whether other controls in the first view look the same as it."""
    if not pr:
        return []
    sel = pr.get("declared", "")
    if pr.get("error"):
        return [_finding("primary-action", "measured", width, f"--primary `{sel}` is {pr['error']}", key="primary-action|selector")]
    if not pr.get("visible"):
        what = (f"the primary action `{sel}` matches nothing" if not pr.get("found") else
                f"the primary action `{sel}` is on the page but not shown (in a closed menu, or hidden at this width)")
        return [_finding("primary-action", "measured", width, what, sel, key=f"primary-action|missing|{width}")]
    out: List[Dict] = []
    name = f"the primary action \"{pr.get('text') or sel}\""
    if not pr.get("inFirstView"):
        out.append(_finding("primary-action", "measured", width, f"{name} starts {pr['top']}px down, below the first view ({pr['viewport']}px tall)",
                            pr.get("selector", sel), key=f"primary-action|below|{width}"))
    if pr.get("covered"):
        out.append(_finding("primary-action", "measured", width, f"{name} is covered at its centre by `{pr['covered']}`",
                            pr.get("selector", sel), key=f"primary-action|covered|{width}"))
    if pr.get("alike"):
        out.append(_finding("primary-action", "uncertain", width,
                            f"{name} looks the same (fill, text colour, border, weight, height) as {len(pr['alike'])} other control(s) in the first view: "
                            + ", ".join(f'"{t}"' for t in pr["alike"][:4]), pr.get("selector", sel), key=f"primary-action|alike|{width}"))
    return out


def document_findings(m: Dict) -> List[Dict]:
    f = []
    if not m["document"].get("lang"):
        f.append(_finding("lang", "measured", None, "<html> has no lang attribute", "html"))
    levels = [h["level"] for h in m.get("headings", [])]
    if levels.count(1) == 0:
        f.append(_finding("headings", "measured", None, "no h1 on the page", "h1"))
    elif levels.count(1) > 1:
        f.append(_finding("headings", "uncertain", None, f"{levels.count(1)} h1 elements", "h1"))
    for prev, cur in zip(levels, levels[1:]):
        if cur > prev + 1:
            f.append(_finding("headings", "measured", None, f"heading level skips from h{prev} to h{cur}", f"h{cur}", key=f"headings|skip|{prev}|{cur}"))
            break
    toks, animated = m.get("tokens", {}), m.get("animated", 0)
    if animated and not toks.get("reducedMotionRule") and not toks.get("unreadableSheets"):
        f.append(_finding("reduced-motion", "uncertain", None,
                          f"{animated} element(s) animate and no prefers-reduced-motion rule was found", "stylesheets"))
    return f


def focus_findings(steps: List[Optional[Dict]]) -> List[Dict]:
    out, seen = [], set()
    for s in steps:
        if not s or s["selector"] in seen:
            continue
        seen.add(s["selector"])
        if not s.get("visible"):
            out.append(_finding("focus", "measured", None, "keyboard focus lands on an element that is not visible on screen", s["selector"],
                                key=f"focus-hidden|{s['selector']}"))
        elif not s.get("changed"):
            why = ("focus is on a visually hidden control and its label or sibling does not change" if s.get("hiddenControl")
                   else "no visible change detected on keyboard focus (indicator may sit on a child; check the capture)")
            out.append(_finding("focus", "uncertain", None, why,
                                s["selector"], key=f"focus-none|{s['selector']}"))
        elif (s.get("outlineRatio") is not None and s["outlineRatio"] < 3
              and not set(s["changed"]) - {"outlineStyle", "outlineWidth", "outlineColor"}):
            # Only when the outline is the whole indicator; a two-colour indicator (outline plus shadow or fill) is judged in the capture.
            out.append(_finding("focus", "measured", None, f"focus outline contrast {s['outlineRatio']}:1 (needs 3:1)", s["selector"],
                                key=f"focus-contrast|{s['selector']}"))
    return out


def colour_sources(m: Dict, min_area: float = 0) -> Dict[str, Tuple[Optional[int], str]]:
    """For each rendered colour, the element first seen with it and the property that paints it (text, fill, border),
    in the order the colour checks below pick their selector."""
    out: Dict[str, Tuple[Optional[int], str]] = {}
    for g in m.get("text", []):
        out.setdefault(g["fg"], (g.get("ref"), "color"))
    for f in m.get("fills", []):
        if f["area"] >= min_area:
            out.setdefault(f["colour"], (f.get("ref"), "background-image" if f.get("gradient") else "background-color"))
    for b in m.get("borders", []):
        out.setdefault(b["colour"], (b.get("ref"), "border-top-color"))  # measure.js reads the top border
    return out


def token_findings(m: Dict, width: int) -> Tuple[List[Dict], str]:
    """Rendered colours that are not near any colour token on :root. Skipped, with a reason, when there are no tokens."""
    tokens = {k: tuple(v[:3]) for k, v in (m.get("tokens", {}).get("colours") or {}).items()}
    if not tokens:
        return [], "no colour custom properties found on :root, so token adherence was not checked"
    used: Dict[str, Tuple[float, str, str]] = {}
    for g in m.get("text", []):
        used.setdefault(g["fg"], (0, "text", g["selector"]))
        used[g["fg"]] = (used[g["fg"]][0] + g["chars"], "text", used[g["fg"]][2])
    for fill in m.get("fills", []):
        used.setdefault(fill["colour"], (fill["area"], "background", fill["selector"]))
    for b in m.get("borders", []):
        used.setdefault(b["colour"], (b["length"], "border", b["selector"]))
    out = []
    for colour, (weight, kind, selector) in used.items():
        rgb = hex_to_rgb(colour)
        name, dist = min(((n, delta_e(rgb, t)) for n, t in tokens.items()), key=lambda nd: nd[1])
        if dist > 0.02 and colour not in ("#ffffff", "#000000"):
            ua = (f", the browser's {UA_DEFAULTS[colour]}, so never styled" if colour in UA_DEFAULTS else
                  f", matches the browser's default {UA_LOOKALIKES[colour]}" if colour in UA_LOOKALIKES else "")
            out.append((weight, trace_hint(_finding("off-token", "measured", width,
                                         f"{kind} {colour} is not a token colour{ua} (nearest {name} {rgb_to_hex(tokens[name])}, dE {dist:.3f})",
                                         selector, key=f"off-token|{colour}"), *colour_sources(m).get(colour, (None, "")))))
    out.sort(key=lambda wf: -wf[0])
    return [f for _, f in out[:10]], f"{len(tokens)} colour tokens on :root"


# --------------------------------------------------------------------------- fingerprint and pattern questions

def fingerprint(m: Dict) -> Dict:
    """Palette and type signature of a rendered page, for spotting a house style across projects."""
    ground = m.get("ground", "#ffffff")
    text = m.get("text", [])
    by_fg: Dict[str, int] = {}
    for g in text:
        by_fg[g["fg"]] = by_fg.get(g["fg"], 0) + g["chars"]
    ink = max(by_fg, key=by_fg.get) if by_fg else "#000000"
    total_area = sum(fl["area"] for fl in m.get("fills", [])) or 1
    total_chars = sum(g["chars"] for g in text) or 1
    candidates: Dict[str, float] = {}
    for fl in m.get("fills", []):
        candidates[fl["colour"]] = candidates.get(fl["colour"], 0) + fl["area"] / total_area
    for g in text:
        candidates[g["fg"]] = candidates.get(g["fg"], 0) + g["chars"] / total_chars
    for b in m.get("borders", []):
        candidates[b["colour"]] = candidates.get(b["colour"], 0) + 0.02
    accent = None
    for colour, _ in sorted(candidates.items(), key=lambda cw: -cw[1]):
        rgb = hex_to_rgb(colour)
        if oklch(rgb)[1] >= 0.07 and delta_e(rgb, hex_to_rgb(ground)) > 0.05 and delta_e(rgb, hex_to_rgb(ink)) > 0.05:
            accent = colour
            break
    fonts = m.get("fonts", {})
    body_chars: Dict[str, int] = {}
    display = None
    biggest = 0.0
    for key, chars in fonts.items():
        family, size, _weight = key.rsplit("|", 2)
        body_chars[family] = body_chars.get(family, 0) + chars
        if float(size) > biggest and chars >= 3:
            biggest, display = float(size), family
    body = max(body_chars, key=body_chars.get) if body_chars else None
    return {
        "ground": ground, "ink": ink, "accent": accent,
        "display": display, "body": body,
        "dark": oklch(hex_to_rgb(ground))[0] < 0.45,
    }


def planned_fingerprint(ground: str, ink: str, accent: Optional[str], display: Optional[str], body: Optional[str]) -> Dict:
    norm = lambda v: rgb_to_hex(hex_to_rgb(v)) if v else None  # noqa: E731 - "#FFF" -> "#ffffff"
    ground, ink, accent = norm(ground), norm(ink), norm(accent)
    return {"ground": ground, "ink": ink, "accent": accent,
            "display": display, "body": body or display, "dark": oklch(hex_to_rgb(ground))[0] < 0.45}


def _near(a: Optional[str], b: Optional[str], span: float = 0.15) -> float:
    if not a or not b:
        return 0.0  # a missing accent is not a shared one: black on white alone is not a house style
    return max(0.0, 1 - delta_e(hex_to_rgb(a), hex_to_rgb(b)) / span)


def similarity(a: Dict, b: Dict) -> Tuple[float, List[str]]:
    """0-1 closeness of two fingerprints (palette 60%, type 30%, light/dark 10%) and the named overlaps."""
    parts = {k: _near(a.get(k), b.get(k)) for k in ("ground", "ink", "accent")}
    palette = 0.4 * parts["ground"] + 0.2 * parts["ink"] + 0.4 * parts["accent"]
    same = lambda x, y: bool(x) and bool(y) and x.strip().lower() == y.strip().lower()  # noqa: E731
    type_score = (same(a.get("display"), b.get("display")) + same(a.get("body"), b.get("body"))) / 2
    mode = 1.0 if a.get("dark") == b.get("dark") else 0.0
    score = round(0.6 * palette + 0.3 * type_score + 0.1 * mode, 2)
    overlaps = []
    for k in ("ground", "ink", "accent"):
        if a.get(k) and b.get(k) and parts[k] >= 0.8:
            overlaps.append(f"{k} {a[k]} ~ {b[k]}")
    for k in ("display", "body"):
        if same(a.get(k), b.get(k)):
            overlaps.append(f"same {k} face ({a[k]})")
    return score, overlaps


def pattern_questions(m: Dict, fp: Dict) -> List[Tuple[str, str]]:
    """Signals for patterns.md entries. Each is a question for the brief, never a verdict."""
    q: List[Tuple[str, str]] = []
    if m.get("gradients"):
        q.append(("Overused gradient backgrounds", f"{len(m['gradients'])} large gradient background(s), e.g. {m['gradients'][0]['selector']}"))
    if fp.get("accent"):
        L, C, H = oklch(hex_to_rgb(fp["accent"]))
        if 255 <= H <= 310 and C >= 0.12 and 0.45 <= L <= 0.78:
            q.append(("Generic purple or blue accent", f"accent {fp['accent']} ({oklch_text(fp['accent'])})"))
        gL, gC, gH = oklch(hex_to_rgb(fp["ground"]))
        if gL >= 0.9 and 0.008 <= gC <= 0.05 and 50 <= gH <= 110 and oklch(hex_to_rgb(fp["ink"]))[0] <= 0.35 and (H <= 55 or H >= 350) and C >= 0.08:
            q.append(("Warm paper with one earthy accent", f"ground {fp['ground']}, ink {fp['ink']}, accent {fp['accent']}"))
    if m.get("uppercaseTracked", 0) >= 5:
        q.append(("Tracked uppercase micro-labels", f"{m['uppercaseTracked']} tracked uppercase text elements"))
    families = {x for x in (fp.get("display"), fp.get("body")) if x}
    if families and all(f.lower() in DEFAULT_FONTS for f in families):
        q.append(("Default font combinations", "type is set only in " + " and ".join(sorted(families))))
    fv = m.get("firstViewport") or {}
    largest = fv.get("largest") or {}
    if fv.get("centred") and largest.get("size", 0) >= 48 and fv.get("mediaShare", 0) < 0.15:
        q.append(("Oversized centred hero", f"centred {largest['size']:g}px \"{largest['text']}\" with no image or product over 15% of the first viewport"))
    rows = m.get("cardRows", [])
    if len(rows) >= 2 or any(r["perRow"] == 3 for r in rows):
        q.append(("Repetitive three-column cards", f"{len(rows)} row(s) of equal card-like siblings, e.g. {rows[0]['selector']} ({rows[0]['perRow']} per row)"))
    if m.get("nestedCards", 0) >= 3:
        q.append(("Excessive rounded cards", f"{m['nestedCards']} rounded containers nested inside other rounded containers"))
    if m.get("glass", 0):
        q.append(("Unnecessary glassmorphism", f"{m['glass']} element(s) use backdrop-filter blur"))
    glows = sum(glow_shadows(s) for s in m.get("shadows", []))
    if glows:
        q.append(("Decorative glow", f"{glows} coloured blurred shadow(s)"))
    if m.get("animated", 0) >= 6:
        q.append(("Unnecessary animations", f"{m['animated']} elements run CSS animations"))
    return q


# Short ids for the pattern questions above, used by a direction's avoid and embrace lists.
PATTERN_IDS = {
    "gradient": "Overused gradient backgrounds",
    "violet-accent": "Generic purple or blue accent",
    "warm-paper": "Warm paper with one earthy accent",
    "tracked-labels": "Tracked uppercase micro-labels",
    "default-fonts": "Default font combinations",
    "centred-hero": "Oversized centred hero",
    "equal-cards": "Repetitive three-column cards",
    "nested-cards": "Excessive rounded cards",
    "glass": "Unnecessary glassmorphism",
    "glow": "Decorative glow",
    "animation": "Unnecessary animations",
}


# --------------------------------------------------------------------------- anatomy and the reference benchmark

def _median(values: Sequence[float]) -> Optional[float]:
    vals = sorted(values)
    if not vals:
        return None
    mid = len(vals) // 2
    return vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2


def _share(fills: Dict[str, float], colour: Optional[str], area: float, tolerance: float = 0.04) -> Optional[float]:
    if not colour:
        return None
    rgb = hex_to_rgb(colour)
    return round(sum(a for c, a in fills.items() if delta_e(hex_to_rgb(c), rgb) <= tolerance) / area, 3)


def anatomy_summary(m: Dict, accent: Optional[str] = None) -> Dict:
    """Inventory of one viewport's measurement: counts, ratios and shares, never a score.

    `accent` is the declared accent when a direction names one; otherwise the detected accent is used.
    Keys missing from an older or partial measurement are None ("not measured")."""
    vw, vh = m["viewport"]["width"], m["viewport"]["height"]
    area = float(vw * vh) or 1.0
    sizes: Dict[float, int] = {}
    families: Dict[str, int] = {}
    for key, chars in (m.get("fonts") or {}).items():
        family, size, _weight = key.rsplit("|", 2)
        sizes[float(size)] = sizes.get(float(size), 0) + chars
        families[face_key(family)] = families.get(face_key(family), 0) + chars
    ordered = sorted(sizes)
    steps = [b / a for a, b in zip(ordered, ordered[1:]) if a > 0]
    body = max(sizes, key=sizes.get) if sizes else None
    fp = fingerprint(m)
    clusters = [c for c in cluster_colours([(f["colour"], f["area"]) for f in m.get("fills", [])]) if c["share"] >= 0.01]
    fv = m.get("firstViewport") or {}
    s: Dict[str, Optional[float]] = {
        "type_sizes": len(sizes),
        "faces": len(families),
        "scale_step": round(_median(steps), 2) if steps else None,
        "display_ratio": round(max(sizes) / body, 2) if body else None,
        "colours": len(clusters),
        "chromatic": sum(oklch(hex_to_rgb(c["colour"]))[1] >= 0.06 for c in clusters),
        "actions": fv.get("actions"),
        "media_share": fv.get("mediaShare"),
        "shadows": len(m.get("shadows", [])) + len(m.get("otherShadows", [])),
        "page_height": round(m["document"].get("height", vh) / vh, 1) if vh else None,
    }
    a = m.get("anatomy")
    for k in ("accent_share", "text_density", "elements", "controls", "radii", "gap_values", "gaps_on_4", "line_length"):
        s[k] = None
    if a:
        gaps = {int(g): n for g, n in (a.get("gaps") or {}).items()}
        total = sum(gaps.values())
        lines = _median(a.get("lines") or [])
        s.update({
            "accent_share": _share(a.get("viewportFills") or {}, accent or fp.get("accent"), area),
            "text_density": round(a.get("textArea", 0) / area, 3),
            "elements": a.get("elements"),
            "controls": len(a.get("controls") or {}),
            "radii": len([k for k in (a.get("radii") or {}) if k != "0"]),
            "gap_values": len(gaps),
            "gaps_on_4": round(sum(n for g, n in gaps.items() if _on_scale(g, 4)) / total, 2) if total else None,
            "line_length": round(lines) if lines else None,
        })
    return s


def _on_scale(gap: float, base: int) -> bool:
    """Gaps are whole pixels (rounded in the page), so on the scale means an exact multiple."""
    return abs(gap - base * round(gap / base)) < 0.5


# (key, label, kind): kind decides formatting and how far outside the references' range counts as outside.
BENCHMARK_ROWS = [
    ("type_sizes", "Type sizes", "count"),
    ("faces", "Font families", "count"),
    ("scale_step", "Median step between sizes", "ratio"),
    ("display_ratio", "Largest size / body size", "ratio"),
    ("colours", "Painted colours (1% of area or more)", "count"),
    ("chromatic", "  of which chromatic", "count"),
    ("accent_share", "Accent share of the first viewport", "share"),
    ("text_density", "Text coverage of the first viewport", "share"),
    ("elements", "Text blocks and media in the first viewport", "count"),
    ("actions", "Links and buttons in the first viewport", "count"),
    ("media_share", "Largest image in the first viewport", "share"),
    ("controls", "Distinct button styles", "count"),
    ("radii", "Distinct rounded corner radii", "count"),
    ("shadows", "Elements with a shadow", "count"),
    ("gap_values", "Distinct vertical gaps", "count"),
    ("gaps_on_4", "Vertical gaps on a 4px grid", "share"),
    ("line_length", "Median line length (characters)", "count"),
    ("page_height", "Page height (viewports)", "ratio"),
]


def _fmt(value: Optional[float], kind: str) -> str:
    if value is None:
        return "n/m"
    if kind == "share":
        return f"{value * 100:.0f}%"
    if kind == "ratio":
        return f"{value:g}"
    return f"{value:g}"


def benchmark(build: Dict, references: Sequence[Tuple[str, Dict]]) -> List[Dict]:
    """The build's anatomy beside each reference's, with where the build sits outside their range."""
    rows = []
    for key, label, kind in BENCHMARK_ROWS:
        value = build.get(key)
        refs = [r.get(key) for _, r in references]
        known = [r for r in refs if r is not None]
        note = ""
        if value is not None and known:
            lo, hi = min(known), max(known)
            margin = {"count": max(1.0, 0.2 * hi), "ratio": 0.1 * hi, "share": max(0.02, 0.2 * hi)}[kind]
            if value > hi + margin:
                note = f"above the references ({_fmt(lo, kind)}-{_fmt(hi, kind)})"
            elif value < lo - margin:
                note = f"below the references ({_fmt(lo, kind)}-{_fmt(hi, kind)})"
        rows.append({"key": key, "label": label, "build": _fmt(value, kind), "refs": [_fmt(r, kind) for r in refs], "note": note})
    return rows


def load_references(paths: Sequence[str]) -> List[Tuple[str, Dict, int]]:
    """[(label, anatomy summary, width)] from reference captures' evidence.json files."""
    out = []
    for p in paths:
        path = Path(p)
        if not path.is_file() and any(ch in p for ch in "*?["):
            # bash passes an unmatched glob through literally: no reference captures yet, not an error.
            print(f"note: --references {p} matched no files; comparing without references", file=sys.stderr)
            continue
        if not path.is_file():
            sys.exit(f"--references: no such file: {p}")
        try:
            ev = json.loads(path.read_text(encoding="utf-8"))
            width = ev["widths"][0]
            out.append((path.parent.name or path.stem, anatomy_summary(ev["viewports"][str(width)]), width))
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            sys.exit(f"--references: {p} is not an atelier evidence.json ({exc})")
    return out


def page_colours(m: Dict, limit: int = 12) -> List[Tuple[str, str]]:
    """Chromatic colours the page actually uses for fills, text and borders, heaviest first, near-duplicates merged."""
    found: List[Tuple[str, str]] = []
    for f in sorted(m.get("fills", []), key=lambda f: -f["area"]):
        if f["area"] >= 400:
            found.append((f["colour"], f"fill at {f['selector']}"))
    for g in sorted(m.get("text", []), key=lambda g: -g["chars"]):
        if g["chars"] >= 8:
            found.append((g["fg"], f"text at {g['selector']}"))
    for b in sorted(m.get("borders", []), key=lambda b: -b["length"]):
        if b["length"] >= 40:
            found.append((b["colour"], f"border at {b['selector']}"))
    out: List[Tuple[str, str]] = []
    for colour, label in found:
        rgb = hex_to_rgb(colour)
        if oklch(rgb)[1] < 0.06 or any(delta_e(rgb, hex_to_rgb(c)) <= 0.03 for c, _ in out):
            continue
        out.append((colour, label))
    return out[:limit]


def vision_findings(m: Dict, width: int) -> List[Dict]:
    out = []
    for c in vision_collisions(page_colours(m)):
        out.append(_finding("colour-vision", "uncertain", width,
                            f"{c['a']} ({c['a_label']}) and {c['b']} ({c['b_label']}) differ by dE {c['normal']} but only {c['simulated']} "
                            f"under simulated {c['kind']}: if they tell things apart, add a second cue (label, icon, shape)",
                            "palette", key=f"colour-vision|{c['a']}|{c['b']}"))
    return out


# --------------------------------------------------------------------------- the direction contract

DIRECTION_ROLES = ("ground", "ink", "muted", "accent", "on_accent")
DIRECTION_KEYS = set(DIRECTION_ROLES) | {
    "name", "concept", "display", "body", "mono", "extra_faces", "colours", "accent_budget", "type_sizes_max",
    "spacing_base", "radii", "shadows", "motion", "avoid", "embrace", "picked", "recommended", "sketch", "sample",
    "action", "references", "notes", "controls_max", "schemes",
}
SCHEMES = ("light", "dark")
# What a colour scheme may override: colour only. Faces, budgets and stances are shared by every theme.
SCHEME_KEYS = set(DIRECTION_ROLES) | {"colours"}
SHADOW_STANCES = ("none", "subtle", "any")
MOTION_STANCES = ("none", "feedback", "expressive")


def _is_hex(value) -> bool:
    try:
        hex_to_rgb(value)
        return True
    except (ValueError, AttributeError, TypeError):
        return False


def face_key(name: str) -> str:
    """Comparable family name: next/font's '__Inter_Fallback_d65c78' and Fontsource's 'Inter Variable' are both 'inter'."""
    n = name.strip().strip("'\"").lower()
    n = re.sub(r"^__", "", n)
    n = re.sub(r"_[0-9a-f]{5,8}$", "", n)
    n = re.sub(r"_fallback$", "", n)
    n = re.sub(r"\s+variable$", "", n.replace("_", " "))
    return n.strip()


def unknown_keys(d: Dict) -> Tuple[List[str], List[str]]:
    """(likely typos of a known key, other keys the checks ignore). Only typos are errors, so a board file
    that also records a direction's 'risks' or 'layout' still works."""
    typos, ignored = [], []
    for k in d:
        if k in DIRECTION_KEYS:
            continue
        close = difflib.get_close_matches(k, sorted(DIRECTION_KEYS), n=1, cutoff=0.8)
        if close:
            typos.append(f"unknown key {k!r} (did you mean {close[0]!r}?)")
        else:
            ignored.append(k)
    return typos, ignored


def _pattern_id(value: str) -> Optional[str]:
    v = str(value).strip().lower()
    if v in PATTERN_IDS:
        return v
    return next((k for k, name in PATTERN_IDS.items() if name.lower() == v), None)


def _colour_errors(d: Dict, label: str) -> List[str]:
    """Role colours must be hex; extra colours hex or a custom property name. Shared by a direction and its schemes."""
    errs = []
    for k in DIRECTION_ROLES:
        if d.get(k) and not _is_hex(d[k]):
            errs.append(f"{label}: {k} must be a hex colour such as #1b1b1b, got {d[k]!r}")
    colours = d.get("colours", {})
    if not isinstance(colours, dict):
        errs.append(f"{label}: colours must be an object of role: colour")
    else:
        for role, v in colours.items():
            if not (_is_hex(v) or (isinstance(v, str) and v.startswith("--") and len(v) > 2)):
                errs.append(f"{label}: colours.{role} must be hex or a custom property name such as --status-ok, got {v!r}")
    return errs


def for_scheme(d: Dict, scheme: Optional[str]) -> Dict:
    """The direction as it applies under one colour scheme: its colour overrides laid over the shared direction."""
    over = (d.get("schemes") or {}).get(scheme or "") or {}
    if not over:
        return d
    merged = dict(d, **{k: v for k, v in over.items() if k != "colours"})
    merged["colours"] = dict(d.get("colours") or {}, **(over.get("colours") or {}))
    return merged


def validate_direction(d: Dict) -> List[str]:
    """Every problem with one direction, so a typo can never silently switch a check off."""
    if not isinstance(d, dict):
        return ["a direction must be a JSON object"]
    label = d.get("name") or "direction"
    errs = [f"{label}: {t}" for t in unknown_keys(d)[0]]
    for k in ("name", "ground", "ink"):
        if not d.get(k):
            errs.append(f"{label}: {k!r} is required")
    errs += _colour_errors(d, label)
    for k in ("display", "body", "mono"):
        if k in d and not isinstance(d[k], str):
            errs.append(f"{label}: {k} must be a font family name")
    if "extra_faces" in d and not (isinstance(d["extra_faces"], list) and all(isinstance(f, str) for f in d["extra_faces"])):
        errs.append(f"{label}: extra_faces must be a list of font family names")
    schemes = d.get("schemes", {})
    if not isinstance(schemes, dict):
        errs.append(f"{label}: schemes must be an object such as {{\"dark\": {{\"ground\": \"#101418\", \"ink\": \"#e8e4da\"}}}}")
    else:
        for name, over in schemes.items():
            where = f"{label}: schemes.{name}"
            if name not in SCHEMES:
                errs.append(f"{where}: unknown scheme (known: {', '.join(SCHEMES)})")
            elif not isinstance(over, dict) or not over:
                errs.append(f"{where} must be an object of colour overrides")
            else:
                for k in over:
                    if k not in SCHEME_KEYS:
                        close = difflib.get_close_matches(k, sorted(SCHEME_KEYS), n=1, cutoff=0.8)
                        errs.append(f"{where}: {k!r} cannot change per scheme; only colours can "
                                    f"({', '.join(sorted(SCHEME_KEYS))})" + (f"; did you mean {close[0]!r}?" if close else ""))
                errs += _colour_errors(over, where)
    if "accent_budget" in d:
        b = d["accent_budget"]
        if isinstance(b, bool) or not isinstance(b, (int, float)) or not 0 < b <= 1:
            errs.append(f"{label}: accent_budget is a share of the first viewport between 0 and 1, such as 0.08")
        elif not d.get("accent"):
            errs.append(f"{label}: accent_budget needs an accent colour")
    for k, lo, hi in (("type_sizes_max", 1, 40), ("spacing_base", 2, 32), ("controls_max", 1, 40)):
        if k in d and (isinstance(d[k], bool) or not isinstance(d[k], int) or not lo <= d[k] <= hi):
            errs.append(f"{label}: {k} must be a whole number from {lo} to {hi}")
    if "radii" in d:
        r = d["radii"]
        if not isinstance(r, list) or not r or not all(v == "pill" or (isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0) for v in r):
            errs.append(f"{label}: radii must be a list of pixel values and/or \"pill\", such as [0, 4, \"pill\"]")
    if "shadows" in d and d["shadows"] not in SHADOW_STANCES:
        errs.append(f"{label}: shadows must be one of {', '.join(SHADOW_STANCES)}")
    if "motion" in d and d["motion"] not in MOTION_STANCES:
        errs.append(f"{label}: motion must be one of {', '.join(MOTION_STANCES)}")
    lists = {}
    for k in ("avoid", "embrace"):
        v = d.get(k, [])
        if not isinstance(v, list):
            errs.append(f"{label}: {k} must be a list of pattern ids")
            continue
        ids = []
        for p in v:
            pid = _pattern_id(p)
            if pid is None:
                errs.append(f"{label}: {k} names unknown pattern {p!r} (known: {', '.join(PATTERN_IDS)})")
            else:
                ids.append(pid)
        lists[k] = set(ids)
    both = lists.get("avoid", set()) & lists.get("embrace", set())
    if both:
        errs.append(f"{label}: {', '.join(sorted(both))} is in both avoid and embrace")
    return errs


def pick_direction(data) -> Dict:
    """The contract: a single direction object, or the one marked "picked": true in a directions list."""
    if isinstance(data, dict):
        return data
    if isinstance(data, list) and all(isinstance(d, dict) for d in data):
        picked = [d for d in data if d.get("picked")]
        if len(picked) == 1:
            return picked[0]
        if not picked and len(data) == 1:
            return data[0]
        raise ValueError("mark exactly one direction with \"picked\": true" if data else "the directions list is empty")
    raise ValueError("a direction file holds one direction object or a list of them")


def load_direction(path: str) -> Dict:
    p = Path(path)
    if not p.is_file():
        sys.exit(f"--direction: no such file: {path}")
    try:
        d = pick_direction(json.loads(p.read_text(encoding="utf-8")))
    except (ValueError, json.JSONDecodeError) as exc:
        sys.exit(f"--direction {path}: {exc}")
    errs = validate_direction(d)
    if errs:
        sys.exit("--direction " + path + ":\n  " + "\n  ".join(errs))
    ignored = unknown_keys(d)[1]
    if ignored:
        print(f"note: {d['name']}: keys not used by the checks: {', '.join(ignored)}", file=sys.stderr)
    return d


def declared_colours(d: Dict, tokens: Dict[str, Sequence[int]]) -> Tuple[Dict[str, str], List[str]]:
    """{role: hex} for the role colours and extra colours, resolving custom property names; and the names not found.

    A translucent token (a hairline at 10% ink) is composited over the declared ground, as it would render there."""
    out, missing = {}, []
    for k in DIRECTION_ROLES:
        if d.get(k):
            out[k] = rgb_to_hex(hex_to_rgb(d[k]))
    ground = hex_to_rgb(out["ground"]) if "ground" in out else (255, 255, 255)
    for role, v in (d.get("colours") or {}).items():
        if _is_hex(v):
            out[role] = rgb_to_hex(hex_to_rgb(v))
        elif v in tokens:
            t = tokens[v]
            alpha = float(t[3]) if len(t) > 3 else 1.0
            out[role] = rgb_to_hex([alpha * t[j] + (1 - alpha) * ground[j] for j in range(3)])
        else:
            missing.append(f"{role} ({v})")
    return out, missing


def mix_position(colour: str, p: str, q: str) -> Optional[Tuple[float, float]]:
    """Where `colour` sits on the line from p to q in sRGB, the way alpha mixes (0 at p, 1 at q), and how far it is from
    that line in OKLab. None when p and q are one colour. The palette check and try-on share this definition of a mix."""
    rgb, a, b = hex_to_rgb(colour), hex_to_rgb(p), hex_to_rgb(q)
    d = [b[j] - a[j] for j in range(3)]
    norm = sum(x * x for x in d)
    if not norm:
        return None
    t = max(0.0, min(1.0, sum((rgb[j] - a[j]) * d[j] for j in range(3)) / norm))
    return t, delta_e(rgb, [a[j] + t * d[j] for j in range(3)])


def in_palette(colour: str, palette: Sequence[str], tolerance: float = 0.03) -> bool:
    """A declared colour, or a mix of two declared colours (a tint, hairline or hover made with alpha)."""
    rgb = hex_to_rgb(colour)
    if any(delta_e(rgb, hex_to_rgb(p)) <= tolerance for p in palette):
        return True
    for i, p in enumerate(palette):
        for q in palette[i + 1:]:
            pos = mix_position(colour, p, q)
            if pos and pos[1] <= tolerance:
                return True
    return False


def _shadow_parts(shadow: Dict) -> List[Tuple[float, float, float, Optional[str], float]]:
    """(x, y, blur, colour, alpha) for each painted part of one computed box-shadow."""
    out = []
    colours = shadow.get("normalized") or []
    for i, part in enumerate(split_shadows(shadow.get("value", ""))):
        c = colours[i] if i < len(colours) else None
        if not c or c[1] < 0.05:
            continue  # a transparent placeholder shadow, kept for transitions
        lengths = [float(x) for x in re.findall(r"(-?[\d.]+)px", re.sub(r"\([^)]*\)", "", part))] + [0.0, 0.0, 0.0]
        out.append((lengths[0], lengths[1], lengths[2], c[0], c[1]))
    return out


def radius_allowed(key: str, allowed: Sequence) -> bool:
    """A measured radius key ("0", "8", "pill") against the contract's list; square corners are always allowed."""
    if key == "0":
        return True
    if key == "pill":
        return "pill" in allowed
    return any(abs(float(key) - n) <= 0.5 for n in allowed if n != "pill")


def control_label(signature: str) -> str:
    """'#b4441c|#ffffff|4|no border|16|700|40|none' -> 'fill #b4441c, text #ffffff, radius 4, no border, 16px/700, 40px tall'."""
    parts = signature.split("|")
    if len(parts) < 8:
        return signature
    fill, text, radius, border, size, weight, height, transform = parts[:8]
    radius = "/".join(r if r == "pill" else f"{r}px" for r in radius.split())  # one value per distinct corner
    return (f"fill {fill}, text {text}, radius {radius}, {border if border == 'no border' else 'border ' + border}, "
            f"{size}px/{weight}, {height}px tall" + ("" if transform == "none" else f", {transform}"))


def describe_controls(styles: Dict[str, Dict], top: int) -> str:
    ranked = sorted(styles.items(), key=lambda kv: -kv[1].get("count", 0))[:top]
    return "; ".join(f"{v.get('count', 0)}x {control_label(k)} e.g. {v.get('selector', '?')}" for k, v in ranked)


def scheme_not_rendered(m: Dict, d: Dict, scheme: Optional[str]) -> Optional[str]:
    """Why the page still shows the shared (light) theme when it was captured under a scheme the direction overrides."""
    over = (d.get("schemes") or {}).get(scheme or "") or {}
    if not over.get("ground"):
        return None
    shared, wanted = hex_to_rgb(d["ground"]), hex_to_rgb(over["ground"])
    if delta_e(shared, wanted) <= 0.03:
        return None
    rendered = hex_to_rgb(m.get("ground", "#ffffff"))
    if delta_e(rendered, shared) <= 0.03 and delta_e(rendered, wanted) > 0.03:
        return f"the ground is {rgb_to_hex(rendered)}, the shared ground, not the {scheme} ground {rgb_to_hex(wanted)}"
    return None


def direction_conformance(m: Dict, d: Dict, width: int, questions: Sequence[Tuple[str, str]], scheme: Optional[str] = None) -> Dict:
    """Check one rendered viewport against the picked direction, under `scheme` when the page was captured in one.

    Returns rows ("declared X, rendered Y") for evidence.md, findings (check "direction"), the pattern questions
    left open, and those the direction embraced (struck)."""
    rows: List[Dict] = []
    findings: List[Dict] = []

    def row(aspect: str, declared: str, rendered: str, result: str) -> None:
        rows.append({"aspect": aspect, "declared": declared, "rendered": rendered, "result": result})

    def find(rule: str, confidence: str, what: str, where: str = "", key: str = "") -> Dict:
        findings.append(_finding("direction", confidence, width, what, where, key=f"direction|{rule}|{key or where}"))
        return findings[-1]

    base, d = d, for_scheme(d, scheme)
    tokens = (m.get("tokens") or {}).get("colours") or {}
    vw, vh = m["viewport"]["width"], m["viewport"]["height"]
    anat = m.get("anatomy")

    # Faces: declared faces used and loaded; nothing else rendered.
    families: Dict[str, int] = {}  # by face_key, so loader-renamed families match the names the brief uses
    shown: Dict[str, str] = {}
    for key, chars in (m.get("fonts") or {}).items():
        fam = key.rsplit("|", 2)[0]
        families[face_key(fam)] = families.get(face_key(fam), 0) + chars
        shown.setdefault(face_key(fam), fam)
    loaded = {face_key(w) for w in m.get("webfonts", [])}
    declared_faces = {r: d[r] for r in ("display", "body", "mono") if d.get(r)}
    allowed = {face_key(f) for f in list(declared_faces.values()) + list(d.get("extra_faces", []))}
    for role, face in declared_faces.items():
        fl = face_key(face)
        if fl not in families:
            row(f"{role.capitalize()} face", face, "not used", "off" if role != "mono" else "not used")
            if role != "mono":
                find("face", "measured", f"the direction's {role} face {face} is not used on the page", "fonts", key=f"unused|{fl}")
        elif fl not in loaded and fl not in SYSTEM_FONTS:
            row(f"{role.capitalize()} face", face, "declared but never loaded", "off")
            find("face", "measured", f"the direction's {role} face {face} never loaded, so the page shows a fallback "
                 "(it may be installed on this machine; visitors will not have it)", "fonts", key=f"fallback|{fl}")
        else:
            row(f"{role.capitalize()} face", face, f"{families[fl]} characters", "ok")
    if declared_faces:
        for fk, chars in sorted(families.items(), key=lambda fc: -fc[1]):
            if fk not in allowed:
                row("Other face", "none", f"{shown[fk]}, {chars} characters", "off")
                find("face", "measured", f"{shown[fk]} sets {chars} characters; the direction's faces are {', '.join(declared_faces.values())}",
                     "fonts", key=f"extra|{fk}")

    # Colours: the ground, and every rendered colour against the declared palette and its mixes.
    # When a scheme's theme never rendered (a class-based dark mode that was not switched on), say so once
    # instead of reporting every light colour as off-palette.
    missing_theme = scheme_not_rendered(m, base, scheme)
    if missing_theme:
        row("Colours", f"the {scheme} theme", missing_theme, "off")
        find("scheme", "measured", f"the {scheme} theme did not render: {missing_theme}. Colours were not checked; "
             "if the theme is switched by a class or a stored setting, capture with --dark-class or --dark-storage", "ground", key=scheme)
    else:
        palette, missing = declared_colours(d, tokens)
        for name in missing:
            row("Colour token", name, "not found on :root", "not measured")
            find("colour", "uncertain", f"colour {name} is not a custom property on :root; its uses could not be checked", "colours", key=f"token|{name}")
        ground = rgb_to_hex(hex_to_rgb(m.get("ground", "#ffffff")))
        ok_ground = delta_e(hex_to_rgb(ground), hex_to_rgb(palette["ground"])) <= 0.03
        row("Ground", palette["ground"], ground, "ok" if ok_ground else "off")
        if not ok_ground:
            find("ground", "measured", f"the page's ground is {ground}; the direction's is {palette['ground']}", "ground")
        used: Dict[str, Tuple[float, str, str]] = {}
        for g in m.get("text", []):
            w, kind, sel = used.get(g["fg"], (0.0, "text", g["selector"]))
            used[g["fg"]] = (w + g["chars"] * 40, kind, sel)  # a character weighs about as much as 40px of fill
        for f in m.get("fills", []):
            if f["area"] >= 16:
                w, kind, sel = used.get(f["colour"], (0.0, "background", f["selector"]))
                used[f["colour"]] = (w + f["area"], kind, sel)
        for b in m.get("borders", []):
            w, kind, sel = used.get(b["colour"], (0.0, "border", b["selector"]))
            used[b["colour"]] = (w + b["length"], kind, sel)
        off = sorted(((w, c, kind, sel) for c, (w, kind, sel) in used.items() if not in_palette(c, list(palette.values()))), reverse=True)
        row("Palette", ", ".join(f"{k} {v}" for k, v in palette.items()), f"{len(used)} colours rendered, {len(off)} outside it",
            "ok" if not off else "off")
        painted = colour_sources(m, min_area=16)
        for _, colour, kind, sel in off[:8]:
            trace_hint(find("colour", "measured", f"{kind} {colour} ({oklch_text(colour)}) is neither a direction colour nor a mix of two",
                            sel, key=colour), *painted.get(colour, (None, "")))
        if d.get("accent_budget") is not None:
            budget = float(d["accent_budget"])
            if anat is None:
                row("Accent budget", f"{budget * 100:.0f}% of the first viewport", "not in this measurement", "not measured")
            else:
                share = _share(anat.get("viewportFills") or {}, palette["accent"], float(vw * vh) or 1.0) or 0.0
                row("Accent budget", f"at most {budget * 100:.0f}% of the first viewport", f"{share * 100:.1f}%", "ok" if share <= budget else "off")
                if share > budget:
                    find("accent", "measured", f"accent {palette['accent']} fills {share * 100:.1f}% of the first viewport; "
                         f"the direction's budget is {budget * 100:.0f}%", "first viewport")
        collisions = vision_collisions([(v, k) for k, v in palette.items()])
        if collisions:
            row("Colour vision", "declared colours stay distinct",
                "; ".join(f"{c['a_label']} and {c['b_label']} merge under {c['kind']}" for c in collisions), "check")

    # Type, spacing, shape, depth, motion.
    sizes = sorted({float(k.rsplit("|", 2)[1]) for k in (m.get("fonts") or {})})
    if d.get("type_sizes_max"):
        mx = d["type_sizes_max"]
        row("Type sizes", f"at most {mx}", f"{len(sizes)}: {', '.join(f'{s:g}' for s in sizes)}", "ok" if len(sizes) <= mx else "off")
        if len(sizes) > mx:
            find("type-scale", "measured", f"{len(sizes)} distinct type sizes ({', '.join(f'{s:g}' for s in sizes)}); the direction allows {mx}", "fonts")
    if d.get("controls_max"):
        mx = d["controls_max"]
        if anat is None:
            row("Button styles", f"at most {mx}", "not in this measurement", "not measured")
        else:
            styles = anat.get("controls") or {}
            row("Button styles", f"at most {mx}", str(len(styles)), "ok" if len(styles) <= mx else "off")
            if len(styles) > mx:
                find("controls", "measured", f"{len(styles)} distinct button styles ({describe_controls(styles, 4)}); the direction allows {mx}",
                     "controls")
    if d.get("spacing_base"):
        base = d["spacing_base"]
        gaps = {int(g): n for g, n in ((anat or {}).get("gaps") or {}).items()}
        total = sum(gaps.values())
        if anat is None or total < 5:
            row("Spacing", f"multiples of {base}px", f"{total} stacked gaps measured, too few to judge", "not measured")
        else:
            offscale = sorted(((n, g) for g, n in gaps.items() if not _on_scale(g, base)), reverse=True)
            share_off = sum(n for n, _ in offscale) / total
            row("Spacing", f"multiples of {base}px", f"{(1 - share_off) * 100:.0f}% of {total} vertical gaps", "ok" if share_off <= 0.2 else "off")
            if share_off > 0.2:
                find("spacing", "uncertain", f"{share_off * 100:.0f}% of vertical gaps are off the {base}px scale: "
                     + ", ".join(f"{g}px x{n}" for n, g in offscale[:5]), "layout")
    if d.get("radii"):
        allowed_r = d["radii"]
        listed = ", ".join(str(v) for v in allowed_r)
        if anat is None:
            row("Corner radii", listed, "not in this measurement", "not measured")
        else:
            seen = anat.get("radii") or {}
            bad = [(k, v) for k, v in seen.items() if not radius_allowed(k, allowed_r)]
            row("Corner radii", listed + " (square corners always allowed)",
                ", ".join(f"{k}{'' if k == 'pill' else 'px'} x{v['count']}" for k, v in sorted(seen.items())) or "none", "ok" if not bad else "off")
            for k, v in bad:
                trace_hint(find("radius", "measured", f"corner radius {k}{'' if k == 'pill' else 'px'} on {v['count']} element(s); the direction allows {listed}",
                                v["selector"], key=k), v.get("ref"), v.get("corner") or "border-radius")
    if d.get("shadows") in ("none", "subtle"):
        stance = d["shadows"]
        bad: Dict[str, List[str]] = {}  # kind -> selectors: box-shadow, drop-shadow (filter), text-shadow
        first_ref: Dict[str, Optional[int]] = {}
        every = [dict(sh, kind="box-shadow") for sh in m.get("shadows", [])] + list(m.get("otherShadows", []))
        for sh in every:
            parts = _shadow_parts(sh)
            if stance == "none" and parts:
                bad.setdefault(sh["kind"], []).append(sh["selector"])
                first_ref.setdefault(sh["kind"], sh.get("ref"))
            elif stance == "subtle" and any(blur > 24 or abs(y) > 16 or (blur >= 12 and a >= 0.2 and oklch(hex_to_rgb(c))[1] >= 0.08)
                                            for _x, y, blur, c, a in parts):
                bad.setdefault(sh["kind"], []).append(sh["selector"])
                first_ref.setdefault(sh["kind"], sh.get("ref"))
        total = sum(len(v) for v in bad.values())
        row("Shadows", stance, ", ".join(f"{len(v)} {k}" for k, v in bad.items()) + " outside the stance" if bad else "within",
            "off" if bad else "ok")
        what = "shadows" if stance == "none" else "heavy or coloured shadows"
        for kind, selectors in bad.items():
            trace_hint(find("shadow", "measured", f"{len(selectors)} element(s) have {what} ({kind}); the direction's shadow stance is {stance}"
                            + ("" if total == len(selectors) else f" ({total} in all)"), selectors[0], key=kind),
                       first_ref.get(kind), {"drop-shadow": "filter"}.get(kind, kind))
    if d.get("motion") in ("none", "feedback"):
        animated = m.get("animated", 0)
        limit = 0 if d["motion"] == "none" else 3
        row("Motion", d["motion"], f"{animated} element(s) run CSS animations", "ok" if animated <= limit else "off")
        if animated > limit:
            find("motion", "measured" if d["motion"] == "none" else "uncertain",
                 f"{animated} element(s) run CSS animations; the direction's motion stance is {d['motion']}", "animations")

    # Patterns the direction named: avoided ones that show are findings; embraced ones are struck.
    avoid = {_pattern_id(p) for p in d.get("avoid", [])}
    embrace = {_pattern_id(p) for p in d.get("embrace", [])}
    by_name = {name: pid for pid, name in PATTERN_IDS.items()}
    remaining, embraced = [], []
    for name, detail in questions:
        pid = by_name.get(name)
        if pid in embrace:
            embraced.append((name, detail))
        elif pid in avoid:
            find("avoid", "uncertain", f"the direction's avoid list names \"{name}\" ({pid}) and the page shows it: {detail}", "patterns", key=pid)
        else:
            remaining.append((name, detail))
    if avoid:
        row("Avoid list", ", ".join(sorted(avoid)), f"{len([f for f in findings if f['key'].startswith('direction|avoid|')])} shown", "ok"
            if not any(f["key"].startswith("direction|avoid|") for f in findings) else "off")
    return {"name": d.get("name", ""), "scheme": scheme, "rows": rows, "findings": findings, "questions": remaining, "embraced": embraced}


# --------------------------------------------------------------------------- evidence assembly

# Checks that do not describe a state: a menu or dialog covers the page by design, and first-viewport shares, motion,
# spacing rhythm, unused faces and pattern signals describe the page at rest. Budgets are counted over page plus state.
STATE_DROP_CHECKS = {"overlay"}
STATE_DROP_RULES = {"accent", "scheme", "avoid", "motion", "spacing", "type-scale", "controls"}


# The contract at narrower widths: what the narrow layout renders (a radius or shadow inside a media query, a fallback
# face) is checked there too. The accent budget is a share of the widest first viewport; spacing rhythm and patterns
# describe the page at rest; a face a narrow layout hides is not missing; the theme is the same at every width.
NARROW_DROP_RULES = {"accent", "spacing", "avoid", "scheme"}
# Budgets are counted at each width on its own, never across widths: fluid type renders other sizes at each width.
PER_WIDTH_RULES = {"type-scale", "controls"}
RULE_ASPECTS = {"face": "faces", "colour": "palette", "ground": "ground", "type-scale": "type sizes", "controls": "button styles",
                "radius": "corner radii", "shadow": "shadows", "motion": "motion"}


def narrow_conformance(viewports: Dict[int, Dict], direction: Dict, scheme: Optional[str]) -> List[Dict]:
    """Direction findings at every width but the widest. A finding also seen at the widest merges with it by key."""
    out: List[Dict] = []
    for w in sorted(viewports, reverse=True)[1:]:
        for f in direction_conformance(viewports[w], direction, w, [], scheme=scheme)["findings"]:
            rule = f["key"].split("|")[1]
            if rule in NARROW_DROP_RULES or f["key"].startswith("direction|face|unused|"):
                continue
            out.append(dict(f, key=f"{f['key']}|{w}") if rule in PER_WIDTH_RULES else f)
    return out


def _state_checks(m: Dict, width: int, direction: Optional[Dict], scheme: Optional[str]) -> List[Dict]:
    found = analyse_viewport(m, width) + vision_findings(m, width) + token_findings(m, width)[0]
    if direction:
        for f in direction_conformance(m, direction, width, [], scheme=scheme)["findings"]:
            rule = f["key"].split("|")[1]
            if rule not in STATE_DROP_RULES and not f["key"].startswith("direction|face|unused|"):
                found.append(f)
    return [f for f in found if f["check"] not in STATE_DROP_CHECKS]


def _sizes(m: Dict) -> set:
    return {float(k.rsplit("|", 2)[1]) for k in (m.get("fonts") or {})}


ADAPT_CAP = 8  # findings of one kind per adaptation and width; the summary row counts them all


def adaptation_findings(adapt: Dict, width: int) -> Tuple[List[Dict], List[Dict]]:
    """Findings for what each reader setting newly breaks at one width, and a summary row per adaptation."""
    findings: List[Dict] = []
    rows: List[Dict] = []
    base = adapt.get("base")
    if not base:
        return findings, [{"adaptation": a, "width": width, "applied": False, "new": 0, "note": "not run (see the runtime findings)"}
                          for a in ADAPTATIONS if a in adapt.get("requested", ADAPTATIONS)]
    for mode, label in (("spacing", "with WCAG text spacing"), ("text", "with the browser's text size doubled")):
        m = adapt.get(mode)
        if m is None:
            continue
        # The setting's own effect: there with it, gone before it and gone again once it is removed. Anything still
        # there after (content that moves on its own, a late load) is not the setting's, so it is left out and counted.
        undone = adapt.get(f"{mode}-undone") or {"cut": [], "overlaps": [], "overflow": None}
        # Compared by element (its index in the probe's list), not by selector: two cards can share one.
        def cid(c): return c.get("i", c["selector"])
        def oid(o): return (o.get("ia", o["a"]), o.get("ib", o["b"]))
        cut0 = {cid(c) for c in base["cut"] + undone["cut"]}
        over0 = {oid(o) for o in base["overlaps"] + undone["overlaps"]}
        unsettled = len({cid(c) for c in undone["cut"]} - {cid(c) for c in base["cut"]}) \
            + len({oid(o) for o in undone["overlaps"]} - {oid(o) for o in base["overlaps"]})
        cuts = [c for c in m["cut"] if cid(c) not in cut0]
        overs = [o for o in m["overlaps"] if oid(o) not in over0]
        new: List[Dict] = []
        for c in cuts[:ADAPT_CAP]:
            what = (f"{label}, text is cut off: {c['lost']}px of \"{c['text']}\" hidden by "
                    + ("its own box" if c["by"] == "itself" else f"`{c['by']}`") + " (overflow hidden)"
                    + ("; it truncates with an ellipsis or line clamp, so the rest is lost" if c.get("ellipsis") else ""))
            new.append(_finding("text-spacing", "measured", width, what, c["selector"], key=f"text-spacing|cut|{c['selector']}") if mode == "spacing"
                       else _finding("text-size", "measured", width, what, c["selector"], key=f"text-size|cut|{c['selector']}"))
        for o in overs[:ADAPT_CAP]:
            what = f"{label}, text overlaps other text: \"{o['aText']}\" and \"{o['bText']}\" (`{o['b']}`)"
            new.append(_finding("text-spacing", "measured", width, what, o["a"], key=f"text-spacing|overlap|{o['a']}|{o['b']}") if mode == "spacing"
                       else _finding("text-size", "measured", width, what, o["a"], key=f"text-size|overlap|{o['a']}|{o['b']}"))
        if m.get("overflow") and not base.get("overflow") and not undone.get("overflow"):
            what = f"{label}, the page scrolls sideways: {m['overflow']['scrollWidth']}px wide in a {width}px viewport"
            new.append(_finding("text-spacing", "measured", width, what, "page", key=f"text-spacing|overflow|{width}") if mode == "spacing"
                       else _finding("text-size", "measured", width, what, "page", key=f"text-size|overflow|{width}"))
        note = ""
        held = adapt.get("spacing-held") if mode == "spacing" else None
        if held:
            for h in held["inline"][:ADAPT_CAP]:
                new.append(_finding("text-spacing", "measured", width,
                                    f"\"{h['text']}\" keeps its own spacing: an !important line height, letter, word or paragraph spacing in its "
                                    "style attribute outranks the reader's; drop the !important", h["selector"],
                                    key=f"text-spacing|fixed|{h['selector']}"))
            if held["held"]:
                note = f"not tested on {held['held']} element(s): an !important in the page's own CSS outranks the test spacing"
        if mode == "text":
            total = fixed = 0
            for before, after, chars in zip(base["sizes"], m["sizes"], base["chars"]):
                if before > 0 and chars:
                    total += chars
                    fixed += chars if after < before * 1.2 else 0
            share = fixed / total if total else 0.0
            note = f"{(1 - share) * 100:.0f}% of the text grew"
            if share >= 0.05:
                new.append(_finding("text-size", "uncertain", width,
                                    f"{share * 100:.0f}% of the text (by characters) kept its size when the browser's text size was doubled: "
                                    "sizes set in px, or a px size on the root, ignore the reader's setting (zoom still works); "
                                    "set type in rem", "fonts", key="text-size|fixed"))
        findings += new
        n_all = len(cuts) + len(overs) + bool(m.get("overflow") and not base.get("overflow") and not undone.get("overflow")) \
            + (len(held["inline"]) if held else 0)
        if unsettled:
            note = "; ".join(x for x in (note, f"{unsettled} change(s) that stayed after the setting was removed left out (moving content?)") if x)
        rows.append({"adaptation": mode, "width": width, "applied": True, "new": n_all, "note": note})
    palettes = [p for p in ("light", "dark") if f"contrast-{p}" in adapt]
    if palettes:
        lost: Dict[str, Dict] = {}
        n_icons = 0
        notes = []
        for p in palettes:
            c = adapt[f"contrast-{p}"]
            if not c.get("active"):
                notes.append(f"the {p} contrast theme did not apply")
                continue
            for b in c["boundaries"]:
                lost.setdefault(b["selector"], dict(b, palettes=[]))["palettes"].append(p)
            n_icons += len(c["icons"])
            for i in c["icons"][:ADAPT_CAP]:
                findings.append(_finding("forced-colours", "measured", width,
                                         f"in the {p} contrast theme, an icon keeps its own colour {i['colour']} at {i['ratio']}:1 on "
                                         f"{i['bg']} (needs 3:1)" + (f", \"{i['label']}\"" if i.get("label") else "")
                                         + "; draw it with currentColor, or set a system colour under @media (forced-colors: active)",
                                         i["selector"], key=f"forced-colours|icon|{p}|{i['selector']}"))
        for b in list(lost.values())[:ADAPT_CAP]:
            findings.append(_finding("forced-colours", "measured", width,
                                     f"in a contrast theme ({' and '.join(b['palettes'])}), {b['tag']} \"{b['text']}\" loses its boundary: "
                                     "the theme removes its fill and shadow and it has no border, so it reads as plain text; "
                                     "add a transparent border or outline (the theme makes it visible)", b["selector"],
                                     key=f"forced-colours|boundary|{b['selector']}"))
        rows.append({"adaptation": "contrast", "width": width, "applied": len(notes) < len(palettes), "new": len(lost) + n_icons,
                     "note": "; ".join(notes) or f"{' and '.join(palettes)} themes"})
    return findings, rows


def state_findings(name: str, base: Dict, m: Dict, width: int, direction: Optional[Dict] = None,
                   scheme: Optional[str] = None) -> List[Dict]:
    """What a state (an open menu, a hover, an error) adds to its page at the same width, keyed state|<name>|<key>.

    Anything the page already shows is reported once, on the page. The type-size and button-style budgets count the
    page and the state together, so a third button style inside a dialog is the page's third style."""
    before = {f["key"] for f in _state_checks(base, width, direction, scheme)}
    # Colour findings are capped by weight (the heaviest eight or ten), and a state re-weights them; a colour the page
    # already renders is the page's, whatever its rank.
    page_colours = ({g["fg"] for g in base.get("text", [])} | {x["colour"] for x in base.get("fills", [])}
                    | {x["colour"] for x in base.get("borders", [])})
    # The page's own controls may now sit under the open menu; only targets the state adds are its to answer for.
    page_targets = {t["selector"] for t in base.get("targets", [])}
    out: Dict[str, Dict] = {}
    for f in _state_checks(m, width, direction, scheme):
        if f["check"] == "target-size" and f["where"] in page_targets:
            continue
        colour = f["key"].rsplit("|", 1)[-1]
        if f["key"].startswith(("direction|colour|#", "off-token|#")) and colour in page_colours:
            continue
        if f["check"] == "colour-vision" and set(f["key"].split("|")[1:3]) <= page_colours:
            continue
        if f["key"] not in before:
            k = f"state|{name}|{f['key']}"
            out.setdefault(k, dict(f, key=k, what=f"[{name}] {f['what']}"))
    d = for_scheme(direction, scheme) if direction else {}
    if d.get("type_sizes_max"):
        mx, page_sizes = d["type_sizes_max"], _sizes(base)
        added = sorted(_sizes(m) - page_sizes)
        if added and len(page_sizes) + len(added) > mx:
            out[f"state|{name}|type-scale"] = _finding(
                "direction", "measured", width, f"[{name}] adds {', '.join(f'{x:g}px' for x in added)}: page and state use "
                f"{len(page_sizes) + len(added)} type sizes; the direction allows {mx}", "fonts", key=f"state|{name}|type-scale")
    if d.get("controls_max"):
        mx = d["controls_max"]
        page_styles = (base.get("anatomy") or {}).get("controls") or {}
        styles = (m.get("anatomy") or {}).get("controls") or {}
        added = {k: v for k, v in styles.items() if k not in page_styles}
        if added and len(page_styles) + len(added) > mx:
            out[f"state|{name}|controls"] = _finding(
                "direction", "measured", width, f"[{name}] adds {len(added)} button style(s) ({describe_controls(added, 3)}): page and "
                f"state use {len(page_styles) + len(added)}; the direction allows {mx}", "controls", key=f"state|{name}|controls")
    return list(out.values())


def build_evidence(target: str, viewports: Dict[int, Dict], focus: Optional[List] = None, console: Optional[List[str]] = None,
                   pseudo: Optional[Dict[int, Dict]] = None, captures: Optional[Dict[str, str]] = None,
                   direction: Optional[Dict] = None, references: Optional[Sequence[Tuple[str, Dict, int]]] = None,
                   scheme: Optional[str] = None, setup: Optional[List[str]] = None, states: Optional[Dict[str, Dict]] = None,
                   adaptations: Optional[Dict[int, Dict]] = None) -> Dict:
    """`scheme` is the colour scheme the page was captured in; `setup` says how (theme hooks, a signed-in state), never secrets.
    `states` maps a state name to {width, action, selector, and its measurement "m" or a "navigated" path}."""
    widths = sorted(viewports, reverse=True)
    widest = viewports[widths[0]]
    findings: List[Dict] = []
    fp = fingerprint(widest)
    questions = pattern_questions(widest, fp)
    conformance = None
    if direction is not None:
        conformance = direction_conformance(widest, direction, widths[0], questions, scheme=scheme)
        wide = conformance.pop("findings")
        questions = conformance.pop("questions")
        narrow = narrow_conformance(viewports, direction, scheme)
        # The table describes the widest width; this names aspects off only at narrower ones, so each "off" has a
        # finding. By aspect, not by finding: lists are capped and ranked per width (a colour ninth at 1440 can be
        # eighth at 390), and a different radius at each width is the same aspect off at both.
        wide_rules = {f["key"].split("|")[1] for f in wide}
        only: Dict[int, List[str]] = {}
        for f in narrow:
            rule = f["key"].split("|")[1]
            if rule not in wide_rules:
                aspect = RULE_ASPECTS.get(rule, rule)
                if aspect not in only.setdefault(f["width"], []):
                    only[f["width"]].append(aspect)
        conformance["narrower"] = [{"width": w, "aspects": a} for w, a in sorted(only.items(), reverse=True)]
        attach_sources(wide, widest)
        for f in narrow:
            attach_sources([f], viewports.get(f["width"]))
        findings += wide + narrow
    findings += vision_findings(widest, widths[0])
    for w in widths:
        here = analyse_viewport(viewports[w], w)
        attach_sources(here, viewports[w])
        findings += here
    base_keys = {f["key"] for f in findings}
    for w, pm in sorted((pseudo or {}).items(), reverse=True):
        # Only what longer text newly breaks; anything already broken is reported once, above.
        findings += [f for f in analyse_viewport(pm, w, prefix="pseudo-locale ")
                     if f["key"][len("pseudo-locale "):] not in base_keys]
    adapt_rows: List[Dict] = []
    for w, adapt in sorted((adaptations or {}).items(), reverse=True):
        found, rows = adaptation_findings(adapt, w)
        findings += found
        adapt_rows += rows
    findings += document_findings(widest)
    findings += focus_findings(focus or [])
    state_rows = []
    for name, st in (states or {}).items():
        row = {"name": name, "width": st["width"], "action": st["action"], "selector": st["selector"],
               "steps": st.get("steps") or [], "navigated": st.get("navigated"), "client_route": st.get("client_route"),
               "reloaded": bool(st.get("reloaded")), "network": st.get("network") or [], "offline": bool(st.get("offline")),
               "measured": "m" in st and st["width"] in viewports, "new": []}
        if row["measured"]:
            new = state_findings(name, viewports[st["width"]], st["m"], st["width"], direction, scheme)
            attach_sources(new, st["m"])
            findings += new
            row["new"] = [f["key"] for f in new]
            # Visible text elements the state shows beyond the page: 0 means the measurement saw no change.
            row["text_delta"] = st["m"].get("textElements", 0) - viewports[st["width"]].get("textElements", 0)
        state_rows.append(row)
    tok, token_note = token_findings(widest, widths[0])
    attach_sources(tok, widest)
    findings += tok
    for line in (console or [])[:10]:
        line = line if len(line) <= 200 else (line[:12] + "…" + line[-110:] if line.startswith("HTTP ") else line[:200])
        findings.append(_finding("runtime", "measured", None, line, "console/network", key=f"runtime|{line[:80]}"))
    merged: Dict[str, Dict] = {}
    for f in findings:
        f.pop("trace", None)  # what capture traced is in "source"; the hint itself is not evidence
        if f["key"] in merged:
            m = merged[f["key"]]
            if f["width"] and f["width"] not in m["widths"]:
                m["widths"].append(f["width"])
                fs, ms = f.get("source") or {}, m.get("source") or {}
                if fs.get("traced") and any(fs.get(k) != ms.get(k) for k in ("selector", "file", "line", "declared")):
                    m.setdefault("source_at", {})[str(f["width"])] = fs  # a media query sets it there
                # A direction finding is a measured count against the contract: a narrower layout's own count is kept
                # (8px corners on 1 element at 1440 and on 8 at 390), not folded into the widest width's text.
                if f["check"] == "direction" and f["what"] != m["what"].split("; at ")[0]:
                    m["what"] += f"; at {f['width']}: {f['what']}"
            continue
        f = dict(f, widths=[f["width"]] if f["width"] else [])
        f.pop("width")
        merged[f["key"]] = f
    order = {"measured": 0, "uncertain": 1, "unmeasurable": 2}
    anatomy = anatomy_summary(widest, accent=for_scheme(direction, scheme).get("accent") if direction else None)
    return {
        "target": target,
        "captured_at": _dt.datetime.now().replace(microsecond=0).isoformat(),
        "widths": widths,
        "scheme": scheme,
        "setup": setup or [],
        "captures": captures or {},
        "findings": sorted(merged.values(), key=lambda f: (order[f["confidence"]], f["check"])),
        "token_note": token_note,
        "fingerprint": fp,
        "questions": questions,
        "direction": conformance,
        "anatomy": anatomy,
        "benchmark": ({"references": [{"label": label, "width": w} for label, _, w in references],
                       "rows": benchmark(anatomy, [(label, s) for label, s, _ in references])} if references else None),
        # Traces live on the findings that use them; the measurement keeps none (each would be stored twice).
        "viewports": {str(w): {k: v for k, v in viewports[w].items() if k != "sources"} for w in widths},
        "focus": focus or [],
        "states": state_rows,
        "adaptations": adapt_rows,
    }


def diff_evidence(old: Dict, new: Dict) -> Dict[str, List[Dict]]:
    before = {f["key"]: f for f in old.get("findings", [])}
    after = {f["key"]: f for f in new.get("findings", [])}
    return {
        "resolved": [before[k] for k in before if k not in after],
        "new": [after[k] for k in after if k not in before],
        "persisting": [after[k] for k in after if k in before],
    }


def _cell(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def _code(text: str) -> str:
    """A key as inline code outside a table: one line, and no backtick to end the span early."""
    return "`" + " ".join(str(text).split()).replace("`", "'") + "`"


def accepted_markdown(acc: Optional[Dict]) -> List[str]:
    """The decisions in accepted.json, as they stand against this evidence."""
    if not acc or not any(acc.values()):
        return []
    lines = []
    if acc["accepted"]:
        lines += ["", f"## Accepted: {len(acc['accepted'])}", "",
                  "Findings left on purpose (or, if uncertain, checked and judged fine), with the reason recorded in accepted.json. "
                  "They are not open.", "",
                  "| Check | What | Reason | Until |", "|---|---|---|---|"]
        lines += [f"| {a['check']} | {_cell(a['what'])} | {_cell(a['reason'])} | {a.get('until') or ''} |" for a in acc["accepted"]]
    if acc["refused"]:
        lines += ["", "Not accepted, because accessibility is never traded for decoration (they stay in Findings): "
                  + "; ".join(f"{_code(a['key'])} ({a['basis']})" for a in acc["refused"]) + "."]
    if acc["expired"]:
        lines += ["", "Acceptances past their date, so open again: "
                  + "; ".join(f"{_code(a['key'])} (until {a['until']})" for a in acc["expired"]) + "."]
    if acc["stale"]:
        lines += ["", "Acceptances no finding matches any more (remove them from accepted.json): "
                  + "; ".join(_code(a["key"]) for a in acc["stale"]) + "."]
    return lines


def render_markdown(ev: Dict, diff: Optional[Dict] = None, compared_to: str = "") -> str:
    fnd = open_findings(ev)
    measured = sum(f["confidence"] == "measured" for f in fnd)
    uncertain = sum(f["confidence"] == "uncertain" for f in fnd)
    widest = ev["viewports"][str(ev["widths"][0])]
    lines = [f"# Atelier evidence: {ev['target']}", "",
             f"Captured {ev['captured_at']} at {', '.join(map(str, ev['widths']))} wide"
             + (f", {ev['scheme']} colour scheme" if ev.get("scheme") else "")
             + (f" ({'; '.join(_cell(x) for x in ev['setup'])})" if ev.get("setup") else "") + ".",
             "**measured** = computed from the rendered page (treat as fact). **uncertain** = a heuristic; confirm it in the capture. "
             "Pattern questions are prompts for the brief, never verdicts.", ""]
    if ev.get("captures"):
        lines += ["## Captures", ""] + [f"- {name}: `{path}`" for name, path in ev["captures"].items()] + [""]
    if diff is not None:
        lines += [f"## Since {compared_to}", "",
                  f"{len(diff['resolved'])} resolved, {len(diff['new'])} new, {len(diff['persisting'])} persisting.", ""]
        for label in ("new", "resolved"):
            for f in diff[label][:10]:
                lines.append(f"- {label}: {f['check']}: {_cell(f['what'])} ({_cell(f['where'])})")
        lines.append("")
    lines += [f"## Findings: {measured} measured, {uncertain} uncertain", ""]
    if fnd:
        traced = any(f.get("source") for f in fnd[:MAX_ROWS])
        if traced:  # the rule, file and line that set the value, so a fix lands where the value is decided
            lines += ["| Confidence | Check | Widths | What | Where | Set by |", "|---|---|---|---|---|---|"]
        else:
            lines += ["| Confidence | Check | Widths | What | Where |", "|---|---|---|---|---|"]
        for f in fnd[:MAX_ROWS]:
            widths = ", ".join(map(str, f["widths"])) or "all"
            lines.append(f"| {f['confidence']} | {f['check']} | {widths} | {_cell(f['what'])} | `{_cell(f['where'])}` |"
                         + (f" {_cell(describe_source(f.get('source')) + ''.join(f'; at {w}: ' + describe_source(x) for w, x in (f.get('source_at') or {}).items()))} |"
                            if traced else ""))
        if len(fnd) > MAX_ROWS:
            lines.append(f"\n{len(fnd) - MAX_ROWS} more in evidence.json.")
    else:
        lines.append("None.")
    lines += accepted_markdown(ev.get("accepted"))
    dc = ev.get("direction")
    if dc:
        off = sum(r["result"] == "off" for r in dc["rows"])
        lines += ["", f"## Direction conformance: {_cell(dc['name'])}", "",
                  f"The rendered page at {ev['widths'][0]} (the widest width) against the picked direction: {off} aspect(s) off. "
                  "Each \"off\" row has a `direction` finding above.", "",
                  "| Aspect | Declared | Rendered | Result |", "|---|---|---|---|"]
        lines += [f"| {_cell(r['aspect'])} | {_cell(r['declared'])} | {_cell(r['rendered'])} | {r['result']} |" for r in dc["rows"]]
        if dc.get("narrower"):
            lines += ["", "Off only at narrower widths, each with a `direction` finding above: "
                      + "; ".join(f"{', '.join(n['aspects'])} at {n['width']}" for n in dc["narrower"]) + "."]
    lines += ["", "## Not measured", ""]
    unmeas = widest.get("unmeasurable", [])
    if unmeas:
        samples = "; ".join(f"\"{u['text']}\" ({u['reason']})" for u in unmeas[:4])
        lines.append(f"- Contrast of {len(unmeas)} text element(s) over an image or gradient: judge them in the capture. {samples}")
    toks = widest.get("tokens", {})
    if toks.get("unreadableSheets"):
        lines.append(f"- {toks['unreadableSheets']} cross-origin stylesheet(s) could not be read (tokens and reduced-motion rules there are unseen).")
    if widest["document"].get("iframes"):
        lines.append(f"- {widest['document']['iframes']} iframe(s) not measured.")
    lines.append(f"- Token adherence: {ev['token_note']}.")
    if not widest.get("anatomy"):
        why = f"the measurement failed ({widest['anatomyError']})" if widest.get("anatomyError") else "rerun with the current measure.js"
        lines.append(f"- Anatomy (accent share, text density, gaps, radii, button styles): not in this measurement; {why}.")
    lines.append("- Layout similarity, imagery quality and taste: for the reviewer, from the captures.")
    contrast = sorted(widest.get("text", []), key=lambda g: g["ratio"])[:12]
    if contrast:
        lines += ["", f"## Contrast at {ev['widths'][0]} (lowest first)", "", "| Ratio | Needs | Text | Ground | Size | Sample |", "|---|---|---|---|---|---|"]
        for g in contrast:
            lines.append(f"| {g['ratio']} | {g['required']} | {g['fg']} | {g['bg']} | {g['size']:g}/{g['weight']} | {_cell(g['text'])} |")
    fonts = sorted(widest.get("fonts", {}).items(), key=lambda kv: -kv[1])
    if fonts:
        lines += ["", "## Type", "", "Roles by amount of text (family / size / weight: characters):", ""]
        lines += [f"- {k.replace('|', ' / ')}: {v}" for k, v in fonts[:10]]
        sizes = sorted({float(k.rsplit('|', 2)[1]) for k, _ in fonts})
        lines.append(f"\n{len(sizes)} distinct sizes: {', '.join(f'{s:g}' for s in sizes)}. Loaded web fonts: {', '.join(widest.get('webfonts', [])) or 'none'}.")
        missing = sorted({k.split('|')[0] for k, _ in fonts} - {w for w in widest.get('webfonts', [])}
                         - {f for f in {k.split('|')[0] for k, _ in fonts} if f.lower() in SYSTEM_FONTS})
        if missing:
            lines.append(f"Declared but not loaded as web fonts (fallback unless installed locally): {', '.join(missing)}.")
    fp = ev["fingerprint"]
    palette = cluster_colours([(fl["colour"], fl["area"]) for fl in widest.get("fills", [])])[:8]
    lines += ["", "## Palette", "",
              f"Ground {fp['ground']} ({oklch_text(fp['ground'])}), ink {fp['ink']} ({oklch_text(fp['ink'])}), accent "
              + (f"{fp['accent']} ({oklch_text(fp['accent'])})" if fp["accent"] else "none detected")
              + f". {'Dark' if fp['dark'] else 'Light'} ground. Type: display {fp['display']}, body {fp['body']}.", ""]
    if palette:
        lines.append("Painted area: " + ", ".join(f"{c['colour']} {c['share'] * 100:.0f}%" for c in palette) + ".")
    fv = widest.get("firstViewport") or {}
    if fv.get("largest"):
        lg = fv["largest"]
        lines += ["", "## First viewport", "",
                  f"Largest text {lg['size']:g}px \"{_cell(lg['text'])}\"{' (centred)' if fv.get('centred') else ''}; "
                  f"largest image or media covers {fv.get('mediaShare', 0) * 100:.0f}% of it; {fv.get('actions', 0)} links or buttons."]
    bm, anat = ev.get("benchmark"), ev.get("anatomy")
    if bm:
        refs = bm["references"]
        named = ", ".join(_cell(r["label"]) + " at " + str(r["width"]) for r in refs)
        lines += ["", "## Against the references", "",
                  f"The build at {ev['widths'][0]} beside each reference capture ({named}). "
                  "An inventory, not a score: a note marks where the build "
                  "sits outside the references' range, which is a question for the reviewer, not a defect.", "",
                  "| Measure | Build | " + " | ".join(_cell(r["label"]) for r in refs) + " | Note |",
                  "|---|---|" + "---|" * len(refs) + "---|"]
        lines += [f"| {r['label'].strip()} | {r['build']} | " + " | ".join(r["refs"]) + f" | {r['note']} |" for r in bm["rows"]]
    elif anat:
        lines += ["", f"## Anatomy at {ev['widths'][0]}", "",
                  "Inventory for the brief and the reviewer; capture references with the same tool and pass `--references` to compare. "
                  "n/m = not measured.", "", "| Measure | Value |", "|---|---|"]
        lines += [f"| {label.strip()} | {_fmt(anat.get(key), kind)} |" for key, label, kind in BENCHMARK_ROWS]
    if ev.get("focus"):
        steps = [s for s in ev["focus"] if s]
        lines += ["", "## Keyboard", "", f"Tab order (first {len(steps)}): "
                  + " → ".join(f"`{s['selector']}`{'' if s.get('changed') else ' (no indicator?)'}" for s in steps)]
    if ev.get("states"):
        by_key = {f["key"]: f for f in ev["findings"]}
        lines += ["", "## States", "", "Each state is measured with the page's checks; only what it adds to the page at that width is listed "
                  "(and appears in Findings under `state|<name>|…`). Overlays and first-viewport shares are not checked in a state.", ""]
        for st in ev["states"]:
            acted = st.get("action") != "load"  # rows from 0.5 evidence have an action and no steps list
            how = "; ".join(_cell(x) for x in state_conditions(st)) + (
                "; " if state_conditions(st) and acted else "") + (
                " → ".join(_cell(x) for x in st["steps"]) if len(st.get("steps") or []) > 1
                else f"{st['action']} `{_cell(st['selector'])}`" if acted else "")
            head = f"- **{_cell(st['name'])}** at {st['width']} ({how})" + (
                f", client route {_cell(st['client_route'])}" if st.get("client_route") else "") + (
                ", the page loaded again" if st.get("reloaded") else "")
            # Said once, under the heading, and never as one of the state's findings.
            notes = [f"  - capture note (not a finding): {_cell(r['rule'])} matched no request, so the capture may show the "
                     "normal page. Rules touch only fetch and XHR requests, and capture waits up to 5 s after the steps for "
                     "each; check the glob (`**/api/items` does not match `/api/items?page=1`; `**/api/items*` does), the "
                     "method and the capture." for r in st.get("network") or [] if not r["matched"]]
            head_at = len(lines)
            if st.get("navigated"):
                lines.append(f"{head}: the {st['action']} navigated to {_cell(st['navigated'])}, so it was not measured. "
                             "Target a control that opens something in place, or capture that page on its own.")
            elif not st.get("measured"):
                lines.append(f"{head}: not measured (see the runtime findings).")
            elif not st["new"]:
                seen = st.get("text_delta")
                lines.append(f"{head}: nothing new measured" + (f" ({seen:+d} visible text elements against the page)." if seen else
                             ". The measurement saw no more text than the page: confirm in the capture that the state took effect."
                             if seen == 0 and st["action"] == "click" else "."))
            else:
                lines.append(f"{head}: {len(st['new'])} new:")
                lines += [f"  - {by_key[k]['confidence']}: {_cell(by_key[k]['what'])} (`{_cell(by_key[k]['where'])}`)" for k in st["new"] if k in by_key]
            lines[head_at + 1:head_at + 1] = notes
    if ev.get("adaptations"):
        names = {"spacing": "WCAG text spacing (line height 1.5, letter 0.12em, word 0.16em, paragraphs 2em)",
                 "text": "the browser's text size doubled (16px to 32px)", "contrast": "contrast theme (forced colours)"}
        lines += ["", "## User adaptations", "", "The page as readers set their own browsers, against the same page just before; only "
                  "what the setting breaks is a finding (`text-spacing`, `text-size`, `forced-colours`).", "",
                  "| Adaptation | Width | New findings | Note |", "|---|---|---|---|"]
        for r in ev["adaptations"]:
            lines.append(f"| {names.get(r['adaptation'], r['adaptation'])} | {r['width']} | {r['new'] if r['applied'] else 'not applied'} | {_cell(r['note'])} |")
    if ev.get("questions"):
        lines += ["", "## Pattern questions", "", "Each names a patterns.md entry this page shows. Strike it if the brief chose it; otherwise it is a finding.", ""]
        lines += [f"- **{name}**: {_cell(detail)}. Did the brief choose this?" for name, detail in ev["questions"]]
    if dc and dc.get("embraced"):
        lines += ["", "Struck, because the direction embraces them: " + "; ".join(f"{name} ({_cell(detail)})" for name, detail in dc["embraced"]) + "."]
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------------- ledger

def ledger_path() -> Optional[Path]:
    v = os.environ.get("ATELIER_LEDGER", "").strip()
    if v.lower() in ("off", "0", "false", "no"):
        return None
    return Path(v).expanduser() if v else Path.home() / ".claude" / "atelier" / "ledger.jsonl"


def ledger_read(path: Path) -> List[Dict]:
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            entry = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(entry, dict) and isinstance(entry.get("fingerprint"), dict):
            out.append(entry)
    return out


def ledger_check(entries: List[Dict], fp: Dict, project: str, top: int = 3) -> List[Dict]:
    """Closest fingerprints from *other* projects, most similar first."""
    latest: Dict[str, Dict] = {}
    for e in entries:
        if e.get("project") != project:
            latest[e.get("project", "?")] = e
    scored = []
    for e in latest.values():
        score, overlaps = similarity(fp, e["fingerprint"])
        scored.append({"project": e.get("project"), "date": e.get("date"), "score": score, "overlaps": overlaps})
    return sorted(scored, key=lambda s: -s["score"])[:top]


def ledger_add(path: Path, fp: Dict, project: str, source: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    entry = {"date": _dt.date.today().isoformat(), "project": project, "source": source, "fingerprint": fp}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(entry, sort_keys=True) + "\n")


# --------------------------------------------------------------------------- direction board and sheets

def best_on(colour: str, options: Sequence[str]) -> Tuple[str, float]:
    rgb = hex_to_rgb(colour)
    return max(((o, contrast_ratio(hex_to_rgb(o), rgb)) for o in options), key=lambda oc: oc[1])


def direction_checks(d: Dict) -> List[Dict]:
    """Contrast pre-checks for a proposed palette, before anything is built."""
    g, ink = d["ground"], d["ink"]
    rows = [("ink on ground", ink, g, 4.5)]
    if d.get("muted"):
        rows.append(("muted on ground", d["muted"], g, 4.5))
    if d.get("accent"):
        rows.append(("accent on ground (controls, large text)", d["accent"], g, 3.0))
        on = d.get("on_accent") or best_on(d["accent"], [ink, g, "#ffffff", "#111111"])[0]
        rows.append(("text on accent", on, d["accent"], 4.5))
    out = []
    for label, fg, bg, need in rows:
        r = contrast_ratio(hex_to_rgb(fg), hex_to_rgb(bg))
        out.append({"pair": label, "fg": fg, "bg": bg, "ratio": r, "required": need, "pass": r >= need})
    return out


def _font_stack(name: Optional[str], generic: str) -> str:
    return f"\"{name}\", {generic}" if name else generic


def board_html(directions: List[Dict], webfonts: bool = True) -> str:
    families = sorted({f for d in directions for f in (d.get("display"), d.get("body")) if f and f.lower() not in SYSTEM_FONTS})
    link = ""
    if webfonts:
        # One request per family, so a face without a 700 weight cannot fail the others; a weightless
        # request after it still loads the regular when the bold request is refused.
        for f in families:
            name = f.replace(" ", "+")
            for query in (f"family={name}:wght@400;700", f"family={name}"):
                link += f'<link rel="stylesheet" href="https://fonts.googleapis.com/css2?{html.escape(query)}&display=block">'
    cols = []
    for i, d in enumerate(directions):
        checks = direction_checks(d)
        on_accent = next((c["fg"] for c in checks if c["pair"] == "text on accent"), d["ground"])
        chips = "".join(
            f'<div class="chip"><span style="background:{html.escape(d[k])}"></span>{k} {html.escape(d[k])}</div>'
            for k in ("ground", "ink", "muted", "accent") if d.get(k))
        def verdict(c: Dict) -> str:
            if c["pass"]:
                return f"pass ({c['required']:g})"
            near = nearest_passing(c["fg"], c["bg"], c["required"])
            return f"FAIL ({c['required']:g})" + (f" · try {near[0]}" if near else "")
        table = "".join(
            f'<tr><td>{html.escape(c["pair"])}</td><td>{c["ratio"]}:1</td><td>{html.escape(verdict(c))}</td></tr>'
            for c in checks)
        sketch = f'<pre>{html.escape(d["sketch"])}</pre>' if d.get("sketch") else ""
        stances = [s for s in (
            f"accent ≤ {d['accent_budget'] * 100:g}% of first view" if d.get("accent_budget") else "",
            f"≤ {d['type_sizes_max']} type sizes" if d.get("type_sizes_max") else "",
            f"spacing ×{d['spacing_base']}px" if d.get("spacing_base") else "",
            "radii " + "/".join(str(r) for r in d["radii"]) if d.get("radii") else "",
            f"shadows {d['shadows']}" if d.get("shadows") else "",
            f"motion {d['motion']}" if d.get("motion") else "",
            "avoid " + ", ".join(str(p) for p in d["avoid"]) if d.get("avoid") else "",
        ) if s]
        sketch += f'<p class="stance">{html.escape(" · ".join(stances))}</p>' if stances else ""
        accent = d.get("accent") or d["ink"]
        cols.append(f"""
<section style="background:{html.escape(d['ground'])};color:{html.escape(d['ink'])}">
  <p class="idx" style="font-family:{html.escape(_font_stack(d.get('body'), 'sans-serif'))}">Direction {i + 1}{' · recommended' if d.get('recommended') else ''}</p>
  <h2 style="font-family:{html.escape(_font_stack(d.get('display'), 'serif'))}">{html.escape(d['name'])}</h2>
  <p class="concept" style="font-family:{html.escape(_font_stack(d.get('body'), 'sans-serif'))}">{html.escape(d.get('concept', ''))}</p>
  <div class="spec" style="font-family:{html.escape(_font_stack(d.get('display'), 'serif'))}">Aa Gg 0123456789</div>
  <p class="body" style="font-family:{html.escape(_font_stack(d.get('body'), 'sans-serif'))};{f"color:{html.escape(d['muted'])}" if d.get('muted') else ''}">
    {html.escape(d.get('sample', 'The quick brown fox jumps over the lazy dog. 1,284 items · 3.6% · 12:40'))}</p>
  <p><span class="btn" style="background:{html.escape(accent)};color:{html.escape(on_accent)};font-family:{html.escape(_font_stack(d.get('body'), 'sans-serif'))}">{html.escape(d.get('action', 'Primary action'))}</span></p>
  <div class="meta">
    <div class="chips">{chips}</div>
    <p class="fonts" data-display="{html.escape(d.get('display') or '')}" data-body="{html.escape(d.get('body') or '')}">Display: {html.escape(d.get('display') or 'unset')} · Body: {html.escape(d.get('body') or 'unset')}</p>
    <table>{table}</table>
    {sketch}
  </div>
</section>""")
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Atelier directions</title>{link}
<style>
*{{box-sizing:border-box}} body{{margin:0;display:grid;grid-template-columns:repeat({len(directions)},1fr);min-height:100vh;font:14px/1.4 system-ui,sans-serif}}
section{{padding:48px 40px;display:flex;flex-direction:column;gap:18px}} .idx{{margin:0;font-size:13px;opacity:.75}}
h2{{margin:0;font-size:52px;line-height:1.02;font-weight:700}} .concept{{margin:0;font-size:18px;max-width:34ch}}
.spec{{font-size:72px;line-height:1}} .body{{margin:0;font-size:16px;max-width:40ch}}
.btn{{display:inline-block;padding:12px 20px;font-weight:700;font-size:15px}}
.meta{{margin-top:12px;background:#fff;color:#111;padding:16px;font:12px/1.45 ui-monospace,Menlo,monospace}}
.chips{{display:flex;flex-wrap:wrap;gap:10px}} .chip{{display:flex;align-items:center;gap:6px}} .chip span{{width:18px;height:18px;border:1px solid #0003;display:inline-block}}
table{{border-collapse:collapse;margin-top:8px;width:100%}} td{{padding:2px 6px 2px 0;border-top:1px solid #0001}} pre{{margin:8px 0 0;white-space:pre-wrap}}
.missing{{color:#a00;font-weight:700}} .stance{{margin:8px 0 0}}
</style></head><body>{''.join(cols)}</body></html>"""


def sheet_html(images: Sequence[Path], labels: Sequence[str], crop: Optional[int]) -> str:
    cells = []
    for img, label in zip(images, labels):
        style = f"height:{crop}px;overflow:hidden" if crop else ""
        cells.append(f'<figure><figcaption>{html.escape(label)}</figcaption><div style="{style}"><img src="{img.resolve().as_uri()}"></div></figure>')
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Atelier sheet</title><style>
body{{margin:0;padding:24px;background:#d9d9d6;display:grid;grid-template-columns:repeat({len(cells)},1fr);gap:24px;align-items:start;font:600 15px system-ui,sans-serif}}
figure{{margin:0}} figcaption{{margin-bottom:8px}} img{{width:100%;display:block;outline:1px solid #0002}}
</style></head><body>{''.join(cells)}</body></html>"""


# --------------------------------------------------------------------------- browser (Playwright, imported lazily)

def _playwright():
    try:
        from playwright.sync_api import sync_playwright  # noqa: WPS433
    except ImportError:
        sys.exit("Playwright for Python is not installed: pip install playwright && python -m playwright install chromium\n"
                 "Other browser tools can load scripts/measure.js, save atelierMeasure() as JSON, and run `atelier.py report`.")
    return sync_playwright


def _url(target: str) -> str:
    if re.match(r"^[a-zA-Z][\w+.-]*://", target) or target.startswith(("about:", "data:")):
        return target
    try:
        p = Path(target)
        return p.resolve().as_uri() if p.exists() else target
    except OSError:
        return target


def _settle(page, settle_ms: int, idle: bool = True) -> None:
    """`idle` False skips waiting for the network to go quiet: a state that holds a request never would."""
    try:
        if idle:
            page.wait_for_load_state("networkidle", timeout=10000)
    except Exception:  # noqa: BLE001 - long-polling pages never go idle; carry on
        pass
    page.evaluate("document.fonts ? document.fonts.ready.then(() => true) : true")
    page.evaluate("""async () => {
        const se = document.scrollingElement || document.documentElement;
        const step = Math.max(200, innerHeight * 0.8);
        for (let y = 0, n = 0; y < se.scrollHeight && n < 60; y += step, n++) { scrollTo(0, y); await new Promise(r => setTimeout(r, 120)); }
        scrollTo(0, 0); await new Promise(r => setTimeout(r, 120));
    }""")
    page.wait_for_timeout(settle_ms)


def _height(width: int) -> int:
    return DEFAULT_HEIGHTS.get(width, 844 if width <= 480 else round(width * 0.625))


def parse_state(spec: str) -> Tuple[int, str, str, str]:
    """'390:menu=click:button.menu-toggle' -> (390, 'menu', 'click', 'button.menu-toggle')."""
    m = re.fullmatch(r"(\d+):([\w-]+)=(?:(click|hover|focus):)?(.+)", spec.strip())
    if not m:
        raise argparse.ArgumentTypeError(f"state must look like 390:menu=click:button.menu, got {spec!r}")
    return int(m.group(1)), m.group(2), m.group(3) or "click", m.group(4)


# ---- states as steps ------------------------------------------------------------------------------------------------

# Each step is one object with exactly one verb key. Its value is the selector the step acts on (for press, the key).
STEP_VERBS = ("click", "hover", "focus", "fill", "select", "check", "press", "wait")
STEP_EXTRA = {"fill": {"text"}, "select": {"value"}, "press": {"on"}, "wait": {"timeout"}}
STEP_NEEDS = {"fill": "text", "select": "value"}


def validate_states(data, widths: Sequence[int], taken: Sequence[Tuple[str, int]] = ()) -> Tuple[List[Dict], List[str]]:
    """A states file ([{name, width, steps: [...]}, ...]) as state specs, and every problem with it."""
    errs: List[str] = []
    specs: List[Dict] = []
    if not isinstance(data, list) or not data:
        return [], ["a states file holds a non-empty list of states: [{\"name\": ..., \"width\": ..., \"steps\": [...]}]"]
    seen = set(taken)
    for i, st in enumerate(data, 1):
        where = f"state {i}"
        if not isinstance(st, dict):
            errs.append(f"{where} must be an object")
            continue
        name, width, steps = st.get("name"), st.get("width"), st.get("steps")
        if isinstance(name, str) and name:
            where = f"state {name!r}"
        for k in st:
            if k not in ("name", "width", "steps", "network", "offline", "notes"):
                errs.append(f"{where}: unknown key {k!r} (a state has name, width, steps, network, offline and notes)")
        if not isinstance(name, str) or not re.fullmatch(r"[\w-]+", name):
            errs.append(f"{where}: name must be letters, digits, - and _, such as signup-error")
        elif name in RESERVED_STATES or name.startswith("vision-"):
            errs.append(f"{where}: the name is reserved; choose another")
        if isinstance(width, bool) or not isinstance(width, int):
            errs.append(f"{where}: width must be one of the captured widths, such as {widths[0]}")
        elif width not in widths:
            errs.append(f"{where}: width {width} is not in --widths {','.join(map(str, widths))}")
        if isinstance(name, str) and isinstance(width, int):
            if (name, width) in seen:
                errs.append(f"{where}: two states are named {name!r} at {width}")
            seen.add((name, width))
        offline = st.get("offline", False)
        if not isinstance(offline, bool):
            errs.append(f"{where}: offline is true or false")
        rules = validate_rules(st.get("network", []), where, errs)
        conditioned = bool(st.get("network")) or offline is True
        if steps is None and conditioned:
            steps = []  # a loading or empty state needs no action
        if not isinstance(steps, list) or (not steps and not conditioned):
            errs.append(f"{where}: steps must be a non-empty list, such as [{{\"click\": \"button.menu\"}}], "
                        "unless the state has network rules or offline")
            continue
        clean = []
        for j, step in enumerate(steps, 1):
            at = f"{where}, step {j}"
            verbs = [k for k in (step if isinstance(step, dict) else {}) if k in STEP_VERBS]
            if not isinstance(step, dict) or len(verbs) != 1:
                errs.append(f"{at}: give exactly one of {', '.join(STEP_VERBS)}, such as {{\"click\": \"#menu\"}}")
                continue
            verb = verbs[0]
            target = step[verb]
            for k in step:
                if k != verb and k not in STEP_EXTRA.get(verb, ()):
                    allowed = sorted(STEP_EXTRA.get(verb, ()))
                    errs.append(f"{at}: {k!r} does not go with {verb}" + (f" (it takes {', '.join(allowed)})" if allowed else ""))
            if not isinstance(target, str) or not target.strip():
                errs.append(f"{at}: {verb} needs " + ("a key such as Escape or Meta+K" if verb == "press" else "a selector"))
            need = STEP_NEEDS.get(verb)
            if need and not isinstance(step.get(need), str):
                errs.append(f"{at}: {verb} needs {need!r} (a string)")
            if verb == "press" and "on" in step and not (isinstance(step["on"], str) and step["on"].strip()):
                errs.append(f"{at}: 'on' must be a selector")
            if verb == "wait" and "timeout" in step and (isinstance(step["timeout"], bool) or not isinstance(step["timeout"], int)
                                                         or not 100 <= step["timeout"] <= 30000):
                errs.append(f"{at}: timeout is in milliseconds, from 100 to 30000")
            clean.append(dict(step, verb=verb))
        if isinstance(name, str) and isinstance(width, int):
            specs.append({"name": name, "width": width, "steps": clean, "network": rules, "offline": offline is True})
    return specs, errs


RULE_ACTIONS = ("hold", "fail", "respond")
RULE_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")


def validate_rules(rules, where: str, errs: List[str]) -> List[Dict]:
    """A state's network rules: {match, method?, hold | fail | respond: {status, json | body, content_type?}}."""
    if not isinstance(rules, list):
        errs.append(f"{where}: network must be a list of rules, such as [{{\"match\": \"**/api/items*\", \"hold\": true}}]")
        return []
    clean = []
    for i, r in enumerate(rules, 1):
        at = f"{where}, network rule {i}"
        if not isinstance(r, dict):
            errs.append(f"{at} must be an object")
            continue
        for k in r:
            if k not in ("match", "method") + RULE_ACTIONS:
                errs.append(f"{at}: unknown key {k!r} (a rule has match, method, and one of hold, fail, respond)")
        if not isinstance(r.get("match"), str) or not r["match"].strip():
            errs.append(f"{at}: match must be a URL glob, such as **/api/items*")
        if "method" in r and (not isinstance(r["method"], str) or r["method"].upper() not in RULE_METHODS):
            errs.append(f"{at}: method is one of {', '.join(RULE_METHODS)}")
        actions = [a for a in RULE_ACTIONS if a in r]
        if len(actions) != 1:
            errs.append(f"{at}: give exactly one of hold, fail, respond")
            continue
        action = actions[0]
        if action in ("hold", "fail") and r[action] is not True:
            errs.append(f"{at}: {action} is true")
        if action == "respond":
            resp = r["respond"]
            if not isinstance(resp, dict):
                errs.append(f"{at}: respond is an object such as {{\"status\": 200, \"json\": []}}")
                continue
            for k in resp:
                if k not in ("status", "json", "body", "content_type"):
                    errs.append(f"{at}: unknown respond key {k!r} (status, json, body, content_type)")
            status = resp.get("status", 200)
            if isinstance(status, bool) or not isinstance(status, int) or not 100 <= status <= 599:
                errs.append(f"{at}: status is an HTTP status from 100 to 599")
            if "json" in resp and "body" in resp:
                errs.append(f"{at}: respond takes json or body, not both")
            if "body" in resp and not isinstance(resp["body"], str):
                errs.append(f"{at}: body is a string; use json for data")
            if "content_type" in resp and not isinstance(resp["content_type"], str):
                errs.append(f"{at}: content_type is a string such as text/html")
        method = r.get("method")
        clean.append(dict(r, action=action, method=method.upper() if isinstance(method, str) else ""))
    return clean


def state_conditions(st: Dict) -> List[str]:
    """A state row's network rules (with what each matched) and offline, as evidence shows them."""
    out = [f"{r['rule']} (matched {r['matched']})" for r in st.get("network") or []]
    return out + (["offline"] if st.get("offline") else [])


def describe_rule(rule: Dict) -> str:
    """A rule as evidence shows it. A response body is never written down."""
    # The glob as written, cut at its query: a query in a URL can carry a token.
    glob = rule["match"].split("?")[0] + ("?…" if "?" in rule["match"] else "")
    who = f"{rule['method'] or 'any'} {glob}"
    if rule["action"] == "hold":
        return f"{who} held"
    if rule["action"] == "fail":
        return f"{who} failed"
    resp = rule["respond"]
    kind = " JSON" if "json" in resp else " text" if "body" in resp else ""
    return f"{who} answered {resp.get('status', 200)}{kind}"


def _request_id(request) -> Tuple[str, str, int]:
    """One request, as the route handler and the response and console listeners all see it."""
    return (request.method, request.url, id(request))


def install_rules(ctx, rules: Sequence[Dict], counts: List[int], routed: set, held: List) -> None:
    """Route each rule on a state's own context. Only fetch and XHR requests: holding the page, a script or a stylesheet
    would block the page's load. The latest route is tried first, so rules are added in reverse: the first rule wins."""
    for i in reversed(range(len(rules))):
        rule = rules[i]

        def handler(route, request=None, i=i, rule=rule):
            request = request or route.request
            if (request.resource_type not in ("fetch", "xhr") or request.is_navigation_request()
                    or (rule["method"] and request.method != rule["method"])):
                route.fallback()
                return
            counts[i] += 1
            # What it answered or broke is the state working, not a runtime finding. The request itself, not its URL: a
            # GET to the address a POST rule answered is still the app's own, and its failure still counts.
            routed.add(_request_id(request))
            routed.add(request.url)  # a console line names only the address; the HTTP line is matched by the request
            if rule["action"] == "hold":
                held.append(route)
            elif rule["action"] == "fail":
                route.abort()
            else:
                resp = rule["respond"]
                # JSON is serialised here, so null is sent as null and a content_type given with it is kept.
                is_json = "json" in resp
                route.fulfill(status=resp.get("status", 200),
                              body=json.dumps(resp["json"]) if is_json else resp.get("body", ""),
                              content_type=resp.get("content_type", "application/json" if is_json else "text/plain"))
        ctx.route(rule["match"], handler)


def load_states(path: str, widths: Sequence[int], taken: Sequence[Tuple[str, int]] = ()) -> List[Dict]:
    p = Path(path)
    if not p.is_file():
        sys.exit(f"--states: no such file: {path}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        sys.exit(f"--states {path}: not valid JSON ({exc})")
    specs, errs = validate_states(data, widths, taken)
    if errs:
        sys.exit(f"--states {path}:\n  " + "\n  ".join(errs))
    return specs


def state_spec(flag: Tuple[int, str, str, str]) -> Dict:
    """A --state WIDTH:NAME=ACTION:SELECTOR as a one-step state."""
    w, name, action, selector = flag
    return {"name": name, "width": w, "steps": [{"verb": action, action: selector}], "network": [], "offline": False}


def describe_step(step: Dict) -> str:
    """A step as evidence shows it. What is typed or chosen is never written down, only its length."""
    verb = step["verb"]
    if verb == "fill":
        return f"fill {step['fill']} ({len(step.get('text', ''))} characters)"
    if verb == "select":
        return f"select an option in {step['select']}"
    if verb == "press":
        return f"press {step['press']}" + (f" on {step['on']}" if step.get("on") else "")
    if verb == "wait":
        return f"wait for {step['wait']}"
    return f"{verb} {step[verb]}"


def typed_values(specs: Sequence[Dict]) -> List[str]:
    """What the steps type or choose, longest first. Four characters or more: shorter strings match too much page text."""
    vals = {x.get(k) for spec in specs for x in spec["steps"] for k in ("text", "value")}
    return sorted((v for v in vals if isinstance(v, str) and len(v.strip()) >= 4), key=len, reverse=True)


def redact(text: str, secrets: Sequence[str]) -> str:
    """`text` without any typed value, as typed or as a URL carries it (percent-encoded, spaces as + or %20)."""
    for v in secrets:
        for form in dict.fromkeys((v, urllib.parse.quote(v, safe=""), urllib.parse.quote_plus(v), urllib.parse.quote(v))):
            text = text.replace(form, "…")
    return text


def scrub(ev: Dict, secrets: Sequence[str]) -> Dict:
    """Evidence with typed values removed where the page can echo them back ("No account for name@example.com").

    That is finding text, and the key of a runtime finding (a console line). The page's own measurements are taken
    before anything is typed and a state's are not stored, so selectors, paths and other keys are left as they are."""
    if not secrets:
        return ev

    def clean(text: str) -> str:
        return redact(text, secrets)
    findings = []
    for f in ev.get("findings", []):
        f = dict(f, what=clean(f["what"]))
        if f["key"].startswith("runtime|"):
            f["key"] = clean(f["key"])
        findings.append(f)
    return dict(ev, findings=findings)


class StepFailed(Exception):
    def __init__(self, index: int, step: Dict, reason: str):
        super().__init__(f"step {index} ({describe_step(step)}) failed: {reason}")


def run_steps(page, steps: Sequence[Dict]) -> None:
    """Perform a state's steps in order. A failure names the step; a typed value never appears in the message."""
    for i, step in enumerate(steps, 1):
        verb = step["verb"]
        try:
            if verb == "press":
                if step.get("on"):
                    page.locator(step["on"]).first.press(step["press"], timeout=5000)
                else:
                    page.keyboard.press(step["press"])
            elif verb == "wait":
                page.locator(step["wait"]).first.wait_for(state="visible", timeout=step.get("timeout", 5000))
            else:
                loc = page.locator(step[verb]).first
                if verb == "fill":
                    loc.fill(step["text"], timeout=5000)
                elif verb == "select":
                    loc.select_option(step["value"], timeout=5000)
                else:
                    getattr(loc, verb)(timeout=5000)
        except Exception as exc:  # noqa: BLE001
            reason = (str(exc).splitlines() or [type(exc).__name__])[0]
            reason = redact(reason, [x for x in (step.get("text"), step.get("value")) if x])
            raise StepFailed(i, step, reason[:120]) from None



def _measure(page, script: str, call: str = "atelierMeasure()"):
    """Inject measure.js and run it; works on SVG documents and survives one late navigation."""
    for attempt in (1, 2):
        try:
            page.evaluate(script)
            return page.evaluate(call)
        except Exception:  # noqa: BLE001 - "Execution context was destroyed" after a redirect
            if attempt == 2:
                raise
            page.wait_for_load_state("load")
            page.wait_for_timeout(500)


def _check_compare(path: Optional[str]) -> None:
    if path and not Path(path).is_file():
        sys.exit(f"--compare: no such file: {path}")


RESERVED_STATES = {"viewport", "pseudo-locale", "reduced-motion"}
VISION_KINDS = ("deuteranopia", "protanopia", "tritanopia", "achromatopsia")


def _context_inputs(args) -> Tuple[Optional[Dict], Optional[List[Tuple[str, Dict, int]]]]:
    """The direction contract and reference anatomies, checked before any browser starts."""
    _check_compare(args.compare)
    direction = load_direction(args.direction) if args.direction else None
    references = load_references(args.references) if args.references else None
    return direction, references


def traceable(m: Dict, width: int, direction: Optional[Dict], scheme: Optional[str]) -> List[Dict]:
    """The findings one measurement will give, with what each would trace: a superset of what build_evidence keeps
    (it drops some direction rules at narrower widths), computed by the same functions."""
    out = analyse_viewport(m, width)
    if direction is not None:
        out += direction_conformance(m, direction, width, [], scheme=scheme)["findings"]
    return out + token_findings(m, width)[0]


def capture_page(browser, url: str, out: Path, args, widths: Sequence[int], ctx_opts: Optional[Dict] = None) -> Dict:
    """Capture and measure one page in an open browser: each width, the focus probe, vision, states, pseudo-locale
    and reduced motion, as `args` asks. Returns the raw parts for build_evidence and the URL the first load landed on."""
    ctx_opts = dict(ctx_opts or {})
    init = ctx_opts.pop("init_script", None)  # theme hooks run before the page's own scripts
    script = MEASURE_JS.read_text(encoding="utf-8")
    viewports, pseudo, captures, console, focus = {}, {}, {}, [], []
    states: Dict[str, Dict] = {}
    landed, status = "", None
    direction = getattr(args, "direction_contract", None)
    trace_on = not getattr(args, "no_trace", True)  # capture traces unless --no-trace; survey never does

    def open_page(w: int, routed: Optional[set] = None, block_workers: bool = False, quiet: Optional[Dict] = None):
        """A context at width `w`. `routed` holds the URLs a state's rules answered or broke, and `quiet["offline"]` is
        set once a state takes the browser offline: those failed requests are the state doing what it was asked, not
        findings. A page error the app throws is still reported."""
        routed = routed if routed is not None else set()
        quiet = quiet if quiet is not None else {}
        extra = {"service_workers": "block"} if block_workers else {}  # a worker's answers bypass routing
        c = browser.new_context(viewport={"width": w, "height": _height(w)}, bypass_csp=True, **ctx_opts, **extra)  # measure.js is injected
        if init:
            c.add_init_script(init)
        pg = c.new_page()

        def on_console(msg) -> None:
            if msg.type != "error":
                return
            if msg.text.startswith("Failed to load resource") and (quiet.get("offline") or (msg.location or {}).get("url") in routed):
                return
            # Kept whole here and cut when evidence is built, so a typed value is removed before any cut can split it.
            console.append(f"console error: {msg.text[:4000]}")
        pg.on("console", on_console)
        pg.on("pageerror", lambda exc: console.append(f"page error: {str(exc)[:4000]}"))
        # Scheme, host and path: a query can carry a token or what a form sent.
        pg.on("response", lambda r: r.status >= 400 and _request_id(r.request) not in routed
              and console.append(f"HTTP {r.status}: {failed_address(r.url, url)}"))
        return c, pg

    for w in widths:
        ctx, page = open_page(w)
        resp = page.goto(url, wait_until="load", timeout=args.timeout * 1000)
        if not landed:
            landed, status = page.url, (resp.status if resp is not None else None)
        _settle(page, args.settle)
        shot = out / f"{w}.png"
        try:
            page.screenshot(path=str(shot), full_page=True, timeout=20000)
        except Exception:  # noqa: BLE001 - e.g. standalone SVG documents
            page.screenshot(path=str(shot), timeout=20000)
            console.append(f"capture at {w}: full-page screenshot failed; {shot.name} is the viewport only")
        captures[f"{w} full page"] = str(shot)
        if w <= 480:
            vshot = out / f"{w}-viewport.png"
            page.screenshot(path=str(vshot))
            captures[f"{w} viewport"] = str(vshot)
        viewports[w] = _measure(page, script)
        if getattr(args, "primary", None):
            viewports[w]["primary"] = dict(page.evaluate("s => atelierPrimary(s)", args.primary), declared=args.primary)
        if getattr(args, "squint", False):
            # The squint test, for the reviewer: the first view blurred, so only mass, contrast and placement remain.
            page.evaluate("scrollTo({top: 0, left: 0, behavior: 'instant'})")
            prev = page.evaluate("""() => { const s = document.documentElement.style;
                const p = [s.getPropertyValue('filter'), s.getPropertyPriority('filter')];
                s.setProperty('filter', 'blur(8px)', 'important'); return p; }""")
            qshot = out / f"{w}-squint.png"
            page.wait_for_timeout(100)
            page.screenshot(path=str(qshot))
            captures[f"{w} squint"] = str(qshot)
            page.evaluate("p => { const s = document.documentElement.style; s.removeProperty('filter'); if (p[0]) s.setProperty('filter', p[0], p[1]); }", prev)
        if trace_on:  # before the keyboard probe moves focus: trace the page as it was measured
            viewports[w]["sources"] = trace_findings(page, url, traceable(viewports[w], w, direction, args.scheme))
        if w == max(widths):
            page.mouse.move(0, 0)
            _measure(page, script, "atelierFocusSnapshot()")
            seen_idx = set()
            for _ in range(args.tabs):
                page.keyboard.press("Tab")
                page.wait_for_timeout(220)
                step = page.evaluate("atelierFocusCheck()")
                if step and step.get("index", -1) >= 0:
                    if step["index"] in seen_idx:
                        break  # focus wrapped around the page
                    seen_idx.add(step["index"])
                focus.append(step)
            page.evaluate("document.activeElement && document.activeElement.blur && document.activeElement.blur()")
        if args.vision and w == max(widths):
            # Chromium simulates the deficiency at paint time; screenshots for the reviewer, first viewport only.
            cdp = None
            try:
                cdp = ctx.new_cdp_session(page)
                page.evaluate("scrollTo(0, 0)")
                for kind in VISION_KINDS:
                    cdp.send("Emulation.setEmulatedVisionDeficiency", {"type": kind})
                    vshot = out / f"{w}-vision-{kind}.png"
                    page.screenshot(path=str(vshot))
                    captures[f"{w} vision {kind}"] = str(vshot)
            except Exception as exc:  # noqa: BLE001 - CDP is Chromium-only
                console.append(f"vision captures not taken: {str(exc).splitlines()[0][:100]}")
            finally:
                # Never let a simulation leak into the state and pseudo-locale captures that follow.
                if cdp is not None:
                    try:
                        cdp.send("Emulation.setEmulatedVisionDeficiency", {"type": "none"})
                        cdp.detach()
                    except Exception:  # noqa: BLE001
                        pass
        width_page = page
        specs = getattr(args, "state_specs", None)
        if specs is None:
            specs = [state_spec(f) for f in args.state]
        for spec in specs:
            if spec["width"] != w:
                continue
            name, steps = spec["name"], spec["steps"]
            rules, offline = spec.get("network") or [], spec.get("offline", False)
            last = steps[-1] if steps else None
            st: Dict = {"width": w, "action": last["verb"] if len(steps) == 1 else "steps" if steps else "load",
                        "selector": (last.get("on") or last[last["verb"]]) if last else "",
                        "steps": [describe_step(x) for x in steps]}
            if rules:
                st["network"] = [{"rule": describe_rule(r), "matched": 0} for r in rules]
            if offline:
                st["offline"] = True
            # A name used at two widths (390:menu and 1440:menu) keeps both, as menu-390 and menu-1440.
            states[name if sum(x["name"] == name for x in specs) == 1 else f"{name}-{w}"] = st
            # Each state starts from a fresh load in its own browser context, so no earlier click, hover or focus, and no
            # cookie or stored setting an earlier state wrote (a dismissed banner, a chosen theme), leaks into it. Its
            # network rules live and die with that context.
            routed: set = set()
            counts = [0] * len(rules)
            held: List = []
            quiet: Dict = {}
            sctx, page = open_page(w, routed, block_workers=bool(rules), quiet=quiet)
            try:
                install_rules(sctx, rules, counts, routed, held)
                page.goto(url, wait_until="load", timeout=args.timeout * 1000)
                _settle(page, min(args.settle, 600), idle=not any(r["action"] == "hold" for r in rules))
                if offline:
                    quiet["offline"] = True
                    sctx.set_offline(True)
                page.mouse.move(0, 0)
                here = page.url  # where the load landed (after any redirect): the state is of this page
                # A marker on this document: gone after the steps means a new page loaded; still there with a new URL
                # means the app changed route in place (pushState, a hash route), a state of this page, measured.
                marker = f"atelier-{w}-{name}"
                try:
                    page.evaluate("m => { window.__atelierDocument = m; }", marker)
                except Exception:  # noqa: BLE001 - a late redirect or reload replaced the document: mark the one it settled on
                    page.wait_for_load_state("load", timeout=args.timeout * 1000)
                    here = page.url
                    page.evaluate("m => { window.__atelierDocument = m; }", marker)
                run_steps(page, steps)
                # Apps fetch after hydration, often after load: wait until every rule has met its request.
                deadline = time.monotonic() + 5
                while not all(counts) and time.monotonic() < deadline:
                    page.wait_for_timeout(100)
                if not last or last["verb"] != "wait":
                    page.wait_for_timeout(450)  # after a wait step, what was waited for is already there
                sshot = out / f"{w}-{name}.png"
                page.screenshot(path=str(sshot))
                captures[f"{w} {name}"] = str(sshot)
                try:
                    same_document = page.evaluate("() => window.__atelierDocument") == marker
                except Exception:  # noqa: BLE001 - the context was destroyed by a navigation still under way
                    page.wait_for_load_state("load", timeout=args.timeout * 1000)
                    same_document = False
                if not same_document and not _same_page(page.url, here):
                    # Another page is not a state of this one. Path only: a query can carry a token.
                    st["navigated"] = route_label(_bare(page.url).split("?")[0], url)
                else:
                    if not same_document:
                        # The same page loaded again, as a server-rendered form does when it shows its errors.
                        st["reloaded"] = True
                    elif not _same_url(page.url, here):
                        st["client_route"] = route_label(_bare(page.url).split("?")[0], url)
                    st["m"] = _measure(page, script)  # read-only: no scroll, blur or pointer move, so the state stays open
                    if trace_on:
                        st["m"]["sources"] = trace_findings(
                            page, url, state_findings(name, viewports[w], st["m"], w, direction, args.scheme))
            except StepFailed as exc:
                console.append(f"state {name} at {w}: {exc}")
            except Exception as exc:  # noqa: BLE001
                console.append(f"state {name} at {w}: {(str(exc).splitlines() or [type(exc).__name__])[0][:120]}")
            finally:
                if rules:  # what each rule met, also when a step or the load failed
                    st["network"] = [{"rule": describe_rule(r), "matched": n} for r, n in zip(rules, counts)]
                # A held request is left held: closing the context ends it without telling the page it failed, which
                # could make the app throw and add a runtime error the capture itself caused.
                sctx.close()
        page = width_page
        if args.pseudo_locale and w in (max(widths), min(widths)):
            page.goto(url, wait_until="load", timeout=args.timeout * 1000)  # a fresh load after the focus probe
            _settle(page, args.settle)
            _measure(page, script, "atelierPseudoLocalize()")
            page.wait_for_timeout(200)
            pshot = out / f"{w}-pseudo-locale.png"
            page.screenshot(path=str(pshot), full_page=True)
            captures[f"{w} pseudo-locale"] = str(pshot)
            pseudo[w] = page.evaluate("atelierMeasure()")
        ctx.close()
    if not args.no_reduced_motion:
        w = max(widths)
        ctx = browser.new_context(viewport={"width": w, "height": _height(w)}, reduced_motion="reduce", **ctx_opts)
        if init:
            ctx.add_init_script(init)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=args.timeout * 1000)
        _settle(page, 300)
        rshot = out / f"{w}-reduced-motion.png"
        page.screenshot(path=str(rshot), full_page=True)
        captures[f"{w} reduced motion"] = str(rshot)
        ctx.close()
    adaptations = capture_adaptations(browser, url, out, args, widths, ctx_opts, init, script, captures, console) \
        if getattr(args, "adapt", None) else {}
    seen, unique = set(), []
    for c in console:
        if c not in seen:
            seen.add(c)
            unique.append(c)
    return {"viewports": viewports, "pseudo": pseudo, "captures": captures, "console": unique, "focus": focus,
            "landed": landed or url, "status": status, "states": states, "adaptations": adaptations}


# User adaptations: settings readers change in their own browser. WCAG 1.4.12's test values, as the W3C's Understanding
# document and the text-spacing bookmarklet set them; adopted as a constructed sheet, which a page's CSP cannot refuse.
# A reader's own stylesheet outranks the author's !important; `:is(#_#_#_, *)` matches everything with three ids'
# specificity, the nearest an author-level sheet gets to that.
ADAPTATIONS = ("spacing", "text", "contrast")
TEXT_SPACING_CSS = (":is(#_#_#_,*){line-height:1.5!important;letter-spacing:.12em!important;word-spacing:.16em!important}"
                    ":is(#_#_#_,p){margin-bottom:2em!important}")
TEXT_SIZE = {"standard": 32, "fixed": 26}  # Chromium's defaults are 16 and 13: the reader's text size, doubled
_SPACING_ON = "s => { const sh = new CSSStyleSheet(); sh.replaceSync(s); document.adoptedStyleSheets = [...document.adoptedStyleSheets, sh]; window.__atelierSpacing = sh; }"
_SPACING_OFF = "() => { document.adoptedStyleSheets = document.adoptedStyleSheets.filter(x => x !== window.__atelierSpacing); }"


def capture_adaptations(browser, url: str, out: Path, args, widths: Sequence[int], ctx_opts: Dict, init: Optional[str],
                        script: str, captures: Dict[str, str], console: List[str]) -> Dict[int, Dict]:
    """The page under each reader setting, at the widest and narrowest widths, on a fresh load: what each adaptation
    breaks is measured against the same page, just before, so only what the setting breaks is reported."""
    result: Dict[int, Dict] = {}
    for w in sorted({max(widths), min(widths)}, reverse=True):
        ctx = browser.new_context(viewport={"width": w, "height": _height(w)}, **ctx_opts)
        if init:
            ctx.add_init_script(init)
        page = ctx.new_page()
        row: Dict = {"requested": list(args.adapt)}
        try:
            page.goto(url, wait_until="load", timeout=args.timeout * 1000)
            _settle(page, args.settle)
            row["base"] = _measure(page, script, "atelierAdaptProbe(true)")

            def shot(name: str) -> None:
                path = out / f"{w}-{name}.png"
                page.screenshot(path=str(path), full_page=True)
                captures[f"{w} {name.replace('-', ' ')}"] = str(path)

            if "spacing" in args.adapt:
                page.evaluate(_SPACING_ON, TEXT_SPACING_CSS)
                page.wait_for_timeout(250)
                row["spacing"] = page.evaluate("atelierAdaptProbe()")
                row["spacing-held"] = page.evaluate("atelierSpacingHeld()")
                shot("text-spacing")
                page.evaluate(_SPACING_OFF)
                page.wait_for_timeout(250)
                row["spacing-undone"] = page.evaluate("atelierAdaptProbe()")
            if "text" in args.adapt:
                cdp = ctx.new_cdp_session(page)
                cdp.send("Page.setFontSizes", {"fontSizes": TEXT_SIZE})
                page.wait_for_timeout(250)
                row["text"] = page.evaluate("atelierAdaptProbe()")
                shot("text-size")
                cdp.send("Page.setFontSizes", {"fontSizes": {"standard": 16, "fixed": 13}})
                cdp.detach()
                page.wait_for_timeout(250)
                row["text-undone"] = page.evaluate("atelierAdaptProbe()")
            if "contrast" in args.adapt:
                page.evaluate("atelierForcedSnapshot()")
                for palette in ("light", "dark"):  # Windows offers light and dark contrast themes
                    page.emulate_media(forced_colors="active", color_scheme=palette)
                    page.wait_for_timeout(250)
                    row[f"contrast-{palette}"] = page.evaluate("atelierForcedCheck()")
                    shot(f"contrast-{palette}")
        except Exception as exc:  # noqa: BLE001 - an adaptation that cannot run is noted, never the end of the capture
            console.append(f"adaptations at {w}: {(str(exc).splitlines() or [type(exc).__name__])[0][:120]}")
        finally:
            ctx.close()
        result[w] = row
    return result


def theme_setup(args, scheme: Optional[str]) -> Tuple[Dict, List[str]]:
    """Browser context options for one colour scheme, and notes for evidence (what was set, never a value that could be secret).

    `prefers-color-scheme` is emulated for the scheme. Many apps switch themes by a class on <html> or a stored setting
    instead, so the --dark-* hooks run before the page's own scripts when the scheme is dark."""
    opts: Dict = {}
    notes: List[str] = []
    js: List[str] = []
    if scheme:
        opts["color_scheme"] = scheme
    if scheme == "dark":
        for cls in args.dark_class or []:
            js.append("(function (c) { var add = function () { if (document.documentElement) document.documentElement.classList.add(c); };"
                      " add(); document.addEventListener('DOMContentLoaded', add); })(" + json.dumps(cls) + ");")
            notes.append(f"class {cls} on <html>")
        for kv in args.dark_storage or []:
            key, _, value = kv.partition("=")
            js.append("try { localStorage.setItem(" + json.dumps(key) + ", " + json.dumps(value) + "); } catch (e) {}")
            notes.append(f"localStorage {key} set")
        if args.dark_script:
            js.append(Path(args.dark_script).read_text(encoding="utf-8"))
            notes.append(f"init script {Path(args.dark_script).name}")
    if getattr(args, "storage_state", None):
        opts["storage_state"] = args.storage_state
        notes.append("signed in with --storage-state")
    if js:
        opts["init_script"] = "\n".join(js)
    return opts, notes


def _check_setup(args, schemes: Sequence[Optional[str]]) -> None:
    hooks = bool(args.dark_class or args.dark_storage or args.dark_script)
    if hooks and "dark" not in schemes:
        sys.exit("--dark-class, --dark-storage and --dark-script switch on a dark theme; use them with the dark scheme")
    for kv in args.dark_storage or []:
        if "=" not in kv or not kv.partition("=")[0]:
            sys.exit(f"--dark-storage must look like KEY=VALUE, such as theme=dark; got {kv!r}")
    for flag, path in (("--dark-script", args.dark_script), ("--storage-state", getattr(args, "storage_state", None))):
        if path and not Path(path).is_file():
            sys.exit(f"{flag}: no such file: {path}")


def cmd_capture(args) -> int:
    direction, references = _context_inputs(args)
    args.direction_contract = direction  # capture traces direction findings to their rules on the live page
    accepted = load_accepted(args.accepted)  # before the browser starts: a typo found after the capture wastes it
    if args.adapt == []:  # --adapt with no names: every adaptation
        args.adapt = list(ADAPTATIONS)
    widths = [int(w) for w in args.widths.split(",")]
    seen: List[Tuple[str, int]] = []
    for sw, name, _action, _sel in args.state:
        if sw not in widths:
            sys.exit(f"--state {name}: width {sw} is not in --widths {args.widths}")
        if name in RESERVED_STATES or name.startswith("vision-"):
            sys.exit(f"--state name {name!r} is reserved; choose another")
        if (name, sw) in seen:
            sys.exit(f"--state: two states are named {name!r} at {sw}")
        seen.append((name, sw))
    args.state_specs = [state_spec(f) for f in args.state] + (load_states(args.states, widths, seen) if args.states else [])
    if getattr(args, "storage_state", None) and args.state_specs:
        print("note: states act on a signed-in app; a click or a submit can change data, so use a test account on a local "
              "or staging server", file=sys.stderr)
    _check_setup(args, [args.scheme])
    opts, setup = theme_setup(args, args.scheme)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    url = _url(args.target)
    with _playwright()() as p:
        browser = p.chromium.launch()
        raw = capture_page(browser, url, out, args, widths, opts)
        browser.close()
    if not _same_url(raw["landed"], url):
        # Scheme, host and path only: a redirect's query or fragment can carry a token.
        setup = setup + [f"landed on {_bare(raw['landed']).split('?')[0]}"]
    # The steps' own descriptions never hold a typed value; this removes it where the page showed it back, from console
    # lines before they are cut into findings and from finding text after.
    typed = typed_values(args.state_specs)
    ev = build_evidence(url, raw["viewports"], focus=raw["focus"], console=[redact(x, typed) for x in raw["console"]],
                        pseudo=raw["pseudo"], captures=raw["captures"], direction=direction, references=references,
                        scheme=args.scheme, setup=setup, states=raw["states"], adaptations=raw["adaptations"])
    return _write_evidence(scrub(ev, typed), out, args.compare, accepted)


def _write_evidence(ev: Dict, out: Path, compare: Optional[str], accepted: Optional[List[Dict]] = None) -> int:
    if accepted:
        ev["accepted"] = apply_accepted(ev, accepted, _dt.date.today())
        for a in ev["accepted"]["refused"]:
            print(f"atelier: {one_line(a['key'])} is an accessibility finding ({a['basis']}) and cannot be accepted; it stays open. "
                  "Remove it from accepted.json.", file=sys.stderr)
    diff = None
    if compare:
        keys = accepted_keys(ev)  # decided, so not part of what changed
        old = json.loads(Path(compare).read_text(encoding="utf-8"))
        diff = diff_evidence({"findings": [f for f in old.get("findings", []) if f["key"] not in keys]}, {"findings": open_findings(ev)})
    (out / "evidence.json").write_text(json.dumps(ev, indent=1), encoding="utf-8")
    (out / "evidence.md").write_text(render_markdown(ev, diff, compare or ""), encoding="utf-8")
    update_state(out, out / "evidence.md")
    measured = sum(f["confidence"] == "measured" for f in open_findings(ev))
    n_acc = len(accepted_keys(ev))
    off = sum(r["result"] == "off" for r in ev["direction"]["rows"]) if ev.get("direction") else None
    narrower = sum(len(n["aspects"]) for n in (ev.get("direction") or {}).get("narrower") or [])
    print(f"{out / 'evidence.md'}: {measured} measured, {len(ev['findings']) - n_acc - measured} uncertain finding(s), "
          + (f"{n_acc} accepted, " if n_acc else "")
          + 
          f"{len(ev['questions'])} pattern question(s), {len(ev['captures'])} capture(s)"
          + (f", {off} direction aspect(s) off" if off is not None else "")
          + (f" at {ev['widths'][0]} and {narrower} more at narrower widths" if narrower else "") + ".")
    return 2 if (ev.get("accepted") or {}).get("refused") else 0  # as check does: the decisions file is wrong


# ---- where a value comes from: the rule, file and line that set it ---------------------------------------------------

# A finding that names one element's style records what to trace: the element (its measure.js ref) and a property
# family. Capture traces it on the live page, at that width or in that state, through the DevTools protocol, which
# reports the cascade as the browser resolved it. Nothing here guesses: a winner that does not reproduce the computed
# value is recorded as not traced.
TRACE_FAMILIES: Dict[str, Tuple[str, ...]] = {
    "border-radius": ("border-top-left-radius", "border-top-right-radius", "border-bottom-right-radius", "border-bottom-left-radius"),
    # One corner or side: the one measure.js measured for the finding.
    **{c: (c,) for c in ("border-top-left-radius", "border-top-right-radius", "border-bottom-right-radius",
                         "border-bottom-left-radius", "border-top-color")},
    "box-shadow": ("box-shadow",), "text-shadow": ("text-shadow",), "filter": ("filter",), "color": ("color",),
    "background-color": ("background-color",), "background-image": ("background-image",),
}
# The declarations that can set each longhand (physical, then logical for horizontal, left-to-right text).
_SETTERS: Dict[str, Tuple[str, ...]] = {
    "border-top-left-radius": ("border-radius", "border-top-left-radius", "border-start-start-radius"),
    "border-top-right-radius": ("border-radius", "border-top-right-radius", "border-start-end-radius"),
    "border-bottom-right-radius": ("border-radius", "border-bottom-right-radius", "border-end-end-radius"),
    "border-bottom-left-radius": ("border-radius", "border-bottom-left-radius", "border-end-start-radius"),
    "border-top-color": ("border", "border-color", "border-top", "border-top-color", "border-block", "border-block-color",
                         "border-block-start", "border-block-start-color"),
    "border-right-color": ("border", "border-color", "border-right", "border-right-color", "border-inline", "border-inline-color",
                           "border-inline-end", "border-inline-end-color"),
    "border-bottom-color": ("border", "border-color", "border-bottom", "border-bottom-color", "border-block", "border-block-color",
                            "border-block-end", "border-block-end-color"),
    "border-left-color": ("border", "border-color", "border-left", "border-left-color", "border-inline", "border-inline-color",
                          "border-inline-start", "border-inline-start-color"),
    "box-shadow": ("box-shadow",), "text-shadow": ("text-shadow",), "filter": ("filter",), "color": ("color",),
    "background-color": ("background", "background-color"), "background-image": ("background", "background-image"),
}
MINIFIED_COL = 100  # a declaration this far along its line is in minified CSS; its column is recorded too
TRACE_MAX = 40  # elements traced per width or state: each costs a protocol round trip (about 25 ms on a large site)
MAP_MAX_BYTES = 5 * 1024 * 1024
_VAR = re.compile(r"var\(\s*(--[A-Za-z0-9_-]+)")
_B64 = {c: i for i, c in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/")}

# In the page: the element a ref names, the longhand to judge, and what a declared value computes to on that element
# (a probe child inherits its custom properties and font size, so var() and em resolve as they did for the element).
TRACE_JS = """([ref, up, longhands, declared]) => {
  let el = (window.__atelierRefs || [])[ref];
  for (let i = 0; el && i < up; i++) el = el.parentElement;
  if (!el) return null;
  const cs = getComputedStyle(el);
  const out = {computed: {}, resolved: null, vars: {}};
  for (const p of longhands) out.computed[p] = cs.getPropertyValue(p);
  if (declared) {
    const probe = document.createElement("atelier-probe");
    probe.style.setProperty(declared[0], declared[1]);
    el.appendChild(probe);
    out.resolved = getComputedStyle(probe).getPropertyValue(declared[2]);
    probe.remove();
    if (!out.resolved && el.parentNode) {
      // Children of some elements (input, select) are never styled: a sibling with the context the value uses.
      const twin = document.createElement("atelier-probe");
      for (const v of declared[3] || []) twin.style.setProperty(v, cs.getPropertyValue(v));
      twin.style.setProperty("font-size", cs.fontSize);
      twin.style.setProperty("color", cs.color);
      twin.style.setProperty(declared[0], declared[1]);
      el.parentNode.insertBefore(twin, el.nextSibling);
      out.resolved = getComputedStyle(twin).getPropertyValue(declared[2]);
      twin.remove();
    }
  }
  for (const v of (declared && declared[3]) || []) out.vars[v] = cs.getPropertyValue(v).trim();
  return out;
}"""


def trace_hint(f: Dict, ref, family: str) -> Dict:
    """Record on a finding what capture should trace; returns the finding."""
    if isinstance(ref, int) and family in TRACE_FAMILIES:
        f["trace"] = {"ref": ref, "family": family}
    return f


def _vlq(segment: str) -> List[int]:
    out, value, shift = [], 0, 0
    for ch in segment:
        d = _B64[ch]
        value += (d & 31) << shift
        if d & 32:
            shift += 5
            continue
        out.append(-(value >> 1) if value & 1 else value >> 1)
        value, shift = 0, 0
    return out


def _map_lines(smap: Dict) -> Optional[List[List[Tuple[int, int, int, int]]]]:
    """A map's mappings decoded once, per generated line: (column, source, original line, original column); source -1
    where the code from that column on is unmapped."""
    if "\0lines" not in smap:
        mappings, lines = smap.get("mappings"), None
        if isinstance(mappings, str):
            lines, src, oline, ocol = [], 0, 0, 0
            try:
                for text in mappings.split(";"):
                    gcol, row = 0, []
                    for seg in text.split(",") if text else []:
                        v = _vlq(seg)
                        if not v:
                            continue
                        gcol += v[0]
                        if len(v) >= 4:
                            src, oline, ocol = src + v[1], oline + v[2], ocol + v[3]
                            row.append((gcol, src, oline, ocol))
                        else:  # a one-field segment: the generated code from here on maps to nothing
                            row.append((gcol, -1, -1, -1))
                    lines.append(row)
            except KeyError:
                lines = None
        smap["\0lines"] = lines
    return smap["\0lines"]


def map_lookup(smap: Dict, line: int, col: int) -> Optional[Tuple[str, int, int]]:
    """Source map v3: the original (source, line, column), all 0-based, for a generated position; None when unmapped."""
    sources = smap.get("sources") or []
    lines = _map_lines(smap)
    best = None
    for gcol, src, oline, ocol in (lines[line] if lines and 0 <= line < len(lines) else []):
        if gcol <= col:
            best = (src, oline, ocol)
    if best is None or best[0] < 0 or not 0 <= best[0] < len(sources) or not isinstance(sources[best[0]], str):
        return None
    root = smap.get("sourceRoot") if isinstance(smap.get("sourceRoot"), str) else ""
    name = sources[best[0]]
    if root and not name.startswith(("/", "webpack:")) and "://" not in name:
        name = (root if root.endswith("/") else root + "/") + name
    return name, best[1], best[2]


def _origin(url: str) -> Tuple[str, str, Optional[int]]:
    """Scheme, host and port, as browsers compare origins: the host's case and a default port do not matter."""
    u = urllib.parse.urlsplit(url)
    try:
        port = u.port
    except ValueError:
        port = -1
    return u.scheme.lower(), (u.hostname or ""), port or {"http": 80, "https": 443}.get(u.scheme.lower())


def project_path(path_or_url: str, target: str) -> str:
    """A source as evidence names it: never an absolute path from this machine, never a query. A file under the working
    folder is relative to it; an address on the target's own site is its path; anything else is the bare address or the
    last two parts of the path."""
    text = one_line(path_or_url)
    text = re.sub(r"^webpack://[^/]*/", "", text)
    u = urllib.parse.urlsplit(text)
    if u.scheme in ("http", "https"):
        return u.path or "/" if _origin(text) == _origin(target) else _bare(text).split("?")[0]
    if len(u.scheme) == 1 or text.startswith("\\"):  # a Windows path (C:\\…), from a map or a dev server
        parts = [x for x in re.split(r"[\\/]", text) if x]
        return "…/" + "/".join(parts[-2:])
    if u.scheme == "file":
        text = urllib.parse.unquote(u.path)
    elif u.scheme:  # data:, about:, chrome: and the like name no file
        return u.scheme + ":"
    text = text.split("?")[0]
    if text.startswith("/"):  # a filesystem path (a dev id, a map's source), here or on another machine
        try:
            return Path(text).resolve().relative_to(Path.cwd().resolve()).as_posix()
        except (ValueError, OSError):
            return "…/" + "/".join([x for x in text.split("/") if x][-2:])
    return re.sub(r"^(\./)+", "", text)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **kw):  # a redirect could leave the stylesheet's site
        return None


def _fetch_map(sheet_url: str, map_url: str, target: str) -> Tuple[Optional[Dict], Optional[str]]:
    """A stylesheet's source map: a data: URI, or http(s) on the origin of the page being captured (the address the
    user gave, never one the page reports), at most 5 MB, read in a stream that stops at the cap. Anything else is
    refused, so a page cannot point the capture at an internal address or a local file."""
    import base64
    full = urllib.parse.urljoin(sheet_url, map_url)
    try:
        if full.startswith("data:"):
            head, _, body = full.partition(",")
            raw = base64.b64decode(body) if head.endswith(";base64") else urllib.parse.unquote_to_bytes(body)
        else:
            m = urllib.parse.urlsplit(full)
            if m.scheme not in ("http", "https") or _origin(full) != _origin(target):
                return None, "its source map is not on the captured site, so it was not read"
            opener = urllib.request.build_opener(_NoRedirect)
            with opener.open(urllib.request.Request(full, headers={"User-Agent": "atelier"}), timeout=5) as r:
                if r.status != 200:
                    return None, f"its source map answered HTTP {r.status}"
                if int(r.headers.get("Content-Length") or 0) > MAP_MAX_BYTES:
                    return None, "its source map is over 5 MB, so it was not read"
                raw = r.read(MAP_MAX_BYTES + 1)
        if len(raw) > MAP_MAX_BYTES:
            return None, "its source map is over 5 MB, so it was not read"
        data = json.loads(raw.decode("utf-8"))
        return (data, None) if isinstance(data, dict) and isinstance(data.get("mappings"), str) else (None, "its source map is not a v3 map")
    except Exception as exc:  # noqa: BLE001 - a map that cannot be read only means no original line
        return None, f"its source map could not be read ({type(exc).__name__})"


class Tracer:
    """Traces findings' styles to the declarations that set them, on one live page (one width or one state)."""

    def __init__(self, page, target: str):
        self.page, self.target = page, target
        self.cdp = page.context.new_cdp_session(page)
        self.sheets: Dict[str, Dict] = {}
        self.cdp.on("CSS.styleSheetAdded", lambda e: self.sheets.__setitem__(e["header"]["styleSheetId"], e["header"]))
        self.cdp.send("DOM.enable")
        self.cdp.send("CSS.enable")  # reports every existing stylesheet before it returns
        self.cdp.send("DOM.getDocument", {"depth": 0})
        self.maps: Dict[str, Tuple[Optional[Dict], Optional[str]]] = {}

    def close(self) -> None:
        try:
            self.cdp.detach()
        except Exception:  # noqa: BLE001
            pass

    def _node(self, ref: int) -> Optional[int]:
        obj = self.cdp.send("Runtime.evaluate", {"expression": f"(window.__atelierRefs || [])[{int(ref)}]"})["result"]
        if not obj.get("objectId"):
            return None
        return self.cdp.send("DOM.requestNode", {"objectId": obj["objectId"]}).get("nodeId") or None

    def _location(self, rule: Optional[Dict], decl: Dict, important: bool) -> Dict:
        loc: Dict = {"declared": one_line(f"{decl['name']}: {decl['value']}")[:160], "important": important}
        if rule is None:
            return dict(loc, selector="style attribute", origin="style attribute")
        loc["selector"] = one_line(rule["selectorList"]["text"])[:160]
        if rule.get("origin") == "user-agent":
            return dict(loc, origin="browser default")
        header = self.sheets.get(rule.get("styleSheetId") or "", {})
        rng = decl.get("range") or (rule.get("style") or {}).get("range") or {}
        line0, col0 = rng.get("startLine", 0), rng.get("startColumn", 0)
        url = header.get("sourceURL") or ""
        if header.get("isConstructed"):
            return dict(loc, origin="script-built stylesheet")
        loc["origin"] = "stylesheet"
        if header.get("sourceMapURL"):  # an external map, or one inline in the CSS (Vite's dev server writes those)
            key = header["styleSheetId"]
            if key not in self.maps:
                self.maps[key] = _fetch_map(url or self.target, header["sourceMapURL"], self.target)
            smap, why = self.maps[key]
            hit = map_lookup(smap, line0, col0) if smap else None
            if hit:
                original = urllib.parse.urljoin(urllib.parse.urljoin(url or self.target, header["sourceMapURL"]), hit[0]) \
                    if not hit[0].startswith(("/", "webpack:")) and "://" not in hit[0] else hit[0]
                return dict(loc, file=project_path(original, self.target), line=hit[1] + 1, mapped=True)
            if why:
                loc["note"] = why
        dev_id = self._dev_id(header)
        if dev_id:  # Vite's dev server names the file each <style> it injects came from
            return dict(loc, file=project_path(dev_id, self.target), line=line0 + 1, served=True)
        if header.get("isInline"):
            return dict(loc, file=project_path(url or self.target, self.target), line=header.get("startLine", 0) + line0 + 1)
        if not url:  # a <style> element a script added, with nothing naming its file
            return dict(loc, origin="script-built stylesheet")
        # A minified bundle is a few long lines: the column is what finds the rule there.
        return dict(loc, file=project_path(url, self.target), line=line0 + 1, **({"column": col0 + 1} if col0 >= MINIFIED_COL else {}))

    def _dev_id(self, header: Dict) -> Optional[str]:
        owner = header.get("ownerNode")
        if not owner:
            return None
        try:
            attrs = self.cdp.send("DOM.describeNode", {"backendNodeId": owner})["node"].get("attributes") or []
        except Exception:  # noqa: BLE001
            return None
        pairs = dict(zip(attrs[::2], attrs[1::2]))
        return pairs.get("data-vite-dev-id")

    @staticmethod
    def _winner(matched: Dict, names: Sequence[str]) -> Optional[Tuple[Optional[Dict], Dict, bool]]:
        """The declaration the cascade picked among the rules matching one element: rules arrive lowest precedence
        first (layers and source order included), the style attribute beats them, !important beats all that, and an
        important style attribute beats everything. Layered important rules reverse layer order."""
        normal: List[Tuple[Optional[Dict], Dict]] = []
        important: List[Tuple[Optional[Dict], Dict]] = []
        for r in matched.get("matchedCSSRules") or []:
            ua = r["rule"].get("origin") == "user-agent"  # the browser's own rules carry no source range
            for d in (r["rule"].get("style") or {}).get("cssProperties") or []:
                if ("range" in d or ua) and d.get("name") in names and d.get("parsedOk", True) and not d.get("disabled"):
                    (important if d.get("important") else normal).append((r["rule"], d))
        inline_imp = None
        for d in (matched.get("inlineStyle") or {}).get("cssProperties") or []:
            if "range" in d and d.get("name") in names and d.get("parsedOk", True) and not d.get("disabled"):
                if d.get("important"):
                    inline_imp = (None, d)
                else:
                    normal.append((None, d))
        if inline_imp:
            return inline_imp[0], inline_imp[1], True
        if important:
            # Important layered rules reverse layer order: the first layer wins, and within it the last rule
            # (specificity and source order still apply). Unlayered important rules lose to every layer.
            layered = [x for x in important if x[0].get("layers")]
            if layered:
                first = _layer_names(layered[0][0])
                pick = [x for x in layered if _layer_names(x[0]) == first][-1]
            else:
                pick = important[-1]
            return pick[0], pick[1], True
        if normal:
            return normal[-1][0], normal[-1][1], False
        return None

    def trace(self, ref: int, family: str) -> Dict:
        longhands = TRACE_FAMILIES[family]
        try:
            node = self._node(ref)
            if not node:
                return {"traced": False, "why": "the element was gone"}
            matched = self.cdp.send("CSS.getMatchedStylesForNode", {"nodeId": node})
            probe = self.page.evaluate(TRACE_JS, [ref, 0, list(longhands), None])
            if probe is None:
                return {"traced": False, "why": "the element was gone"}
            comp = probe["computed"]
            if family == "border-radius":  # no corner named: the largest
                longhand = max(longhands, key=lambda p: _px(comp.get(p)))
            else:
                longhand = longhands[0]
            names = _SETTERS[longhand]
            # A value taken from the parent (`inherit`; for text colour also `unset` and `currentColor`, and colour
            # inherits by default) is decided by an ancestor. A probe inside the element would reproduce it by
            # construction, so such a declaration is walked past, never reported as the source.
            defers = DEFERS if family == "color" else {"inherit"}
            entries = [matched] + list(matched.get("inherited") or [])
            found, up = None, 0
            for up, entry in enumerate(entries):
                found = self._winner(entry, names)
                if found and _keyword(found[1]["value"]) in defers:
                    found = None
                    continue
                if found or family != "color":
                    break
            if found is None:
                return {"traced": False, "why": "no rule sets it (an initial value)"}
            rule, decl, important = found
            value = re.sub(r"\s*!\s*important\s*$", "", decl["value"])
            vars_ = _VAR.findall(value)
            check = self.page.evaluate(TRACE_JS, [ref, up, list(longhands), [decl["name"], value, longhand, vars_]])
            # The winner must reproduce what the element shows; if not, say so rather than point at the wrong line.
            if check is None or check["resolved"] != comp.get(longhand):
                return {"traced": False, "why": "the rule found does not reproduce the rendered value"}
            out = dict(self._location(rule, decl, important), traced=True, property=longhand)
            if up:
                out["inherited"] = up
            if family != "color" and re.search(r"(?i)\bcurrentcolor\b", value):
                # The rule is right, but the colour itself is the element's text colour: say where that is decided.
                out["current_color"] = {k: v for k, v in self.trace(ref, "color").items() if k != "current_color"}
            tokens = []
            for v in vars_[:3]:
                tokens.append(dict(self._token(node, v), name=v, value=one_line(check["vars"].get(v, ""))[:80]))
            if tokens:
                out["tokens"] = tokens
            return out
        except Exception as exc:  # noqa: BLE001 - tracing explains a finding; it must never lose the capture
            return {"traced": False, "why": f"tracing failed ({type(exc).__name__})"}

    def _token(self, node: int, name: str) -> Dict:
        """Where a custom property is defined for this element: its own rules, then its ancestors' (custom properties inherit)."""
        matched = self.cdp.send("CSS.getMatchedStylesForNode", {"nodeId": node})
        for entry in [matched] + list(matched.get("inherited") or []):
            found = self._winner(entry, (name,))
            if found:
                rule, decl, important = found
                loc = self._location(rule, decl, important)
                return {k: loc[k] for k in ("selector", "file", "line", "origin", "mapped", "served") if k in loc}
        return {"origin": "not defined (the fallback applies)"}


DEFERS = {"inherit", "unset", "currentcolor", "revert", "revert-layer"}


def _layer_names(rule: Dict) -> Tuple[str, ...]:
    return tuple(one_line((layer or {}).get("text", "")) for layer in rule.get("layers") or [])


def _keyword(value: str) -> str:
    return re.sub(r"\s*!\s*important\s*$", "", str(value)).strip().lower()


def _px(value) -> float:
    try:
        return float(str(value).split("px")[0].split()[0])
    except (ValueError, IndexError):
        return 0.0


def trace_findings(page, target: str, findings: Iterable[Dict], limit: int = TRACE_MAX) -> Dict[str, Dict]:
    """Trace every distinct element and family the findings name, on the live page. Keyed "ref|family"."""
    wanted: List[Tuple[int, str]] = []
    for f in sorted(findings, key=lambda f: f["check"] != "direction"):  # the direction's findings first, within the cap
        t = f.get("trace")
        if t and (t["ref"], t["family"]) not in wanted:
            wanted.append((t["ref"], t["family"]))
    if not wanted:
        return {}
    out: Dict[str, Dict] = {}
    tracer = None
    try:
        tracer = Tracer(page, target)
        for i, (ref, family) in enumerate(wanted):
            out[f"{ref}|{family}"] = tracer.trace(ref, family) if i < limit else \
                {"traced": False, "why": f"over the {limit} elements traced per capture"}
    except Exception as exc:  # noqa: BLE001
        for ref, family in wanted:
            out.setdefault(f"{ref}|{family}", {"traced": False, "why": f"tracing was unavailable ({type(exc).__name__})"})
    finally:
        if tracer:
            tracer.close()
    return out


def attach_sources(findings: List[Dict], m: Optional[Dict]) -> None:
    """Give each finding the trace capture recorded for its element; the hint itself never reaches evidence."""
    sources = (m or {}).get("sources") or {}
    for f in findings:
        t = f.pop("trace", None)
        if t and "source" not in f:
            src = sources.get(f"{t['ref']}|{t['family']}")
            if src:
                f["source"] = src


def describe_source(src: Optional[Dict]) -> str:
    """One line for evidence.md: where the value comes from, or why that is unknown."""
    if not src:
        return ""
    if not src.get("traced"):
        return f"not traced: {src.get('why', 'unknown')}"
    where = ""
    if src.get("file"):
        where = f" in {src['file']}" + (f":{src['line']}" if src.get("line") else "") + (f":{src['column']}" if src.get("column") else "")
    origin = src.get("origin")
    head = (f"`{src['selector']}`{where}" if origin == "stylesheet" else
            "the element's style attribute" if origin == "style attribute" else
            f"the browser's default (`{src['selector']}`)" if origin == "browser default" else
            f"`{src['selector']}` in a stylesheet the page's scripts built")
    text = f"{head}: `{src.get('declared', '')}`"
    if src.get("inherited"):
        text += f", inherited from {src['inherited']} level(s) up"
    cc = src.get("current_color")
    if cc:
        text += f"; its currentColor is the text colour, {describe_source(cc) if cc.get('traced') else 'not traced'}"
    for t in src.get("tokens") or []:
        tw = f" in {t['file']}" + (f":{t['line']}" if t.get("line") else "") if t.get("file") else ""
        text += f"; {t['name']} = {t.get('value', '')}, from `{t.get('selector', '?')}`{tw}" if t.get("selector") else f"; {t['name']}: {t.get('origin')}"
    if src.get("served"):
        text += " (line in the CSS the dev server served; a source map gives the original line)"
    if src.get("note"):
        text += f" ({src['note']})"
    return one_line(text)


# ---- accepted findings and the gate --------------------------------------------------------------------------------

# Findings that can never be accepted: accessibility is never traded for decoration (SKILL.md step 5). By the finding's
# check, so a state's contrast finding and a pseudo-locale overflow are covered too. Each names its basis: a WCAG success
# criterion (AAA where it is one), or best practice where no criterion requires it (axe-core tags heading order and a
# missing h1 as best practice).
ACCESSIBILITY = {"contrast": "WCAG 1.4.3", "placeholder-contrast": "WCAG 1.4.3", "target-size": "WCAG 2.5.8",
                 "name": "WCAG 4.1.2", "focus": "WCAG 2.4.7", "headings": "heading structure, best practice",
                 "lang": "WCAG 3.1.1", "focus-order": "WCAG 2.4.3", "overflow": "WCAG 1.4.10", "reduced-motion": "WCAG 2.3.3, AAA",
                 "text-spacing": "WCAG 1.4.12", "text-size": "the reader's text size, best practice (WCAG 1.4.4 is met by zoom)",
                 "forced-colours": "contrast themes, best practice"}


def accessibility_basis(f: Dict) -> Optional[str]:
    """The WCAG criterion a finding fails, or None for a design finding that a person may accept with a reason."""
    check = f["check"][len("pseudo-locale "):] if f["check"].startswith("pseudo-locale ") else f["check"]
    if check == "image":
        return "WCAG 1.1.1" if f["key"].endswith("|missing") else None  # a missing alt; broken or upscaled are not
    return ACCESSIBILITY.get(check)


def validate_accepted(data) -> Tuple[List[Dict], List[str]]:
    """accepted.json: [{"key": ..., "reason": ..., "until": "YYYY-MM-DD"}], and every problem with it."""
    if not isinstance(data, list):
        return [], ["accepted.json holds a list: [{\"key\": \"direction|radius|12\", \"reason\": \"...\"}]"]
    out, errs, seen = [], [], set()
    for i, a in enumerate(data, 1):
        at = f"entry {i}"
        if not isinstance(a, dict):
            errs.append(f"{at} must be an object")
            continue
        if isinstance(a.get("key"), str):
            at = f"entry {i} ({one_line(a['key'])[:120]})"
        for k in a:
            if k not in ("key", "reason", "until", "by"):
                errs.append(f"{at}: unknown field {k!r} (an entry has key, reason, and optional until and by)")
        key, reason, until = a.get("key"), a.get("reason"), a.get("until")
        if not isinstance(key, str) or not key.strip():
            errs.append(f"{at}: key must be a finding's key, copied from evidence.json")
        elif key in seen:
            errs.append(f"{at}: the key is accepted twice")
        else:
            seen.add(key)
        if not isinstance(reason, str) or len(reason.strip()) < 8:
            errs.append(f"{at}: reason must say why it stays (a sentence, not a word)")
        if until is not None:
            try:
                if not (isinstance(until, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", until)):
                    raise ValueError(until)
                _dt.date.fromisoformat(until)
            except ValueError:
                errs.append(f"{at}: until must be a date, YYYY-MM-DD")
        if "by" in a and not isinstance(a["by"], str):
            errs.append(f"{at}: by must be a name or a role")
        out.append(a)
    return out, errs


def read_accepted(path: str) -> Tuple[List[Dict], List[str]]:
    p = Path(path)
    if not p.is_file():
        return [], [f"no such file: {path}"]
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except ValueError as exc:
        return [], [f"not valid JSON ({exc})"]
    return validate_accepted(data)


def load_accepted(path: Optional[str]) -> List[Dict]:
    if not path:
        return []
    entries, errs = read_accepted(path)
    if errs:
        sys.exit(f"--accepted {path}:\n  " + "\n  ".join(errs))
    return entries


def apply_accepted(ev: Dict, entries: Sequence[Dict], today: _dt.date) -> Dict:
    """What `entries` decide for this evidence. The findings are left as they are; the decision sits beside them.

    accepted: findings that stay, with their reasons; refused: accessibility findings someone tried to accept;
    expired: acceptances past their date (the finding is open again); stale: keys this evidence no longer has."""
    by_key = {f["key"]: f for f in ev.get("findings", [])}
    out: Dict[str, List[Dict]] = {"accepted": [], "refused": [], "expired": [], "stale": []}
    for a in entries:
        f = by_key.get(a["key"])
        entry = {"key": a["key"], "reason": a["reason"].strip(), "until": a.get("until"), "by": a.get("by")}
        if f is None:
            out["stale"].append(entry)
            continue
        entry.update(check=f["check"], what=f["what"], confidence=f["confidence"])
        basis = accessibility_basis(f)
        if basis:
            out["refused"].append(dict(entry, basis=basis))
        elif a.get("until") and _dt.date.fromisoformat(a["until"]) < today:
            out["expired"].append(entry)
        else:
            out["accepted"].append(entry)
    return out


def recorded_entries(ev: Dict) -> List[Dict]:
    """The accepted.json entries a capture applied, as it recorded them in evidence.json."""
    return [{k: a[k] for k in ("key", "reason", "until", "by") if a.get(k) is not None}
            for group in (ev.get("accepted") or {}).values() for a in group]


def accepted_keys(ev: Dict) -> set:
    return {a["key"] for a in (ev.get("accepted") or {}).get("accepted", [])}


def open_findings(ev: Dict) -> List[Dict]:
    """The findings no one has accepted."""
    keys = accepted_keys(ev)
    return [f for f in ev.get("findings", []) if f["key"] not in keys]


def one_line(text) -> str:
    """Text a page wrote, printed in plain output: whitespace (newlines included) collapsed, control characters dropped,
    so it can never start a line of its own. CI runners read workflow commands from any line a step prints."""
    return " ".join("".join(ch if ch.isprintable() or ch.isspace() else " " for ch in str(text)).split())


def gh_data(text: str) -> str:
    """A workflow command's message, escaped as the Actions toolkit does: % first, then CR and LF."""
    return text.replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")


def gh_property(text: str) -> str:
    """A workflow command's property value: the message escapes, and : and , which end a property."""
    return gh_data(text).replace(":", "%3A").replace(",", "%2C")


def annotation_place(src: Dict) -> str:
    """file= and line= for an annotation, so it lands on the line that set the value: only for a file that exists in
    the working folder (the repository, in CI). A dev server's path (/src/App.css) is tried relative to it too."""
    path = (src or {}).get("file")
    if not src or not src.get("traced") or not path or path.startswith(("…", "http:", "https:")):
        return ""
    rel = path.lstrip("/")
    try:
        here = Path.cwd().resolve()
        target = (here / rel).resolve()
        target.relative_to(here)
    except (ValueError, OSError):
        return ""
    if not target.is_file():
        return ""
    line = src.get("line") if isinstance(src.get("line"), int) and not src.get("served") else None
    return f"file={gh_property(rel)}," + (f"line={line}," if line else "")


GH_ANNOTATIONS = 10  # GitHub shows at most 10 error annotations per step
SUMMARY_ROWS = 200  # the step summary has a size limit (1 MiB); a long table helps no one anyway


def gate(ev: Dict, baseline_keys: Optional[set] = None, runtime: bool = False) -> Tuple[List[Dict], List[str]]:
    """The findings that fail the gate, and the baseline keys that are gone (resolved debt)."""
    failing = [f for f in open_findings(ev) if f["confidence"] == "measured" and (runtime or f["check"] != "runtime")
               and f["key"] not in (baseline_keys or set())]
    present = {f["key"] for f in ev.get("findings", [])}
    return failing, sorted(k for k in (baseline_keys or set()) if k not in present)


def _check_broken(msg: str) -> int:
    print(f"atelier check: {msg}", file=sys.stderr)
    return 2


def cmd_check(args) -> int:
    """Exit 0 when nothing new fails, 1 when a measured finding does, 2 when the input is broken. A crash is broken input
    too: CI must never read a malformed file or an unwritable path as a design regression."""
    try:
        return _check(args)
    except Exception as exc:  # noqa: BLE001 - every failure here is the input's, and must exit 2
        return _check_broken(f"could not check {args.evidence}: {one_line(type(exc).__name__ + ': ' + str(exc))[:200]}")


def _check(args) -> int:
    broken = _check_broken
    p = Path(args.evidence)
    try:
        ev = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(ev["findings"], list) or not all(
                isinstance(f, dict) and isinstance(f.get("key"), str) and isinstance(f.get("check"), str)
                and f.get("confidence") in ("measured", "uncertain") for f in ev["findings"]):
            raise ValueError("a finding is not {key, check, confidence, ...}")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        return broken(f"{args.evidence} is not an atelier evidence.json ({str(exc).splitlines()[0][:100]})")
    today = _dt.date.fromisoformat(args.today) if args.today else _dt.date.today()
    # The decisions the capture recorded, unless a file is given: then the file is the record (it may be newer).
    entries = recorded_entries(ev)
    if args.accepted:
        entries, errs = read_accepted(args.accepted)
        if errs:
            return broken(f"--accepted {args.accepted}:\n  " + "\n  ".join(errs))
    ev["accepted"] = apply_accepted(ev, entries, today)
    if ev["accepted"]["refused"]:
        return broken("accessibility findings cannot be accepted; fix them, or baseline them if they are a measurement "
                      "limit:\n  " + "\n  ".join(f"{one_line(a['key'])} ({a['basis']})" for a in ev["accepted"]["refused"]))
    if args.write_baseline:
        keep = [{"key": f["key"], "check": f["check"], "what": f["what"]} for f in open_findings(ev) if f["confidence"] == "measured"]
        Path(args.write_baseline).write_text(json.dumps({"atelier_baseline": 1, "target": _bare(str(ev.get("target") or "")).split("?")[0],
                                                         "written": today.isoformat(), "findings": keep}, indent=1), encoding="utf-8")
        print(f"{args.write_baseline}: {len(keep)} measured finding(s) recorded as the baseline.")
        return 0
    baseline_keys = None
    if args.baseline:
        try:
            base = json.loads(Path(args.baseline).read_text(encoding="utf-8"))
            if base.get("atelier_baseline") != 1:
                raise KeyError("atelier_baseline")
            baseline_keys = {x["key"] for x in base["findings"]}
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return broken(f"--baseline {args.baseline} is not an atelier baseline ({str(exc).splitlines()[0][:100]})")
    failing, resolved = gate(ev, baseline_keys, runtime=args.runtime)
    acc = ev["accepted"]
    notes = []
    if acc["accepted"]:
        notes.append(f"{len(acc['accepted'])} accepted with a reason")
    if acc["expired"]:
        notes.append(f"{len(acc['expired'])} acceptance(s) expired, so open again: " + ", ".join(a["key"] for a in acc["expired"]))
    if acc["stale"]:
        notes.append(f"{len(acc['stale'])} stale acceptance(s) no finding matches; remove them: " + ", ".join(a["key"] for a in acc["stale"]))
    if resolved:
        notes.append(f"{len(resolved)} baseline finding(s) resolved; rewrite the baseline to ratchet")
    if args.format == "github":
        for f in failing[:GH_ANNOTATIONS]:
            where = f"{f['where']}" + (f" at {', '.join(map(str, f['widths']))}" if f.get("widths") else "")
            src = f.get("source") or {}
            set_by = describe_source(src) if src else ""
            print(f"::error {annotation_place(src)}title={gh_property('atelier ' + f['check'])}::"
                  + gh_data(f['what'] + ' (' + where + ')' + (f'; set by {set_by}' if src.get('traced') else '')))
        if len(failing) > GH_ANNOTATIONS:
            print(f"::notice::{gh_data(f'{len(failing) - GH_ANNOTATIONS} more failing finding(s) in the step summary')}")
        for n in notes:
            print(f"::notice::{gh_data(n)}")
        summary = os.environ.get("GITHUB_STEP_SUMMARY")
        if summary:
            rows = "".join(f"| {_cell(one_line(f['check']))} | {_cell(one_line(f['what']))} | {_code(_cell(f['where']))} |\n"
                           for f in failing[:SUMMARY_ROWS])
            more = f"\n{len(failing) - SUMMARY_ROWS} more in evidence.json.\n" if len(failing) > SUMMARY_ROWS else ""
            with open(summary, "a", encoding="utf-8") as fh:
                fh.write(f"## atelier check: {len(failing)} failing\n\n" + (f"| Check | What | Where |\n|---|---|---|\n{rows}{more}\n" if failing else "")
                         + "".join(f"- {_cell(n)}\n" for n in notes))
    else:
        for f in failing:
            print(f"FAIL {one_line(f['check'])}: {one_line(f['what'])} ({one_line(f['where'])})")
        for n in notes:
            print(f"note: {one_line(n)}")
        print(f"atelier check: {len(failing)} failing measured finding(s)" + (" (runtime included)" if args.runtime else "") + ".")
    return 1 if failing else 0


# ---- survey: many routes, one product -------------------------------------------------------------------------------

# Links a survey never follows: they can sign the session out or change data.
DESTRUCTIVE = re.compile(
    r"(^|[/_.#!-])(log[-_]?(out|off)|sign[-_]?(out|off)|delete|remove|destroy|purge|wipe|erase|unsubscribe|deactivate|disable|"
    r"enable|revoke|reset|cancel|archive|disconnect|unlink|leave|terminate|close|approve|reject|decline|accept|confirm|verify|"
    r"toggle|switch|activate|checkout|purchase|pay|order|transfer|send|publish|invite|impersonate|sudo|undo|clear|flush)"
    r"(?=$|[/_.#!?-])", re.I)  # whole words in the site's own path: /border and a project folder named order-portal pass
PAGE_EXTENSIONS = ("", ".html", ".htm", ".php", ".asp", ".aspx")


def _origin_root(url: str) -> Tuple[str, str]:
    """(scheme://host, path prefix every same-site URL shares). A file:// site is the folder the first page is in."""
    u = urllib.parse.urlsplit(url)
    if u.scheme == "file":
        return "file://", u.path.rsplit("/", 1)[0] + "/"
    return f"{u.scheme}://{u.netloc}".lower(), "/"


def same_site(url: str, start: str) -> bool:
    origin, prefix = _origin_root(start)
    u = urllib.parse.urlsplit(url)
    here = "file://" if u.scheme == "file" else f"{u.scheme}://{u.netloc}".lower()
    return here == origin and (u.path or "/").startswith(prefix)


def _hash_route(fragment: str) -> bool:
    """#/settings and #!/settings are routes in a hash-routed app; #main is an anchor."""
    return fragment.startswith(("/", "!/"))


def _bare(url: str) -> str:
    """The URL without an anchor (a hash route is kept), with an empty path written as /."""
    u = urllib.parse.urlsplit(url)
    return urllib.parse.urlunsplit((u.scheme, u.netloc, u.path or "/", u.query, u.fragment if _hash_route(u.fragment) else ""))


def _same_page(a: str, b: str) -> bool:
    """The same address apart from the query: a form that submits to its own page and shows its errors."""
    def drop(url: str) -> str:
        u = urllib.parse.urlsplit(url)
        return urllib.parse.urlunsplit((u.scheme, u.netloc, u.path, "", u.fragment))
    return _same_url(drop(a), drop(b))


def _same_url(a: str, b: str) -> bool:
    """Equal after the normalisations a server or browser makes without redirecting: host case, a default port,
    a trailing slash, percent-encoding."""
    def norm(url: str) -> Tuple:
        u = urllib.parse.urlsplit(_bare(url))
        port = u.port if u.port not in (None, 80 if u.scheme == "http" else 443 if u.scheme == "https" else None) else None
        path = urllib.parse.unquote(u.path).rstrip("/") or "/"
        return (u.scheme, (u.hostname or "").lower(), port, path, u.query, urllib.parse.unquote(u.fragment))
    return norm(a) == norm(b)


def resolve_routes(start: str, routes: Sequence[str]) -> List[str]:
    """The start page, then each --routes entry: a path (/pricing, or docs/a.html for a local site) or a same-site URL."""
    out = [_bare(start)]
    file_site = start.startswith("file:")
    for r in routes:
        r = r.strip()
        if not r:
            continue
        if re.match(r"^[a-zA-Z][\w+.-]*://", r):
            url = r
        else:
            # On a local site "/a.html" means the site's folder, not the disk's root.
            url = urllib.parse.urljoin(start, r.lstrip("/") if file_site else r)
        if not same_site(url, start):
            sys.exit(f"--routes {r}: not on the surveyed site ({_origin_root(start)[0]}); survey one site at a time")
        url = _bare(url)
        if url not in out:
            out.append(url)
    return out


def discover_routes(start: str, hrefs: Iterable[str], limit: int) -> List[str]:
    """Same-site page links in document order: no fragments or queries, no files, nothing that looks destructive."""
    found: List[str] = []
    for href in hrefs:
        if len(found) >= limit:
            break
        try:
            u = urllib.parse.urlsplit(urllib.parse.urljoin(start, href))
        except ValueError:
            continue
        if u.scheme not in ("http", "https", "file"):
            continue
        # Path only (?action=... is never followed), plus a hash route (#/settings), never an anchor.
        frag = u.fragment if _hash_route(u.fragment) else ""
        url = urllib.parse.urlunsplit((u.scheme, u.netloc.lower(), u.path or "/", "", frag))
        ext = os.path.splitext(u.path.rsplit("/", 1)[-1])[1].lower()
        if (ext not in PAGE_EXTENSIONS or not same_site(url, start) or url == _bare(start) or url in found
                or DESTRUCTIVE.search(urllib.parse.unquote(route_label(url, start)))):
            continue
        found.append(url)
    return found


def failed_address(address: str, target: str) -> str:
    """A failed request as a runtime finding names it: a path on the target's own site (so the key is the same on any
    port or host the site is served from), the address elsewhere. Never the query, which can carry a token."""
    a, t = urllib.parse.urlsplit(address), urllib.parse.urlsplit(target)
    bare = _bare(address).split("?")[0]
    if (a.scheme, a.netloc) == (t.scheme, t.netloc) and a.scheme in ("http", "https", "file"):
        if a.scheme != "file" or (a.path or "/").startswith(_origin_root(target)[1]):
            return route_label(bare, target)
    return bare


def route_label(url: str, start: str) -> str:
    """How a route is shown: its path, or for a local site its path inside the site's folder."""
    u = urllib.parse.urlsplit(url)
    path = u.path or "/"
    if u.scheme == "file":
        path = "/" + path[len(_origin_root(start)[1]):]
    return path + (f"?{u.query}" if u.query else "") + (f"#{u.fragment}" if _hash_route(u.fragment) else "")


def route_slug(label: str, taken: Iterable[str] = ()) -> str:
    """A folder name for a route: lower-case letters, digits, - and _ only, so it can never leave --out."""
    parts = [re.sub(r"[^a-z0-9_]+", "-", seg.lower()).strip("-") for seg in re.split(r"[/?&=#!]", re.sub(r"\.html?$", "", label))]
    slug = "-".join(x for x in parts if x)[:60].strip("-") or "home"
    taken = set(taken)
    base, n = slug, 2
    while slug in taken:
        slug, n = f"{base}-{n}", n + 1
    return slug


def _routes_of(pages: Sequence[Dict]) -> str:
    return ", ".join(sorted({pg["route"] for pg in pages}))


def survey_summary(pages: Sequence[Dict], direction: Optional[Dict] = None) -> Dict:
    """Aggregate per-route measurements into one product view, per colour scheme.

    Each page is {"route", "scheme", "m": the widest measurement, "ev": its evidence}. Budgets that only add up
    across a product (type sizes, button styles) are checked on the union of routes; one-off values are inventory,
    not findings, because a home hero is always a one-off."""
    findings: List[Dict] = []
    schemes: Dict[str, Dict] = {}
    budgeted = False
    for scheme in dict.fromkeys(pg.get("scheme") or "" for pg in pages):
        group = [pg for pg in pages if (pg.get("scheme") or "") == scheme]
        n = len(group)
        unthemed = [pg["route"] for pg in group if any(f["key"].startswith("direction|scheme|") for f in pg["ev"].get("findings", []))]
        if unthemed:
            whole = len(unthemed) == n
            findings.append(_finding("survey", "measured", None,
                                     (f"the {scheme} theme did not render on any of the {n} routes" if whole
                                      else f"the {scheme} theme did not render on {len(unthemed)} of {n} routes: {', '.join(unthemed)}")
                                     + "; see a route's evidence.md for the ground it showed", scheme, key=f"survey|scheme|{scheme}"))
            if whole:  # not this theme at all: nothing here is about it, and the budgets wait for a scheme that rendered
                schemes[scheme] = {"routes": n, "not_rendered": True, "budgets": [], "inventory": False, "sizes": [], "faces": [],
                                   "radii": [], "controls": [], "shared": []}
                continue
        sizes: Dict[float, set] = {}
        radii: Dict[str, Dict] = {}
        controls: Dict[str, Dict] = {}
        faces: Dict[str, set] = {}
        shared: Dict[str, Dict] = {}
        for pg in group:
            m, route = pg["m"], pg["route"]
            for k in (m.get("fonts") or {}):
                family, size, _weight = k.rsplit("|", 2)
                sizes.setdefault(float(size), set()).add(route)
                faces.setdefault(family, set()).add(route)
            anat = m.get("anatomy") or {}
            for k, v in (anat.get("radii") or {}).items():
                r = radii.setdefault(k, {"routes": set(), "count": 0, "selector": v.get("selector", "")})
                r["routes"].add(route)
                r["count"] += v.get("count", 0)
            for k, v in (anat.get("controls") or {}).items():
                c = controls.setdefault(k, {"routes": set(), "count": 0, "selector": v.get("selector", ""), "text": v.get("text", "")})
                c["routes"].add(route)
                c["count"] += v.get("count", 0)
            for f in pg["ev"].get("findings", []):
                s = shared.setdefault(f["key"], {"check": f["check"], "confidence": f["confidence"], "what": f["what"],
                                                 "where": f.get("where", ""), "routes": set()})
                s["routes"].add(route)
        # A scheme only changes colour (the contract allows nothing else), so sizes, shapes and button styles are
        # budgeted and inventoried once, on the first scheme that rendered.
        first, budgeted = not budgeted, True
        label = f" ({scheme})" if scheme else ""
        rows: List[Dict] = []
        d = for_scheme(direction, scheme or None) if direction and first else None
        if d and d.get("type_sizes_max"):
            mx = d["type_sizes_max"]
            ok = len(sizes) <= mx
            rows.append({"budget": "Type sizes", "declared": f"at most {mx}", "across": f"{len(sizes)} on {n} route(s)", "result": "ok" if ok else "off"})
            if not ok:
                spread = ", ".join(f"{s:g}px ({len(r)})" for s, r in sorted(sizes.items()))
                findings.append(_finding("survey", "measured", None, f"{len(sizes)} distinct type sizes across {n} routes{label}; "
                                         f"the direction allows {mx}. Size (routes): {spread}", "fonts", key=f"survey|type-sizes|{scheme}"))
        if d and d.get("controls_max"):
            mx = d["controls_max"]
            ok = len(controls) <= mx
            rows.append({"budget": "Button styles", "declared": f"at most {mx}", "across": f"{len(controls)} on {n} route(s)", "result": "ok" if ok else "off"})
            if not ok:
                findings.append(_finding("survey", "measured", None, f"{len(controls)} distinct button styles across {n} routes{label}; "
                                         f"the direction allows {mx}. Most used: {describe_controls(controls, 3)}", "controls",
                                         key=f"survey|controls|{scheme}"))
        if d and d.get("radii"):
            bad = sorted(k for k in radii if not radius_allowed(k, d["radii"]))
            rows.append({"budget": "Corner radii", "declared": ", ".join(str(v) for v in d["radii"]),
                         "across": ", ".join(sorted(radii, key=lambda k: (k == "pill", float(k) if k != "pill" else 0))) or "none",
                         "result": "off" if bad else "ok"})
        schemes[scheme] = {
            "routes": n,
            "not_rendered": False,
            "inventory": first,
            "budgets": rows,
            "sizes": [{"size": s, "routes": sorted(r)} for s, r in sorted(sizes.items())],
            "faces": [{"family": f, "routes": sorted(r)} for f, r in sorted(faces.items(), key=lambda kv: (-len(kv[1]), kv[0]))],
            "radii": [{"radius": k, "count": v["count"], "routes": sorted(v["routes"]), "selector": v["selector"]}
                      for k, v in sorted(radii.items(), key=lambda kv: (-len(kv[1]["routes"]), -kv[1]["count"]))],
            "controls": [{"style": control_label(k), "signature": k, "count": v["count"], "routes": sorted(v["routes"]),
                          "selector": v["selector"], "text": v["text"]}
                         for k, v in sorted(controls.items(), key=lambda kv: (-len(kv[1]["routes"]), -kv[1]["count"]))],
            # Findings on two or more routes. Keys without a selector (contrast pairs, budgets) group cleanly; selector-keyed
            # ones group only where the DOM path matches, so this is "seen on N routes", not "a shared component".
            "shared": sorted(({"key": k, **{x: v[x] for x in ("check", "confidence", "what", "where")}, "routes": sorted(v["routes"])}
                              for k, v in shared.items() if len(v["routes"]) >= 2), key=lambda x: (-len(x["routes"]), x["key"])),
        }
    return {"schemes": schemes, "findings": findings}


def sign_in_wall(rows: Sequence[Dict]) -> Tuple[Optional[str], int]:
    """The page most routes were redirected to, when that is at least two routes and at least half of those that loaded."""
    loaded = [r for r in rows if not r.get("error")]
    counts: Dict[str, int] = {}
    for r in loaded:
        if r.get("landed_on"):
            counts[r["landed_on"]] = counts.get(r["landed_on"], 0) + 1
    if not counts:
        return None, 0
    page, n = max(counts.items(), key=lambda kv: kv[1])
    return (page, n) if n >= 2 and n * 2 >= len(loaded) else (None, 0)


def render_survey(sv: Dict) -> str:
    lines = [f"# Survey: {_cell(sv['target'])}", "",
             f"Captured {sv['captured_at']} at {', '.join(map(str, sv['widths']))} wide: {len(sv['routes'])} route(s)"
             + (f", {', '.join(s for s in sv['scheme_names'] if s)} colour scheme(s)" if any(sv['scheme_names']) else "")
             + (f" ({'; '.join(_cell(x) for x in sv['setup'])})" if sv.get("setup") else "") + ".",
             "", "Each route has its own evidence.md (the link in the table); this page is what only shows across routes.",
             "Budgets are checked on the union of routes. Values on one route only are inventory, not findings.", ""]
    if sv.get("wall"):
        lines += ["## Routes landed on one page", "", f"Most routes landed on {_cell(sv['wall'])}, "
                  "so that page was measured once. If it is a sign-in page, sign in once in a browser, save the session with "
                  "Playwright's storage_state, and survey again with --storage-state.", ""]
    lines += ["## Routes", "", "| Route | Scheme | Measured | Uncertain | Direction off | Evidence |", "|---|---|---|---|---|---|"]
    for r in sv["routes"]:
        note = r.get("error") or (f"same page as {r['same_as']}" if r.get("same_as") else "")
        if r.get("status"):
            note = (note + "; " if note else "") + f"HTTP {r['status']}"
        if r.get("landed_on"):
            note = (note + "; " if note else "") + f"landed on {r['landed_on']}"
        ev = f"[evidence.md]({r['folder']}/evidence.md)" if r.get("folder") else _cell(note) or "-"
        lines.append(f"| {_cell(r['route'])} | {r.get('scheme') or '-'} | {r.get('measured', '-')} | {r.get('uncertain', '-')} | "
                     f"{r.get('off', '-') if r.get('off') is not None else '-'} | {ev}{' (' + _cell(note) + ')' if note and r.get('folder') else ''} |")
    if sv["findings"]:
        lines += ["", "## Findings across routes", "", "| Confidence | Finding |", "|---|---|"]
        lines += [f"| {f['confidence']} | {_cell(f['what'])} |" for f in sv["findings"]]
    for scheme, s in sv["summary"]["schemes"].items():
        title = f" ({scheme})" if scheme else ""
        if s["budgets"]:
            lines += ["", f"## Product budgets{title}", "", "| Budget | Declared | Across routes | Result |", "|---|---|---|---|"]
            lines += [f"| {b['budget']} | {_cell(b['declared'])} | {_cell(b['across'])} | {b['result']} |" for b in s["budgets"]]
        if s["shared"]:
            lines += ["", f"## Seen on more than one route{title}", "",
                      "Grouped by finding key. Contrast pairs and budgets group across pages; selector-keyed findings group only where "
                      "the element path matches, so a component used on many routes may still show as separate rows.", "",
                      "| Routes | Check | Finding | Where |", "|---|---|---|---|"]
            lines += [f"| {len(x['routes'])}: {_cell(', '.join(x['routes']))} | {x['check']} | {_cell(x['what'])} | `{_cell(x['where'])}` |"
                      for x in s["shared"][:25]]
            if len(s["shared"]) > 25:
                lines.append(f"\n{len(s['shared']) - 25} more in survey.json.")
        if not s["inventory"]:
            continue
        lines += ["", f"## Inventory{title}", ""]
        def where(routes: Sequence[str]) -> str:
            return f"all {s['routes']}" if len(routes) == s["routes"] and s["routes"] > 1 else ("only " if len(routes) == 1 and s["routes"] > 1 else "") + ", ".join(routes)
        lines.append("- **Type sizes**: " + ("; ".join(f"{x['size']:g}px ({_cell(where(x['routes']))})" for x in s["sizes"]) or "none"))
        lines.append("- **Faces**: " + ("; ".join(f"{_cell(x['family'])} ({_cell(where(x['routes']))})" for x in s["faces"]) or "none"))
        lines.append("- **Corner radii**: " + ("; ".join(f"{x['radius']}{'' if x['radius'] == 'pill' else 'px'} x{x['count']} ({_cell(where(x['routes']))})"
                                                         for x in s["radii"]) or "none"))
        lines += ["", f"Button styles ({len(s['controls'])}):", ""]
        lines += [f"- {x['count']}x {_cell(x['style'])}, e.g. `{_cell(x['selector'])}` \"{_cell(x['text'])}\" ({_cell(where(x['routes']))})"
                  for x in s["controls"][:12]] or ["- none"]
    return "\n".join(lines) + "\n"


def cmd_survey(args) -> int:
    direction = load_direction(args.direction) if args.direction else None
    widths = [int(w) for w in args.widths.split(",")]
    if args.schemes:
        schemes: List[Optional[str]] = [s.strip() for s in args.schemes.split(",") if s.strip()]
        for s in schemes:
            if s not in SCHEMES:
                sys.exit(f"--schemes: unknown scheme {s!r} (known: {', '.join(SCHEMES)})")
    elif direction and direction.get("schemes"):
        schemes = ["light"] + [s for s in SCHEMES if s != "light" and s in direction["schemes"]]
    else:
        schemes = [None]
    _check_setup(args, schemes)
    if args.discover and args.storage_state:
        sys.exit("--discover is off while signed in (--storage-state): a plain link can still change data. "
                 "Name the routes to survey with --routes")
    if not 1 <= args.max_routes <= 40:
        sys.exit("--max-routes must be from 1 to 40")
    start = _url(args.target)
    routes = resolve_routes(start, args.routes or [])
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    # One quiet pass for the product: no keyboard probe, states, pseudo-locale or reduced-motion capture (capture does those).
    probe = argparse.Namespace(**dict(vars(args), tabs=0, state=[], vision=False, pseudo_locale=False, no_reduced_motion=True))
    pages: List[Dict] = []
    rows: List[Dict] = []
    setup_all: List[str] = []
    with _playwright()() as p:
        browser = p.chromium.launch()
        if args.discover:
            ctx = browser.new_context(**{k: v for k, v in theme_setup(args, None)[0].items() if k != "init_script"})
            page = ctx.new_page()
            try:
                page.goto(start, wait_until="load", timeout=args.timeout * 1000)
                hrefs = page.evaluate("Array.prototype.map.call(document.querySelectorAll('a[href]'), function (a) { return a.href; })")
            except Exception as exc:  # noqa: BLE001
                sys.exit(f"--discover: could not load {start} ({str(exc).splitlines()[0][:120]})")
            ctx.close()
            # The cap is for discovery; routes named on the command line are always surveyed.
            for url in discover_routes(start, hrefs, args.max_routes):
                if url not in routes and len(routes) < args.max_routes:
                    routes.append(url)
        multi = len(schemes) > 1
        for scheme in schemes:
            opts, setup = theme_setup(args, scheme)
            setup_all += [x for x in setup if x not in setup_all]
            landed_by: Dict[str, str] = {}  # where a route ended up -> the first route that did
            taken: List[str] = []
            for url in routes:
                label = route_label(url, start)
                slug = route_slug(label, taken)
                taken.append(slug)
                folder = out / scheme / slug if multi and scheme else out / slug
                row = {"route": label, "url": url, "scheme": scheme}
                rows.append(row)
                made = not folder.exists()  # only a folder this run made is ever removed
                folder.mkdir(parents=True, exist_ok=True)
                try:
                    raw = capture_page(browser, url, folder, probe, widths, opts)
                except Exception as exc:  # noqa: BLE001 - one broken route must not end the survey
                    row["error"] = f"could not load: {str(exc).splitlines()[0][:120]}"
                    if made:
                        shutil.rmtree(folder, ignore_errors=True)
                    continue
                landed = _bare(raw["landed"])
                if raw.get("status") and raw["status"] >= 400:
                    row["status"] = raw["status"]
                same = landed
                if not _same_url(landed, url):
                    # A redirect target is one page whatever its query (/login?return_to=/a and /login?return_to=/b).
                    same = landed.split("?")[0]
                    row["landed_on"] = route_label(same, start) if same_site(same, start) else same
                if same in landed_by:  # two routes, one page (both redirected to a sign-in page, say)
                    row["same_as"] = landed_by[same]
                    if made:
                        shutil.rmtree(folder, ignore_errors=True)
                    continue
                landed_by[same] = label
                ev = build_evidence(url, raw["viewports"], focus=raw["focus"], console=raw["console"], pseudo=raw["pseudo"],
                                    captures=raw["captures"], direction=direction, scheme=scheme, setup=setup)
                _write_evidence(ev, folder, None)
                row.update(folder=folder.relative_to(out).as_posix(),
                           measured=sum(f["confidence"] == "measured" for f in ev["findings"]),
                           uncertain=sum(f["confidence"] != "measured" for f in ev["findings"]),
                           off=sum(r["result"] == "off" for r in ev["direction"]["rows"]) if ev.get("direction") else None)
                pages.append({"route": label, "scheme": scheme, "m": raw["viewports"][max(widths)], "ev": ev})
        browser.close()
    summary = survey_summary(pages, direction)
    findings = list(summary["findings"])
    wall = None
    captured = [r for r in rows if r.get("folder")]
    wall, walled = sign_in_wall(rows)
    if wall:
        loaded = sum(1 for r in rows if not r.get("error"))
        who = "every route" if walled == loaded else f"{walled} of {loaded} routes"
        findings.insert(0, _finding("survey", "measured", None, f"{who} landed on {wall}; it was measured once "
                                    "(sign in with --storage-state to survey the product)", wall, key="survey|wall"))
    for r in rows:
        if r.get("error"):
            findings.append(_finding("survey", "measured", None, f"{r['route']}: {r['error']}", r["route"], key=f"survey|error|{r['route']}"))
        elif r.get("status"):
            findings.append(_finding("survey", "measured", None, f"{r['route']} answered HTTP {r['status']}; its evidence is of the error page",
                                     r["route"], key=f"survey|status|{r['route']}|{r.get('scheme') or ''}"))
    sv = {"target": start, "captured_at": _dt.datetime.now().replace(microsecond=0).isoformat(), "widths": widths,
          "scheme_names": [s or "" for s in schemes], "setup": setup_all, "routes": rows, "wall": wall, "findings": findings,
          "summary": summary}
    (out / "survey.json").write_text(json.dumps(sv, indent=1), encoding="utf-8")
    (out / "survey.md").write_text(render_survey(sv), encoding="utf-8")
    measured = sum(f["confidence"] == "measured" for f in findings)
    print(f"{out / 'survey.md'}: {len(captured)} of {len(rows)} route capture(s) measured, {measured} finding(s) across routes"
          + (f"; {findings[0]['what'].split(';')[0]}" if wall else "") + ".")
    return 0


# ---- infer: the contract a product already keeps ---------------------------------------------------------------------

# A value is part of the system when the product repeats it: on two or more routes, or more than once on one route
# (two elements, or a real share of its text or paint). What a single element uses once is an outlier: drift to fix,
# or a one-off that earns its place, and a person decides which. The largest size on a route is its display size, a
# deliberate one-off, so it is kept.
INFER_COLOUR_SHARE = 0.01  # of a route's painted weight (text, fills and borders, weighted as the palette check weighs them)
INFER_TEXT_SHARE = 0.01  # of a route's characters, at one width
INFER_FACE_SHARE = 0.02  # of a route's characters
INFER_SPACING_BASES = (8, 6, 4)
MONO_FACE = re.compile(r"mono|code|courier|consolas|menlo|monaco", re.I)


def infer_pages(paths: Sequence[str]) -> List[Dict]:
    """[{"route", "scheme", "vps": {width: measurement}}] from evidence.json files, capture folders or survey folders."""
    pages, seen, errs = [], set(), []

    def add(ev_path: Path, route: str) -> None:
        key = ev_path.resolve()
        if key in seen:
            return
        seen.add(key)
        try:
            ev = json.loads(ev_path.read_text(encoding="utf-8"))
            vps = {int(w): m for w, m in ev["viewports"].items()}
            if not vps or not all(isinstance(m, dict) and "viewport" in m for m in vps.values()):
                raise ValueError
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            errs.append(f"{ev_path}: not an evidence.json written by capture, survey or report")
            return
        pages.append({"route": route, "scheme": ev.get("scheme") or "", "vps": vps})

    for raw in paths:
        p = Path(raw)
        if p.is_file():
            add(p, p.parent.name or p.stem)
        elif (p / "survey.json").is_file():
            try:
                rows = json.loads((p / "survey.json").read_text(encoding="utf-8"))["routes"]
            except (OSError, ValueError, KeyError, TypeError):
                errs.append(f"{p / 'survey.json'}: not a survey.json written by survey")
                continue
            for r in rows:
                folder = r.get("folder") if isinstance(r, dict) else None
                # A survey's folders are its own; anything that would leave the survey folder is not read.
                if folder and ".." not in Path(folder).parts and not Path(folder).is_absolute() and (p / folder / "evidence.json").is_file():
                    add(p / folder / "evidence.json", str(r.get("route") or folder))
        elif (p / "evidence.json").is_file():
            add(p / "evidence.json", p.name)
        else:
            errs.append(f"{raw}: pass evidence.json files, capture folders or a survey folder")
    if errs:
        raise ValueError("\n  ".join(errs))
    if not pages:
        raise ValueError("no evidence to infer from")
    return pages


def _widest(pg: Dict) -> Dict:
    return pg["vps"][max(pg["vps"])]


def _num(v: float):
    return int(v) if float(v).is_integer() else v


def _pct(share: float) -> str:
    return f"{share * 100:.1f}%" if share >= 0.001 else "under 0.1%"


def _kept(routes: set, repeats: bool) -> bool:
    return len(routes) >= 2 or repeats


def _consensus(values: Iterable) -> Optional[str]:
    counts: Dict[str, int] = {}
    for v in values:
        if v:
            counts[v] = counts.get(v, 0) + 1
    return max(counts, key=lambda k: (counts[k], k)) if counts else None


def infer_colours(group: Sequence[Dict], outliers: List[Dict], scheme: str) -> Tuple[Dict, Dict[str, str], Dict[str, str]]:
    """Role colours and extra colours for one scheme's routes. Returns (fields for the direction,
    {role: hex} for the tokens export, {role: basis})."""
    weight: Dict[str, float] = {}
    kinds: Dict[str, Dict[str, float]] = {}
    grounds: Dict[str, Dict[str, float]] = {}  # text colour -> the colours it is set on, by characters
    routes: Dict[str, set] = {}
    for pg in group:
        used: Dict[str, float] = {}
        for m in pg["vps"].values():
            for kind, items, colour, w in (("text", m.get("text", []), "fg", lambda g: g["chars"] * 40),
                                           ("fill", [f for f in m.get("fills", []) if f["area"] >= 16], "colour", lambda f: f["area"]),
                                           ("border", m.get("borders", []), "colour", lambda b: b["length"])):
                for it in items:
                    c = rgb_to_hex(hex_to_rgb(it[colour]))
                    used[c] = used.get(c, 0.0) + w(it)
                    kinds.setdefault(c, {}).setdefault(kind, 0.0)
                    kinds[c][kind] += w(it)
                    if kind == "text":
                        bg = rgb_to_hex(hex_to_rgb(it["bg"])) if _is_hex(it.get("bg")) else ""
                        grounds.setdefault(c, {}).setdefault(bg, 0.0)
                        grounds[c][bg] += it["chars"]
        total = sum(used.values()) or 1.0
        for c, w in used.items():
            weight[c] = weight.get(c, 0.0) + w / total / len(group)  # every route counts the same, whatever its length
            routes.setdefault(c, set()).add(pg["route"])
    fps = [fingerprint(_widest(pg)) for pg in group]
    ground = rgb_to_hex(hex_to_rgb(_consensus(rgb_to_hex(hex_to_rgb(fp["ground"])) for fp in fps) or "#ffffff"))
    ink = _consensus(fp["ink"] for fp in fps) or "#000000"
    accent = _consensus(fp["accent"] for fp in fps)
    out: Dict = {"ground": ground, "ink": ink}
    hexes = {"ground": ground, "ink": ink}
    basis = {"ground": "the page ground on most routes", "ink": "the commonest text colour on most routes"}
    if accent:
        out["accent"] = hexes["accent"] = accent
        basis["accent"] = "the heaviest chromatic colour on most routes"
    palette = list(hexes.values())
    # Custom properties on :root on every route, so a declared token resolves wherever the contract is checked.
    shared_tokens: Optional[Dict[str, Sequence[int]]] = None
    for pg in group:
        t = {k: v for k, v in ((_widest(pg).get("tokens") or {}).get("colours") or {}).items() if len(v) < 4 or float(v[3]) >= 1}
        shared_tokens = t if shared_tokens is None else {k: v for k, v in shared_tokens.items() if k in t and list(t[k]) == list(v)}
    extra: Dict[str, str] = {}
    counter: Dict[str, int] = {}
    for c in sorted(cluster_colours(weight.items()), key=lambda c: (-len(set().union(*(routes[x] for x in c["members"]))), -c["share"])):
        colour = c["colour"]
        if in_palette(colour, palette):
            continue  # a declared colour or a mix of two: tints and hairlines need no entry
        seen = set().union(*(routes[x] for x in c["members"]))
        share = sum(weight[x] for x in c["members"])
        if not _kept(seen, share >= INFER_COLOUR_SHARE):
            outliers.append({"aspect": "colour", "value": colour, "routes": sorted(seen), "scheme": scheme,
                             "why": f"{_pct(share)} of the paint on one route"})
            continue
        kind = max(kinds[colour], key=kinds[colour].get)
        on = max(grounds.get(colour) or {"": 0}, key=lambda b: (grounds.get(colour) or {"": 0})[b])
        if kind == "text" and accent and "on_accent" not in out and on and delta_e(hex_to_rgb(on), hex_to_rgb(accent)) <= 0.03:
            out["on_accent"] = hexes["on_accent"] = colour
            basis["on_accent"] = f"text set on the accent on {len(seen)} route(s)"
        elif kind == "text" and "muted" not in out and oklch(hex_to_rgb(colour))[1] < 0.06                 and contrast_ratio(hex_to_rgb(colour), hex_to_rgb(ground)) >= 3:  # secondary text on the ground, not text on a fill
            out["muted"] = hexes["muted"] = colour
            basis["muted"] = f"a neutral text colour on {len(seen)} route(s), {_pct(share)} of the paint"
        else:
            counter[kind] = counter.get(kind, 0) + 1
            role = f"{kind}-{counter[kind]}"
            token = next((name for name, v in sorted((shared_tokens or {}).items()) if delta_e(hex_to_rgb(colour), v[:3]) <= 0.01), None)
            extra[role] = token or colour
            hexes[role] = colour
            basis[role] = (f"{colour} as {token}, " if token else "") + f"{kind} on {len(seen)} route(s), {_pct(share)} of the paint"
        palette.append(colour)
    if extra:
        out["colours"] = extra
    return out, hexes, basis


def infer_contract(pages: Sequence[Dict], label: str = "") -> Dict:
    """The contract the captured product already keeps: its system values, the outliers left out, and the basis of each.

    Only the stances a measurement can decide are inferred (faces, colours, budgets, spacing base, radii, shadows,
    motion); avoid and embrace are judgments a person makes."""
    schemes = sorted({pg["scheme"] for pg in pages}, key=lambda s: (s == "dark", s))  # light or unnamed first
    base_scheme = schemes[0]
    base = [pg for pg in pages if pg["scheme"] == base_scheme]
    n = len(base)
    outliers: List[Dict] = []
    basis: Dict[str, str] = {}
    d: Dict = {"name": f"As built{': ' + label if label else ''}"}
    colours, hexes, colour_basis = infer_colours(base, outliers, base_scheme)
    d.update(colours)
    basis.update(colour_basis)

    # Faces, from the widest width: a role face must be on every route, or the contract would call it unused.
    chars: Dict[str, int] = {}
    shown: Dict[str, str] = {}
    face_routes: Dict[str, set] = {}
    face_repeat: Dict[str, bool] = {}
    for pg in base:
        m = _widest(pg)
        page: Dict[str, int] = {}
        for k, c in (m.get("fonts") or {}).items():
            fam = k.rsplit("|", 2)[0]
            fk = face_key(fam)
            page[fk] = page.get(fk, 0) + c
            shown.setdefault(fk, fam.strip().strip("'\""))
        total = sum(page.values()) or 1
        display_here = face_key(fingerprint(m)["display"] or "")  # the face of the route's largest size: its headings
        for fk, c in page.items():
            chars[fk] = chars.get(fk, 0) + c
            face_routes.setdefault(fk, set()).add(pg["route"])
            face_repeat[fk] = face_repeat.get(fk, False) or c / total >= INFER_FACE_SHARE or fk == display_here
    kept_faces = [fk for fk in sorted(chars, key=lambda k: -chars[k]) if _kept(face_routes[fk], face_repeat[fk])]
    for fk in chars:
        if fk not in kept_faces:
            outliers.append({"aspect": "face", "value": shown[fk], "routes": sorted(face_routes[fk]), "scheme": base_scheme,
                             "why": f"{chars[fk]} characters on one route"})
    everywhere = [fk for fk in kept_faces if len(face_routes[fk]) == n]
    display = _consensus(face_key(fingerprint(_widest(pg))["display"] or "") for pg in base)
    extra_faces = []
    for fk in kept_faces:
        if fk in everywhere and MONO_FACE.search(fk) and "mono" not in d:
            d["mono"] = shown[fk]
        elif fk in everywhere and "body" not in d:
            d["body"] = shown[fk]
        elif fk in everywhere and fk == display and "display" not in d:
            d["display"] = shown[fk]
        else:
            extra_faces.append(shown[fk])
    if extra_faces:
        d["extra_faces"] = extra_faces
    basis["faces"] = (", ".join(f"{r} {d[r]}" for r in ("display", "body", "mono") if r in d) or "no face on every route") + \
        (f"; also {', '.join(extra_faces)}" if extra_faces else "") + "; a role face is one on every route"

    # Type sizes and button styles: budgets are counted per width, so the budget is the most system values at one width.
    def budget(aspect: str, per_width) -> Tuple[Optional[int], List[str]]:
        best, at_widest = 0, None
        for w in sorted({w for pg in base for w in pg["vps"]}, reverse=True):
            routes_of: Dict[str, set] = {}
            repeat: Dict[str, bool] = {}
            for pg in base:
                if w in pg["vps"]:
                    for value, rep in per_width(pg["vps"][w]).items():
                        routes_of.setdefault(value, set()).add(pg["route"])
                        repeat[value] = repeat.get(value, False) or rep
            kept = [v for v in routes_of if _kept(routes_of[v], repeat[v])]
            best = max(best, len(kept))
            at_widest = kept if at_widest is None else at_widest
            for v in routes_of:
                if v not in kept:
                    o = next((o for o in outliers if o["aspect"] == aspect and o["value"] == v), None)
                    if o:  # the same one-off at another width
                        o["routes"] = sorted(set(o["routes"]) | routes_of[v])
                        o["widths"].append(w)
                    else:
                        outliers.append({"aspect": aspect, "value": v, "routes": sorted(routes_of[v]), "scheme": base_scheme,
                                         "widths": [w], "why": "used once on one route"})
        return best or None, at_widest or []

    def sizes(m: Dict) -> Dict[str, bool]:
        per: Dict[float, int] = {}
        for k, c in (m.get("fonts") or {}).items():
            s = float(k.rsplit("|", 2)[1])
            per[s] = per.get(s, 0) + c
        total = sum(per.values()) or 1
        largest = max((s for s, c in per.items() if c >= 3), default=None)
        return {f"{s:g}px": c / total >= INFER_TEXT_SHARE or s == largest for s, c in per.items()}

    def controls(m: Dict) -> Dict[str, bool]:
        return {control_label(sig): v.get("count", 0) >= 2 for sig, v in ((m.get("anatomy") or {}).get("controls") or {}).items()}

    ts, kept_sizes = budget("type size", sizes)
    if ts:
        d["type_sizes_max"] = min(ts, 40)
        basis["type_sizes_max"] = f"{ts} sizes kept at the busiest width (a size on two routes, over 1% of a route's text, or its largest)"
    cm, _ = budget("button style", controls)
    if cm:
        d["controls_max"] = min(cm, 40)
        basis["controls_max"] = f"{cm} button styles kept at the busiest width (on two routes, or on two buttons)"

    # Radii and shadows: the contract checks them at every width, so every width counts. A repeat is two elements in
    # one layout of one route: counts are never added across widths, where one element shows once per width.
    r_routes: Dict[str, set] = {}
    r_repeat: Dict[str, bool] = {}
    heavy_routes: set = set()
    heavy_repeat = False
    shadowed = False
    animated = 0
    for pg in base:
        for m in pg["vps"].values():
            for k, v in ((m.get("anatomy") or {}).get("radii") or {}).items():
                if k != "0":
                    r_routes.setdefault(k, set()).add(pg["route"])
                    r_repeat[k] = r_repeat.get(k, False) or v.get("count", 0) >= 2
            heavy_here = 0
            for sh in [dict(s, kind="box-shadow") for s in m.get("shadows", [])] + list(m.get("otherShadows", [])):
                parts = _shadow_parts(sh)
                shadowed = shadowed or bool(parts)
                if any(blur > 24 or abs(y) > 16 or (blur >= 12 and a >= 0.2 and oklch(hex_to_rgb(c))[1] >= 0.08) for _x, y, blur, c, a in parts):
                    heavy_routes.add(pg["route"])
                    heavy_here += 1
            heavy_repeat = heavy_repeat or heavy_here >= 2
            animated = max(animated, m.get("animated", 0))
    radii = []
    for k in sorted(r_routes, key=lambda k: (k == "pill", float(k) if k != "pill" else 0)):
        if _kept(r_routes[k], r_repeat[k]):
            radii.append("pill" if k == "pill" else _num(float(k)))
        else:
            outliers.append({"aspect": "radius", "value": k if k == "pill" else f"{k}px", "routes": sorted(r_routes[k]),
                             "scheme": base_scheme, "why": "one element on one route"})
    d["radii"] = radii or [0]
    basis["radii"] = (", ".join(str(r) for r in radii) + " (on two routes, or on more than one element)") if radii else \
        "square corners only: no rounded corner repeats"
    d["shadows"] = "none" if not shadowed else "any" if _kept(heavy_routes, heavy_repeat) else "subtle"
    basis["shadows"] = {"none": "no shadow on any route", "subtle": "shadows, none heavy or coloured more than once",
                        "any": "heavy or coloured shadows on two routes or more"}[d["shadows"]]
    if d["shadows"] == "subtle" and heavy_routes:
        outliers.append({"aspect": "shadow", "value": "heavy or coloured shadow", "routes": sorted(heavy_routes), "scheme": base_scheme,
                         "why": "one element on one route"})
    d["motion"] = "none" if animated == 0 else "feedback" if animated <= 3 else "expressive"
    basis["motion"] = f"at most {animated} animated element(s) on a route"

    # Spacing: the largest base most stacked gaps sit on, pooled over routes at the widest width.
    gaps: Dict[int, int] = {}
    for pg in base:
        for g, c in ((_widest(pg).get("anatomy") or {}).get("gaps") or {}).items():
            gaps[int(g)] = gaps.get(int(g), 0) + c
    total = sum(gaps.values())
    if total >= 5:
        for b in INFER_SPACING_BASES:
            on = sum(c for g, c in gaps.items() if _on_scale(g, b)) / total
            if on >= 0.8:
                d["spacing_base"] = b
                basis["spacing_base"] = f"{on * 100:.0f}% of {total} stacked gaps are multiples of {b}px"
                break
        else:
            basis["spacing_base"] = f"not inferred: no base of {', '.join(map(str, INFER_SPACING_BASES))}px holds 80% of {total} stacked gaps"
    else:
        basis["spacing_base"] = f"not inferred: {total} stacked gaps measured, too few"

    # The accent budget: the most any route's first viewport paints today, so a page that paints more is a finding.
    if d.get("accent"):
        shares = [_share(((_widest(pg).get("anatomy") or {}).get("viewportFills") or {}), d["accent"],
                         float(_widest(pg)["viewport"]["width"] * _widest(pg)["viewport"]["height"]) or 1.0) for pg in base
                  if _widest(pg).get("anatomy")]
        shares = [s for s in shares if s is not None]
        if shares:
            d["accent_budget"] = min(1.0, max(0.01, math.ceil(round(max(shares) * 100, 6)) / 100))  # round first: 0.07 * 100 is 7.000000000000001
            basis["accent_budget"] = f"the most accent a route's first viewport paints, {max(shares) * 100:.1f}%, rounded up"

    # Other schemes: colours only, as the contract allows.
    for scheme in schemes[1:]:
        over, _, sb = infer_colours([pg for pg in pages if pg["scheme"] == scheme], outliers, scheme)
        sb = "; ".join(f"{k}: {v}" for k, v in sb.items())
        diff = {k: v for k, v in over.items() if k != "colours" and d.get(k) != v}
        if over.get("colours"):
            diff["colours"] = over["colours"]
        if diff and scheme in SCHEMES:
            d.setdefault("schemes", {})[scheme] = diff
            basis[f"schemes.{scheme}"] = sb
    d["picked"] = True
    d["notes"] = (f"Inferred by atelier.py infer from {len(pages)} capture(s) on {_dt.date.today().isoformat()}: the product as "
                  "built, not a direction. Review each stance, rename the colour roles, and add avoid and embrace before adopting it.")
    return {"direction": d, "hexes": hexes, "basis": basis, "outliers": outliers, "routes": [pg["route"] for pg in pages],
            "schemes": schemes, "sizes": sorted(float(s[:-2]) for s in kept_sizes),
            "widths": sorted({w for pg in pages for w in pg["vps"]}, reverse=True)}


def infer_drift(pages: Sequence[Dict], d: Dict) -> List[Dict]:
    """Check every route and width against the inferred contract, as capture would: what the contract flags today,
    grouped by key across routes."""
    grouped: Dict[str, Dict] = {}
    for pg in pages:
        scheme = pg["scheme"] or None
        widest = max(pg["vps"])
        found = direction_conformance(pg["vps"][widest], d, widest, [], scheme=scheme)["findings"] + \
            narrow_conformance(pg["vps"], d, scheme)
        for f in found:
            g = grouped.setdefault(f["key"], {"key": f["key"], "confidence": f["confidence"], "what": f["what"],
                                              "where": f.get("where", ""), "routes": set(), "widths": set()})
            g["routes"].add(pg["route"] + (f" ({pg['scheme']})" if pg["scheme"] and len({p["scheme"] for p in pages}) > 1 else ""))
            if f.get("width"):
                g["widths"].add(f["width"])
    return [dict(g, routes=sorted(g["routes"]), widths=sorted(g["widths"], reverse=True))
            for g in sorted(grouped.values(), key=lambda g: (g["confidence"] != "measured", -len(g["routes"]), g["key"]))]


def _token_name(text: str) -> str:
    """DTCG names cannot hold '{', '}', '.' or start with '$'."""
    return re.sub(r"[{}.$]", "-", str(text)).strip("-") or "value"


def dtcg_tokens(result: Dict) -> Dict:
    """The inferred system as a Design Tokens (DTCG 2025.10) file: colours, faces, radii, type sizes and the spacing base."""
    d, hexes = result["direction"], result["hexes"]

    def colour(h: str) -> Dict:
        return {"$type": "color", "$value": {"colorSpace": "srgb", "components": [round(c / 255, 4) for c in hex_to_rgb(h)], "hex": h}}

    def dim(v: float) -> Dict:
        return {"$type": "dimension", "$value": {"value": _num(v), "unit": "px"}}

    out: Dict = {"$description": f"{d['name']}: inferred by atelier.py infer from measured captures. "
                 + ("Base scheme only; " + ", ".join(d.get("schemes", {})) + " colours are in directions.json. " if d.get("schemes") else "")}
    out["color"] = {_token_name(k): colour(v) for k, v in hexes.items()}
    faces = {r: d[r] for r in ("display", "body", "mono") if d.get(r)}
    for i, f in enumerate(d.get("extra_faces", []), 1):
        faces[f"extra-{i}"] = f
    if faces:
        out["font-family"] = {k: {"$type": "fontFamily", "$value": v} for k, v in faces.items()}
    radii = [r for r in d.get("radii", []) if r != "pill" and r != 0]
    if radii or "pill" in d.get("radii", []):
        out["radius"] = {_token_name(f"r{r:g}"): dim(r) for r in radii}
        if "pill" in d.get("radii", []):
            out["radius"]["pill"] = dict(dim(9999), **{"$description": "fully rounded"})
    if result["sizes"]:  # the sizes kept at the widest width; fluid type renders others at narrower ones
        out["font-size"] = {_token_name(f"s{s:g}"): dim(s) for s in result["sizes"]}
    if d.get("spacing_base"):
        out["space"] = {"base": dim(d["spacing_base"])}
    return out


def render_infer(result: Dict, drift: List[Dict]) -> str:
    d = result["direction"]
    widths = result["widths"]
    lines = [f"# Inferred contract: {_cell(d['name'])}", "",
             f"From {len(result['routes'])} capture(s) ({', '.join(_cell(r) for r in result['routes'])}) at {', '.join(map(str, widths))} wide"
             + (f", schemes {', '.join(s or 'default' for s in result['schemes'])}" if len(result["schemes"]) > 1 else "") + ".", "",
             "This is the design system the product keeps today, measured: the values it repeats. It is not a direction. "
             "Review every stance before you adopt it: an as-built contract also enshrines the product's mistakes.", "",
             "## Contract", "", "| Field | Inferred | Basis |", "|---|---|---|"]
    for field in ("ground", "ink", "muted", "accent", "on_accent", "colours", "display", "body", "mono", "extra_faces", "type_sizes_max",
                  "controls_max", "spacing_base", "radii", "shadows", "motion", "accent_budget"):
        if field not in d:
            if field in result["basis"]:
                lines.append(f"| `{field}` | not inferred | {_cell(result['basis'][field])} |")
            continue
        v = d[field]
        shown = ", ".join(f"{k} {x}" for k, x in v.items()) if isinstance(v, dict) else ", ".join(map(str, v)) if isinstance(v, list) else str(v)
        why = "; ".join(f"{k}: {result['basis'].get(k, '')}" for k in v) if field == "colours" else             result["basis"]["faces"] if field in ("display", "body", "mono", "extra_faces") else result["basis"].get(field, "")
        lines.append(f"| `{field}` | {_cell(shown)} | {_cell(why)} |")
    for s, over in (d.get("schemes") or {}).items():
        lines.append(f"| `schemes.{s}` | {_cell(', '.join(f'{k} {v}' for k, v in over.items()))} | {_cell(result['basis'].get(f'schemes.{s}', ''))} |")
    lines += ["", "Not inferred: `avoid` and `embrace` (which familiar patterns the product rejects is a judgment, not a measurement), "
              "and the concept.", "", "## Outliers", ""]
    if result["outliers"]:
        lines += ["Values the product uses without repeating them, left out of the contract. Each is drift to fix, or a one-off that "
                  "earns its place: then add it to the contract and say why.", "",
                  "| Aspect | Value | Routes | Why left out |", "|---|---|---|---|"]
        for o in result["outliers"]:
            at_w = f" at {', '.join(map(str, o['widths']))}" if o.get("widths") else ""
            sch = f" ({o['scheme']})" if o.get("scheme") and len(result["schemes"]) > 1 else ""
            lines.append(f"| {o['aspect']}{sch} | {_cell(o['value'])} | {_cell(', '.join(o['routes']))} | {_cell(o['why'] + at_w)} |")
    else:
        lines.append("None: every value measured repeats across routes or elements.")
    lines += ["", "## What this contract flags today", "",
              "Every route and width checked against the inferred contract, as `capture --direction` will check them. "
              "This is the drift a gate would hold the product to.", ""]
    if drift:
        lines += ["| Confidence | Finding | Where | Routes | Widths |", "|---|---|---|---|---|"]
        for g in drift:
            lines.append(f"| {g['confidence']} | {_cell(g['what'])} | {_cell(g['where'])} | {_cell(', '.join(g['routes']))} | "
                         f"{', '.join(map(str, g['widths']))} |")
    else:
        lines.append("Nothing: every route conforms to the contract it keeps.")
    lines += ["", "## Next", "",
              "1. Read the contract and the outliers with the product's owner; rename the colour roles (`text-1`, `fill-1`) to what they mean.",
              "2. Add `avoid` and `embrace`, then copy the entry into `review/directions.json` (`\"picked\": true`).",
              "3. Capture with `--direction review/directions.json`; fix or accept each finding, and start the gate with `check --write-baseline` "
              "if the product cannot be fixed at once.",
              "4. `tokens.tokens.json` holds the same system as Design Tokens (DTCG 2025.10), for Style Dictionary or a design tool.", ""]
    return "\n".join(lines)


def cmd_infer(args) -> int:
    try:
        pages = infer_pages(args.inputs)
    except ValueError as exc:
        print(f"infer: {exc}", file=sys.stderr)
        return 2
    out = Path(args.out)
    target = out / "directions.json"
    if target.is_file():  # never overwrite a contract a person wrote: only one this command wrote
        try:
            mine = all(str(e.get("notes", "")).startswith("Inferred by atelier.py infer") for e in json.loads(target.read_text(encoding="utf-8")))
        except (ValueError, AttributeError, TypeError):
            mine = False
        if not mine:
            print(f"infer: {target} exists and was not written by infer; choose another --out", file=sys.stderr)
            return 2
    result = infer_contract(pages, args.name or "")
    d = result["direction"]
    errs = validate_direction(d)
    if errs:  # a bug, not the user's input: never write a contract the checks would refuse
        print("infer: the inferred contract is invalid:\n  " + "\n  ".join(errs), file=sys.stderr)
        return 2
    drift = infer_drift(pages, d)
    out.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps([d], indent=1), encoding="utf-8")
    (out / "tokens.tokens.json").write_text(json.dumps(dtcg_tokens(result), indent=1), encoding="utf-8")
    (out / "inferred.md").write_text(render_infer(result, drift), encoding="utf-8")
    print(f"{out / 'inferred.md'}: a contract from {len(pages)} capture(s), {len(result['outliers'])} outlier(s), "
          f"{sum(g['confidence'] == 'measured' for g in drift)} measured finding(s) against it.")
    return 0


# ---- dossier: one offline record of a run ----------------------------------------------------------------------------

def _pass_order(p: Path) -> Tuple[int, str]:
    m = re.match(r"pass(\d+)(.*)$", p.name)
    return (int(m.group(1)), m.group(2)) if m else (10 ** 6, p.name)


def _read_json(path: Path, problems: List[str]):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        problems.append(f"{path.name} in {path.parent.name}: could not be read ({str(exc).splitlines()[0][:80]})")
        return None


def collect_run(review: Path) -> Dict:
    """Everything a run left in review/, read from known paths only. Never globs arbitrary JSON, so a session file
    (--storage-state) kept there by mistake cannot end up in the dossier."""
    problems: List[str] = []
    run: Dict = {"review": str(review), "problems": problems}
    brief = review / "BRIEF.md"
    run["brief"] = brief.read_text(encoding="utf-8") if brief.is_file() else None
    state = review / "STATE.md"
    run["state"] = state.read_text(encoding="utf-8") if state.is_file() else None
    run["direction"], run["others"] = None, []
    dj = review / "directions.json"
    if dj.is_file():
        data = _read_json(dj, problems)
        if data is not None:
            try:
                run["direction"] = pick_direction(data)
                run["others"] = [d.get("name", "?") for d in data if d is not run["direction"]] if isinstance(data, list) else []
            except ValueError as exc:
                problems.append(f"directions.json: {exc}")
    # pass2 and its variants (pass2-dark, captured under another scheme) are one step of the loop: passes are diffed
    # only against the pass before, and a variant is shown beside its pass.
    run["passes"] = []
    for d in sorted((p for p in review.glob("pass*") if p.is_dir()), key=_pass_order):
        if not (d / "evidence.json").is_file() or not re.match(r"pass\d+", d.name):
            continue
        ev = _read_json(d / "evidence.json", problems)
        if ev is None:
            continue
        number = _pass_order(d)[0]
        if run["passes"] and run["passes"][-1]["number"] == number:
            run["passes"][-1]["variants"].append({"name": d.name, "dir": d, "ev": ev})
        else:
            run["passes"].append({"name": d.name, "number": number, "dir": d, "ev": ev, "variants": []})
    run["surveys"] = []
    for d in sorted(p for p in review.glob("survey*") if p.is_dir()):
        if (d / "survey.json").is_file():
            sv = _read_json(d / "survey.json", problems)
            if sv is not None:
                run["surveys"].append({"name": d.name, "dir": d, "sv": sv})
    run["references"] = []
    for d in sorted(p for p in (review / "references").glob("*") if p.is_dir()) if (review / "references").is_dir() else []:
        if (d / "evidence.json").is_file():
            ev = _read_json(d / "evidence.json", problems)
            if ev is not None:
                run["references"].append({"name": d.name, "dir": d, "ev": ev})
    acc = review / "accepted.json"
    entries: Optional[List[Dict]] = None  # None: no file, so each capture's own recorded decisions stand
    if acc.is_file():
        entries, errs = read_accepted(str(acc))
        problems.extend(f"accepted.json: {x}" for x in errs)
        entries = [] if errs else entries
    today = _dt.date.today()
    for ev in [p["ev"] for p in run["passes"]] + [v["ev"] for p in run["passes"] for v in p["variants"]]:
        ev["accepted"] = apply_accepted(ev, recorded_entries(ev) if entries is None else entries, today)
    run["sheets"] = sorted(review.glob("*.png"))
    run["board"] = review / "directions" / "board.html" if (review / "directions" / "board.html").is_file() else None
    run["tryon"] = review / "tryon" / "index.html" if (review / "tryon" / "index.html").is_file() else None
    return run


def _rel(path, base: Path, folder: Optional[Path] = None) -> Optional[str]:
    """A link from the dossier to a file of the run, or None when the file is gone. Evidence records capture paths as they
    were given (often relative to wherever capture ran), so a path that does not resolve is looked for in `folder`."""
    p = Path(path)
    if not p.is_file() and folder is not None and (folder / p.name).is_file():
        p = folder / p.name
    if not p.is_file():
        return None
    return urllib.parse.quote(os.path.relpath(p.resolve(), base.resolve()).replace(os.sep, "/"))


def _counts(ev: Dict) -> Tuple[int, int, Optional[int]]:
    f = open_findings(ev)
    measured = sum(x["confidence"] == "measured" for x in f)
    off = sum(r["result"] == "off" for r in ev["direction"]["rows"]) if ev.get("direction") else None
    return measured, len(f) - measured, off


def _md_html(text: str) -> str:
    """A small, escaped rendering of the brief: headings, lists and paragraphs; no raw HTML, no links."""
    out: List[str] = []
    para: List[str] = []
    in_list = False

    def flush():
        nonlocal para
        if para:
            out.append(f"<p>{html.escape(' '.join(para))}</p>")
            para = []
    for line in text.splitlines():
        s = line.strip()
        heading = re.match(r"^(#{1,4})\s+(.*)", s)
        item = re.match(r"^[-*]\s+(.*)", s)
        if not s or heading or not item:
            if in_list and not item:
                out.append("</ul>")
                in_list = False
        if not s:
            flush()
        elif heading:
            flush()
            level = min(len(heading.group(1)) + 2, 6)
            out.append(f"<h{level}>{html.escape(heading.group(2))}</h{level}>")
        elif item:
            flush()
            if not in_list:
                out.append("<ul>")
                in_list = True
            out.append(f"<li>{html.escape(item.group(1))}</li>")
        else:
            para.append(s)
    flush()
    if in_list:
        out.append("</ul>")
    return "\n".join(out)


DOSSIER_CSS = """
:root { color-scheme: light; --ink: #1c1d1f; --muted: #5d6066; --rule: #d9d6cf; --ground: #fbfaf7; --off: #a3361a; --ok: #2f6b3b; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--ground); color: var(--ink); font: 15px/1.5 system-ui, -apple-system, "Segoe UI", sans-serif; }
main { max-width: 1120px; margin: 0 auto; padding: 40px 28px 80px; }
h1 { font-size: 28px; margin: 0 0 4px; } h2 { font-size: 19px; margin: 40px 0 12px; padding-top: 16px; border-top: 1px solid var(--rule); }
h3, h4, h5, h6 { font-size: 15px; margin: 18px 0 6px; }
.meta, .note { color: var(--muted); } .note { font-size: 13px; }
table { border-collapse: collapse; width: 100%; font-size: 13.5px; margin: 8px 0; }
th, td { text-align: left; vertical-align: top; padding: 6px 10px 6px 0; border-bottom: 1px solid var(--rule); }
th { font-weight: 600; color: var(--muted); }
code { font: 12.5px ui-monospace, Menlo, monospace; overflow-wrap: break-word; }
.off { color: var(--off); font-weight: 600; } .ok { color: var(--ok); }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; margin: 20px 0; }
.card { border: 1px solid var(--rule); padding: 12px 14px; background: #fff; }
.card b { display: block; font-size: 24px; }
.swatch { display: inline-block; width: 14px; height: 14px; border: 1px solid var(--rule); vertical-align: -2px; margin-right: 4px; }
.shots { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 14px; }
.shots figure { margin: 0; } .shots img { width: 100%; height: 220px; object-fit: cover; object-position: top; border: 1px solid var(--rule); background: #fff; }
.shots figcaption { font-size: 12.5px; color: var(--muted); }
pre { white-space: pre-wrap; font: 12.5px ui-monospace, Menlo, monospace; background: #fff; border: 1px solid var(--rule); padding: 10px; }
.brief { background: #fff; border: 1px solid var(--rule); padding: 4px 18px; }
"""


def render_dossier(run: Dict, out: Path) -> str:
    e = html.escape
    base = out.parent
    passes, last = run["passes"], (run["passes"][-1] if run["passes"] else None)
    target = last["ev"].get("target", "") if last else ""
    parts: List[str] = [
        "<!doctype html><html lang=\"en\"><head><meta charset=\"utf-8\">",
        # Offline and inert: no scripts, no remote anything; images only from the run's own folder.
        "<meta http-equiv=\"Content-Security-Policy\" content=\"default-src 'none'; style-src 'unsafe-inline'; img-src 'self' file: data:\">",
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
        f"<title>Atelier run: {e(target or run['review'])}</title><style>{DOSSIER_CSS}</style></head><body><main>",
        f"<h1>Atelier run{': ' + e(run['direction'].get('name', '')) if run['direction'] and run['direction'].get('name') else ''}</h1>",
        f"<p class=\"meta\">{e(target) if target else 'No captured pass.'}"
        + (f" &middot; {e(passes[0]['ev'].get('captured_at', ''))} to {e(last['ev'].get('captured_at', ''))}" if last else "")
        + f" &middot; written {e(_dt.datetime.now().replace(microsecond=0).isoformat())} from <code>{e(run['review'])}</code></p>",
    ]
    missing = []
    if not run["brief"]:
        missing.append("no BRIEF.md: the direction's reasoning is not recorded")
    if not run["direction"]:
        missing.append("no picked direction in directions.json: nothing was checked against a contract")
    if not run["references"]:
        missing.append("no reference captures in references/")
    if len(passes) < 2:
        missing.append(f"{len(passes)} captured pass(es): the critique loop needs a baseline and at least two passes")
    if last and not last["ev"].get("direction"):
        missing.append(f"{last['name']} was not captured with --direction")
    missing += run["problems"]

    if last:
        m, u, off = _counts(last["ev"])
        cards = [("passes", len(passes)), (f"measured open in {last['name']}", m), ("uncertain to confirm", u)]
        if off is not None:
            cards.append(("direction findings open", sum(f["check"] == "direction" for f in open_findings(last["ev"]))))
        if run["surveys"]:
            sv = run["surveys"][-1]["sv"]
            cards.append((f"findings across routes ({run['surveys'][-1]['name']})", len(sv.get("findings", []))))
        parts.append("<div class=\"cards\">" + "".join(f"<div class=\"card\"><b>{v}</b>{e(k)}</div>" for k, v in cards) + "</div>")
    if missing:
        parts.append("<h2>Not in this run</h2><ul>" + "".join(f"<li>{e(x)}</li>" for x in missing) + "</ul>")

    d = run["direction"]
    if d:
        parts.append(f"<h2>Direction: {e(d.get('name', ''))}</h2>")
        if d.get("concept"):
            parts.append(f"<p>{e(d['concept'])}</p>")
        rows = []
        faces = ", ".join(f"{k} {d[k]}" for k in ("display", "body", "mono") if d.get(k))
        if faces:
            rows.append(("Faces", e(faces)))
        sw = [(k, d[k]) for k in DIRECTION_ROLES if d.get(k)] + [(k, v) for k, v in (d.get("colours") or {}).items()]
        if sw:
            rows.append(("Colours", " ".join(f"<span class=\"swatch\" style=\"background:{e(v)}\"></span>{e(k)} <code>{e(v)}</code>"
                                             if _is_hex(v) else f"{e(k)} <code>{e(v)}</code>" for k, v in sw)))
        for k, label in (("accent_budget", "Accent budget"), ("type_sizes_max", "Type sizes, at most"), ("controls_max", "Button styles, at most"),
                         ("spacing_base", "Spacing base"), ("radii", "Corner radii"), ("shadows", "Shadows"), ("motion", "Motion"),
                         ("avoid", "Avoids"), ("embrace", "Embraces")):
            if d.get(k) not in (None, [], ""):
                v = d[k]
                rows.append((label, e(", ".join(map(str, v)) if isinstance(v, list) else (f"{v * 100:g}% of the first viewport" if k == "accent_budget" else str(v)))))
        for scheme, over in (d.get("schemes") or {}).items():
            rows.append((f"{scheme.capitalize()} scheme", " ".join(f"<span class=\"swatch\" style=\"background:{e(v)}\"></span>{e(k)} <code>{e(v)}</code>"
                                                                  for k, v in over.items() if _is_hex(v))))
        parts.append("<table>" + "".join(f"<tr><th>{e(k)}</th><td>{v}</td></tr>" for k, v in rows) + "</table>")
        if run["others"]:
            parts.append(f"<p class=\"note\">Also considered: {e(', '.join(run['others']))}.</p>")
        if run["board"]:
            link = _rel(run["board"], base)
            parts.append(f"<p class=\"note\"><a href=\"{link}\">The direction board</a></p>")
        if run.get("tryon"):
            parts.append(f"<p class=\"note\"><a href=\"{e(_rel(run['tryon'], base) or '')}\">The directions tried on the product</a> "
                         "(a simulation for choosing, not evidence about the build)</p>")
    if run["brief"]:
        parts.append(f"<h2>Brief</h2><div class=\"brief\">{_md_html(run['brief'])}</div>")

    if passes:
        parts.append("<h2>Passes</h2><table><tr><th>Pass</th><th>Captured</th><th>Measured</th><th>Uncertain</th><th>Direction off</th>"
                     "<th>Since the pass before</th><th>Evidence</th></tr>")
        prev = None
        for p in passes:
            m, u, off = _counts(p["ev"])
            change = ""
            if prev is not None:
                df = diff_evidence(prev["ev"], p["ev"])
                change = f"{len(df['resolved'])} resolved, {len(df['new'])} new, {len(df['persisting'])} persisting"
            link = _rel(p["dir"] / "evidence.md", base)
            ev_cell = '<a href="' + link + '">evidence.md</a>' if link else "missing"
            parts.append(f"<tr><td>{e(p['name'])}</td><td>{e(p['ev'].get('captured_at', ''))}</td><td>{m}</td><td>{u}</td>"
                         f"<td>{'-' if off is None else off}</td><td>{e(change) or '-'}</td><td>{ev_cell}</td></tr>")
            for v in p["variants"]:
                vm, vu, voff = _counts(v["ev"])
                vlink = _rel(v["dir"] / "evidence.md", base)
                vcell = '<a href="' + vlink + '">evidence.md</a>' if vlink else "missing"
                scheme = f", {v['ev']['scheme']} scheme" if v["ev"].get("scheme") else ""
                parts.append(f"<tr><td>&nbsp;&nbsp;{e(v['name'])}</td><td>{e(v['ev'].get('captured_at', ''))}</td><td>{vm}</td><td>{vu}</td>"
                             f"<td>{'-' if voff is None else voff}</td><td>variant of {e(p['name'])}{e(scheme)}</td><td>{vcell}</td></tr>")
            prev = p
        parts.append("</table>")
        if len(passes) >= 2:
            df = diff_evidence(passes[0]["ev"], last["ev"])
            if df["resolved"]:
                parts.append(f"<h3>Resolved since {e(passes[0]['name'])} ({len(df['resolved'])})</h3><ul>"
                             + "".join(f"<li>{e(f['check'])}: {e(f['what'])}</li>" for f in df["resolved"][:40]) + "</ul>")
        decided = last["ev"].get("accepted") or {"accepted": [], "refused": [], "expired": [], "stale": []}
        open_m = [f for f in open_findings(last["ev"]) if f["confidence"] == "measured"]
        open_u = [f for f in open_findings(last["ev"]) if f["confidence"] != "measured"]
        # A decision is stale only when no capture of this pass (its scheme variants included) has its finding; refusals
        # and expiries are named wherever they apply.
        evs = [last["ev"]] + [v["ev"] for v in last["variants"]]
        notes: Dict[str, Dict[str, Dict]] = {"refused": {}, "expired": {}}
        for x in evs:
            for group in notes:
                for a in (x.get("accepted") or {}).get(group, []):
                    notes[group].setdefault(a["key"], a)
        stale = [a for a in decided["stale"] if all(a["key"] in {s["key"] for s in (x.get("accepted") or {}).get("stale", [])} for x in evs)]
        parts.append(f"<h2>Still open in {e(last['name'])}</h2>")
        if open_m:
            parts.append("<p class=\"note\">Measured findings are facts: each is fixed, or the report says why it stays.</p>"
                         "<table><tr><th>Check</th><th>Finding</th><th>Where</th></tr>"
                         + "".join(f"<tr><td>{e(f['check'])}</td><td>{e(f['what'])}</td><td><code>{e(f.get('where', ''))}</code></td></tr>"
                                   for f in open_m) + "</table>")
        else:
            parts.append("<p class=\"ok\">No measured finding is open.</p>")
        for v in last["variants"]:
            vm = [f for f in open_findings(v["ev"]) if f["confidence"] == "measured"]
            parts.append(f"<h3>Also open in {e(v['name'])}</h3>" + ("<table><tr><th>Check</th><th>Finding</th><th>Where</th></tr>"
                         + "".join(f"<tr><td>{e(f['check'])}</td><td>{e(f['what'])}</td><td><code>{e(f.get('where', ''))}</code></td></tr>" for f in vm)
                         + "</table>" if vm else "<p class=\"ok\">No measured finding is open.</p>"))
        # Every decision that applies to this pass, its scheme variants included, once, with the captures it applies to.
        accepted: Dict[str, Tuple[Dict, List[str]]] = {}
        for name, x in [(last["name"], last["ev"])] + [(v["name"], v["ev"]) for v in last["variants"]]:
            for a in (x.get("accepted") or {}).get("accepted", []):
                accepted.setdefault(a["key"], (a, []))[1].append(name)
        if accepted:
            parts.append(f"<h2>Accepted in {e(last['name'])} ({len(accepted)})</h2>"
                         "<p class=\"note\">Left on purpose; the reason is recorded in accepted.json.</p>"
                         "<table><tr><th>Check</th><th>Finding</th><th>Reason</th><th>Until</th><th>In</th></tr>"
                         + "".join(f"<tr><td>{e(a['check'])}</td><td>{e(a['what'])}</td><td>{e(a['reason'])}</td>"
                                   f"<td>{e(a.get('until') or '')}</td><td>{e(', '.join(names))}</td></tr>"
                                   for a, names in accepted.values()) + "</table>")
        for label, rows in (("Not accepted: accessibility findings", list(notes["refused"].values())),
                            ("Acceptances past their date, open again", list(notes["expired"].values())),
                            ("Acceptances no finding matches (remove them)", stale)):
            if rows:
                parts.append(f"<p class=\"note\">{e(label)}: " + e("; ".join(a["key"] for a in rows)) + "</p>")
        if open_u:
            parts.append(f"<p class=\"note\">{len(open_u)} uncertain finding(s), to confirm in the captures: "
                         + e("; ".join(f"{f['check']}: {f['what']}" for f in open_u[:12])) + ("…" if len(open_u) > 12 else "") + "</p>")
        first_dc = next((p for p in passes if p["ev"].get("direction")), None)
        if last["ev"].get("direction"):
            before = {r["aspect"]: r for r in (first_dc["ev"]["direction"]["rows"] if first_dc and first_dc is not last else [])}
            parts.append(f"<h2>Direction conformance</h2><table><tr><th>Aspect</th><th>Declared</th>"
                         + (f"<th>{e(first_dc['name'])}</th>" if before else "") + f"<th>{e(last['name'])}</th></tr>")
            for r in last["ev"]["direction"]["rows"]:
                b = before.get(r["aspect"])
                cell = lambda row: f"<td class=\"{'off' if row['result'] == 'off' else 'ok' if row['result'] == 'ok' else ''}\">{e(row['rendered'])} ({e(row['result'])})</td>"
                parts.append(f"<tr><td>{e(r['aspect'])}</td><td>{e(r['declared'])}</td>" + ((cell(b) if b else "<td>-</td>") if before else "") + cell(r) + "</tr>")
            parts.append("</table>")
            narrower = last["ev"]["direction"].get("narrower") or []
            if narrower:
                parts.append("<p class=\"note\">Off only at narrower widths in " + e(last["name"]) + ": "
                             + e("; ".join(f"{', '.join(n['aspects'])} at {n['width']}" for n in narrower)) + ".</p>")
        if last["ev"].get("states"):
            parts.append(f"<h2>States in {e(last['name'])}</h2><ul>")
            for st in last["ev"]["states"]:
                what = (f"navigated to {st['navigated']}; not measured" if st.get("navigated") else
                        "not measured" if not st.get("measured") else f"{len(st['new'])} new finding(s)" if st["new"] else "nothing new measured")
                cond = state_conditions(st)
                acted = st.get("action") != "load"
                how = e("; ".join(cond)) + ("; " if cond and acted else "") + (
                    e(" → ".join(st["steps"])) if len(st.get("steps") or []) > 1
                    else f"{e(st['action'])} <code>{e(st['selector'])}</code>" if acted else "")
                route = (f", client route {e(st['client_route'])}" if st.get("client_route") else
                         ", the page loaded again" if st.get("reloaded") else "")
                parts.append(f"<li><b>{e(st['name'])}</b> at {st['width']} ({how}){route}: {e(what)}</li>")
            parts.append("</ul>")

    for s in run["surveys"]:
        sv = s["sv"]
        parts.append(f"<h2>Survey: {e(s['name'])}</h2><p class=\"meta\">{len(sv.get('routes', []))} route capture(s), "
                     f"{e(sv.get('captured_at', ''))}{' &middot; ' + e('; '.join(sv['setup'])) if sv.get('setup') else ''}</p>")
        if sv.get("findings"):
            parts.append("<ul>" + "".join(f"<li>{e(f['what'])}</li>" for f in sv["findings"]) + "</ul>")
        else:
            parts.append("<p class=\"ok\">No finding across routes.</p>")
        link = _rel(s["dir"] / "survey.md", base)
        if link:
            parts.append(f"<p class=\"note\"><a href=\"{link}\">survey.md</a></p>")

    if run["references"]:
        parts.append("<h2>References</h2><div class=\"shots\">")
        for r in run["references"]:
            shot = next((v for k, v in (r["ev"].get("captures") or {}).items() if "full page" in k), None)
            link = _rel(shot, base, r["dir"]) if shot else None
            parts.append("<figure>" + (f"<a href=\"{link}\"><img src=\"{link}\" alt=\"\" loading=\"lazy\"></a>" if link else "<p>capture missing</p>")
                         + f"<figcaption>{e(r['name'])}: {e(r['ev'].get('target', ''))}</figcaption></figure>")
        parts.append("</div>")

    if last:
        parts.append(f"<h2>Captures of {e(last['name'])}</h2><div class=\"shots\">")
        for k, v in (last["ev"].get("captures") or {}).items():
            link = _rel(v, base, last["dir"])
            parts.append("<figure>" + (f"<a href=\"{link}\"><img src=\"{link}\" alt=\"\" loading=\"lazy\"></a>" if link else "<p>capture missing</p>")
                         + f"<figcaption>{e(k)}</figcaption></figure>")
        for sheet in run["sheets"]:
            link = _rel(sheet, base)
            parts.append(f"<figure><a href=\"{link}\"><img src=\"{link}\" alt=\"\" loading=\"lazy\"></a><figcaption>sheet: {e(sheet.name)}</figcaption></figure>")
        parts.append("</div>")
    if run["state"]:
        parts.append(f"<h2>Run state</h2><pre>{e(run['state'])}</pre>")
    parts.append("<p class=\"note\">Written by atelier.py dossier. Measured numbers come from each pass's evidence.json; nothing here is a score.</p>")
    parts.append("</main></body></html>")
    return "\n".join(parts) + "\n"


def cmd_dossier(args) -> int:
    review = Path(args.review)
    if not review.is_dir():
        sys.exit(f"dossier: no such folder: {review}")
    out = Path(args.out) if args.out else review / "dossier.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    run = collect_run(review)
    out.write_text(render_dossier(run, out), encoding="utf-8")
    print(f"{out}: {len(run['passes'])} pass(es), {len(run['surveys'])} survey(s), {len(run['references'])} reference(s)"
          + (f", {len(run['problems'])} file(s) unreadable" if run["problems"] else "") + ".")
    return 0


def cmd_report(args) -> int:
    direction, references = _context_inputs(args)
    accepted = load_accepted(args.accepted)
    viewports: Dict[int, Dict] = {}
    for f in args.measurements:
        data = json.loads(Path(f).read_text(encoding="utf-8"))
        w = int(data["viewport"]["width"])
        if w in viewports:
            sys.exit(f"two measurements for width {w} ({f}); give one file per width")
        viewports[w] = data
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    return _write_evidence(build_evidence(args.target or "page", viewports, direction=direction, references=references,
                                          scheme=args.scheme), out, args.compare, accepted)


def contrast_pairs(values: Sequence[str]) -> List[Dict]:
    """FG BG [FG BG ...] -> ratio and the thresholds it meets (4.5 text, 3 large text and UI)."""
    if not values or len(values) % 2:
        raise ValueError("give colours in pairs: FG BG [FG BG ...]")
    out = []
    for fg, bg in zip(values[::2], values[1::2]):
        r = contrast_ratio(hex_to_rgb(fg), hex_to_rgb(bg))
        out.append({"fg": fg, "bg": bg, "ratio": r, "text": r >= 4.5, "large_or_ui": r >= 3})
    return out


def cmd_contrast(args) -> int:
    try:
        rows = contrast_pairs(args.colours)
    except ValueError as exc:
        sys.exit(str(exc))
    for r in rows:
        verdict = "passes for text" if r["text"] else ("large text and UI only" if r["large_or_ui"] else "fails")
        line = f"{r['fg']} on {r['bg']}: {r['ratio']}:1, {verdict}"
        if not r["text"]:
            near = nearest_passing(r["fg"], r["bg"], 4.5)
            line += f"; nearest for text: {near[0]} ({near[1]}:1)" if near else ""
            if not r["large_or_ui"]:
                near3 = nearest_passing(r["fg"], r["bg"], 3)
                line += f"; nearest for large text and UI: {near3[0]} ({near3[1]}:1)" if near3 else ""
        print(line)
    return 0


def parse_named_colours(values: Sequence[str]) -> List[Tuple[str, str]]:
    """'danger=#e5484d' or '#e5484d' -> [(hex, label)]."""
    out = []
    for v in values:
        label, _, colour = v.rpartition("=")
        colour = colour.strip()
        if not _is_hex(colour):
            raise ValueError(f"not a hex colour: {v!r} (use #rrggbb or name=#rrggbb)")
        out.append((rgb_to_hex(hex_to_rgb(colour)), label.strip() or colour))
    if len(out) < 2:
        raise ValueError("give at least two colours")
    return out


def cmd_vision(args) -> int:
    try:
        colours = parse_named_colours(args.colours)
    except ValueError as exc:
        sys.exit(str(exc))
    hits = vision_collisions(colours)
    for c in hits:
        print(f"MERGE {c['a_label']} {c['a']} and {c['b_label']} {c['b']}: dE {c['normal']} with typical vision, "
              f"{c['simulated']} under {c['kind']}. Do not let colour alone tell them apart.")
    near = [(a, b) for i, a in enumerate(colours) for b in colours[i + 1:] if delta_e(hex_to_rgb(a[0]), hex_to_rgb(b[0])) < 0.10]
    for a, b in near:
        print(f"close {a[1]} {a[0]} and {b[1]} {b[0]}: dE {delta_e(hex_to_rgb(a[0]), hex_to_rgb(b[0])):.3f} even with typical vision.")
    if not hits and not near:
        print(f"All {len(colours)} colours stay distinct under simulated protanopia, deuteranopia and tritanopia.")
    return 0


def update_state(out: Path, evidence_md: Path) -> bool:
    """Keep review/STATE.md's 'Latest capture' line current when a run keeps one."""
    state = out.resolve().parent / "STATE.md"
    if state.parent.name != "review" or not state.is_file():  # only a run's own review/STATE.md
        return False
    line = f"Latest capture: {evidence_md} ({_dt.datetime.now().replace(microsecond=0).isoformat()})"
    text = state.read_text(encoding="utf-8")
    new, n = re.subn(r"^Latest capture:.*$", line, text, flags=re.M)
    state.write_text(new if n else text.rstrip("\n") + "\n" + line + "\n", encoding="utf-8")
    return True


def cmd_ledger(args) -> int:
    path = ledger_path()
    if path is None:
        print("Ledger is off (ATELIER_LEDGER=off).")
        return 0
    if args.evidence:
        fp = json.loads(Path(args.evidence).read_text(encoding="utf-8"))["fingerprint"]
    elif args.ground and args.ink:
        try:
            fp = planned_fingerprint(args.ground, args.ink, args.accent, args.display, args.body)
        except ValueError as exc:
            sys.exit(f"colours must be hex: {exc}")
    else:
        sys.exit("give --evidence FILE, or --ground and --ink (plus --accent, --display, --body when known)")
    if args.action == "add":
        if not path.exists() and not args.init:
            print(f"No ledger at {path}. It is opt-in: rerun with --init to start one.")
            return 0
        ledger_add(path, fp, args.project, "build" if args.evidence else "plan")
        print(f"Recorded {args.project} in {path}.")
        return 0
    entries = ledger_read(path)
    if not entries:
        print(f"No ledger entries at {path} (opt-in; `ledger add --init` starts one). Nothing to compare.")
        return 0
    rows = ledger_check(entries, fp, args.project)
    if not rows:
        print("No other projects recorded yet. Nothing to compare.")
    for row in rows:
        flag = "CLOSE" if row["score"] >= 0.7 else "distinct"
        print(f"{flag} {row['score']:.2f} {row['project']} ({row['date']}): {', '.join(row['overlaps']) or 'no shared palette or faces'}")
    return 0


def cmd_board(args) -> int:
    directions = json.loads(Path(args.directions).read_text(encoding="utf-8"))
    if not isinstance(directions, list) or not all(isinstance(d, dict) for d in directions):
        sys.exit("directions.json must be a list of objects")
    # The same file becomes the contract once one is picked, so its contract fields are checked now.
    errs = [e for d in directions for e in validate_direction(d)]
    if sum(bool(d.get("picked")) for d in directions) > 1:
        errs.append("more than one direction is marked \"picked\": true")
    if errs:
        sys.exit("directions.json:\n  " + "\n  ".join(errs))
    for d in directions:
        ignored = unknown_keys(d)[1]
        if ignored:
            print(f"note: {d['name']}: kept but not drawn or checked: {', '.join(ignored)}", file=sys.stderr)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    page_path = out / "board.html"
    page_path.write_text(board_html(directions, webfonts=not args.offline), encoding="utf-8")
    report = []
    for i, d in enumerate(directions, 1):
        fails = [c for c in direction_checks(d) if not c["pass"]]
        report.append(f"Direction {i} {d['name']}: " + ("contrast pre-check passes" if not fails else
                      "FAILS " + "; ".join(f"{c['pair']} {c['ratio']}:1 < {c['required']:g}"
                                           + (lambda n: f" (try {n[0]}, {n[1]}:1)" if n else "")(nearest_passing(c["fg"], c["bg"], c["required"]))
                                           for c in fails)))
    with _playwright()() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.goto(page_path.resolve().as_uri(), wait_until="load", timeout=30000)
        page.evaluate("document.fonts.ready.then(() => true)")
        missing = page.evaluate("""() => {
            const loaded = new Set([...document.fonts].filter(f => f.status === 'loaded').map(f => f.family.replace(/^["']|["']$/g, '')));
            const out = [];
            document.querySelectorAll('.fonts').forEach(el => {
                const gone = [el.dataset.display, el.dataset.body].filter(f => f && !loaded.has(f));
                if (gone.length) {
                    const note = document.createElement('span');
                    note.className = 'missing';
                    note.textContent = 'Not loaded, shown in a fallback: ' + [...new Set(gone)].join(', ');
                    el.append(document.createElement('br'), note);
                    out.push(...gone);
                }
            });
            return [...new Set(out)];
        }""")
        page.screenshot(path=str(out / "board.png"), full_page=True)
        browser.close()
    sysfonts = [f for f in missing if f.lower() in SYSTEM_FONTS]
    missing = [f for f in missing if f.lower() not in SYSTEM_FONTS]
    print("\n".join(report))
    if missing:
        print("Fonts not loaded (board shows a fallback for them): " + ", ".join(missing))
    if sysfonts:
        print("System fonts (rendered only if installed here): " + ", ".join(sysfonts))
    print(f"Board: {out / 'board.png'}")
    return 0


def cmd_sheet(args) -> int:
    images = [Path(i) for i in args.images]
    for i in images:
        if not i.is_file():
            sys.exit(f"no such image: {i}")
    labels = [s.strip() for s in args.labels.split(",")] if args.labels else [i.stem for i in images]
    if len(labels) != len(images):
        sys.exit("give one label per image")
    out = Path(args.out)
    if out.suffix.lower() not in (".png", ".jpg", ".jpeg"):
        sys.exit("--out must end in .png or .jpg")
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        page_path = Path(tmp) / "sheet.html"
        page_path.write_text(sheet_html(images, labels, args.crop), encoding="utf-8")
        with _playwright()() as p:
            browser = p.chromium.launch()
            page = browser.new_page(viewport={"width": max(900, 640 * len(images)), "height": 200})
            page.goto(page_path.resolve().as_uri(), wait_until="load")
            page.screenshot(path=str(out), full_page=True)
            browser.close()
    print(f"Sheet: {out}")
    return 0


# ---------------------------------------------------------------------------------------------------------------------
# Try-on: every proposed direction painted onto the product's own page before anything is built. The page keeps its
# layout and content; the direction brings its colours, faces, corners and shadows. A simulation for choosing, written
# to tryon.json (never evidence.json), so nothing in it can reach `check`, `--compare`, accepted.json or the ledger.
# ---------------------------------------------------------------------------------------------------------------------

TRYON_ROLES = ("ground", "ink", "muted", "accent", "on_accent")
TRYON_TOLERANCE = 0.03  # the palette check's: within it a colour is the role, or a mix of two roles
TRYON_CAP = 8  # findings listed per direction and width
MONO_FAMILY = re.compile(r"mono|code|courier|consol|menlo", re.I)
NEUTRAL_CHROMA = 0.04  # OKLCH chroma under which a colour is a grey: a step on the ladder from ground to ink


def _mix(p: str, q: str, t: float) -> str:
    a, b = hex_to_rgb(p), hex_to_rgb(q)
    return rgb_to_hex([a[j] + t * (b[j] - a[j]) for j in range(3)])


def _dark_on_light(ground: str, ink: str) -> bool:
    return oklch(hex_to_rgb(ink))[0] < oklch(hex_to_rgb(ground))[0]


def _shift(colour: str, src: str, tgt: str, flip: bool) -> str:
    """`colour` moved with its role: the same OKLab offset from the target as it had from the source. Lightness turns
    over when the direction inverts the page (dark ink on light becomes light on dark), so a card a little darker than a
    light ground becomes a little lighter than a dark one: raised either way."""
    c, s, t = (rgb_to_oklab(hex_to_rgb(x)) for x in (colour, src, tgt))
    lin = oklab_to_linear(t[0] + (c[0] - s[0]) * (-1 if flip else 1), t[1] + c[1] - s[1], t[2] + c[2] - s[2])
    return rgb_to_hex([_enc(x) for x in lin])


def tryon_targets(src: Dict[str, str], d: Dict) -> Tuple[Dict[str, str], List[str]]:
    """The direction's colour for each of the product's roles, deriving what the direction leaves open, with a note
    for each derivation and for a role the direction has that the product does not."""
    tgt = {k: d[k] for k in TRYON_ROLES if _is_hex(d.get(k))}
    notes: List[str] = []
    if "muted" in src and "muted" not in tgt:
        pos = mix_position(src["muted"], src["ground"], src["ink"])
        t = pos[0] if pos else 0.6
        tgt["muted"] = _mix(tgt["ground"], tgt["ink"], t)
        notes.append(f"muted text derived as {round(t * 100)}% of the way from ground to ink, as the product's is: {tgt['muted']}")
    if "accent" in src and "accent" not in tgt:
        tgt["accent"] = tgt["ink"]
        notes.append("the direction has no accent, so the product's accent becomes the ink")
    if "on_accent" in src and "on_accent" not in tgt:
        tgt["on_accent"] = best_on(tgt["accent"], [tgt["ground"], tgt["ink"], "#ffffff", "#000000"])[0]
        notes.append(f"text on the accent set to {tgt['on_accent']}, the most legible of ground, ink, white and black")
    if "accent" in d and "accent" not in src:
        notes.append("the page has no accent colour today, so the direction's accent has nowhere to land")
    return tgt, notes


def remap_colour(colour: str, src: Dict[str, str], tgt: Dict[str, str], tolerance: float = TRYON_TOLERANCE) -> Optional[Tuple[str, str]]:
    """The direction's colour for one the page paints, and how it was found: the role it is (moved with that role), or
    a mix of two roles (the same mix of the direction's two). None: the colour has no role here (a status colour, a
    brand mark's) and stays as it is."""
    roles = [r for r in TRYON_ROLES if r in src and r in tgt]
    rgb = hex_to_rgb(colour)
    flip = _dark_on_light(src["ground"], src["ink"]) != _dark_on_light(tgt["ground"], tgt["ink"])
    best: Optional[Tuple[float, str, str]] = None
    for r in roles:
        e = delta_e(rgb, hex_to_rgb(src[r]))
        if e <= tolerance and (best is None or e < best[0]):
            best = (e, _shift(colour, src[r], tgt[r], flip) if e > 0.002 else tgt[r], r)
    for i, a in enumerate(roles):
        for b in roles[i + 1:]:
            pos = mix_position(colour, src[a], src[b])
            if pos and 0 < pos[0] < 1 and pos[1] <= tolerance and (best is None or pos[1] < best[0] - 0.002):
                best = (pos[1], _mix(tgt[a], tgt[b], pos[0]), f"{round(pos[0] * 100)}% {a} to {b}")
    if best:
        return best[1], best[2]
    return neutral_step(colour, src, tgt)


def neutral_step(colour: str, src: Dict[str, str], tgt: Dict[str, str]) -> Optional[Tuple[str, str]]:
    """A grey no role or mix explains (a heading darker than the body ink, a rule lighter than the ground) keeps its
    place on the ladder from ground to ink, extended past either end: its lightness relative to those two, carried to
    the direction's ground and ink. So a heading darker than the ink on white becomes brighter than the ink on black.
    A grey is under NEUTRAL_CHROMA, or tinted as the product's own ink is (a slate system): within 30 degrees of its hue
    and at most 0.02 more chroma. A navy panel richer than that is a brand colour and stays."""
    L, C, H = oklch(hex_to_rgb(colour))
    _, ic, ih = oklch(hex_to_rgb(src["ink"]))
    tinted = ic >= NEUTRAL_CHROMA / 2 and C <= ic + 0.02 and min(abs(H - ih), 360 - abs(H - ih)) <= 30
    if C >= NEUTRAL_CHROMA and not tinted:
        return None
    g, i = rgb_to_oklab(hex_to_rgb(src["ground"])), rgb_to_oklab(hex_to_rgb(src["ink"]))
    if abs(i[0] - g[0]) < 0.1:
        return None  # ground and ink too close to make a ladder
    t = (L - g[0]) / (i[0] - g[0])
    tg, ti = rgb_to_oklab(hex_to_rgb(tgt["ground"])), rgb_to_oklab(hex_to_rgb(tgt["ink"]))
    k = max(0.0, min(1.0, t))
    lab = (max(0.0, min(1.0, tg[0] + t * (ti[0] - tg[0]))), tg[1] + k * (ti[1] - tg[1]), tg[2] + k * (ti[2] - tg[2]))
    return rgb_to_hex([_enc(x) for x in oklab_to_linear(*lab)]), f"grey, {round(t * 100)}% of the way from ground to ink"


def _generic(name: str, role: str) -> str:
    if role == "mono":
        return "monospace"
    low = name.lower()
    return "serif" if ("serif" in low and "sans" not in low) or low in {"georgia", "times new roman", "garamond"} else "sans-serif"


def tryon_faces(families: Dict[str, Dict], d: Dict) -> Tuple[Dict[str, Dict], Dict[str, str], List[str]]:
    """Which of the page's families become which of the direction's faces: the family setting the most text is the
    body; the one setting the most headings is the display (when one family sets both, headings and text of 24px or
    more take the display face); a monospace family becomes `mono`. Other families (icon fonts, a logo's) stay.
    Returns the plan's faces, {page family: role}, and notes."""
    notes: List[str] = []
    text = {f: v for f, v in families.items() if v.get("chars")}
    mono = {f for f in text if MONO_FAMILY.search(f) or f.lower() == "monospace"}
    prose = {f: v for f, v in text.items() if f not in mono}
    roles: Dict[str, str] = {}
    faces: Dict[str, Dict] = {}
    if prose:
        body = max(prose, key=lambda f: (prose[f]["chars"], f))
        display = max(prose, key=lambda f: (prose[f].get("headingChars", 0), f))
        if not prose[display].get("headingChars"):
            display = body
        roles[body] = "body"
        if display != body:
            roles[display] = "display"
        want_body, want_display = d.get("body"), d.get("display") or d.get("body")
        if want_body:
            split = None
            if display == body and d.get("display") and d["display"] != want_body:
                split = _font_stack(d["display"], _generic(d["display"], "display"))
                roles[body] = "body and display"
            faces[body] = {"to": _font_stack(want_body, _generic(want_body, "body")), "split": split}
        if display != body and want_display:
            faces[display] = {"to": _font_stack(want_display, _generic(want_display, "display")), "split": None}
    if d.get("mono"):
        for f in mono:
            roles[f] = "mono"
            faces[f] = {"to": _font_stack(d["mono"], "monospace"), "split": None}
    left = sorted(f for f in text if f not in faces)
    if left:
        notes.append("kept as they are: " + ", ".join(left))
    return faces, roles, notes


def tryon_source(hexes: Dict[str, str], basis: Dict[str, str], m: Dict) -> Tuple[Dict[str, str], Dict[str, str]]:
    """The product's role colours: infer's, plus the two small roles one page can carry under infer's share threshold.
    Text set on the accent is `on_accent`, and the commonest neutral text on the ground quieter than the ink is `muted`.
    Left out, a button's white label would stay white on a pale accent and read as the direction's failure."""
    src = {k: v for k, v in hexes.items() if k in TRYON_ROLES}
    basis = {k: v for k, v in basis.items() if k in TRYON_ROLES}
    on: Dict[str, float] = {}
    quiet: Dict[str, float] = {}
    for g in m.get("text", []):
        if not (_is_hex(g.get("fg")) and _is_hex(g.get("bg"))):
            continue
        fg, bg = rgb_to_hex(hex_to_rgb(g["fg"])), hex_to_rgb(g["bg"])
        if "accent" in src and delta_e(bg, hex_to_rgb(src["accent"])) <= TRYON_TOLERANCE:
            on[fg] = on.get(fg, 0) + g.get("chars", 0)
        elif delta_e(bg, hex_to_rgb(src["ground"])) <= 0.06 and oklch(hex_to_rgb(fg))[1] < 0.06 \
                and delta_e(hex_to_rgb(fg), hex_to_rgb(src["ink"])) > TRYON_TOLERANCE \
                and contrast_ratio(hex_to_rgb(fg), hex_to_rgb(src["ground"])) < contrast_ratio(hex_to_rgb(src["ink"]), hex_to_rgb(src["ground"])):
            quiet[fg] = quiet.get(fg, 0) + g.get("chars", 0)
    if on and "on_accent" not in src:
        src["on_accent"] = max(on, key=lambda c: (on[c], c))
        basis["on_accent"] = "the commonest text set on the accent on this page"
    if quiet and "muted" not in src:
        src["muted"] = max(quiet, key=lambda c: (quiet[c], c))
        basis["muted"] = "the commonest neutral text on the ground quieter than the ink, on this page"
    return src, basis


def tryon_plan(scan: Dict, src: Dict[str, str], d: Dict) -> Tuple[Dict, Dict]:
    """The plan atelierTryonApply() paints, and what it means for the report: the role targets, the faces, and the
    heaviest colours left as they are."""
    tgt, notes = tryon_targets(src, d)
    colours: Dict[str, str] = {}
    kept: List[Tuple[float, str, str]] = []
    how: Dict[str, str] = {}
    for c, use in (scan.get("colours") or {}).items():
        if not _is_hex(c):
            continue
        r = remap_colour(c, src, tgt)
        if r:
            colours[c] = r[0]
            how[c] = r[1]
        else:
            weight = use.get("text", 0) * 40 + use.get("fill", 0) + use.get("border", 0) + use.get("other", 0)
            kind = max(("text", "fill", "border", "other"), key=lambda k: use.get(k, 0))
            kept.append((weight, c, kind))
    faces, roles, face_notes = tryon_faces(scan.get("families") or {}, d)
    plan = {"colours": colours, "faces": faces, "radii": d.get("radii"), "shadows": "none" if d.get("shadows") == "none" else None,
            "canvas": tgt["ground"]}
    kept.sort(reverse=True)
    info = {"targets": tgt, "notes": notes + face_notes, "face_roles": roles, "how": how,
            "kept": [{"colour": c, "use": k} for _, c, k in kept[:TRYON_CAP]], "kept_count": len(kept)}
    return plan, info


def tryon_fit(before: Dict, after: Dict, width: int) -> List[Dict]:
    """Text the direction's faces newly cut off or overlap (compared by element, as the adaptations are), and overflow
    they cause. A measured fact about this page in this direction; still a simulation, so it is never gated."""
    def cid(c): return c.get("i", c["selector"])
    def oid(o): return (o.get("ia", o["a"]), o.get("ib", o["b"]))
    cut0 = {cid(c) for c in before.get("cut", [])}
    over0 = {oid(o) for o in before.get("overlaps", [])}
    out: List[Dict] = []
    for c in [c for c in after.get("cut", []) if cid(c) not in cut0][:TRYON_CAP]:
        out.append(_finding("tryon-fit", "measured", width, f"text is cut off: {c['lost']}px of \"{c['text']}\" hidden by "
                            + ("its own box" if c["by"] == "itself" else f"`{c['by']}`"), c["selector"],
                            key=f"tryon-fit|cut|{c['selector']}"))
    for o in [o for o in after.get("overlaps", []) if oid(o) not in over0][:TRYON_CAP]:
        out.append(_finding("tryon-fit", "measured", width, f"text overlaps other text: \"{o['aText']}\" and \"{o['bText']}\" (`{o['b']}`)",
                            o["a"], key=f"tryon-fit|overlap|{o['a']}|{o['b']}"))
    if after.get("overflow") and not before.get("overflow"):
        out.append(_finding("tryon-fit", "measured", width, f"the page now scrolls sideways ({after['overflow'].get('scrollWidth')}px wide)",
                            key=f"tryon-fit|overflow|{width}"))
    return out


def load_directions(path: str) -> List[Dict]:
    """Every direction in a directions file (one object or a list), each validated as the contract is."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        sys.exit(f"{path}: {e}")
    items = data if isinstance(data, list) else [data]
    if not items or not all(isinstance(d, dict) for d in items):
        sys.exit(f"{path}: must be a direction object or a list of them")
    errs = [e for d in items for e in validate_direction(d)]
    if errs:
        sys.exit(f"{path}:\n  " + "\n  ".join(errs))
    return items


def _contrast_only(findings: Sequence[Dict]) -> List[Dict]:
    return [f for f in findings if f["check"] in ("contrast", "placeholder-contrast")]


def _webfont_urls(names: Iterable[str]) -> List[str]:
    urls = []
    for f in sorted({n for n in names if n and n.lower() not in SYSTEM_FONTS}):
        urls.append("https://fonts.googleapis.com/css2?family=" + urllib.parse.quote(f).replace("%20", "+") + ":wght@400;700&display=block")
    return urls


def tryon_page(browser, url: str, w: int, args, opts: Dict, init: Optional[str], script: str, shot: Path,
               src: Optional[Dict[str, str]] = None, d: Optional[Dict] = None) -> Dict:
    """One width of the page, as it is (no direction) or in a direction: the screenshot, its measurement and, in a
    direction, the plan, what it changed and what it broke."""
    ctx = browser.new_context(viewport={"width": w, "height": _height(w)}, bypass_csp=True, **opts)
    try:
        if init:
            ctx.add_init_script(init)
        page = ctx.new_page()
        page.goto(url, wait_until="load", timeout=args.timeout * 1000)
        _settle(page, args.settle)
        page.evaluate(script)
        row: Dict = {}
        if d is not None and src is not None:
            before = page.evaluate("atelierAdaptProbe(true)")
            scan = page.evaluate("atelierTryonScan()")
            plan, info = tryon_plan(scan, src, d)
            named = [n for n in (d.get("display"), d.get("body"), d.get("mono")) if n]
            if not args.offline:
                page.evaluate("""urls => Promise.all(urls.map(u => new Promise(res => {
                    const l = document.createElement('link'); l.rel = 'stylesheet'; l.href = u;
                    l.onload = l.onerror = () => res(); document.head.appendChild(l); setTimeout(res, 8000); })))""",
                              _webfont_urls(named))
            applied = page.evaluate("p => atelierTryonApply(p)", plan)
            page.evaluate("""names => Promise.all(names.flatMap(n => ['400', '700'].map(wt =>
                document.fonts.load(wt + ' 16px "' + n.replace(/"/g, '') + '"').catch(() => null))))
                .then(() => document.fonts.ready).then(() => true)""", named)
            page.wait_for_timeout(300)
            after = page.evaluate("atelierAdaptProbe(false)")
            avail = page.evaluate("n => atelierFaceAvailable(n)", named)
            row.update(info=info, applied=applied, faces={n: bool(avail.get(n)) for n in named}, colours=plan["colours"], source=src,
                       fit=tryon_fit(before, after, w), image_share=scan.get("imageShare", 0), imagery=scan.get("imagery", []),
                       gradients=scan.get("gradients", 0), frames=scan.get("frames", 0))
        m = page.evaluate("atelierMeasure()")
        page.screenshot(path=str(shot.with_name(f"{shot.stem}-view.png")))  # the first view, for the board
        page.screenshot(path=str(shot), full_page=True)
        row["contrast"] = _contrast_only(analyse_viewport(m, w))
        row["shot"] = shot.name
        return row
    finally:
        ctx.close()


def _coverage(applied: Dict) -> Tuple[Optional[float], Optional[float]]:
    t = applied.get("textMapped", 0) + applied.get("textKept", 0)
    f = applied.get("fillMapped", 0) + applied.get("fillKept", 0)
    return (applied.get("textMapped", 0) / t if t else None), (applied.get("fillMapped", 0) / f if f else None)


def _pair(f: Dict) -> Optional[Tuple[str, str]]:
    parts = f.get("key", "").split("|")
    return (parts[1], parts[2]) if parts[0] == "contrast" and len(parts) >= 4 else None


def tryon_new_contrast(row: Dict, original: Dict) -> List[Dict]:
    """Contrast failures in the direction that the page does not already have: the direction's own. A failure is the
    page's when, at the same element, the pair that failed as built becomes this pair under the plan (each colour
    mapped, or kept). A selector alone is a label: repeated cards share one, and one card failing as built must not
    hide a new failure on the others. A colour with alpha, or under an ancestor's opacity, is measured composited, a
    colour the plan has no key for: it goes through the same remap (a mix of two roles becomes the same mix of the
    direction's two), and a composite is matched within the remap's tolerance."""
    plan = row.get("colours") or {}
    src, tgt = row.get("source"), (row.get("info") or {}).get("targets")
    def becomes(old: str, new: str) -> bool:
        if new in (old, plan.get(old)):
            return True
        if old in plan or not (src and tgt and _is_hex(old) and _is_hex(new)):
            return False
        r = remap_colour(old, src, tgt)
        return r is not None and delta_e(hex_to_rgb(new), hex_to_rgb(r[0])) <= TRYON_TOLERANCE
    out = []
    for f in row["contrast"]:
        pair = _pair(f)
        inherited = False
        for o in original["contrast"]:
            if o["where"] != f["where"]:
                continue
            was = _pair(o)
            if pair is None or was is None or (becomes(was[0], pair[0]) and becomes(was[1], pair[1])):
                inherited = True
                break
        if not inherited:
            out.append(f)
    return out


def tryon_lines(row: Dict, original: Dict) -> List[str]:
    """The pre-flight for one direction at one width, as short lines for tryon.md and the board."""
    lines: List[str] = []
    new = tryon_new_contrast(row, original)
    n, n0 = len(row["contrast"]), len(original["contrast"])
    if new:
        lines.append(f"Contrast: {len(new)} text group(s) fail that pass as built ({n} fail in all, {n0} as built). "
                     + "; ".join(f["what"].split(", \"")[0] + f" `{f['where']}`" for f in new[:3]))
    else:
        lines.append(f"Contrast: nothing fails that passes as built ({n} fail in all, {n0} as built)")
    missing = [f for f, ok in row["faces"].items() if not ok]
    if row["faces"]:
        lines.append("Faces: " + ", ".join(f"{f} " + ("renders" if ok else "NOT AVAILABLE, a fallback is shown") for f, ok in row["faces"].items()))
    fit = row["fit"]
    lines.append((f"Fit: the faces cut, overlap or push {len(fit)} piece(s) of text" if fit else "Fit: nothing newly cut or overlapping")
                 + (" (measured with a fallback face, so not the direction's own)" if missing else ""))
    text_cov, fill_cov = _coverage(row["applied"])
    cov = [f"{text_cov * 100:.0f}% of text" if text_cov is not None else "", f"{fill_cov * 100:.0f}% of filled area" if fill_cov is not None else ""]
    lines.append("Repainted: " + (", ".join(c for c in cov if c) or "nothing measurable")
                 + (f"; {row['image_share'] * 100:.0f}% of the first view is imagery, left as it is ("
                    + ", ".join(f"`{x['selector']}` {x['share'] * 100:.0f}%" for x in row.get("imagery", [])) + ")"
                    if row["image_share"] >= 0.01 else ""))
    kept = row["info"]["kept"]
    if kept:
        lines.append("Kept (no role in the product): " + ", ".join(f"{k['colour']} ({k['use']})" for k in kept[:5])
                     + (f" and {row['info']['kept_count'] - 5} more" if row["info"]["kept_count"] > 5 else ""))
    return lines + row["info"]["notes"]


def tryon_markdown(result: Dict) -> str:
    out = [f"# Try-on: {result['target']}", "",
           "A simulation, not the build: each direction's colours, faces, corners and shadows painted onto this page as it "
           "renders today. Layout, spacing, content and imagery are the product's own. Use it to choose a direction; "
           "nothing here is evidence about what gets built.", "",
           "## The product's roles", "",
           "| Role | Colour | Basis |", "|---|---|---|"]
    for r in TRYON_ROLES:
        if r in result["source"]:
            out.append(f"| {r} | `{result['source'][r]}` | {_cell(result['basis'].get(r, ''))} |")
    out += ["", f"Inferred from {result['source_from']}. A colour within {TRYON_TOLERANCE} (OKLab) of a role, or of a mix of "
            "two roles, moves with them; anything else stays as it is.", ""]
    for dr in result["directions"]:
        flag = " (picked)" if dr.get("picked") else " (recommended)" if dr.get("recommended") else ""
        out += [f"## {_cell(dr['name'])}{flag}", ""]
        if dr.get("concept"):
            out += [_cell(dr["concept"]), ""]
        for w, row in dr["widths"].items():
            if row.get("error"):
                out += [f"**{w}px** · not captured: {_cell(row['error'])}", ""]
                continue
            alt = re.sub(r"[\[\]\n\r]+", " ", dr["name"])
            out.append(f"**{w}px** · ![{alt} at {w}]({dr['slug']}/{row['shot']})")
            out.append("")
            out += [f"- {_cell(line)}" for line in tryon_lines(row, result["original"][w])]
            for f in row["fit"]:
                out.append(f"- fit: {_cell(f['what'])} `{_cell(f['where'])}`")
            out.append("")
    out += ["## Not simulated", "",
            "- Layout, spacing, type sizes and density: the direction's composition is decided in step 4, not here.",
            "- Pictures, video, canvas and background images, and colours inside frames and closed shadow roots.",
            "- Hover, focus and other states: the page is painted once, at rest.", ""]
    return "\n".join(out)


def tryon_board(result: Dict) -> str:
    """One offline page: for each width, the product as built beside it in every direction, each with its pre-flight."""
    e = html.escape
    sections = []
    for w in result["widths"]:
        cols = [f'<figure><figcaption><b>As built</b><span>today</span></figcaption>'
                f'<a class="frame" href="original/{w}.png"><img src="original/{w}-view.png" alt="The page as built at {w}px, first view"></a>'
                f'<ul><li>Contrast: {len(result["original"][w]["contrast"])} text group(s) fail</li></ul></figure>']
        for dr in result["directions"]:
            row = dr["widths"][w]
            if row.get("error"):
                cols.append(f'<figure><figcaption><b>{e(dr["name"])}</b></figcaption><p class="frame miss">Not captured: {e(row["error"])}</p></figure>')
                continue
            flag = '<span class="tag">picked</span>' if dr.get("picked") else '<span class="tag">recommended</span>' if dr.get("recommended") else ""
            items = "".join(f"<li>{e(line)}</li>" for line in tryon_lines(row, result["original"][w]))
            sw = "".join(f'<i title="{e(k)} {e(v)}" style="background:{e(v)}"></i>' for k, v in row["info"]["targets"].items())
            cols.append(f'<figure><figcaption><b>{e(dr["name"])}</b>{flag}<span class="sw">{sw}</span></figcaption>'
                        f'<a class="frame" href="{e(dr["slug"])}/{w}.png"><img src="{e(dr["slug"])}/{w}-view.png" alt="The page in {e(dr["name"])} at {w}px, first view"></a>'
                        f'<ul>{items}</ul></figure>')
        sections.append(f'<section><h2>{w}px</h2><div class="row" style="--cols:{len(cols)}">{"".join(cols)}</div></section>')
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Try-on · {e(result['target'])}</title>
<style>
:root {{ color-scheme: light; --ink: #1b1c1e; --muted: #5d6066; --rule: #d9dadd; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; font: 15px/1.5 system-ui, sans-serif; color: var(--ink); background: #f6f6f4; }}
header {{ padding: 32px 32px 8px; max-width: 80rem; }}
h1 {{ font-size: 22px; margin: 0 0 6px; }} h2 {{ font-size: 15px; margin: 0 0 12px; color: var(--muted); }}
header p {{ margin: 0; color: var(--muted); max-width: 70ch; }}
section {{ padding: 24px 32px; border-top: 1px solid var(--rule); }}
.row {{ display: grid; grid-template-columns: repeat(var(--cols), minmax(280px, 1fr)); gap: 20px; overflow-x: auto; }}
figure {{ margin: 0; min-width: 0; }}
figcaption {{ display: flex; gap: 8px; align-items: center; margin-bottom: 8px; flex-wrap: wrap; }}
figcaption span:not(.tag):not(.sw) {{ color: var(--muted); }}
.tag {{ font-size: 12px; padding: 1px 8px; border: 1px solid var(--ink); border-radius: 999px; }}
.sw {{ display: inline-flex; gap: 3px; margin-left: auto; }}
.sw i {{ width: 14px; height: 14px; border-radius: 3px; border: 1px solid rgba(0,0,0,.2); display: inline-block; }}
.frame {{ display: block; border: 1px solid var(--rule); background: #fff; }}
.miss {{ margin: 0; padding: 24px; color: var(--muted); }}
.frame:focus-visible {{ outline: 2px solid var(--ink); outline-offset: 2px; }}
.frame img {{ display: block; width: 100%; height: auto; }}
ul {{ margin: 10px 0 0; padding-left: 18px; font-size: 13px; color: var(--muted); }}
li + li {{ margin-top: 4px; }}
@media (max-width: 720px) {{ header, section {{ padding-left: 16px; padding-right: 16px; }} }}
</style></head><body>
<header><h1>Try-on: {e(result['target'])}</h1>
<p>A simulation, not the build. Each direction's colours, faces, corners and shadows are painted onto this page as it
renders today; layout, spacing, content and imagery stay the product's own. The notes under each say what the direction
would break here, measured on the painted page. Each picture is the first view; open it for the whole page.</p></header>
{''.join(sections)}
</body></html>
"""


def cmd_tryon(args) -> int:
    directions = load_directions(args.directions)
    if args.only:
        wanted = set(args.only)
        directions = [d for d in directions if d["name"] in wanted]
        missing = wanted - {d["name"] for d in directions}
        if missing:
            sys.exit(f"--only: no direction named {', '.join(sorted(missing))}")
    try:
        widths = [int(w) for w in args.widths.split(",")]
    except ValueError:
        sys.exit(f"--widths must be numbers separated by commas; got {args.widths!r}")
    if any(w < 200 or w > 4000 for w in widths) or len(set(widths)) != len(widths):
        sys.exit(f"--widths must be distinct widths from 200 to 4000; got {args.widths!r}")
    _check_setup(args, [args.scheme])
    opts, setup = theme_setup(args, args.scheme)
    init = opts.pop("init_script", None)
    source_pages = None
    if args.source:
        try:
            source_pages = infer_pages(args.source)
        except ValueError as e:
            sys.exit(f"--from: {e}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "original").mkdir(exist_ok=True)
    url = _url(args.target)
    script = MEASURE_JS.read_text(encoding="utf-8")
    result: Dict = {"target": args.target, "scheme": args.scheme or "", "widths": widths, "setup": setup,
                    "original": {}, "directions": []}
    taken: List[str] = ["original"]
    with _playwright()() as p:
        browser = p.chromium.launch()
        try:
            measured: Dict[int, Dict] = {}
            for w in widths:
                ctx = browser.new_context(viewport={"width": w, "height": _height(w)}, bypass_csp=True, **opts)
                try:
                    if init:
                        ctx.add_init_script(init)
                    page = ctx.new_page()
                    try:
                        page.goto(url, wait_until="load", timeout=args.timeout * 1000)
                    except Exception as exc:  # noqa: BLE001 - without the page as built there is nothing to paint
                        sys.exit(f"could not load {args.target} at {w}px: {str(exc).splitlines()[0][:200]}")
                    _settle(page, args.settle)
                    measured[w] = _measure(page, script)
                    shot = out / "original" / f"{w}.png"
                    page.screenshot(path=str(shot.with_name(f"{w}-view.png")))
                    page.screenshot(path=str(shot), full_page=True)
                    result["original"][w] = {"shot": shot.name, "contrast": _contrast_only(analyse_viewport(measured[w], w))}
                finally:
                    ctx.close()
            inferred = infer_contract(source_pages or [{"route": "page", "scheme": args.scheme or "", "vps": measured}])
            src, basis = tryon_source(inferred["hexes"], inferred["basis"], measured[max(widths)])
            result["source"], result["basis"] = src, basis
            result["source_from"] = (f"{len(source_pages)} capture(s) given with --from" if source_pages else "this page at every width")
            for d in directions:
                dd = for_scheme(d, args.scheme)
                slug = route_slug(d["name"], taken)
                taken.append(slug)
                (out / slug).mkdir(exist_ok=True)
                entry = {"name": d["name"], "slug": slug, "concept": d.get("concept", ""), "picked": bool(d.get("picked")),
                         "recommended": bool(d.get("recommended")), "widths": {}}
                for w in widths:
                    try:
                        entry["widths"][w] = tryon_page(browser, url, w, args, opts, init, script, out / slug / f"{w}.png", src, dd)
                    except Exception as exc:  # noqa: BLE001 - a failed load is a row on the board, not the end of the run
                        entry["widths"][w] = {"error": str(exc).splitlines()[0][:200] if str(exc) else type(exc).__name__}
                result["directions"].append(entry)
                print(f"{d['name']}: " + " · ".join(
                    f"{w}px not captured" if r.get("error") else
                    f"{w}px {len(tryon_new_contrast(r, result['original'][w]))} new contrast, {len(r['fit'])} fit"
                    for w, r in entry["widths"].items()))
        finally:
            browser.close()
    (out / "tryon.json").write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    (out / "tryon.md").write_text(tryon_markdown(result), encoding="utf-8")
    (out / "index.html").write_text(tryon_board(result), encoding="utf-8")
    print(f"Try-on: {out / 'index.html'} (read {out / 'tryon.md'})")
    return 0


def main(argv: Optional[Sequence[str]] = None) -> int:
    ap = argparse.ArgumentParser(prog="atelier.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    c = sub.add_parser("capture", help="capture viewports and states, measure, write evidence.md")
    c.add_argument("target", help="URL or path to an HTML file")
    c.add_argument("--out", required=True, help="folder for this pass, e.g. review/pass1")
    c.add_argument("--widths", default="1440,1024,390")
    c.add_argument("--settle", type=int, default=1500, help="ms to wait after load and scroll (entrance motion)")
    c.add_argument("--timeout", type=int, default=45, help="page load timeout, seconds")
    c.add_argument("--tabs", type=int, default=20, help="Tab presses for the keyboard probe")
    c.add_argument("--state", type=parse_state, action="append", default=[], help="WIDTH:NAME=[click|hover|focus:]SELECTOR")
    c.add_argument("--states", metavar="FILE", help="a JSON list of states with several steps each (fill, select, press, wait, ...)")
    c.add_argument("--pseudo-locale", action="store_true", help="also capture with text lengthened and accented")
    c.add_argument("--adapt", nargs="*", choices=ADAPTATIONS, metavar="ADAPTATION",
                   help="also capture under reader settings and report what each breaks: spacing (WCAG text spacing), "
                        "text (the browser's text size doubled), contrast (light and dark contrast themes); none named: all three")
    c.add_argument("--no-reduced-motion", action="store_true")
    c.add_argument("--compare", help="a previous evidence.json: report resolved, new and persisting findings")
    c.add_argument("--no-trace", action="store_true",
                   help="do not trace findings to the CSS rule, file and line that set each value")
    c.add_argument("--vision", action="store_true", help="also capture the first viewport under simulated colour-vision deficiencies")
    c.add_argument("--scheme", choices=SCHEMES, help="emulate prefers-color-scheme; the direction's overrides for it apply")
    c.add_argument("--primary", metavar="SELECTOR",
                   help="the page's primary action, as the composition decided it: is it shown, in the first view, uncovered "
                        "and unlike the other controls there, at every width")
    c.add_argument("--no-squint", dest="squint", action="store_false",
                   help="skip the squint view (the first view blurred, for the reviewer) at each width")
    c.set_defaults(func=cmd_capture, squint=True)

    r = sub.add_parser("report", help="build evidence.md from atelierMeasure() JSON saved by another browser tool")
    r.add_argument("measurements", nargs="+")
    r.add_argument("--out", required=True)
    r.add_argument("--target")
    r.add_argument("--compare")
    r.add_argument("--scheme", choices=SCHEMES, help="the colour scheme the measurements were taken in")
    r.set_defaults(func=cmd_report)

    sv = sub.add_parser("survey", help="capture several routes of one product: budgets across routes, findings seen on many")
    sv.add_argument("target", help="the first route: URL or path to an HTML file")
    sv.add_argument("--out", required=True, help="folder for the survey, e.g. review/survey")
    sv.add_argument("--routes", nargs="+", default=[], metavar="ROUTE", help="more routes: paths such as /pricing, or same-site URLs")
    sv.add_argument("--discover", action="store_true", help="also follow same-site links on the first route (never destructive-looking ones)")
    sv.add_argument("--max-routes", type=int, default=8, help="with --discover, stop adding routes at this many in all (default 8); named routes are never cut")
    sv.add_argument("--widths", default="1440")
    sv.add_argument("--schemes", help="comma-separated colour schemes to survey, such as light,dark (default: light, plus the direction's schemes)")
    sv.add_argument("--settle", type=int, default=1000, help="ms to wait after load and scroll")
    sv.add_argument("--timeout", type=int, default=45, help="page load timeout per route, seconds")
    sv.add_argument("--direction", help="directions.json (the entry marked \"picked\": true): check each route and the product budgets")
    sv.set_defaults(func=cmd_survey)

    inf = sub.add_parser("infer", help="the contract a product already keeps, from its captures: system values, outliers, "
                                       "what the contract flags, and Design Tokens")
    inf.add_argument("inputs", nargs="+", metavar="PATH", help="a survey folder, capture folders or evidence.json files")
    inf.add_argument("--out", required=True, help="folder for directions.json, inferred.md and tokens.tokens.json, e.g. review/inferred")
    inf.add_argument("--name", help="a label for the contract's name (default: none)")
    inf.set_defaults(func=cmd_infer)

    ds = sub.add_parser("dossier", help="one offline HTML record of a run: direction, passes, what was fixed and what is open")
    ds.add_argument("review", nargs="?", default="review", help="the run's folder (default: review)")
    ds.add_argument("--out", help="the HTML file to write (default: <review>/dossier.html)")
    ds.set_defaults(func=cmd_dossier)

    t = sub.add_parser("tryon", help="paint each proposed direction onto the product's own page before anything is built: "
                       "a board of the real page in every direction, with what each would break")
    t.add_argument("target", help="URL or path to an HTML file: a page of the product as it is today")
    t.add_argument("--directions", required=True, help="directions.json: every entry is tried on (or those named by --only)")
    t.add_argument("--out", required=True, help="folder for the try-on, e.g. review/tryon")
    t.add_argument("--only", nargs="+", metavar="NAME", help="try on only the directions with these names")
    t.add_argument("--widths", default="1440,390")
    t.add_argument("--settle", type=int, default=1500, help="ms to wait after load and scroll (entrance motion)")
    t.add_argument("--timeout", type=int, default=45, help="page load timeout, seconds")
    t.add_argument("--scheme", choices=SCHEMES, help="emulate prefers-color-scheme; each direction's overrides for it apply")
    t.add_argument("--from", dest="source", nargs="+", metavar="EVIDENCE",
                   help="infer the product's colour roles from these captures or a survey folder instead of this page alone")
    t.add_argument("--offline", action="store_true", help="do not fetch Google Fonts for the directions' faces")
    t.set_defaults(func=cmd_tryon)

    for p in (c, sv, t):
        p.add_argument("--dark-class", action="append", metavar="CLASS", help="under the dark scheme, add this class to <html> before the page's scripts run")
        p.add_argument("--dark-storage", action="append", metavar="KEY=VALUE", help="under the dark scheme, set this localStorage entry first")
        p.add_argument("--dark-script", metavar="FILE", help="under the dark scheme, run this script before the page's own")
        p.add_argument("--storage-state", metavar="FILE",
                       help="a Playwright storage_state JSON (a signed-in session); read in place, never copied or recorded")

    for p in (c, r):
        p.add_argument("--direction", help="directions.json (the entry marked \"picked\": true) or one direction: check the page against it")
        p.add_argument("--references", nargs="+", metavar="EVIDENCE_JSON",
                       help="reference captures' evidence.json files: compare the build's anatomy with theirs")
        p.add_argument("--accepted", metavar="FILE",
                       help="accepted.json: findings left on purpose, each with its reason (never accessibility)")

    ck = sub.add_parser("check", help="a gate for CI: exit 1 when a measured finding is open, not accepted and not in the "
                                      "baseline; 2 when the input is broken")
    ck.add_argument("evidence", help="an evidence.json written by capture or report")
    ck.add_argument("--accepted", metavar="FILE", help="accepted.json: findings left on purpose, each with its reason")
    ck.add_argument("--baseline", metavar="FILE", help="a baseline written by --write-baseline: known findings that do not fail")
    ck.add_argument("--write-baseline", metavar="FILE", help="record today's open measured findings as the baseline, and pass")
    ck.add_argument("--runtime", action="store_true", help="also fail on runtime findings (console errors, HTTP failures)")
    ck.add_argument("--format", choices=["text", "github"], default="text",
                    help="github: error annotations (at most 10) and a table in the step summary")
    ck.add_argument("--today", help=argparse.SUPPRESS)  # tests: the date acceptances expire against
    ck.set_defaults(func=cmd_check)

    lg = sub.add_parser("ledger", help="opt-in, local record of palettes and faces across projects")
    lg.add_argument("action", choices=["check", "add"])
    lg.add_argument("--project", required=True, help="a label for this project (its folder name is fine)")
    lg.add_argument("--evidence")
    lg.add_argument("--ground")
    lg.add_argument("--ink")
    lg.add_argument("--accent")
    lg.add_argument("--display")
    lg.add_argument("--body")
    lg.add_argument("--init", action="store_true", help="create the ledger if it does not exist")
    lg.set_defaults(func=cmd_ledger)

    k = sub.add_parser("contrast", help="ratios for planned colour pairs, before anything is built")
    k.add_argument("colours", nargs="+", help="FG BG [FG BG ...] as hex")
    k.set_defaults(func=cmd_contrast)

    v = sub.add_parser("vision", help="planned colours that merge under simulated colour-vision deficiencies")
    v.add_argument("colours", nargs="+", help="hex or name=hex, e.g. ok=#30a46c danger=#e5484d")
    v.set_defaults(func=cmd_vision)

    b = sub.add_parser("board", help="render the three directions as specimens with contrast pre-checks")
    b.add_argument("directions", help="JSON list of {name, concept, display, body, ground, ink, muted, accent, sketch}")
    b.add_argument("--out", required=True)
    b.add_argument("--offline", action="store_true", help="do not fetch Google Fonts")
    b.set_defaults(func=cmd_board)

    s = sub.add_parser("sheet", help="place captures side by side in one image")
    s.add_argument("images", nargs="+")
    s.add_argument("--labels")
    s.add_argument("--crop", type=int, help="show only the top N pixels of each image")
    s.add_argument("--out", required=True)
    s.set_defaults(func=cmd_sheet)

    args = ap.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
