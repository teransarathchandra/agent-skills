# Visual review and critique

The builder is the worst judge of the build: it remembers what it intended and sees that instead of what rendered. So the review works from captures, and the judging is done by a fresh reviewer that never saw the build conversation.

## Capture protocol

`python <skill>/scripts/atelier.py capture` implements this protocol and measures the page as it goes ([evidence.md](evidence.md)). Use it whenever Python Playwright works; with another browser tool, follow the steps by hand and run measure.js through it.

1. Plain static HTML can be captured from a `file://` URL. Start a dev server only when the project needs one and you are allowed to; run it in the background and stop it before reporting.
2. Use the tool order and viewports from SKILL.md step 6 (heights: 1440×900, 1024×768, 390×844). Full-page captures, from the top of the document.
3. Capture with motion on, after entrance motion finishes and fonts and images load, so content that stays hidden by a broken reveal is caught. Reduced motion is one extra capture (interaction.md).
   Full-page captures draw fixed and sticky elements (headers, mobile action bars) at one scroll position, often mid-page. Also take a viewport-only capture at 390 and treat a sticky element sitting mid-page in a full-page image as a capture artefact, not a layout bug, unless the viewport capture shows it too.
4. Also capture key states: navigation menu open at 390, a hover or focus state of the primary control, and at least one empty, error or loading state for data surfaces. A state that takes more than one action (a validation error after a submit, a submenu, a dialog opened by a shortcut) goes in a `--states` file of steps (states.md, "States with steps"); type test values only. Loading, empty and error states are made in the same file by holding, failing or answering the page's API requests (states.md, "Loading, empty and error states").
5. Save captures with names that say what they are, one folder per pass, for example `review/pass1/1440.png`, `review/pass1/390-menu.png`.
6. **Open every capture** and check it shows what its name claims: no blank regions, no half-loaded page, right section. Recapture bad ones before review.

If no browser tool works, say so in the report: "Visual review not done: screenshots not captured (reason)." Then review the code against the checks below and label that review as code-only. Never describe what a screen looks like from code alone as if it had been seen.


Give the reviewer the squint views (`<width>-squint.png`) with the Compose plan's intended order: first, second, third and the primary action.

## The independent reviewer

Spawn a fresh, read-only subagent with no access to the build conversation. Use the `atelier-reviewer` agent type when it is available (`teran-skills:atelier-reviewer` when installed as a plugin). Its tools are limited to Read, Glob and Grep, so "edit nothing" is enforced, not just requested. Without it (for example a hand-copied skill), use a general-purpose subagent and give it the instructions below. Do not use a search agent that returns short summaries, such as `Explore`: the rubric answers would be cut. Give it:

- the capture file paths, and the pass's `evidence.md` (for the final verification review, also the latest `survey.md` when one was run);
- a sheet of the build beside each reference capture (evidence.md, "Comparison sheets");
- the Direction Brief (concept, references, personality and avoid list, signature, rationale) and the path of `review/directions.json`;
- the paths of this file, [patterns.md](patterns.md) and [evidence.md](evidence.md);
- the product summary, and the surface type;
- the reference captures from direction.md, if any, with the person's taste anchors marked as theirs;
- the asks from the brief's "Asked for", verbatim.

With taste anchors, the reviewer's first question is the person's: "Shown the build beside their anchors, would they pick the build? What makes it lose?" Then, with any reference captures, the comparative question: "Put the build next to each reference. What specifically makes the build look less finished, less specific or more generic?" Rank those gaps above rubric findings. A build that only passes the rubric but loses clearly to its references has not passed.

With evidence.md, its measured rows are facts the reviewer cites, not re-judges from pixels; uncertain rows are leads to confirm in the captures; pattern questions are checked against the brief. Its "States" section lists what each open menu, dialog or state adds, measured. Its "Direction conformance" table says where the build left its own direction, measured; the reviewer judges whether the build or the contract should give way. Its "Against the references" table gives the comparative question numbers (the build's eleven type sizes beside the references' five); a note there is a lead to look at in the sheet, not a defect by itself.

Instruct it: review only from these inputs; edit nothing; open every image; return the findings ordered by impact, each with the evidence (which capture, where), why it matters for this product, and a concrete fix. It must also answer the rubric below in a line or two per heading, and name the strongest thing in the design so fixes do not erode it.

When no subagent tool exists, do the review yourself as a separate step: re-read only the brief and the captures, not your build notes, and start the report with "Same-context review (no subagent available)".

## Rubric

**The asks.** Is every ask visible in the captures, at the level the anchors set? Name each one that is missing, watered down or traded for the concept. On a personal surface: is the person themselves at the centre, or a metaphor about them?

**Platform (mobile apps).** On each platform the app actually ships to, and only those: does it feel at home there (navigation, gestures, controls, type scale, safe areas), or like a website in a phone frame? An iOS-only app is not marked down for lacking Android conventions, nor the reverse. See [mobile.md](mobile.md).

**Identity.** Is there a recognisable visual identity? Does it feel specific to this product? Could the same direction be applied unchanged to hundreds of unrelated sites?

**Art direction.** Is the concept visible consistently? Are the references translated into principles rather than copied? Do the choices support the personality, and avoid what the avoid list names?

**Typography.** Are the faces appropriate? Is the hierarchy clear at a glance? Readable and distinctive? Any unnecessary sizes, weights or styles?

**Colour.** Is the palette coherent? Is colour distributed the way the brief's colour strategy says (scarce or rich)? Does colour support hierarchy? Does contrast meet color.md's thresholds?

**Composition.** Is the hierarchy clear and the reading order right? Is the layout intentional and balanced? Repetitive template patterns? Is the content in its most useful form?

**Components.** One visual language across all components? Unnecessary decoration? Are interaction states designed?

**Product quality.** Is it intuitive? Is the content easy to understand? Does the interface support the user's real tasks?

**Technical quality.** Responsive at every captured width? Accessible (focus, contrast, labels, reduced motion)? Consistent with the project's architecture? Does it work?

**Patterns.** Which patterns from patterns.md appear, and which of those does the brief not justify?

**Honesty.** Any invented testimonials, metrics, logos or capabilities? Any image or claim that is not real and not labelled as sample?

## The improvement loop

A **pass** is: capture → independent review → fix → recapture. Whenever capture works, run at least two passes (pass 2 reviews pass 1's result), then a **final verification review** of the last recapture by a fresh reviewer, which only reports and changes nothing. A tiny scope (one component) may stop after one pass plus the verification review; say so.

For each pass:

1. Capture (protocol above).
2. Get the review.
3. Rank the findings by impact on the user and on the identity. Material issues first: broken layout, unreadable text, wrong hierarchy, a missing state, an identity failure. Cosmetic notes last.
4. Fix the material findings in one batch. Do not change things the review did not raise just to look busy, and do not weaken the strongest element it named.
5. Recapture the same viewports and states into the next pass folder, with `--compare` pointing at the previous `evidence.json`.
6. Compare before and after for each fix: improved, unchanged, or regressed, using the captures and evidence.md's resolved, new and persisting lists. A regression, or a new measured finding, is fixed before anything else. Fix a value where evidence.md's "Set by" names it (the rule, file and line, or the token), not with an override on top. A measured finding that should stay goes in `review/accepted.json` with its reason ([ci.md](ci.md)), never only in the report's prose; it is then listed as accepted, not open.

After two passes, continue only if a person is present and asks for more, or stop earlier than two only when the first review finds nothing material. A missing ask, or a build that loses clearly beside the anchors, is material however clean evidence.md is: it keeps the loop going past two passes without being asked, up to four passes in all; then it goes in the report as remaining, with what was tried. The verification review's open findings go in the report as remaining issues.

## Change log

Keep a short table in the report (or `review/CHANGELOG.md` for larger work):

| Pass | Finding | Evidence | Change made | Result |
|---|---|---|---|---|
| 1 | Nav overlaps logo at 1024 | pass1/1024.png, header | Collapse nav to menu below 1100px | Fixed (pass2/1024.png) |
| 1 | Muted labels 3.9:1 | pass1/evidence.md, contrast | `--text-muted` darkened in OKLCH | Resolved (pass2/evidence.md) |

## Report wording

State exactly what was verified and how: which viewports were captured, which states, what was measured and what evidence.md lists as not measured, who reviewed (fresh subagent or same context), and what was not checked. "Looks good" is not a finding; name what was seen.
