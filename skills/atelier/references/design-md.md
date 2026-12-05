# DESIGN.md: design memory

DESIGN.md keeps a project's design language consistent across pages, features and sessions. It records this project's decisions; it never imports a global style into an unrelated project.

## Before writing

1. Look for an existing `DESIGN.md` (repo root, `docs/`, or wherever the project keeps it) and any token files it points to.
2. If it exists, read it fully. Its decisions bind the work unless the user asked for a redesign. When the new direction conflicts with a recorded decision, follow the record, name the conflict and why it should change, and ask (unattended: record it in the report instead).
3. Other tools write this file too. If DESIGN.md exists, create or edit only one section headed exactly `## Atelier direction`. The section runs from that heading to the next `## ` heading or the end of file. If absent, append it at the end of the file. Leave every other line byte-for-byte unchanged: never reformat, reorder or "tidy" content outside it.
4. If no DESIGN.md exists, create one at the project root with a short title line and the section below.

## The section

Keep it compact enough to read in a minute; link to token files rather than copying every value. Record decisions and their reasons, not descriptions of the code.

```markdown
## Atelier direction

_Last updated: YYYY-MM-DD_

### Product identity
What it is, who uses it, surface types, intended feeling (from the product summary).

### Direction
Concept (one or two sentences). Personality, with the avoid list. Signature.

### References
Each reference and the principle taken from it.

### Typography
Families and their roles, source and licence. Scale (role → size / line height / weight / tracking). Numeral settings.

### Colour
Token names and values for surfaces, text, lines, accent, states, data. Light and dark if both ship. Contrast notes.

### Spacing and grid
Spacing scale. Columns, gutters, margins, container cap, per breakpoint.

### Components
Shape (radius roles), depth model, borders, control sizes, icon set and weight, button hierarchy, form conventions.

### Interaction
Duration and easing tokens. Motion stance. Reduced-motion behaviour.

### Imagery
Kinds of image used, treatment, aspect ratios, sources and credits.

### Responsive rules
Breakpoints and what changes at each, beyond stacking.

### Decisions
Dated entries: decision, reason, alternatives rejected.

### Exceptions
Known deviations, placeholders awaiting real assets, debts to repay.
```

## Using it next time

- Read the section before any new page or feature and inherit it: same tokens, same component language, same voice.
- A new surface inside the product extends the system; add only what is new, and note it under Decisions.
- If the code has drifted from DESIGN.md, report the drift; fix it only when asked.
