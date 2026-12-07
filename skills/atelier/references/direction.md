# Direction

The Direction Brief is the design decision. Everything later (tokens, layout, components, critique) is checked against it. A brief is good when two different designers could read it and build things that are recognisably the same product.

## The brief

Open with the product summary from [product.md](product.md), then:

### A. Concept

One or two sentences that make decisions. A concept is useful if it tells you what to do with type, space, colour and imagery.

- Fails: "Modern and clean." "Premium and elegant." "Professional SaaS design." These fit every product, so they decide nothing.
- Works: "A field botanist's specimen sheet: pressed, labelled, measured." This already implies small exact type, generous margins, one ink colour plus the specimen's own colour, and labels as a first-class element.
- Works: "A late-night record-shop wall: sleeves crammed edge to edge, hand-cut price stickers, colour everywhere and type as loud as the covers." This implies a dense tiled grid, a saturated multi-colour palette, condensed display type and very little empty space.

Test: replace the product name with a competitor's. If the concept still fits as well, it is not specific enough.

### B. References

Two or three, from anywhere: products, publications, buildings, packaging, signage, instruments, places. For each, name **the principle you are taking**, and what you are deliberately not taking.

| Reference | Take | Leave |
|---|---|---|
| A railway timetable | Strict column alignment, numerals as the main visual material | Its density at reading distance |
| A modernist museum's wayfinding | One typeface doing every job through size and weight only | Its all-caps signage voice |

References are lenses, not templates. Never recreate a specific site's layout, art or branding.

**Reference captures are mandatory.** Besides any non-web references, name at least two live websites or products that are genuinely excellent in this category (not merely similar), and capture each one at 1440 with `atelier.py capture … --out review/references/<name>` ([evidence.md](evidence.md#measuring-the-references)), which gives its screenshot and its measured anatomy. Open each capture to confirm it loaded (cookie walls and blank pages do not count; pick another site). List the folders in the brief. These reference captures are the quality bar for the critique: the finished page goes side by side with them. The only exception is a run with no browser or no web access; then write "Reference captures: not possible (reason)" in the brief and the report.

### C. Personality

Three to five traits with what each means in practice, and an **avoid list**: the traits that would be easy to fall into and wrong for this product.

> Exact: numerals align, edges align, nothing approximate. Calm: one accent, no motion that is not feedback. Avoid: playful, decorative, "techy" neon, dark-mode-by-default.

### D. Signature

The one or two decisions a person would remember and that only this product would make: a typographic treatment, a navigation idea, a way of presenting data, an imagery approach, a spatial structure. It must come from the product's content or use, not be bolted on.

Not every product needs a loud signature. For a tool used all day, the signature may simply be unusual precision: perfect numeral alignment, a status vocabulary that is unmistakably this product's. Write "Signature: restraint, expressed through …" rather than inventing a gimmick.

### E. Rationale

Why this direction suits this product, audience and brand. Tie every major choice back to something in the product summary. If a choice cannot be tied back, it is taste, and taste needs a reason too.

### Implementation consequences

Close the brief with the decisions it implies, as a short list: type families and roles, palette character, grid and density, surface and shape language, imagery source, motion stance. This list is the bridge to the system step. The measurable part of it (faces, colours, accent budget, type sizes, spacing base, radii, shadows, motion, avoid and embrace lists) also goes into the direction's entry in `review/directions.json`, the contract the build is checked against ([contract.md](contract.md)).

## Three directions

When a person is present, offer three directions before building. They must differ in **concept** (and therefore layout, type and imagery), not merely in palette.

For each direction give:

- name and one-line concept;
- references, each with the principle taken;
- type pairing (named families) and palette (named colours with hex);
- layout idea for the key screen, in two or three lines or a small text sketch;
- what it is best at, and what it risks.

Recommend one and say why. Whether to wait for a pick is decided in SKILL.md.

With a person present, also render the three as a direction board ([evidence.md](evidence.md#direction-board)): each in its own faces and colours, with contrast pre-checks. Fix a failing palette before presenting it, and show the board image with the written directions so the pick is made by eye, not from hex codes.

When the product already has pages (a refinement, or a redesign of something that runs), also try the three on it with `atelier.py tryon` ([evidence.md](evidence.md#try-on)): the real page in each direction, with what each would break there (text that fails contrast only in that direction, a face that cuts a label, how much of the first view is imagery no palette will touch). A direction that looks right as a specimen and fails on the product's own pages is fixed or dropped before anyone picks it. Unattended, read the try-on before choosing, and name what it showed in the paragraph that explains the choice.

Good spread: one direction that sits close to the product's category expectations but executes them unusually well, one that leans into the product's most distinctive truth, and one that takes a bigger risk. A spread where all three would share one layout fails.

## Refinement brief

When product.md says preserve, write the brief as a description of the existing direction: what it is, what it is trying to be, where the current implementation falls short of it.

## Check before moving on

- Does the concept decide anything?
- Would a competitor's name fit just as well?
- Is every reference reduced to a principle?
- Is the signature from the product, or bolted on?
- Does the avoid list name the defaults this category usually falls into?
- If the ledger is kept, did `ledger check` call the palette or faces close to another project, and does the brief justify that from this product's world?
- Does the picked entry in `review/directions.json` carry the brief's stances, with every rejected pattern in its avoid list?
