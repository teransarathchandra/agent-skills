# Direction

The Direction Brief is the design decision. Everything later (tokens, layout, components, critique) is checked against it. A brief is good when two different designers could read it and build things that are recognisably the same product.

## The brief

Open with the product summary from [product.md](product.md), then **Asked for**: the person's asks, verbatim, each with what it will look like here (product.md, "The asks"), and, when they named sites, their taste anchors with the genre, staples and energy read off them (product.md, "Taste anchors"). Then:

### A. Concept

One or two sentences that make decisions. A concept is useful if it tells you what to do with type, space, colour and imagery.

- Fails: "Modern and clean." "Premium and elegant." "Professional SaaS design." These fit every product, so they decide nothing.
- Works: "A field botanist's specimen sheet: pressed, labelled, measured." This already implies small exact type, generous margins, one ink colour plus the specimen's own colour, and labels as a first-class element.
- Works: "A late-night record-shop wall: sleeves crammed edge to edge, hand-cut price stickers, colour everywhere and type as loud as the covers." This implies a dense tiled grid, a saturated multi-colour palette, condensed display type and very little empty space.

Test: replace the product name with a competitor's. If the concept still fits as well, it is not specific enough.

"Premium" fails as a concept, not as an ask. When the person used such words they stay in "Asked for", and the concept has to deliver them: a clever concept that leaves out what they asked for is the wrong concept. On a personal surface, the concept serves the person (who they are, what they made, how to reach them); a metaphor about their work that replaces them is a failure, however apt.

### B. References

Two or three, from anywhere: products, publications, buildings, packaging, signage, instruments, places. For each, name **the principle you are taking**, and what you are deliberately not taking.

| Reference | Take | Leave |
|---|---|---|
| A railway timetable | Strict column alignment, numerals as the main visual material | Its density at reading distance |
| A modernist museum's wayfinding | One typeface doing every job through size and weight only | Its all-caps signage voice |

References are lenses, not templates. Never recreate a specific site's layout, art or branding.

**The person's taste anchors come first.** Capture every one, take their staples and energy as the bar, and take principles from them as from any reference. Your own picks add to them and never replace them; with no anchors, pick sites in the genre the person's words describe (product.md), not sites that suit this skill's taste.

**Reference captures are mandatory.** Besides any non-web references, name at least two live websites or products that are genuinely excellent in this category (not merely similar), and capture each one at 1440 with `atelier.py capture … --out review/references/<name>` ([evidence.md](evidence.md#measuring-the-references)), which gives its screenshot and its measured anatomy. Open each capture to confirm it loaded (cookie walls and blank pages do not count; pick another site). List the folders in the brief. These reference captures are the quality bar for the critique: the finished page goes side by side with them. Two exceptions. A mobile app is held against apps, so its anchors are saved screenshots of apps (store screenshots or the person's own, in `review/references/<name>/` with where they came from; [mobile.md](mobile.md)) and no web capture is required; capture a website only when it really is the bar, such as the app's own marketing site. And a run with no browser or no web access: then write "Reference captures: not possible (reason)" in the brief and the report.

### C. Personality

Three to five traits with what each means in practice, and an **avoid list**: the traits that would be easy to fall into and wrong for this product.

> Exact: numerals align, edges align, nothing approximate. Calm: one accent, no motion that is not feedback. Avoid: playful, decorative, "techy" neon, dark-mode-by-default.

The avoid list never contradicts the person. What they asked for, and what every one of their anchors shares (a portrait, a résumé button, colour, motion, cards of real work), is theirs to drop, not the brief's: it goes on the avoid list only when they agree. The defaults in [patterns.md](patterns.md) are questions, not a list to copy into every brief: an avoid-list entry comes from the person's own words, from the product's world, or from what none of the anchors has; before anchors are known, leave a pattern off unless the product itself rules it out.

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

When the product already has pages (a refinement, or a redesign of something that runs), also try the three on it with `atelier.py tryon` ([tryon.md](tryon.md)): the real page in each direction, with what each would break there (text that fails contrast only in that direction, a face that cuts a label, how much of the first view is imagery no palette will touch). A direction that looks right as a specimen and fails on the product's own pages is fixed or dropped before anyone picks it. Unattended, read the try-on before choosing, and name what it showed in the paragraph that explains the choice.

Good spread: one direction in the language of the person's anchors (their genre, staples and energy; without anchors, the category's expectations) executed better than any of them, one that leans into the product's most distinctive truth, and one that takes a bigger risk. Every direction delivers every ask. A spread with no direction in the anchors' language fails, and so does one where all three would share one layout. Recommend the direction that best delivers the asks and would hold up beside the anchors, not the cleverest concept.

### First-view sketches

When the asks are about motion, 3D, imagery or atmosphere, a board of faces and swatches cannot show what is being chosen, and the person picks a type specimen instead of a site. Then build each direction's first view as a throwaway page in `review/directions/sketch-<name>/`: its real type, colour and layout, its imagery or 3D (a placeholder object is fine), its motion, and the real headline and call to action. Capture each at 1440 and 390 with `atelier.py capture`, and, when its motion is scroll-linked, a few frames down the page with any browser tool. Show them beside the anchors' captures, with the direction board for faces and contrast (both, not one instead of the other). Sketches are for choosing, not for building on: the build starts clean in the project. For a mobile app, the first view is its key screen at 390×844, sketched in HTML whatever the app's stack ([mobile.md](mobile.md)); for a tool or dashboard whose asks are about feel (fast, calm, dense), sketch its main working view with real-looking data.

## Refinement brief

When product.md says preserve, write the brief as a description of the existing direction: what it is, what it is trying to be, where the current implementation falls short of it.

## Check before moving on

- Does the concept decide anything?
- Would a competitor's name fit just as well?
- Is every reference reduced to a principle?
- Is the signature from the product, or bolted on?
- Does the avoid list name the defaults this category usually falls into, and leave out everything the person asked for and every staple of their anchors?
- Is every ask in "Asked for", with what it will look like, and does every direction deliver it?
- Is one direction in the language of the anchors, executed better than they are?
- If the ledger is kept, did `ledger check` call the palette or faces close to another project, and does the brief justify that from this product's world?
- Does the picked entry in `review/directions.json` carry the brief's stances, with every rejected pattern in its avoid list?
