# Atelier 0.13: the person's bar before the skill's taste

Date: 2026-12-08. Changes the workflow, not the tools: SKILL.md, product.md, direction.md, interaction.md, patterns.md, critique.md and the reviewer agent.

## Problem

A run of 0.12 was asked for a software engineer's personal portfolio, aimed at clients, users and recruiters: "premium, modern, luxury, smooth, animated, parallax, 3D animated … surprising … very innovative". It finished with every measured check passing (14 passes, 0 open findings, `check` exit 0). The person rejected it. Afterwards they named four sites as what they had expected, all personal-brand developer portfolios.

What the run built was a concept *about* the person: their CV drawn as a 3D dependency graph, with mono readouts and a career shown as a trace waterfall. What the four sites have in common is the person:
- the name or title in huge display type, or a portrait;
- real work shown as cards with screenshots;
- a résumé button and a plain "let's talk";
- colour, warmth and motion on every section.

The skill measured everything except whether it built what was asked for.

## Diagnosis

Each cause is a line the skill gave the run, and each is visible in the run's brief, questions or report.

| Cause | Where in 0.12 | What it did in the run |
|---|---|---|
| The person's words thrown away as generic | SKILL.md "The goal is not 'premium'"; product.md "never generic ones like clean, modern or premium"; direction.md "Fails: Premium and elegant" | "Premium, luxury, smooth, animated, parallax" appear nowhere in the brief as requirements. The brief's motion stance contradicts them: "expressive in exactly two places", and UI feedback otherwise |
| The skill's taste applied as everyone's avoid list | patterns.md's defaults copied into every direction's avoid list | All three directions avoid gradients, glass, glow, a centred hero and equal cards, so all three ruled out the vocabulary of the genre the person wanted. The spread varied concepts, not the axis the person cared about |
| References picked by the skill, never asked for | direction.md: "name at least two live websites … genuinely excellent in this category" | A WebGL studio site and a quiet résumé site were captured; the person's own bar never surfaced. The critique faithfully held the build against the wrong bar |
| Recommended answers that drop what was wanted | product.md "When to ask" had no rule on what a recommendation may trade away | "No CV download" (because the CV has a phone number) was recommended over the phone-free CV that was offered, and "no photo" was recommended too. Both were accepted, as recommended answers usually are |
| A pick made from a type specimen | The direction board shows faces, swatches and a text sketch | The asks were motion, 3D and atmosphere, and the board can show none of them. The person picked the recommended card |
| Done meant hygiene | critique.md stops after two passes when nothing material is found; the report leads with "passes every check" | Fourteen passes fixed contrast, overflow and text spacing. Nothing asked whether the person would choose this over the sites they admire |

The 0.12 skill already said "A build that only passes the rubric but loses clearly to its references has not passed". It held, but against references the skill chose.

## Decisions

| Candidate | Decision | Why |
|---|---|---|
| **The asks**: the person's words, verbatim, each translated into what someone will see, at the top of the brief, delivered by every direction, checked by the reviewer and reported | **Built** | Generic words decide nothing as a concept, but they are the only statement of what the person wants. Keeping both rules ("premium" fails as a concept and is required as an ask) keeps the concept test and stops it eating the request |
| **Taste anchors**: on a brand, marketing or personal surface with no sites named, ask for two to four; capture them first; they outrank the skill's references; read their genre, staples and energy into the brief | **Built** | The cheapest question with the largest effect. One answer here would have changed every later step |
| What every anchor shares stays off the avoid list unless the person drops it; patterns.md strikes out a pattern the person chose | **Built** | patterns.md always said "none is forbidden", but the run's avoid lists made it a house style |
| One direction in the anchors' language, executed better than any of them; recommend for the asks and the anchors, not for cleverness | **Built** | Tightens the old "close to category expectations" slot, which this run's spread did not fill |
| First-view sketches: when the asks are about motion, 3D, imagery or atmosphere, each direction's first view is built as a throwaway page, captured, and shown beside the anchors | **Built** | Uses the existing `capture`; no new tool. The board stays for everything a specimen can show |
| Recommended answers never drop an ask or an anchor staple without naming the cost; they recommend the safe version | **Built** | A recommendation is a default, and defaults are mostly accepted |
| Motion the person asked for is designed as a system (smooth scroll, scroll-linked layers, entrances, pointer response, a set piece), with every accessibility rule kept | **Built** | "At most a single set piece" was the cap the brief quoted against "animated, parallax" |
| A "Personal brand / portfolio" surface, typical failure "a concept piece about the person instead of the person" | **Built** | The run classified the page as a marketing site, whose priorities fit but whose failure mode did not |
| Zero measured findings is hygiene, not done; a missing ask, or a build that loses beside the anchors, is material | **Built** | The stopping rule is what let fourteen passes polish the wrong site |
| An `asks` check: measure smooth scrolling, scroll-linked transforms, a WebGL canvas and imagery share, and fail when an ask is missing | Not built | The rejected build has a WebGL scene, smooth scrolling and a dark ground with one warm accent, so it would have passed. The sites the person named do not share a stack either: their quality is not in their libraries. The gap was judgment about genre; a detector would add a green tick to the wrong site |
| Copying the anchors | Not built | direction.md keeps "never recreate a specific site's layout, art or branding". The bar is "would they pick ours beside theirs", not "match theirs" |

## Every kind of product, and mobile apps (0.14.0)

The same failure is waiting on every surface, not just portfolios. A person asks for a "fast, playful" budgeting app or a "Linear-like" admin tool, and gets the skill's restrained default. Two follow-up decisions:

| Candidate | Decision | Why |
|---|---|---|
| Asks and taste anchors for every new surface or redesign: anchors of the same kind (sites, apps, tools, dashboards), public or sent screenshots enough when the anchor cannot be captured; refinements use anchors for the level of execution only | **Built** | The cause was never specific to portfolios: the person's words and examples were outranked by the skill's taste |
| The asks table gains "fast", "simple", "native feel" and "playful" | **Built** | The words people use for tools and apps, translated as the portfolio words are |
| Library guidance (three.js, smooth scroll, GSAP) allows what the person asked for; dashboards may be louder when the asks and anchors say so | **Built** | These lines restrained only by the skill's taste ("only when the concept …") |
| `references/mobile.md`: the platform as an anchor every app shares, tokens per stack, reach and feel, accessibility on device, states, and evidence from `simctl`, `adb` and the platforms' audits | **Built** | Atelier had no path for native apps at all, and its tools read only web pages |
| A native capture command in `atelier.py` (simulator screenshots, text-size and scheme sweeps) | Not built | No simulator or emulator was available to test it on. The platform's own commands, written into mobile.md, do the same job, and an untested tool would be worse than none. A candidate for a run with devices |

## Acceptance

- [x] Replay: a fresh reviewer is given 0.13's SKILL.md and references and the original request, and walks the workflow to the pick without building. It should:
  - ask for taste anchors;
  - list the asks with what each will look like;
  - keep the CV (without the phone number) and offer a photo slot;
  - leave the anchors' staples off every avoid list;
  - offer one direction in the anchors' language;
  - sketch the first views because the asks are about motion and 3D.
  0.12's questions from the same run are the baseline. Met, after the fixes the replay asked for (VALIDATION.md, 0.13.0).
- [x] `scripts/validate_skills.py` and `python -W error -m unittest discover -s tests` pass; every reference file stays within 250 lines.
- [x] The asks and anchors apply to every surface; mobile.md gives apps a full path; `test_every_kind_of_product_gets_the_persons_bar_and_apps_have_a_path` pins it. The simulator commands were checked against Apple's and Android's documentation, not run (no simulator here).
- [x] No name of the four sites or their owners appears in the skill, this spec, VALIDATION or tests.
