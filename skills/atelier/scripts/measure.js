/*
 * Atelier in-page measurement. No dependencies.
 *
 * Load this file into a rendered page with any browser tool, then call:
 *   atelierMeasure()        -> facts about the page as rendered at the current viewport (JSON-safe object)
 *   atelierFocusSnapshot()  -> record the resting style of every focusable element (call before tabbing)
 *   atelierFocusCheck()     -> after a Tab press: did the focused element visibly change?
 *   atelierAdaptProbe()     -> text cut off or overlapping, and each text element's size; call before and after
 *                              changing a reader setting (text spacing, text size) and compare
 *   atelierForcedSnapshot() -> before a contrast theme: the controls with a boundary and the coloured icons
 *   atelierForcedCheck()    -> in a contrast theme (forced colours): controls left without a boundary, icons it cannot see
 *
 * It reports facts, not verdicts. atelier.py turns them into evidence.md; any other tool can read the JSON.
 * Colours are normalised to sRGB rgba through a canvas, so oklch(), lab() and color() values are measured too.
 */
(function () {
  "use strict";

  var canvas = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas");
  canvas.width = canvas.height = 1;
  var ctx = canvas.getContext("2d", { willReadFrequently: true });
  var colourCache = Object.create(null);
  var RGB_RE = /^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:\s*[,/]\s*([\d.]+%?))?\s*\)$/;

  /** Any CSS colour string -> [r, g, b, a] in sRGB (0-255, alpha 0-1), or null. */
  function rgba(css) {
    if (!css) return null;
    if (css in colourCache) return colourCache[css];
    var out = null;
    var m = RGB_RE.exec(css.trim());
    if (m) {
      var a = m[4] === undefined ? 1 : (m[4].slice(-1) === "%" ? parseFloat(m[4]) / 100 : parseFloat(m[4]));
      out = [Math.round(+m[1]), Math.round(+m[2]), Math.round(+m[3]), a];
    } else if (css === "transparent") {
      out = [0, 0, 0, 0];
    } else if (typeof CSS === "undefined" || CSS.supports("color", css)) {
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = "#000";
      ctx.fillStyle = css;
      ctx.fillRect(0, 0, 1, 1);
      var d = ctx.getImageData(0, 0, 1, 1).data;
      out = [d[0], d[1], d[2], Math.round((d[3] / 255) * 1000) / 1000];
    }
    colourCache[css] = out;
    return out;
  }

  function over(top, bottom) {
    // Source-over compositing of an rgba colour on an opaque one.
    var a = top[3];
    return [
      Math.round(top[0] * a + bottom[0] * (1 - a)),
      Math.round(top[1] * a + bottom[1] * (1 - a)),
      Math.round(top[2] * a + bottom[2] * (1 - a)),
      1,
    ];
  }

  function luminance(c) {
    function ch(v) {
      v /= 255;
      return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4);
    }
    return 0.2126 * ch(c[0]) + 0.7152 * ch(c[1]) + 0.0722 * ch(c[2]);
  }

  function ratio(a, b) {
    var la = luminance(a), lb = luminance(b);
    // Truncated, never rounded up: 4.496 must not pass as 4.5.
    return Math.floor(((Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05)) * 100) / 100;
  }

  function hex(c) {
    return "#" + [c[0], c[1], c[2]].map(function (v) { return ("0" + v.toString(16)).slice(-2); }).join("");
  }

  function selectorOf(el) {
    var parts = [];
    for (var i = 0; el && el.nodeType === 1 && i < 3; i++, el = el.parentElement) {
      var s = el.tagName.toLowerCase();
      if (el.id) { parts.unshift(s + "#" + el.id); break; }
      var cls = (typeof el.className === "string" ? el.className : "").trim().split(/\s+/).filter(Boolean).slice(0, 2);
      if (cls.length) s += "." + cls.join(".");
      parts.unshift(s);
    }
    return parts.join(" > ");
  }

  // Elements whose styles a finding may need traced to the rule that set them. atelierMeasure() starts a fresh list; an
  // item's `ref` is its index, valid until the next measurement.
  function refOf(el) {
    var refs = window.__atelierRefs || (window.__atelierRefs = []);
    refs.push(el);
    return refs.length - 1;
  }

  function sample(text) {
    text = text.replace(/\s+/g, " ").trim();
    return text.length > 48 ? text.slice(0, 47) + "…" : text;
  }

  function visible(el) {
    if (el.checkVisibility) {
      if (!el.checkVisibility({ opacityProperty: true, visibilityProperty: true })) return false;
    } else {
      var cs = getComputedStyle(el);
      if (cs.display === "none" || cs.visibility === "hidden" || +cs.opacity === 0) return false;
    }
    var r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }

  function screenReaderOnly(el) {
    for (var i = 0; el && i < 4; i++, el = el.parentElement) {
      var r = el.getBoundingClientRect();
      var cs = getComputedStyle(el);
      if (r.width <= 1 && r.height <= 1 && cs.overflow !== "visible") return true;
      if (cs.clip && cs.clip.indexOf("rect(0") === 0) return true;
      if (cs.clipPath && /inset\(\s*50%/.test(cs.clipPath)) return true;
    }
    return false;
  }

  /** Text moved out of its own box (text-indent, offscreen positioning) is hidden text, not visible text. */
  function textOutOfBox(el) {
    var range = document.createRange();
    for (var c = el.firstChild; c; c = c.nextSibling) {
      if (c.nodeType !== 3 || !/\S/.test(c.nodeValue)) continue;
      range.selectNodeContents(c);
      var t = range.getBoundingClientRect();
      if (t.right < -window.scrollX || t.bottom < -window.scrollY) return true; // the -9999px pattern
      var cs = getComputedStyle(el);
      if (cs.overflowX === "visible" && cs.overflowY === "visible") return false;
      var b = el.getBoundingClientRect();
      return t.right <= b.left || t.left >= b.right || t.bottom <= b.top || t.top >= b.bottom;
    }
    return false;
  }

  function ariaHidden(el) {
    return !!el.closest('[aria-hidden="true"], [inert]');
  }

  function mix(a, b, o) {
    return [Math.round(a[0] * o + b[0] * (1 - o)), Math.round(a[1] * o + b[1] * (1 - o)), Math.round(a[2] * o + b[2] * (1 - o)), 1];
  }

  /**
   * The colour actually behind an element (and, given fg, the text colour as seen), composited along the
   * ancestor path with every background and every group opacity. {unmeasurable: reason} when an image or
   * gradient can show through.
   */
  function backdrop(el, fg, canvasColour) {
    var path = [];
    for (var node = el; node && node.nodeType === 1; node = node.parentElement) path.push(node);
    var opaqueSeen = false, faded = false;
    for (var i = 0; i < path.length; i++) {
      var cs = getComputedStyle(path[i]);
      if (cs.backgroundImage && cs.backgroundImage !== "none" && (!opaqueSeen || faded)) {
        return { unmeasurable: /gradient\(/.test(cs.backgroundImage) ? "gradient behind text" : "image behind text" };
      }
      var c = rgba(cs.backgroundColor) || [0, 0, 0, 0];
      if (c[3] >= 1) opaqueSeen = true;
      if (opaqueSeen && +cs.opacity < 1) faded = true;
    }
    // Paint from the root down; a group opacity mixes its whole subtree with what lies behind it.
    function paint(i, canvas) {
      var cs = getComputedStyle(path[i]);
      var c = rgba(cs.backgroundColor) || [0, 0, 0, 0];
      var here = c[3] > 0 ? over(c, canvas) : canvas;
      var res = i === 0 ? { bg: here, fg: fg ? over(fg, here) : null } : paint(i - 1, here);
      var o = +cs.opacity;
      if (o < 1) res = { bg: mix(res.bg, canvas, o), fg: res.fg ? mix(res.fg, canvas, o) : null };
      return res;
    }
    return paint(path.length - 1, canvasColour || [255, 255, 255, 1]);
  }

  /** The colour the browser paints behind a page with no background: white, or the contrast theme's Canvas. */
  function systemCanvas() {
    var d = document.createElement("div");
    d.style.cssText = "position:absolute;width:0;height:0;background:Canvas";
    (document.body || document.documentElement).appendChild(d);
    var c = rgba(getComputedStyle(d).backgroundColor);
    d.remove();
    return c && c[3] > 0 ? c : [255, 255, 255, 1];
  }

  function textElements() {
    var seen = new Set(), out = [];
    var walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT);
    for (var n = walker.nextNode(); n; n = walker.nextNode()) {
      if (!/\S/.test(n.nodeValue)) continue;
      var el = n.parentElement;
      if (!el || seen.has(el)) continue;
      var tag = el.tagName;
      if (tag === "SCRIPT" || tag === "STYLE" || tag === "NOSCRIPT" || tag === "TEMPLATE" || tag === "OPTION") continue;
      seen.add(el);
      out.push(el);
    }
    return out;
  }

  function ownText(el) {
    var t = "";
    for (var c = el.firstChild; c; c = c.nextSibling) if (c.nodeType === 3) t += c.nodeValue;
    return t.replace(/\s+/g, " ").trim();
  }

  function firstFamily(stack) {
    return (stack || "").split(",")[0].trim().replace(/^["']|["']$/g, "");
  }

  function isLarge(px, weight) {
    return px >= 24 || (px >= 18.66 && weight >= 700);
  }

  var measureCtx = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas").getContext("2d");
  function charsPerLine(el, cs) {
    measureCtx.font = cs.fontStyle + " " + cs.fontWeight + " " + cs.fontSize + " " + cs.fontFamily;
    var s = "the quick brown fox jumps over a lazy dog and keeps reading";
    var w = measureCtx.measureText(s).width / s.length;
    return w > 0 ? Math.round(el.clientWidth / w) : 0;
  }

  function cardLike(el, cs) {
    var radius = parseFloat(cs.borderTopLeftRadius) || 0;
    var border = (parseFloat(cs.borderTopWidth) || 0) > 0 && (rgba(cs.borderTopColor) || [0, 0, 0, 0])[3] > 0;
    var shadow = cs.boxShadow && cs.boxShadow !== "none";
    var fill = (rgba(cs.backgroundColor) || [0, 0, 0, 0])[3] > 0;
    return radius >= 6 && (border || shadow || fill);
  }

  var INTERACTIVE = 'a[href], button, input:not([type="hidden"]), select, textarea, summary, [role="button"], [role="link"], [role="checkbox"], [role="switch"], [role="tab"], [role="menuitem"], [tabindex]:not([tabindex="-1"])';

  function accessibleName(el) {
    var by = el.getAttribute("aria-labelledby");
    if (by) {
      var t = by.split(/\s+/).map(function (id) { var r = document.getElementById(id); return r ? r.textContent : ""; }).join(" ").trim();
      if (t) return { name: t, how: "aria-labelledby" };
    }
    var al = (el.getAttribute("aria-label") || "").trim();
    if (al) return { name: al, how: "aria-label" };
    var tag = el.tagName;
    if (tag === "INPUT" || tag === "SELECT" || tag === "TEXTAREA") {
      var type = (el.getAttribute("type") || "").toLowerCase();
      if (type === "submit" || type === "reset") {
        return { name: (el.getAttribute("value") || "").trim() || type, how: "value or default" };
      }
      if (type === "button" && (el.value || "").trim()) return { name: el.value, how: "value" };
      if (type === "image" && (el.getAttribute("alt") || "").trim()) return { name: el.alt, how: "alt" };
      if (el.labels && el.labels.length) {
        var lt = Array.prototype.map.call(el.labels, function (l) { return l.textContent; }).join(" ").trim();
        if (lt) return { name: lt, how: "label" };
      }
      if ((el.getAttribute("title") || "").trim()) return { name: el.title, how: "title" };
      if ((el.getAttribute("placeholder") || "").trim()) return { name: el.placeholder, how: "placeholder only" };
      return { name: "", how: "none" };
    }
    var text = (el.innerText || "").trim();
    if (text) return { name: text, how: "content" };
    var labelled = el.querySelector("[aria-label]");
    if (labelled && labelled.getAttribute("aria-label").trim()) return { name: labelled.getAttribute("aria-label"), how: "child aria-label" };
    var img = el.querySelector("img[alt]");
    if (img && img.alt.trim()) return { name: img.alt, how: "img alt" };
    var svgTitle = el.querySelector("svg title");
    if (svgTitle && svgTitle.textContent.trim()) return { name: svgTitle.textContent, how: "svg title" };
    if ((el.getAttribute("title") || "").trim()) return { name: el.title, how: "title" };
    return { name: "", how: "none" };
  }

  function inlineInText(el) {
    var cs = getComputedStyle(el);
    if (cs.display !== "inline") return false;
    var parent = el.parentElement;
    if (!parent) return false;
    return (parent.textContent || "").trim().length > (el.textContent || "").trim().length + 20;
  }

  function tokens() {
    var names = new Set(), unreadable = 0, reducedMotion = false;
    function walk(rules) {
      for (var i = 0; i < rules.length; i++) {
        var r = rules[i];
        if (r.media && /prefers-reduced-motion/.test(r.media.mediaText || "")) reducedMotion = true;
        if (r.style) {
          for (var j = 0; j < r.style.length; j++) if (r.style[j].indexOf("--") === 0) names.add(r.style[j]);
        }
        if (r.cssRules) walk(r.cssRules);
      }
    }
    for (var s = 0; s < document.styleSheets.length; s++) {
      try { walk(document.styleSheets[s].cssRules); } catch (e) { unreadable++; }
    }
    var root = getComputedStyle(document.documentElement);
    // Chromium lists custom properties in a computed style, which catches tokens from stylesheets the page may not read
    // (cross-origin CSS, file:// pages). Other engines simply list none.
    for (var p = 0; p < root.length; p++) if (root[p].indexOf("--") === 0) names.add(root[p]);
    var colours = {};
    names.forEach(function (n) {
      var v = root.getPropertyValue(n).trim();
      if (!v || /^-?[\d.]+(px|rem|em|%|ms|s)?$/.test(v)) return;
      if (typeof CSS !== "undefined" && !CSS.supports("color", v)) return;
      var c = rgba(v);
      if (c && c[3] > 0) colours[n] = c;
    });
    return { colours: colours, count: names.size, unreadableSheets: unreadable, reducedMotionRule: reducedMotion };
  }

  /** [hex, alpha] for each colour in a computed shadow list, in order. */
  function shadowColours(value) {
    return (value.match(/(rgba?|oklch|oklab|lab|lch|hsla?|color)\([^)]*\)/g) || []).map(function (c) { var v = rgba(c); return v ? [hex(v), v[3]] : null; });
  }

  /** The arguments of each drop-shadow() in a computed filter, e.g. "rgba(0, 0, 0, 0.3) 0px 4px 8px". */
  function dropShadows(filter) {
    var out = [], i = filter.indexOf("drop-shadow(");
    while (i !== -1) {
      var depth = 0, j = i + 12;
      for (; j < filter.length; j++) {
        if (filter[j] === "(") depth++;
        else if (filter[j] === ")") { if (depth === 0) break; depth--; }
      }
      out.push(filter.slice(i + 12, j).trim());
      i = filter.indexOf("drop-shadow(", j);
    }
    return out;
  }

  var CONTROL = 'button, [role="button"], input[type="submit"], input[type="button"], input[type="reset"], a[href]';

  /**
   * Inventory of the design's anatomy, for the direction contract and the reference benchmark: which colours
   * paint the first viewport, how much of it is text, the vertical gaps between stacked siblings, the corner
   * radii, the distinct styles of button-like controls and the line lengths. Facts only; no scores.
   */
  function anatomy(vw, vh) {
    var sx = window.scrollX, sy = window.scrollY;
    var out = { viewportFills: {}, textArea: 0, elements: 0, gaps: {}, radii: {}, controls: {}, lines: [] };
    var root = document.body || document.documentElement;
    var rootPaint = null;
    [document.documentElement, document.body].forEach(function (el) {
      var c = el ? rgba(getComputedStyle(el).backgroundColor) : null;
      if (c && c[3] >= 0.5) rootPaint = hex(c);
    });
    // paintOf: the fill each element shows through ({colour, counted}); counted = an element's fill already in viewportFills.
    var paintOf = new Map();
    var rootFill = { colour: rootPaint, counted: false };
    var all = [root].concat(Array.prototype.slice.call(root.getElementsByTagName("*")));
    var pairs = 0;
    function inViewportArea(r) {
      var top = Math.max(r.top + sy, 0), bottom = Math.min(r.bottom + sy, vh);
      var left = Math.max(r.left, 0), right = Math.min(r.right, vw);
      return bottom > top && right > left ? (bottom - top) * (right - left) : 0;
    }
    var CORNERS = ["borderTopLeftRadius", "borderTopRightRadius", "borderBottomRightRadius", "borderBottomLeftRadius"];
    /** Each corner's radius in px (percentages resolve against the box; 50% or more is a pill), as distinct keys. */
    function radiiOf(cs, r, corners) {
      var keys = [];
      CORNERS.forEach(function (prop) {
        var v = cs[prop] || "0";
        var px = /%$/.test(v.split(" ")[0]) ? parseFloat(v) / 100 * Math.min(r.width, r.height) : parseFloat(v) || 0;
        var k = px > 0 && px >= Math.min(r.width, r.height) / 2 - 1 ? "pill" : String(Math.round(px));
        if (keys.indexOf(k) === -1) {
          keys.push(k);
          // The first corner with this radius, as a CSS property: the one a trace should follow.
          if (corners) corners[k] = prop.replace(/[A-Z]/g, function (c) { return "-" + c.toLowerCase(); });
        }
      });
      return keys;
    }
    for (var i = 0; i < all.length; i++) {
      var el = all[i];
      var cs = getComputedStyle(el);
      var inherited = paintOf.has(el.parentElement) ? paintOf.get(el.parentElement) : rootFill;
      var bg = rgba(cs.backgroundColor);
      var own = bg && bg[3] >= 0.5 ? hex(bg) : null;
      var painted = !!own && own !== inherited.colour;
      paintOf.set(el, painted ? { colour: own, counted: false } : inherited);
      if (cs.display === "none" || cs.visibility === "hidden") continue;
      var r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      if (painted) {
        var a = inViewportArea(r);
        if (a > 0) {
          out.viewportFills[own] = (out.viewportFills[own] || 0) + a;
          paintOf.get(el).counted = true;
          // What this fill covers is no longer the ancestor's colour on screen.
          if (inherited.counted) out.viewportFills[inherited.colour] -= a;
        }
      }
      var bw = parseFloat(cs.borderTopWidth) || 0, bc = rgba(cs.borderTopColor);
      var bordered = bw > 0 && cs.borderTopStyle !== "none" && bc && bc[3] >= 0.5;
      var shadowed = (cs.boxShadow && cs.boxShadow !== "none") || /drop-shadow\(/.test(cs.filter || "");
      if ((painted || bordered || shadowed) && Math.min(r.width, r.height) >= 8) {
        var corners = {};
        radiiOf(cs, r, corners).forEach(function (rk) {
          if (!out.radii[rk]) out.radii[rk] = { count: 0, selector: selectorOf(el), ref: refOf(el), corner: corners[rk] };
          out.radii[rk].count++;
        });
      }
      // Vertical gaps between stacked, in-flow siblings: the spacing rhythm.
      if (el.children.length >= 2 && pairs < 3000 && cs.display !== "inline") {
        var prev = null;
        for (var k = 0; k < el.children.length; k++) {
          var kid = el.children[k];
          var kcs = getComputedStyle(kid);
          if (kcs.display === "none" || kcs.position === "absolute" || kcs.position === "fixed" || kcs.float !== "none") continue;
          var kr = kid.getBoundingClientRect();
          if (kr.height <= 0 || kr.width <= 0) continue;
          if (prev && kr.top >= prev.bottom - 0.5 && kr.left < prev.right && kr.right > prev.left) {
            var gap = Math.round(kr.top - prev.bottom);
            if (gap >= 1 && gap <= 160) { out.gaps[gap] = (out.gaps[gap] || 0) + 1; pairs++; }
          }
          prev = kr;
        }
      }
      if (el.matches(CONTROL) && !el.matches(":disabled") && !ariaHidden(el) && !screenReaderOnly(el)) {
        var padX = parseFloat(cs.paddingLeft) || 0;
        var styled = el.tagName !== "A" || ((painted || bordered) && padX >= 6);
        if (styled) {
          var sig = [painted ? own : "none", hex(rgba(cs.color) || [0, 0, 0, 1]), radiiOf(cs, r).join(" "),
            bordered ? Math.round(bw) + " " + hex(bc) : "no border", parseFloat(cs.fontSize), cs.fontWeight,
            Math.round(r.height / 4) * 4, cs.textTransform].join("|");
          if (!out.controls[sig]) out.controls[sig] = { count: 0, selector: selectorOf(el), text: sample(el.textContent || el.value || "") };
          out.controls[sig].count++;
        }
      }
    }
    var range = document.createRange();
    textElements().forEach(function (el) {
      if (!visible(el) || ariaHidden(el) || screenReaderOnly(el) || textOutOfBox(el)) return;
      var cs = getComputedStyle(el);
      var text = ownText(el);
      if (!text) return;
      var b = el.getBoundingClientRect();
      if (b.top + sy < vh && b.bottom + sy > 0) out.elements++;
      for (var c = el.firstChild; c; c = c.nextSibling) {
        if (c.nodeType !== 3 || !/\S/.test(c.nodeValue)) continue;
        range.selectNodeContents(c);
        var rects = range.getClientRects();
        for (var j = 0; j < rects.length; j++) out.textArea += inViewportArea(rects[j]);
      }
      if (/^(P|LI|DD|BLOCKQUOTE)$/.test(el.tagName) && text.length >= 80 && out.lines.length < 80) {
        var cpl = charsPerLine(el, cs);
        if (cpl > 0) out.lines.push(Math.min(cpl, text.length));
      }
    });
    document.querySelectorAll("img, video, canvas, svg").forEach(function (m) {
      if (m.tagName.toLowerCase() === "svg" && m.parentElement && m.parentElement.closest("svg")) return; // nested svg
      var b = m.getBoundingClientRect();
      if (b.width >= 24 && b.height >= 24 && b.top + sy < vh && b.bottom + sy > 0 && visible(m)) out.elements++;
    });
    out.textArea = Math.round(out.textArea);
    Object.keys(out.viewportFills).forEach(function (k) {
      var v = Math.round(out.viewportFills[k]);
      if (v > 0) out.viewportFills[k] = v; else delete out.viewportFills[k];
    });
    return out;
  }

  function atelierMeasure() {
    window.__atelierRefs = [];
    var vw = document.documentElement.clientWidth, vh = window.innerHeight;
    var scrollX = window.scrollX, scrollY = window.scrollY;
    var docEl = document.scrollingElement || document.documentElement;
    var result = {
      viewport: { width: vw, height: vh, dpr: window.devicePixelRatio },
      document: {
        lang: document.documentElement.getAttribute("lang") || "",
        title: document.title || "",
        height: docEl.scrollHeight,
        iframes: document.querySelectorAll("iframe").length,
      },
      text: [], unmeasurable: [], placeholders: [], fills: [], borders: [], shadows: [], otherShadows: [],
      gradients: [], glass: 0, animated: 0, uppercaseTracked: 0, textElements: 0,
      longMeasure: [], hiddenText: [], targets: [], names: [], images: [],
      cardRows: [], nestedCards: 0, headings: [], overflow: null, fonts: {}, clipped: [], overlays: [],
      firstViewport: { largest: null, actions: 0, mediaShare: 0, centred: false },
    };

    var groups = Object.create(null);
    textElements().forEach(function (el) {
      var cs = getComputedStyle(el);
      var text = ownText(el);
      if (!text) return;
      if (ariaHidden(el)) return;
      if (!visible(el)) {
        if (text.length >= 20 && el.getClientRects().length > 0 && cs.display !== "contents" && !el.closest("[hidden], dialog:not([open]), details:not([open]), [role=menu], [role=dialog], [role=tooltip], nav")) {
          result.hiddenText.push({ selector: selectorOf(el), text: sample(text) });
        }
        return;
      }
      if (screenReaderOnly(el) || textOutOfBox(el)) return;
      if (el.closest(":disabled, [aria-disabled=\"true\"]")) return; // inert controls are exempt from contrast
      result.textElements++;
      var px = parseFloat(cs.fontSize), weight = parseInt(cs.fontWeight, 10) || 400;
      var fg = rgba(cs.color) || [0, 0, 0, 1];
      var back = backdrop(el, fg);
      var family = firstFamily(cs.fontFamily);
      var fkey = family + "|" + px + "|" + weight;
      result.fonts[fkey] = (result.fonts[fkey] || 0) + text.length;
      var tr = el.getBoundingClientRect();
      if (tr.top + scrollY < vh) {
        var fv = result.firstViewport;
        if (!fv.largest || px > fv.largest.size) {
          fv.largest = { size: px, text: sample(text), selector: selectorOf(el) };
          fv.centred = cs.textAlign === "center" && Math.abs((tr.left + tr.right) / 2 - vw / 2) < vw * 0.05;
        }
      }
      if (cs.textTransform === "uppercase" || (text.length >= 3 && /[A-Z]/.test(text) && text === text.toUpperCase())) {
        if ((parseFloat(cs.letterSpacing) || 0) >= 0.04 * px) result.uppercaseTracked++;
      }
      if (/^(P|LI|DD|BLOCKQUOTE)$/.test(el.tagName) && text.length > 200) {
        var cpl = charsPerLine(el, cs);
        if (cpl > 0) result.longMeasure.push({ selector: selectorOf(el), chars: cpl });
      }
      if (el.scrollWidth > el.clientWidth + 1 && cs.overflowX !== "visible" && el.clientWidth > 0) {
        if (result.clipped.length < 40) result.clipped.push({ selector: selectorOf(el), text: sample(text), shown: el.clientWidth, needed: el.scrollWidth, ellipsis: cs.textOverflow === "ellipsis", title: !!(el.title || el.closest("[title]")) });
      }
      if (back.unmeasurable) {
        if (result.unmeasurable.length < 40) result.unmeasurable.push({ selector: selectorOf(el), text: sample(text), reason: back.unmeasurable });
        return;
      }
      var effective = back.fg;
      var large = isLarge(px, weight);
      var key = hex(effective) + "|" + hex(back.bg) + "|" + (large ? "L" : "N");
      var g = groups[key];
      if (!g) {
        g = groups[key] = {
          fg: hex(effective), bg: hex(back.bg), large: large, ratio: ratio(effective, back.bg),
          required: large ? 3 : 4.5, count: 0, chars: 0, selector: selectorOf(el), ref: refOf(el), text: sample(text), size: px, weight: weight,
        };
      }
      g.count++;
      g.chars += text.length;
    });
    Object.keys(groups).forEach(function (k) { result.text.push(groups[k]); });

    // Placeholders need 4.5:1 too.
    document.querySelectorAll("input[placeholder], textarea[placeholder]").forEach(function (el) {
      if (!visible(el) || !el.placeholder.trim()) return;
      var pc = rgba(getComputedStyle(el, "::placeholder").color);
      var back = pc ? backdrop(el, pc) : { unmeasurable: "no colour" };
      if (back.unmeasurable) return;
      var eff = back.fg;
      result.placeholders.push({ selector: selectorOf(el), fg: hex(eff), bg: hex(back.bg), ratio: ratio(eff, back.bg), required: 4.5 });
    });

    var all = document.body ? document.body.getElementsByTagName("*") : [];
    var fillMap = Object.create(null), borderMap = Object.create(null);
    var docH = Math.max(docEl.scrollHeight, vh);
    var wide = [];
    var painted = [document.documentElement, document.body].concat(Array.prototype.slice.call(all));
    for (var i = 0; i < painted.length; i++) {
      var el = painted[i];
      if (!el) continue;
      var cs = getComputedStyle(el);
      if (cs.display === "none") continue;
      var r = el.getBoundingClientRect();
      if (r.width <= 0 || r.height <= 0) continue;
      var area = Math.max(0, Math.min(r.right, vw) - Math.max(r.left, 0)) * r.height;
      var bgc = rgba(cs.backgroundColor);
      if (bgc && bgc[3] >= 0.95 && r.width >= 0.9 * vw && area > 0) wide.push([area, hex(bgc)]);
      if (bgc && bgc[3] >= 0.5 && area > 0) {
        var bk = hex(bgc);
        fillMap[bk] = fillMap[bk] || { colour: bk, area: 0, selector: selectorOf(el), ref: refOf(el) };
        fillMap[bk].area += area;
      }
      var bw = parseFloat(cs.borderTopWidth) || 0;
      var bc = rgba(cs.borderTopColor);
      if (bw > 0 && bc && bc[3] >= 0.5 && cs.borderTopStyle !== "none") {
        var bkk = hex(bc);
        borderMap[bkk] = borderMap[bkk] || { colour: bkk, length: 0, selector: selectorOf(el), ref: refOf(el) };
        borderMap[bkk].length += r.width;
      }
      if (cs.boxShadow && cs.boxShadow !== "none" && result.shadows.length < 200) {
        result.shadows.push({ selector: selectorOf(el), ref: refOf(el), value: cs.boxShadow, normalized: shadowColours(cs.boxShadow) });
      }
      // Shadows painted another way: drop-shadow() filters, and text-shadow where it is declared (not inherited).
      if (result.otherShadows.length < 200) {
        var drops = dropShadows(cs.filter || "");
        if (drops.length) {
          var dv = drops.join(", ");
          result.otherShadows.push({ kind: "drop-shadow", selector: selectorOf(el), ref: refOf(el), value: dv, normalized: shadowColours(dv) });
        }
        var ts = cs.textShadow;
        if (ts && ts !== "none" && !(el.parentElement && getComputedStyle(el.parentElement).textShadow === ts)) {
          result.otherShadows.push({ kind: "text-shadow", selector: selectorOf(el), ref: refOf(el), value: ts, normalized: shadowColours(ts) });
        }
      }
      if (/gradient\(/.test(cs.backgroundImage) && area > 0) {
        var stops = cs.backgroundImage.match(/(rgba?|oklch|oklab|lab|lch|hsla?|color)\([^)]*\)/g) || [];
        stops.forEach(function (stop) {
          var sc = rgba(stop);
          if (!sc || sc[3] < 0.5) return;
          var sk = hex(sc);
          fillMap[sk] = fillMap[sk] || { colour: sk, area: 0, selector: selectorOf(el), ref: refOf(el), gradient: true };
          fillMap[sk].area += area / stops.length;
        });
      }
      if (/gradient\(/.test(cs.backgroundImage) && r.width * r.height >= 0.15 * vw * vh) {
        result.gradients.push({ selector: selectorOf(el), area: Math.round((r.width * r.height) / (vw * vh) * 100) / 100 });
      }
      var bf = cs.backdropFilter || cs.webkitBackdropFilter || "";
      if (/blur\(/.test(bf)) result.glass++;
      if (cs.animationName && cs.animationName !== "none") result.animated++;
      if ((cs.position === "fixed" || cs.position === "sticky") && r.width * r.height >= 0.25 * vw * vh && r.top < vh && r.bottom > 0) {
        result.overlays.push({ selector: selectorOf(el), position: cs.position, share: Math.round((r.width * r.height) / (vw * vh) * 100) / 100 });
      }
      if (/^(IMG|VIDEO|CANVAS|PICTURE)$/.test(el.tagName) || (cs.backgroundImage && /url\(/.test(cs.backgroundImage))) {
        var top = Math.max(r.top + scrollY, 0), bottom = Math.min(r.bottom + scrollY, vh);
        if (bottom > top && r.top + scrollY < vh) {
          var share = (bottom - top) * Math.max(0, Math.min(r.right, vw) - Math.max(r.left, 0)) / (vw * vh);
          result.firstViewport.mediaShare = Math.max(result.firstViewport.mediaShare, Math.round(share * 100) / 100);
        }
      }
      if (cardLike(el, cs)) {
        var anc = el.parentElement;
        for (var d = 0; anc && d < 6; d++, anc = anc.parentElement) {
          if (cardLike(anc, getComputedStyle(anc))) { result.nestedCards++; break; }
        }
      }
    }
    Object.keys(fillMap).forEach(function (k) { result.fills.push(fillMap[k]); });
    Object.keys(borderMap).forEach(function (k) { result.borders.push(borderMap[k]); });

    // The ground: what the page itself is painted with.
    // The deepest viewport-wide opaque fill close to the largest one (an #app wrapper over a white body wins).
    result.ground = "#ffffff";
    var maxWide = wide.reduce(function (m, w) { return Math.max(m, w[0]); }, 0);
    wide.forEach(function (w) { if (w[0] >= 0.8 * maxWide) result.ground = w[1]; });

    // Rows of three or more equal, card-like siblings.
    var parents = new Set();
    for (var p = 0; p < all.length; p++) if (all[p].children.length >= 3) parents.add(all[p]);
    parents.forEach(function (parent) {
      var kids = Array.prototype.filter.call(parent.children, function (k) { return visible(k); });
      if (kids.length < 3) return;
      var rects = kids.map(function (k) { return k.getBoundingClientRect(); });
      var rowTop = rects[0].top, inRow = rects.filter(function (r) { return Math.abs(r.top - rowTop) < 2; });
      if (inRow.length < 3) return;
      var w0 = inRow[0].width;
      if (w0 < 120 || !inRow.every(function (r) { return Math.abs(r.width - w0) < 3; })) return;
      var cards = kids.slice(0, inRow.length).filter(function (k) { return cardLike(k, getComputedStyle(k)); }).length;
      if (cards === inRow.length) result.cardRows.push({ selector: selectorOf(parent), perRow: inRow.length, items: kids.length });
    });

    // Targets, names, images.
    document.querySelectorAll(INTERACTIVE).forEach(function (el) {
      if (!visible(el) || ariaHidden(el) || screenReaderOnly(el)) return;
      var n = accessibleName(el);
      if (!n.name.trim() || n.how === "placeholder only") {
        result.names.push({ selector: selectorOf(el), how: n.how, tag: el.tagName.toLowerCase() });
      }
      if (inlineInText(el)) return;
      var r = el.getBoundingClientRect();
      var type = (el.getAttribute("type") || "").toLowerCase();
      if ((type === "checkbox" || type === "radio") && el.labels && el.labels.length) {
        r = el.labels[0].getBoundingClientRect();
      }
      if (r.top + scrollY < vh && /^(A|BUTTON)$/.test(el.tagName)) result.firstViewport.actions++;
      result.targets.push({ selector: selectorOf(el), x: r.left + scrollX, y: r.top + scrollY, w: Math.round(r.width * 10) / 10, h: Math.round(r.height * 10) / 10 });
    });
    document.querySelectorAll("img").forEach(function (img) {
      if (!visible(img) || ariaHidden(img)) return;
      var r = img.getBoundingClientRect();
      var issue = null;
      if (!img.hasAttribute("alt")) issue = "missing alt";
      else if (img.complete && img.naturalWidth === 0) issue = "broken";
      else if (img.naturalWidth > 0 && !/\.svg(\?|$)/i.test(img.currentSrc || img.src) && r.width * window.devicePixelRatio > img.naturalWidth * 1.5) issue = "upscaled " + img.naturalWidth + "px to " + Math.round(r.width * window.devicePixelRatio) + "px";
      if (issue) result.images.push({ selector: selectorOf(img), issue: issue, src: (img.currentSrc || img.src || "").split("/").pop().slice(0, 60) });
    });

    document.querySelectorAll("h1, h2, h3, h4, h5, h6").forEach(function (h) {
      if (!visible(h) && !screenReaderOnly(h)) return;
      result.headings.push({ level: +h.tagName[1], text: sample(h.textContent || "") });
    });

    // Horizontal overflow, with the outermost elements that cause it.
    if (docEl.scrollWidth > vw + 1) {
      var culprits = [];
      for (var q = 0; q < all.length && culprits.length < 200; q++) {
        var e = all[q], rr = e.getBoundingClientRect();
        if (rr.width <= 0 || rr.right <= vw + 1) continue; // only rightward overflow scrolls the page
        var cs2 = getComputedStyle(e);
        if (cs2.position === "fixed" || cs2.display === "none") continue;
        var clipped = false;
        for (var a2 = e.parentElement; a2 && a2 !== document.body && a2 !== document.documentElement; a2 = a2.parentElement) {
          var ox = getComputedStyle(a2).overflowX;
          if (ox !== "visible") { clipped = true; break; }
        }
        if (!clipped) culprits.push(e);
      }
      var outer = culprits.filter(function (c) { return culprits.indexOf(c.parentElement) === -1; });
      result.overflow = {
        scrollWidth: docEl.scrollWidth,
        culprits: outer.slice(0, 5).map(function (c) { var b = c.getBoundingClientRect(); return { selector: selectorOf(c), left: Math.round(b.left), right: Math.round(b.right) }; }),
      };
    }

    // A failure here must never cost the page its contrast, focus and other checks.
    try { result.anatomy = anatomy(vw, vh); } catch (e) { result.anatomy = null; result.anatomyError = String(e && e.message || e).slice(0, 160); }
    result.tokens = tokens();
    result.webfonts = [];
    if (document.fonts) {
      document.fonts.forEach(function (f) {
        if (f.status === "loaded") {
          var fam = f.family.replace(/^["']|["']$/g, "");
          if (result.webfonts.indexOf(fam) === -1) result.webfonts.push(fam);
        }
      });
    }
    result.reorders = readingOrder();
    return result;
  }

  var FOCUSABLE = INTERACTIVE;
  /** A stop Tab lands on: focusable, not disabled (itself or by its fieldset), not taken out with tabindex="-1", not inert. */
  function tabStop(el) {
    return el.matches(FOCUSABLE) && !el.matches(":disabled") && el.getAttribute("tabindex") !== "-1" && !el.closest("[inert]");
  }

  /**
   * Reading order against what is seen. Only flex and grid containers that can reorder (a reversed direction, an
   * `order`, an explicit grid placement or dense packing) are looked at, and only their own children: elsewhere the
   * DOM order is the visual order by construction, and comparing whole-page positions would flag every sidebar.
   * A child counts when it holds text or something focusable. The visual order is read by XY-cut (xyOrder). Keyboard
   * focus and screen readers follow the DOM order.
   */
  /**
   * The order boxes are read in, by recursive XY-cut (as in document layout analysis): split where a horizontal gap
   * runs across every box (rows, top first), otherwise where a vertical gap does (columns, in the line's direction).
   * A two-column block is read column by column, not row by row across both. Boxes that overlap with no gap keep
   * their source order.
   */
  function xyOrder(items, rtl) {
    if (items.length <= 1) return items.slice();
    var byTop = items.slice().sort(function (a, b) { return a.r.top - b.r.top || a.dom - b.dom; });
    var bottom = byTop[0].r.bottom, i;
    for (i = 1; i < byTop.length; i++) {
      if (byTop[i].r.top >= bottom - 1) return xyOrder(byTop.slice(0, i), rtl).concat(xyOrder(byTop.slice(i), rtl));
      bottom = Math.max(bottom, byTop[i].r.bottom);
    }
    var byLine = items.slice().sort(function (a, b) { return (rtl ? b.r.right - a.r.right : a.r.left - b.r.left) || a.dom - b.dom; });
    var edge = rtl ? byLine[0].r.left : byLine[0].r.right;
    for (i = 1; i < byLine.length; i++) {
      if (rtl ? byLine[i].r.right <= edge + 1 : byLine[i].r.left >= edge - 1) return xyOrder(byLine.slice(0, i), rtl).concat(xyOrder(byLine.slice(i), rtl));
      edge = rtl ? Math.min(edge, byLine[i].r.left) : Math.max(edge, byLine[i].r.right);
    }
    return items.slice().sort(function (a, b) { return a.dom - b.dom; });
  }

  function readingOrder() {
    var out = [];
    var root = document.body || document.documentElement;
    var all = root.querySelectorAll("*");
    for (var i = 0; i < all.length && out.length < 20; i++) {
      var el = all[i], cs = getComputedStyle(el);
      var flex = /flex/.test(cs.display), grid = /grid/.test(cs.display);
      if ((!flex && !grid) || !visible(el)) continue;  // an aria-hidden container leaves no children below
      // Whether this container can reorder at all is decided from computed styles alone; the costly part (each
      // child's text and focusable descendants) runs only for the few that can.
      var why = flex && /reverse/.test(cs.flexDirection) ? "flex-direction: " + cs.flexDirection
        : grid && /dense/.test(cs.gridAutoFlow) ? "grid-auto-flow: dense" : "";
      var placed = [];
      for (var k = el.firstElementChild; k; k = k.nextElementSibling) {
        var ks = getComputedStyle(k);
        if (ks.display === "none" || ks.position === "absolute" || ks.position === "fixed") continue;
        placed.push({ el: k, cs: ks });
        if (!why && ks.order !== "0") why = "order";
        else if (!why && grid && (ks.gridRowStart !== "auto" || ks.gridColumnStart !== "auto")) why = "grid placement";
      }
      if (!why || placed.length < 2) continue;
      var kids = [];
      placed.forEach(function (c) {
        if (!visible(c.el) || ariaHidden(c.el)) return;
        var text = (c.el.innerText || "").replace(/\s+/g, " ").trim();
        var focusables = [c.el].concat(Array.prototype.slice.call(c.el.querySelectorAll(FOCUSABLE))).filter(tabStop).length;
        kids.push({ el: c.el, cs: c.cs, r: c.el.getBoundingClientRect(), text: text, focusables: focusables, dom: kids.length });
      });
      if (kids.length < 2) continue;
      var seen = xyOrder(kids, cs.direction === "rtl");
      var content = function (c) { return c.text || c.focusables; };
      var domOrder = kids.filter(content), seenOrder = seen.filter(content);
      var moved = seenOrder.filter(function (c, idx) { return domOrder[idx] !== c; });
      if (!moved.length) continue;
      // Tab goes against what is seen only when the children holding something focusable change their own order.
      var tabbed = function (c) { return c.focusables > 0; };
      var domTab = kids.filter(tabbed), seenTab = seen.filter(tabbed);
      var tabMoved = seenTab.filter(function (c, idx) { return domTab[idx] !== c; });
      out.push({ selector: selectorOf(el), ref: refOf(el), why: why, children: kids.length, moved: moved.length,
                 focusables: tabMoved.reduce(function (n, c) { return n + c.focusables; }, 0),
                 item: sample(moved[0].text || moved[0].el.tagName.toLowerCase()),
                 seenAt: seenOrder.indexOf(moved[0]) + 1, readAt: domOrder.indexOf(moved[0]) + 1 });
    }
    return out;
  }

  /** A control's look, for telling a primary action from the others: fill, text colour, border, weight, height. */
  function lookOf(el) {
    var cs = getComputedStyle(el), r = el.getBoundingClientRect();
    var fill = rgba(cs.backgroundColor) || [0, 0, 0, 0];
    var bw = parseFloat(cs.borderTopWidth) || 0, bc = rgba(cs.borderTopColor) || [0, 0, 0, 0];
    return [fill[3] > 0.1 ? hex(fill) : "none", hex(rgba(cs.color) || [0, 0, 0, 1]),
            bw > 0 && bc[3] > 0 ? Math.round(bw) + " " + hex(bc) : "no border", cs.fontWeight, Math.round(r.height / 4) * 4].join("|");
  }

  /**
   * Facts about the primary action the composition declared (`capture --primary SELECTOR`): found, shown, inside the
   * first view, not covered by something painted over it, and how many other controls in the first view look the same.
   */
  function atelierPrimary(selector) {
    var els;
    try { els = document.querySelectorAll(selector); } catch (e) { return { error: "not a valid selector" }; }
    var el = Array.prototype.find.call(els, visible);
    if (!el) return { found: els.length, visible: false };
    var r = el.getBoundingClientRect(), vh = window.innerHeight, vw = document.documentElement.clientWidth;
    var out = { found: els.length, visible: true, selector: selectorOf(el), ref: refOf(el), top: Math.round(r.top + window.scrollY),
                height: Math.round(r.height), viewport: vh, text: sample(el.innerText || el.value || el.getAttribute("aria-label") || ""),
                inFirstView: r.top + window.scrollY < vh && r.bottom + window.scrollY > 0, covered: null, alike: [] };
    if (out.inFirstView && r.top >= 0 && r.top < vh) {
      var x = Math.min(vw - 1, Math.max(0, r.left + r.width / 2)), y = Math.min(vh - 1, Math.max(0, r.top + r.height / 2));
      var top = document.elementFromPoint(x, y);
      if (top && top !== el && !el.contains(top) && !top.contains(el)) out.covered = selectorOf(top);
    }
    var look = lookOf(el);
    document.querySelectorAll(CONTROL).forEach(function (c) {
      if (c === el || el.contains(c) || c.contains(el) || !visible(c) || ariaHidden(c)) return;
      var cr = c.getBoundingClientRect();
      if (cr.top + window.scrollY >= vh || cr.bottom + window.scrollY <= 0) return;
      if (lookOf(c) === look && out.alike.length < 8) out.alike.push(sample(c.innerText || c.value || c.getAttribute("aria-label") || selectorOf(c)));
    });
    return out;
  }

  var FOCUS_PROPS = ["outlineStyle", "outlineWidth", "outlineColor", "boxShadow", "borderTopColor", "borderBottomColor",
    "borderBottomWidth", "backgroundColor", "color", "textDecorationLine", "textDecorationThickness"];
  var resting = new WeakMap();
  var order = new WeakMap();

  function styleOf(el) {
    var cs = getComputedStyle(el), o = {};
    FOCUS_PROPS.forEach(function (p) { o[p] = cs[p]; });
    ["::before", "::after"].forEach(function (ps) {
      var pcs = getComputedStyle(el, ps);
      o[ps] = pcs.content + "|" + pcs.opacity + "|" + pcs.backgroundColor + "|" + pcs.transform + "|" + pcs.width;
    });
    return o;
  }

  /** Elements that can carry a visually hidden control's focus style: its labels and next sibling. */
  function proxiesOf(el) {
    var out = [];
    if (el.labels) Array.prototype.forEach.call(el.labels, function (l) { out.push(l); });
    if (el.nextElementSibling) out.push(el.nextElementSibling);
    return out;
  }

  function atelierFocusSnapshot() {
    if (document.activeElement && document.activeElement.blur) document.activeElement.blur();
    var n = 0;
    document.querySelectorAll(INTERACTIVE).forEach(function (el) {
      resting.set(el, styleOf(el));
      proxiesOf(el).forEach(function (p) { if (!resting.has(p)) resting.set(p, styleOf(p)); });
      order.set(el, n);
      n++;
    });
    return n;
  }

  function diffStyle(el) {
    var before = resting.get(el);
    if (!before) return ["(not snapshotted)"];
    var now = styleOf(el);
    return Object.keys(now).filter(function (k) { return now[k] !== before[k]; });
  }

  function atelierFocusCheck() {
    var el = document.activeElement;
    if (!el || el === document.body || el === document.documentElement) return null;
    var changed = diffStyle(el);
    var fr = el.getBoundingClientRect();
    var onScreen = fr.right > 0 && fr.left < window.innerWidth && fr.bottom > 0 && fr.top < window.innerHeight;
    var shown = el.checkVisibility ? el.checkVisibility({ visibilityProperty: true }) : getComputedStyle(el).visibility !== "hidden";
    var res = { index: order.has(el) ? order.get(el) : -1, selector: selectorOf(el), tag: el.tagName.toLowerCase(), changed: changed, visible: shown && onScreen };
    // A visually hidden control (opacity 0 or 1px, e.g. a custom checkbox) shows focus on its label or sibling.
    var hiddenControl = (el.checkVisibility && !el.checkVisibility({ opacityProperty: true })) || fr.width <= 1 || fr.height <= 1;
    if (hiddenControl) {
      res.hiddenControl = true;
      res.changed = []; // its own outline is invisible; only the label or sibling can show focus
      proxiesOf(el).forEach(function (p) {
        var pc = diffStyle(p);
        if (pc.length && pc[0] !== "(not snapshotted)" && visible(p)) { res.changed = res.changed.concat(pc); res.proxy = selectorOf(p); }
      });
      var pr = proxiesOf(el).filter(visible)[0];
      if (pr) {
        var r2 = pr.getBoundingClientRect();
        res.visible = r2.right > 0 && r2.left < window.innerWidth && r2.bottom > 0 && r2.top < window.innerHeight;
      }
    }
    var cs = getComputedStyle(el);
    var oc = rgba(cs.outlineColor);
    // A transparent outline is the forced-colours technique; the visible indicator is drawn another way.
    if (cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0 && el.parentElement && oc && oc[3] >= 0.5) {
      var back = backdrop(el.parentElement);
      if (!back.unmeasurable) res.outlineRatio = ratio(over(oc, back.bg), back.bg);
    }
    return res;
  }

  var ACCENTS = { a: "å", b: "ƀ", c: "ç", d: "ð", e: "é", g: "ĝ", h: "ĥ", i: "î", j: "ĵ", k: "ķ", l: "ļ", n: "ñ", o: "ö", r: "ŕ", s: "š", t: "ţ", u: "û", w: "ŵ", y: "ý", z: "ž",
    A: "Å", C: "Ç", E: "É", I: "Î", O: "Ö", S: "Š", U: "Û" };
  var FILLER = ["ļöŕéḿ", "îþšûḿ", "ðöļöŕ", "šîţ", "åḿéţ", "çöñšé", "ţéţûŕ"];

  /** Pseudo-localise visible text in place: accented, and about 40% longer (more for short labels). */
  function pseudo(t, seed) {
    var grow = Math.max(3, Math.round(t.trim().length * (t.trim().length <= 20 ? 0.6 : 0.35)));
    var extra = "", k = 0;
    while (extra.length < grow) extra += " " + FILLER[(k++ + seed) % FILLER.length];
    return t.replace(/[A-Za-z]/g, function (ch) { return ACCENTS[ch] || ch; }).replace(/(\s*)$/, extra + "$1");
  }

  function atelierPseudoLocalize() {
    var changed = 0;
    textElements().forEach(function (el) {
      if (!visible(el) || ariaHidden(el)) return;
      for (var c = el.firstChild; c; c = c.nextSibling) {
        if (c.nodeType !== 3 || !/\S/.test(c.nodeValue)) continue;
        c.nodeValue = pseudo(c.nodeValue, changed++);
      }
    });
    // Visible strings that live in attributes: placeholders and button-like input values.
    document.querySelectorAll("input[placeholder], textarea[placeholder]").forEach(function (el) {
      if (!visible(el) || !/\S/.test(el.placeholder)) return;
      el.setAttribute("placeholder", pseudo(el.placeholder, changed++));
    });
    document.querySelectorAll('input[type="submit"], input[type="button"], input[type="reset"]').forEach(function (el) {
      if (!visible(el)) return;
      var type = el.getAttribute("type").toLowerCase();
      var v = el.getAttribute("value") || (type === "reset" ? "Reset" : type === "submit" ? "Submit" : "");
      if (!/\S/.test(v)) return;
      el.value = pseudo(v, changed++);
    });
    return changed;
  }

  // ---- user adaptations: the page as its readers set it (text spacing, text size, contrast themes) ----------------

  function pinned(el) {
    for (; el && el.nodeType === 1; el = el.parentElement) {
      var p = getComputedStyle(el).position;
      if (p === "fixed" || p === "sticky") return true;
    }
    return false;
  }

  function lineRects(el) {
    var out = [], range = document.createRange();
    for (var c = el.firstChild; c; c = c.nextSibling) {
      if (c.nodeType !== 3 || !/\S/.test(c.nodeValue)) continue;
      range.selectNodeContents(c);
      var rs = range.getClientRects();
      for (var i = 0; i < rs.length; i++) if (rs[i].width > 1 && rs[i].height > 1) out.push(rs[i]);
    }
    return out;
  }

  /**
   * Text a reader cannot read in full: cut off by an ancestor that hides overflow (a scroll container is fine, the
   * reader can scroll), or overlapping other text. Plus each text element's size, so a second call after the reader's
   * setting changed can say which text grew. The text elements are kept from the first call, so both calls see the
   * same elements in the same order; call atelierAdaptProbe(true) to start a new list.
   */
  function atelierAdaptProbe(fresh) {
    restore = null;
    if (fresh || !window.__atelierLeaves) {
      window.__atelierLeaves = textElements().filter(function (el) {
        return visible(el) && !ariaHidden(el) && !screenReaderOnly(el) && !textOutOfBox(el);
      });
    }
    var leaves = window.__atelierLeaves;
    var out = { sizes: [], chars: [], cut: [], overlaps: [], overflow: null };
    var lines = [];
    leaves.forEach(function (el, i) {
      var text = ownText(el);
      out.chars.push(text.length);
      out.sizes.push(el.isConnected ? parseFloat(getComputedStyle(el).fontSize) || 0 : 0);
      if (!el.isConnected || !visible(el)) return;
      var rects = lineRects(el);
      if (!rects.length) return;
      // Per axis, the nearest ancestor that clips: text past its padding box is lost to the reader. A scroll container
      // keeps that axis reachable, so the axis is settled there. Every clipping ancestor also trims what the reader sees.
      var view = { left: -Infinity, top: -Infinity, right: Infinity, bottom: Infinity }, doneX = false, doneY = false, worst = null;
      for (var a = el, depth = 0; a && a !== document.body && depth < 10; a = a.parentElement, depth++) {
        var cs = getComputedStyle(a);
        if (cs.overflowX === "visible" && cs.overflowY === "visible") continue;
        var b = a.getBoundingClientRect();
        var left = b.left + a.clientLeft, top = b.top + a.clientTop, right = left + a.clientWidth, bottom = top + a.clientHeight;
        view = { left: Math.max(view.left, left), top: Math.max(view.top, top), right: Math.min(view.right, right), bottom: Math.min(view.bottom, bottom) };
        var hx = !doneX && cs.overflowX !== "visible", hy = !doneY && cs.overflowY !== "visible";
        if (hx) doneX = true;
        if (hy) doneY = true;
        hx = hx && (cs.overflowX === "hidden" || cs.overflowX === "clip"); // scroll or auto: a scroll away
        hy = hy && (cs.overflowY === "hidden" || cs.overflowY === "clip");
        var lost = 0;
        rects.forEach(function (r) {
          if (hy) lost = Math.max(lost, r.bottom - bottom, top - r.top);
          if (hx) lost = Math.max(lost, r.right - right, left - r.left);
        });
        if (lost > 2 && (!worst || lost > worst.lost)) worst = { lost: lost, a: a, cs: cs };
      }
      if (worst && out.cut.length < 40) {
        out.cut.push({ i: i, selector: selectorOf(el), text: sample(text), lost: Math.round(worst.lost), by: worst.a === el ? "itself" : selectorOf(worst.a),
                       ellipsis: worst.cs.textOverflow === "ellipsis" || (worst.cs.webkitLineClamp && worst.cs.webkitLineClamp !== "none") });
      }
      if (!pinned(el)) rects.forEach(function (r) {
        var l = { i: i, top: Math.max(r.top, view.top), bottom: Math.min(r.bottom, view.bottom), left: Math.max(r.left, view.left), right: Math.min(r.right, view.right),
                  sy: window.scrollY, sx: window.scrollX };
        if (l.bottom - l.top > 1 && l.right - l.left > 1) lines.push(l); // only what the reader can see can overlap
      });
    });
    // Lines of different elements that cross: a sweep down the page, so only lines that share height are compared.
    lines.sort(function (p, q) { return p.top - q.top; });
    var seen = Object.create(null);
    for (var x = 0; x < lines.length && out.overlaps.length < 40; x++) {
      var p = lines[x];
      for (var y = x + 1; y < lines.length && lines[y].top < p.bottom; y++) {
        var q = lines[y];
        if (q.i === p.i) continue;
        var w = Math.min(p.right, q.right) - Math.max(p.left, q.left);
        var h = Math.min(p.bottom, q.bottom) - Math.max(p.top, q.top);
        if (w <= 2 || h < 0.25 * Math.min(p.bottom - p.top, q.bottom - q.top)) continue;
        var A = leaves[p.i], B = leaves[q.i];
        if (A.contains(B) || B.contains(A)) continue;
        var cx = (Math.max(p.left, q.left) + Math.min(p.right, q.right)) / 2 + p.sx;
        var cy = (Math.max(p.top, q.top) + Math.min(p.bottom, q.bottom)) / 2 + p.sy;
        if (!seenTogether(A, B, cx, cy)) continue;
        var key = Math.min(p.i, q.i) + "|" + Math.max(p.i, q.i);
        if (seen[key]) continue;
        seen[key] = true;
        out.overlaps.push({ ia: Math.min(p.i, q.i), ib: Math.max(p.i, q.i), a: selectorOf(A), b: selectorOf(B), aText: sample(ownText(A)), bText: sample(ownText(B)) });
        if (out.overlaps.length >= 40) break;
      }
    }
    var de = document.documentElement;
    if (de.scrollWidth > window.innerWidth + 1) out.overflow = { scrollWidth: de.scrollWidth };
    if (restore) window.scrollTo(restore[0], restore[1]);
    return out;
  }

  var restore = null;

  /**
   * Whether WCAG's spacing took on each text element: at least 0.12em letters, 0.16em words, 1.5 lines, and 2em after
   * each paragraph. An author's
   * !important in a style attribute (or a cascade layer) outranks the test sheet. In a style attribute the reader cannot
   * change it either, so it is named; the rest is counted as not tested.
   */
  function atelierSpacingHeld() {
    var out = { held: 0, inline: [] };
    var els = new Set(window.__atelierLeaves || []);
    document.querySelectorAll("p").forEach(function (p) { els.add(p); }); // a paragraph of links is no leaf, yet has a margin
    els.forEach(function (el) {
      if (!el.isConnected || !visible(el)) return;
      var cs = getComputedStyle(el), fs = parseFloat(cs.fontSize) || 0;
      if (!fs) return;
      var ls = parseFloat(cs.letterSpacing) || 0, ws = parseFloat(cs.wordSpacing) || 0, lh = parseFloat(cs.lineHeight);
      var para = el.tagName !== "P" || parseFloat(cs.marginBottom) >= 2 * fs - 0.5;
      if (para && ls >= 0.12 * fs - 0.5 && ws >= 0.16 * fs - 0.5 && lh >= 1.5 * fs - 0.5) return;
      var inline = ["line-height", "letter-spacing", "word-spacing", "margin-bottom", "margin-block-end"].some(function (p) { return el.style.getPropertyPriority(p) === "important"; });
      if (!inline) out.held++;
      else if (out.inline.length < 40) out.inline.push({ selector: selectorOf(el), text: sample(ownText(el)) });
    });
    return out;
  }

  /**
   * Whether a reader sees both texts where their lines cross: what paints at that point, top first, must reach both
   * with nothing opaque between them. A card stacked over another hides the one below; that is not text on text.
   */
  function seenTogether(A, B, x, y) {
    if (!restore) restore = [window.scrollX, window.scrollY];
    window.scrollTo(Math.max(0, x - window.innerWidth / 2), Math.max(0, y - window.innerHeight / 2));
    var stack = document.elementsFromPoint(x - window.scrollX, y - window.scrollY);
    var ia = -1, ib = -1;
    for (var k = 0; k < stack.length; k++) {
      if (ia < 0 && (stack[k] === A || A.contains(stack[k]))) ia = k;
      if (ib < 0 && (stack[k] === B || B.contains(stack[k]))) ib = k;
    }
    // The stack leaves out pointer-events: none. Such text is still painted: without the stack, report the overlap.
    if ((ia < 0 && getComputedStyle(A).pointerEvents === "none") || (ib < 0 && getComputedStyle(B).pointerEvents === "none")) return true;
    if (ia < 0 || ib < 0) return false; // one of them is not painted there at all
    var low = ia > ib ? A : B;
    for (var j = Math.min(ia, ib); j < Math.max(ia, ib); j++) {
      var e = stack[j];
      if (e.contains(low)) continue; // an ancestor of the lower text paints behind it
      var bg = rgba(getComputedStyle(e).backgroundColor);
      if ((bg && bg[3] >= 0.9) || /^(IMG|VIDEO|CANVAS|IFRAME)$/.test(e.tagName)) return false;
    }
    return true;
  }

  // Links are left out: a contrast theme colours them with its own link colour, so a link keeps its affordance.
  var CONTROLS = 'button, [role="button"]:not(a), [role="tab"], [role="switch"], select, textarea, ' +
    'input:not([type="hidden"]):not([type="checkbox"]):not([type="radio"]):not([type="range"]):not([type="color"])';

  function edged(cs) {
    var sides = ["Top", "Right", "Bottom", "Left"];
    for (var i = 0; i < sides.length; i++) {
      var c = rgba(cs["border" + sides[i] + "Color"]);
      if (parseFloat(cs["border" + sides[i] + "Width"]) > 0 && cs["border" + sides[i] + "Style"] !== "none" && c && c[3] > 0) return true;
    }
    var o = rgba(cs.outlineColor);
    return cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) > 0 && !!o && o[3] > 0;
  }

  function filled(el, canvasColour) {
    // A fill that differs from what lies behind the control: its own boundary in the author's colours.
    var own = backdrop(el, null, canvasColour), behind = el.parentElement ? backdrop(el.parentElement, null, canvasColour) : { bg: canvasColour || [255, 255, 255, 1] };
    if (own.unmeasurable || behind.unmeasurable) return false;
    return ratio(own.bg, behind.bg) >= 1.1;
  }

  function paintOf(svg) {
    var shape = svg.querySelector("path, circle, rect, polygon, ellipse, line, polyline, use, text");
    if (!shape) return null;
    var cs = getComputedStyle(shape);
    var c = cs.fill && cs.fill !== "none" ? rgba(cs.fill) : rgba(cs.stroke);
    return c && c[3] > 0 ? c : null;
  }

  /** Before a contrast theme: which controls show a boundary, and how (a fill or shadow, or a border). */
  function atelierForcedSnapshot() {
    var controls = [], icons = [];
    document.querySelectorAll(CONTROLS).forEach(function (el) {
      if (!visible(el) || ariaHidden(el)) return;
      var cs = getComputedStyle(el);
      var shadow = cs.boxShadow && cs.boxShadow !== "none";
      var fill = filled(el);
      if (fill || shadow || edged(cs)) controls.push(el);
    });
    document.querySelectorAll("svg").forEach(function (svg) {
      // An icon inside a control is often aria-hidden and still the only thing a sighted reader sees there; an aria-hidden
      // graphic elsewhere is decoration, and losing it loses nothing.
      if (svg.ownerSVGElement || !visible(svg)) return;
      if (ariaHidden(svg) && !svg.closest('a, button, [role="button"], [role="tab"], [role="switch"], label')) return;
      var r = svg.getBoundingClientRect();
      if (Math.max(r.width, r.height) < 8 || Math.min(r.width, r.height) < 4 || r.width > 128 || r.height > 128) return; // icons, not illustrations
      if (paintOf(svg)) icons.push(svg);
    });
    window.__atelierForced = { controls: controls, icons: icons };
    return { controls: controls.length, icons: icons.length };
  }

  /** In a contrast theme (forced colours): controls left with no boundary, and icons that kept a colour the theme cannot see. */
  function atelierForcedCheck() {
    var snap = window.__atelierForced || { controls: [], icons: [] };
    var out = { active: matchMedia("(forced-colors: active)").matches, boundaries: [], icons: [], canvas: null };
    var canvasColour = systemCanvas();
    out.canvas = hex(canvasColour);
    snap.controls.forEach(function (el) {
      if (!el.isConnected || !visible(el) || out.boundaries.length >= 40) return;
      var cs = getComputedStyle(el);
      if (edged(cs) || filled(el, canvasColour)) return;
      out.boundaries.push({ selector: selectorOf(el), tag: el.tagName.toLowerCase(), text: sample(el.textContent || el.value || el.getAttribute("aria-label") || "") });
    });
    snap.icons.forEach(function (svg) {
      if (!svg.isConnected || !visible(svg) || out.icons.length >= 40) return;
      var c = paintOf(svg), behind = backdrop(svg, null, canvasColour);
      if (!c || behind.unmeasurable) return;
      var seen = over(c, behind.bg);
      var r = ratio(seen, behind.bg);
      if (r < 3) out.icons.push({ selector: selectorOf(svg), colour: hex(seen), bg: hex(behind.bg), ratio: r,
                                  label: sample(svg.getAttribute("aria-label") || (svg.closest("button, a") || {}).textContent || "") });
    });
    return out;
  }

  // ---------------------------------------------------------------------------------------------------------------
  // Try-on: a proposed direction painted onto the live page before anything is built. A simulation for choosing a
  // direction, never evidence about the build: atelier.py decides every value; these two functions only read the page
  // and apply what they are given, as inline !important styles (which beat the page's own rules) and one constructed
  // stylesheet for pseudo-elements.
  // ---------------------------------------------------------------------------------------------------------------

  var TRYON_COLOUR_PROPS = ["color", "background-color", "border-top-color", "border-right-color", "border-bottom-color",
    "border-left-color", "outline-color", "text-decoration-color", "caret-color"];
  var TRYON_SVG_PROPS = ["fill", "stroke"];
  var TRYON_CORNERS = ["border-top-left-radius", "border-top-right-radius", "border-bottom-right-radius", "border-bottom-left-radius"];
  var COLOUR_FN = /(rgba?|oklch|oklab|lab|lch|hsla?|color)\([^)]*\)/g;

  /** Every element, inside open shadow roots too, with the roots met and the frames that cannot be reached. */
  function tryonElements() {
    var out = { els: [], roots: [document], frames: 0 };
    (function walk(root) {
      var all = root.querySelectorAll("*");
      for (var i = 0; i < all.length; i++) {
        var el = all[i];
        out.els.push(el);
        if (el.tagName === "IFRAME" || el.tagName === "FRAME") out.frames++;
        if (el.shadowRoot) { out.roots.push(el.shadowRoot); walk(el.shadowRoot); }
      }
    })(document);
    return out;
  }

  function rgbKey(c) { return c[0] + "," + c[1] + "," + c[2]; }

  function painted(el, cs) {
    var r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0 || cs.visibility === "hidden" || cs.display === "none") return 0;
    return r.width * r.height;
  }

  /**
   * What the page paints, for atelier.py to plan a try-on: each colour by how it is used (text by characters, fills by
   * area, borders by length, the rest counted), each font family by characters and its largest size, and what a
   * try-on cannot repaint (images, frames).
   */
  function atelierTryonScan() {
    var t = tryonElements();
    var vw = document.documentElement.clientWidth, vh = window.innerHeight;
    var colours = {}, families = {}, gradients = 0, pseudos = 0;
    // The first view as a 32 x 32 grid of points: imagery is the share of points some picture, video, canvas or
    // background image covers, counted once however many overlap.
    var GRID = 32, cells = new Array(GRID * GRID).fill(0), media_ = [];
    function add(c, kind, w) {
      if (!c || c[3] <= 0) return;
      var k = hex(c);
      var e = colours[k] || (colours[k] = { text: 0, fill: 0, border: 0, other: 0 });
      e[kind] += w;
    }
    t.els.forEach(function (el) {
      var cs = getComputedStyle(el);
      if (cs.display === "none") return;
      var area = painted(el, cs);
      var text = ownText(el).length;
      if (text) {
        add(rgba(cs.color), "text", text);
        var fam = firstFamily(cs.fontFamily), size = parseFloat(cs.fontSize) || 0;
        var f = families[fam] || (families[fam] = { chars: 0, maxSize: 0, headingChars: 0 });
        f.chars += text;
        f.maxSize = Math.max(f.maxSize, size);
        if (/^H[1-4]$/.test(el.tagName) || size >= 24) f.headingChars += text;
      }
      add(rgba(cs.backgroundColor), "fill", area);
      ["Top", "Right", "Bottom", "Left"].forEach(function (s) {
        var w = parseFloat(cs["border" + s + "Width"]) || 0;
        if (w > 0) add(rgba(cs["border" + s + "Color"]), "border", w * (s === "Top" || s === "Bottom" ? el.offsetWidth : el.offsetHeight));
      });
      if (el instanceof SVGElement) TRYON_SVG_PROPS.forEach(function (p) { add(rgba(cs.getPropertyValue(p)), "other", 1); });
      ["background-image", "box-shadow", "text-shadow"].forEach(function (p) {
        var v = cs.getPropertyValue(p);
        if (!v || v === "none" || v.indexOf("url(") !== -1) return;
        if (p === "background-image") gradients++;
        (v.match(COLOUR_FN) || []).forEach(function (c) { add(rgba(c), "other", 1); });
      });
      ["::before", "::after"].forEach(function (p) {
        var ps = getComputedStyle(el, p);
        if (!ps.content || ps.content === "none" || ps.content === "normal") return;
        pseudos++;
        add(rgba(ps.color), "other", 1);
        add(rgba(ps.backgroundColor), "other", 1);
      });
      // What a try-on leaves as it is: pictures, video, canvas and background images, by their share of the first view.
      var media = /^(IMG|VIDEO|CANVAS|PICTURE|IFRAME|OBJECT|EMBED)$/.test(el.tagName) || (el.tagName === "image" && el instanceof SVGElement)
        || (cs.backgroundImage && cs.backgroundImage.indexOf("url(") !== -1);
      if (media && area && +cs.opacity > 0) {
        var r = el.getBoundingClientRect(), hit = 0;
        for (var gy = 0; gy < GRID; gy++) for (var gx = 0; gx < GRID; gx++) {
          var x = (gx + 0.5) * vw / GRID, y = (gy + 0.5) * vh / GRID;
          if (x >= r.left && x < r.right && y >= r.top && y < r.bottom) { cells[gy * GRID + gx] = 1; hit++; }
        }
        if (hit) media_.push({ selector: selectorOf(el), share: hit / (GRID * GRID) });
      }
    });
    var covered = cells.reduce(function (a, b) { return a + b; }, 0);
    media_.sort(function (a, b) { return b.share - a.share; });
    return { colours: colours, families: families, imageShare: covered / (GRID * GRID), imagery: media_.slice(0, 3),
             gradients: gradients, pseudos: pseudos, frames: t.frames, shadowRoots: t.roots.length - 1 };
  }

  /** "rgba(r, g, b, a)" with the plan's colour for c, or null when the plan keeps c. */
  function remapped(plan, c) {
    if (!c || c[3] <= 0) return null;
    var to = plan.colours[hex(c)];
    if (!to) return null;
    var n = rgba(to);
    return "rgba(" + n[0] + ", " + n[1] + ", " + n[2] + ", " + c[3] + ")";
  }

  /**
   * Whether the surface right behind el is a colour the plan keeps (a status or brand fill no role owns). Text and
   * icons on such a surface keep their colour too: a pair the direction does not own stays a pair, so a white label on
   * a green button is not turned into the direction's ground on that green.
   */
  function onKeptSurface(plan, el) {
    for (var n = el; n && n.nodeType === 1; n = n.parentElement || (n.getRootNode && n.getRootNode().host) || null) {
      var c = rgba(getComputedStyle(n).backgroundColor);
      if (c && c[3] >= 0.5) return !plan.colours[hex(c)];
    }
    return false;
  }

  function remapList(plan, value, counts) {
    return value.replace(COLOUR_FN, function (fn) {
      var c = rgba(fn), to = remapped(plan, c);
      if (c && c[3] > 0) counts[to ? "mapped" : "kept"]++;
      return to || fn;
    });
  }

  function cornerTo(plan, value, el) {
    var px = parseFloat(value) || 0;
    if (px <= 0) return null;
    var r = el.getBoundingClientRect();
    var round = /%$/.test(value.split(" ")[0]) ? parseFloat(value) >= 50 : px >= Math.min(r.width, r.height) / 2 - 1;
    var allowed = plan.radii;
    if (round && allowed.indexOf("pill") !== -1) return null;
    var nums = allowed.filter(function (a) { return typeof a === "number"; });
    if (!nums.length) return "0px";
    if (round) return Math.max.apply(null, nums) + "px";
    var best = nums.reduce(function (b, a) { return Math.abs(a - px) < Math.abs(b - px) ? a : b; }, nums[0]);
    return best === px ? null : best + "px";
  }

  /**
   * Paint the plan onto the page: colours by the plan's map (alpha kept), faces by family, corners to the nearest
   * allowed radius, shadows removed when the direction has none. Transitions are switched off first so nothing is
   * caught halfway. Returns what was changed and what was left, for the coverage line of the try-on.
   */
  function atelierTryonApply(plan) {
    var t = tryonElements();
    var counts = { elements: 0, textMapped: 0, textKept: 0, fillMapped: 0, fillKept: 0, mapped: 0, kept: 0,
                   faces: 0, corners: 0, shadows: 0, pseudoRules: 0 };
    var still = "*, *::before, *::after { transition: none !important; }";
    var rules = [], seq = 0;
    // Read everything before painting anything. Once a parent is painted its children inherit the new colour and
    // face, which would read as colours the plan does not know, or map a second time.
    var reads = t.els.map(function (el) {
      var cs = getComputedStyle(el);
      if (cs.display === "none") return null;
      var r = { keep: onKeptSurface(plan, el), text: ownText(el).length, area: painted(el, cs), props: {}, svg: {},
                bg: cs.backgroundImage, shadows: {}, filter: cs.filter, family: firstFamily(cs.fontFamily),
                size: parseFloat(cs.fontSize) || 0, corners: {}, pseudo: [] };
      TRYON_COLOUR_PROPS.forEach(function (p) { r.props[p] = cs.getPropertyValue(p); });
      if (el instanceof SVGElement) TRYON_SVG_PROPS.forEach(function (p) { r.svg[p] = cs.getPropertyValue(p); });
      ["box-shadow", "text-shadow"].forEach(function (p) { r.shadows[p] = cs.getPropertyValue(p); });
      if (plan.radii) TRYON_CORNERS.forEach(function (p) { r.corners[p] = cornerTo(plan, cs.getPropertyValue(p), el); });
      ["::before", "::after"].concat(/^(INPUT|TEXTAREA)$/.test(el.tagName) ? ["::placeholder"] : []).forEach(function (p) {
        var ps = getComputedStyle(el, p);
        if (p !== "::placeholder" && (!ps.content || ps.content === "none" || ps.content === "normal")) return;
        var decl = [];
        ["color", "background-color", "border-top-color", "border-right-color", "border-bottom-color", "border-left-color"].forEach(function (prop) {
          var to = remapped(plan, rgba(ps.getPropertyValue(prop)));
          if (to) decl.push(prop + ": " + to + " !important");
        });
        if (decl.length) r.pseudo.push({ p: p, decl: decl });
      });
      return r;
    });
    t.els.forEach(function (el, idx) {
      var r = reads[idx];
      if (!r) return;
      var touched = false;
      var set = function (prop, value) { el.style.setProperty(prop, value, "important"); touched = true; };
      TRYON_COLOUR_PROPS.forEach(function (p) {
        var c = rgba(r.props[p]), to = p === "color" && r.keep ? null : remapped(plan, c);
        if (to) set(p, to);
        if (!c || c[3] <= 0) return;
        if (p === "color" && r.text) counts[to ? "textMapped" : "textKept"] += r.text;
        if (p === "background-color" && r.area) counts[to ? "fillMapped" : "fillKept"] += r.area;
        counts[to ? "mapped" : "kept"]++;
      });
      Object.keys(r.svg).forEach(function (p) {
        var c = rgba(r.svg[p]), to = r.keep ? null : remapped(plan, c);
        if (to) set(p, to);
        if (c && c[3] > 0) counts[to ? "mapped" : "kept"]++;
      });
      if (r.bg && r.bg !== "none" && r.bg.indexOf("url(") === -1) {
        var nb = remapList(plan, r.bg, counts);
        if (nb !== r.bg) set("background-image", nb);
      }
      Object.keys(r.shadows).forEach(function (p) {
        var v = r.shadows[p];
        if (!v || v === "none") return;
        if (plan.shadows === "none") { set(p, "none"); counts.shadows++; return; }
        var nv = remapList(plan, v, counts);
        if (nv !== v) set(p, nv);
      });
      if (plan.shadows === "none" && r.filter && r.filter.indexOf("drop-shadow(") !== -1) {
        set("filter", r.filter.replace(/drop-shadow\((?:[^()]|\([^()]*\))*\)/g, "").trim() || "none");
        counts.shadows++;
      }
      var face = plan.faces[r.family];
      if (face) {
        set("font-family", face.split && (/^H[1-4]$/.test(el.tagName) || r.size >= 24) ? face.split : face.to);
        if (r.text) counts.faces += r.text;
      }
      Object.keys(r.corners).forEach(function (p) {
        if (r.corners[p]) { set(p, r.corners[p]); counts.corners++; }
      });
      r.pseudo.forEach(function (ps) {
        if (!el.hasAttribute("data-atelier-tryon")) el.setAttribute("data-atelier-tryon", String(++seq));
        rules.push({ root: el.getRootNode(), css: '[data-atelier-tryon="' + el.getAttribute("data-atelier-tryon") + '"]' + ps.p + " { " + ps.decl.join("; ") + "; }" });
        counts.pseudoRules++;
      });
      if (touched) counts.elements++;
    });
    // A page that paints no background of its own shows the browser's canvas, which no element owns: give the root
    // the direction's ground, or a dark direction would be shown on white.
    var docBg = rgba(getComputedStyle(document.documentElement).backgroundColor);
    var bodyBg = document.body ? rgba(getComputedStyle(document.body).backgroundColor) : null;
    if (plan.canvas && !(docBg && docBg[3] > 0) && !(bodyBg && bodyBg[3] > 0)) {
      document.documentElement.style.setProperty("background-color", plan.canvas, "important");
      counts.canvas = true;
    }
    // One constructed sheet per root: a content security policy that refuses <style> cannot refuse it.
    t.roots.forEach(function (root) {
      try {
        var sheet = new CSSStyleSheet();
        sheet.replaceSync([still].concat(rules.filter(function (r) { return r.root === root; }).map(function (r) { return r.css; })).join("\n"));
        root.adoptedStyleSheets = (root.adoptedStyleSheets || []).concat([sheet]);
      } catch (e) { /* a root that takes no sheets keeps its pseudo-elements */ }
    });
    counts.shadowRoots = t.roots.length - 1;
    counts.frames = t.frames;
    return counts;
  }

  /** Whether each named family renders as itself, not a fallback: its width beside two different generic faces. */
  function atelierFaceAvailable(names) {
    var c = document.createElementNS("http://www.w3.org/1999/xhtml", "canvas").getContext("2d");
    var s = "mmmmmmmmmmlli WwQq 0123456789";
    var out = {};
    names.forEach(function (n) {
      var same = true;
      ["monospace", "serif"].forEach(function (g) {
        c.font = "72px " + g;
        var base = c.measureText(s).width;
        c.font = '72px "' + n.replace(/"/g, "") + '", ' + g;
        if (c.measureText(s).width !== base) same = false;
      });
      out[n] = !same;
    });
    return out;
  }

  window.atelierPrimary = atelierPrimary;
  window.atelierTryonScan = atelierTryonScan;
  window.atelierTryonApply = atelierTryonApply;
  window.atelierFaceAvailable = atelierFaceAvailable;
  window.atelierAdaptProbe = atelierAdaptProbe;
  window.atelierSpacingHeld = atelierSpacingHeld;
  window.atelierForcedSnapshot = atelierForcedSnapshot;
  window.atelierForcedCheck = atelierForcedCheck;
  window.atelierMeasure = atelierMeasure;
  window.atelierPseudoLocalize = atelierPseudoLocalize;
  window.atelierFocusSnapshot = atelierFocusSnapshot;
  window.atelierFocusCheck = atelierFocusCheck;
})();
