#!/usr/bin/env python3
"""Atelier evidence tools: measured captures, design fingerprints, direction boards and comparison sheets.

Python 3.9+, standard library only. Playwright is needed only for commands that open a browser
(`capture`, `board`, `sheet`) and is imported when one of them runs.

    python scripts/atelier.py capture <url-or-file> --out review/pass1 [--compare review/pass0/evidence.json]
    python scripts/atelier.py report <measure-1440.json> [...] --out review/pass1   # JSON saved by another browser tool
    python scripts/atelier.py ledger check --project NAME (--evidence FILE | --ground HEX --ink HEX [--accent HEX] [--display F] [--body F])
    python scripts/atelier.py ledger add --project NAME --evidence FILE [--init]
    python scripts/atelier.py contrast "#141714" "#ff7a29" ["#6b726b" "#ffffff" ...]
    python scripts/atelier.py board directions.json --out review/directions
    python scripts/atelier.py sheet a.png b.png --labels "Build,Reference" --out review/compare.png [--crop 900]

Everything reported is a fact about the rendered page or a clearly labelled heuristic. Nothing here
judges taste; the Direction Brief and the reviewer do that.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import html
import json
import math
import os
import re
import sys
import tempfile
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
    for g in ([] if prefix else m.get("text", [])):
        if g["ratio"] < g["required"]:
            f.append(_finding(tag + "contrast", "measured", width,
                              f"{g['ratio']}:1 (needs {g['required']}:1) {g['fg']} on {g['bg']}, {g['size']:g}px/{g['weight']}, {g['count']} element(s), \"{g['text']}\"",
                              g["selector"], key=f"{tag}contrast|{g['fg']}|{g['bg']}|{g['large']}"))
    for p in ([] if prefix else m.get("placeholders", [])):
        if p["ratio"] < p["required"]:
            f.append(_finding(tag + "placeholder-contrast", "measured", width,
                              f"{p['ratio']}:1 (needs 4.5:1) {p['fg']} on {p['bg']}", p["selector"],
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
    return f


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
            out.append((weight, _finding("off-token", "measured", width,
                                         f"{kind} {colour} is not a token colour{ua} (nearest {name} {rgb_to_hex(tokens[name])}, dE {dist:.3f})",
                                         selector, key=f"off-token|{colour}")))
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


# --------------------------------------------------------------------------- evidence assembly

def build_evidence(target: str, viewports: Dict[int, Dict], focus: Optional[List] = None, console: Optional[List[str]] = None,
                   pseudo: Optional[Dict[int, Dict]] = None, captures: Optional[Dict[str, str]] = None) -> Dict:
    widths = sorted(viewports, reverse=True)
    widest = viewports[widths[0]]
    findings: List[Dict] = []
    for w in widths:
        findings += analyse_viewport(viewports[w], w)
    base_keys = {f["key"] for f in findings}
    for w, pm in sorted((pseudo or {}).items(), reverse=True):
        # Only what longer text newly breaks; anything already broken is reported once, above.
        findings += [f for f in analyse_viewport(pm, w, prefix="pseudo-locale ")
                     if f["key"][len("pseudo-locale "):] not in base_keys]
    findings += document_findings(widest)
    findings += focus_findings(focus or [])
    tok, token_note = token_findings(widest, widths[0])
    findings += tok
    for line in (console or [])[:10]:
        findings.append(_finding("runtime", "measured", None, line, "console/network", key=f"runtime|{line[:80]}"))
    merged: Dict[str, Dict] = {}
    for f in findings:
        if f["key"] in merged:
            if f["width"] and f["width"] not in merged[f["key"]]["widths"]:
                merged[f["key"]]["widths"].append(f["width"])
            continue
        f = dict(f, widths=[f["width"]] if f["width"] else [])
        f.pop("width")
        merged[f["key"]] = f
    order = {"measured": 0, "uncertain": 1, "unmeasurable": 2}
    fp = fingerprint(widest)
    return {
        "target": target,
        "captured_at": _dt.datetime.now().replace(microsecond=0).isoformat(),
        "widths": widths,
        "captures": captures or {},
        "findings": sorted(merged.values(), key=lambda f: (order[f["confidence"]], f["check"])),
        "token_note": token_note,
        "fingerprint": fp,
        "questions": pattern_questions(widest, fp),
        "viewports": {str(w): viewports[w] for w in widths},
        "focus": focus or [],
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


def render_markdown(ev: Dict, diff: Optional[Dict] = None, compared_to: str = "") -> str:
    fnd = ev["findings"]
    measured = sum(f["confidence"] == "measured" for f in fnd)
    uncertain = sum(f["confidence"] == "uncertain" for f in fnd)
    widest = ev["viewports"][str(ev["widths"][0])]
    lines = [f"# Atelier evidence: {ev['target']}", "",
             f"Captured {ev['captured_at']} at {', '.join(map(str, ev['widths']))} wide.",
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
        lines += ["| Confidence | Check | Widths | What | Where |", "|---|---|---|---|---|"]
        for f in fnd[:MAX_ROWS]:
            widths = ", ".join(map(str, f["widths"])) or "all"
            lines.append(f"| {f['confidence']} | {f['check']} | {widths} | {_cell(f['what'])} | `{_cell(f['where'])}` |")
        if len(fnd) > MAX_ROWS:
            lines.append(f"\n{len(fnd) - MAX_ROWS} more in evidence.json.")
    else:
        lines.append("None.")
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
    if ev.get("focus"):
        steps = [s for s in ev["focus"] if s]
        lines += ["", "## Keyboard", "", f"Tab order (first {len(steps)}): "
                  + " → ".join(f"`{s['selector']}`{'' if s.get('changed') else ' (no indicator?)'}" for s in steps)]
    if ev.get("questions"):
        lines += ["", "## Pattern questions", "", "Each names a patterns.md entry this page shows. Strike it if the brief chose it; otherwise it is a finding.", ""]
        lines += [f"- **{name}**: {_cell(detail)}. Did the brief choose this?" for name, detail in ev["questions"]]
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
        table = "".join(
            f'<tr><td>{html.escape(c["pair"])}</td><td>{c["ratio"]}:1</td><td>{"pass" if c["pass"] else "FAIL"} ({c["required"]:g})</td></tr>'
            for c in checks)
        sketch = f'<pre>{html.escape(d["sketch"])}</pre>' if d.get("sketch") else ""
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
.missing{{color:#a00;font-weight:700}}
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


def _settle(page, settle_ms: int) -> None:
    try:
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


def cmd_capture(args) -> int:
    _check_compare(args.compare)
    widths = [int(w) for w in args.widths.split(",")]
    for sw, name, _action, _sel in args.state:
        if sw not in widths:
            sys.exit(f"--state {name}: width {sw} is not in --widths {args.widths}")
        if name in RESERVED_STATES:
            sys.exit(f"--state name {name!r} is reserved; choose another")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    url = _url(args.target)
    script = MEASURE_JS.read_text(encoding="utf-8")
    viewports, pseudo, captures, console, focus = {}, {}, {}, [], []
    with _playwright()() as p:
        browser = p.chromium.launch()
        for w in widths:
            ctx = browser.new_context(viewport={"width": w, "height": _height(w)}, bypass_csp=True)  # measure.js is injected
            page = ctx.new_page()
            page.on("console", lambda msg: msg.type == "error" and console.append(f"console error: {msg.text[:160]}"))
            page.on("pageerror", lambda exc: console.append(f"page error: {str(exc)[:160]}"))
            page.on("response", lambda r: r.status >= 400 and console.append(f"HTTP {r.status}: {r.url[-100:]}"))
            page.goto(url, wait_until="load", timeout=args.timeout * 1000)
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
            for sw, name, action, selector in args.state:
                if sw != w:
                    continue
                # Each state starts from a fresh load, so no earlier click, hover or focus leaks into it.
                page.goto(url, wait_until="load", timeout=args.timeout * 1000)
                _settle(page, min(args.settle, 600))
                page.mouse.move(0, 0)
                loc = page.locator(selector).first
                try:
                    getattr(loc, action)(timeout=5000)
                    page.wait_for_timeout(450)
                    sshot = out / f"{w}-{name}.png"
                    page.screenshot(path=str(sshot))
                    captures[f"{w} {name}"] = str(sshot)
                except Exception as exc:  # noqa: BLE001
                    console.append(f"state {name} at {w}: could not {action} {selector} ({str(exc).splitlines()[0][:100]})")
            if args.pseudo_locale and w in (max(widths), min(widths)):
                page.goto(url, wait_until="load", timeout=args.timeout * 1000)  # a --state click may have navigated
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
            ctx = browser.new_context(viewport={"width": w, "height": _height(w)}, reduced_motion="reduce")
            page = ctx.new_page()
            page.goto(url, wait_until="load", timeout=args.timeout * 1000)
            _settle(page, 300)
            rshot = out / f"{w}-reduced-motion.png"
            page.screenshot(path=str(rshot), full_page=True)
            captures[f"{w} reduced motion"] = str(rshot)
            ctx.close()
        browser.close()
    seen, unique = set(), []
    for c in console:
        if c not in seen:
            seen.add(c)
            unique.append(c)
    ev = build_evidence(url, viewports, focus=focus, console=unique, pseudo=pseudo, captures=captures)
    return _write_evidence(ev, out, args.compare)


def _write_evidence(ev: Dict, out: Path, compare: Optional[str]) -> int:
    diff = None
    if compare:
        diff = diff_evidence(json.loads(Path(compare).read_text(encoding="utf-8")), ev)
    (out / "evidence.json").write_text(json.dumps(ev, indent=1), encoding="utf-8")
    (out / "evidence.md").write_text(render_markdown(ev, diff, compare or ""), encoding="utf-8")
    update_state(out, out / "evidence.md")
    measured = sum(f["confidence"] == "measured" for f in ev["findings"])
    print(f"{out / 'evidence.md'}: {measured} measured, {len(ev['findings']) - measured} uncertain finding(s), "
          f"{len(ev['questions'])} pattern question(s), {len(ev['captures'])} capture(s).")
    return 0


def cmd_report(args) -> int:
    _check_compare(args.compare)
    viewports: Dict[int, Dict] = {}
    for f in args.measurements:
        data = json.loads(Path(f).read_text(encoding="utf-8"))
        w = int(data["viewport"]["width"])
        if w in viewports:
            sys.exit(f"two measurements for width {w} ({f}); give one file per width")
        viewports[w] = data
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    return _write_evidence(build_evidence(args.target or "page", viewports), out, args.compare)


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
        print(f"{r['fg']} on {r['bg']}: {r['ratio']}:1, {verdict}")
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
    for d in directions:
        for k in ("name", "ground", "ink"):
            if not d.get(k):
                sys.exit(f"each direction needs name, ground and ink; missing {k!r} in {d.get('name', d)}")
        for k in ("ground", "ink", "muted", "accent", "on_accent"):
            if d.get(k):
                try:
                    hex_to_rgb(d[k])
                except ValueError:
                    sys.exit(f"{d['name']}: {k} must be a hex colour such as #1b1b1b, got {d[k]!r}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    page_path = out / "board.html"
    page_path.write_text(board_html(directions, webfonts=not args.offline), encoding="utf-8")
    report = []
    for i, d in enumerate(directions, 1):
        fails = [c for c in direction_checks(d) if not c["pass"]]
        report.append(f"Direction {i} {d['name']}: " + ("contrast pre-check passes" if not fails else
                      "FAILS " + "; ".join(f"{c['pair']} {c['ratio']}:1 < {c['required']:g}" for c in fails)))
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
    c.add_argument("--pseudo-locale", action="store_true", help="also capture with text lengthened and accented")
    c.add_argument("--no-reduced-motion", action="store_true")
    c.add_argument("--compare", help="a previous evidence.json: report resolved, new and persisting findings")
    c.set_defaults(func=cmd_capture)

    r = sub.add_parser("report", help="build evidence.md from atelierMeasure() JSON saved by another browser tool")
    r.add_argument("measurements", nargs="+")
    r.add_argument("--out", required=True)
    r.add_argument("--target")
    r.add_argument("--compare")
    r.set_defaults(func=cmd_report)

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
