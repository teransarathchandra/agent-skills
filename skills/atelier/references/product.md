# Product understanding

Design follows from what the product is. Before any visual decision, be able to answer the questions below in plain sentences. Answers come from the codebase, existing assets and the user's words, in that order. What cannot be found is either asked (if it changes the design) or stated as an assumption.

## The questions

1. **What does it do?** One sentence, in the product's own vocabulary, not marketing language.
2. **Who uses it, and in what situation?** Role, expertise, frequency, device, ambient conditions. "A dispatcher on a second monitor for eight hours" and "a couple planning an anniversary on a phone at night" lead to different designs before any taste is involved.
3. **What problem does it solve, and what is the user's state of mind on arrival?** Curious, stressed, comparing, mid-task, returning.
4. **What is the primary journey on this surface?** The one thing that must succeed. Then the two or three secondary ones.
5. **Market position.** Who it sits beside, and how it should differ from them. A product that looks like its category leader reads as a follower.
6. **Brand identity.** What already exists: name, logo, colours, type, voice, imagery, prior site. Which parts are deliberate and which are accidents.
7. **Functional requirements and constraints.** Framework, existing components, data shape, performance budgets, localisation, accessibility obligations, browser support.
8. **Intended feeling.** Two or three concrete words tied to the use scene ("steady, exact, unhurried"), never generic ones like clean, modern or premium. Generic words the person used are not discarded: they are asks (below).

## Surface types

The surface decides what success looks like. Classify the surface being designed, not the company: a developer tool's pricing page is marketing; a fashion house's returns form is a tool.

| Surface | User's job | Design priority | Typical failure |
|---|---|---|---|
| Marketing / brand site | Decide, believe, act | Narrative, a memorable first viewport, real proof, one clear action | Template sections of interchangeable claims |
| Content / editorial | Read, understand | Measure, hierarchy, reading rhythm, navigation between pieces | Decoration competing with text |
| Commerce | Find, compare, buy | Product imagery, scannable listings, price and option clarity, trust at checkout | Brand theatre that slows buying |
| Tool / internal app | Complete a task, repeatedly | Efficiency, consistency, keyboard paths, predictable states | Marketing visuals inside working screens |
| Dashboard / analytics | Monitor, notice, investigate | Information hierarchy, density with legibility, honest data | Big KPI cards and decorative charts |
| Personal brand / portfolio | Trust a person, remember them, get in touch | The person first (name, face or voice), proof as real work they can see, one clear way to reach them | A concept piece about the person instead of the person |
| Mobile app (native or cross-platform) | Do one thing quickly, often one-handed and in passing | The platform's conventions, the main task within thumb reach, feedback that confirms (motion, haptics) | A website squeezed into a phone; web controls that ignore the platform's navigation and gestures ([mobile.md](mobile.md)) |
| Software product (SaaS app) | Learn, then work in it daily | Clear information architecture, a coherent component language, onboarding and empty states | Landing-page styling applied to the app shell |

A product often has several surfaces. Each gets its own priority inside one shared identity.

## The asks

The person's own words are requirements, however generic they sound. List every quality and feature they named, verbatim, and translate each into what someone will see on this product:

| Ask | Seen as (one example) |
|---|---|
| animated, smooth | Sections and type that move into place as you scroll, smooth scrolling, hover responses designed as part of the identity |
| parallax | Layers that move at different speeds as you scroll, at least between the first view and the next section |
| 3D | A real 3D object in the first view, lit and moving, not a flat diagram drawn in 3D space |
| premium, luxury | Large, confident type; generous, exact spacing; rich real imagery; nothing that looks like a template |
| modern, innovative | Current type, layout and interaction of the anchors' genre, at its best; nothing dated, and nothing copied |
| surprising | One moment the visitor has not seen on other sites in this genre, in the first view or the first scroll |
| fast | The main task in the fewest steps; feedback within 100ms; skeletons rather than spinners; optimistic updates where safe |
| simple, clean | One primary action per view, fewer choices on screen, generous targets; nothing removed that the task needs |
| native feel (apps) | The platform's navigation, gestures, controls and haptics, never web-style substitutes ([mobile.md](mobile.md)) |
| playful, friendly | Springy motion, more colour, illustration or character, copy with a voice, delight in empty and success states |

These are examples of the translation, not a dictionary: the anchors say what the person means by each word.

The list opens the Direction Brief, every direction delivers all of it, and the report says where each was delivered. An ask a direction cannot deliver is said to the person before the pick, never quietly dropped; an ask that conflicts with accessibility is delivered with the accessible fallback (reduced motion, a static image without WebGL), not removed.

## Taste anchors

The products a person holds up as the bar are the best evidence of what they mean by their words. For any new surface or redesign with a person present, if they named none, ask for two to four they wish theirs felt like (to learn from, not to copy), of the same kind: sites for a site, apps for an app, tools for a tool, dashboards for a dashboard. Offer "None: show me some" as an option; then capture four to six strong ones of that kind and let them point. A signed-in tool or an app that cannot be captured is an anchor too: its public screenshots, or ones the person sends, are enough. When refining an established product, anchors set the level of execution, never a replacement identity (brand rules below).

Read three things off the anchors and write them into the brief:

- **Genre:** what kind of product they are (a personal-brand portfolio, a studio showcase, a product launch, a keyboard-first work tool, a calm finance app).
- **Staples:** what every anchor has (a kind of element, never a layout or artwork to reproduce). For a portfolio: the name in huge type, a portrait, project cards with real screenshots, a résumé button, a clear "let's talk". For a work tool: a command palette, keyboard shortcuts shown in menus, instant optimistic updates. A staple stays unless the person drops it.
- **Energy:** how much moves, how much colour, how much imagery, how dense, how fast it responds; these set the level the build is judged at.

Anchors outrank this skill's own references and its pattern questions: what every anchor shares is the person's choice, not a default.

## Brand: preserve, extend or replace

- **Established identity** (deliberate logo, palette, type, voice): preserve it. The Direction Brief articulates and sharpens what exists. Replace nothing unless a redesign was explicitly requested.
- **Partial identity** (a logo and a colour, little else): preserve the confirmed assets and extend them into a full system.
- **No identity, or only accidental defaults** (framework starter styles, a library theme): create one.
- **Requested redesign:** preserve product truth (content, features, behaviour, constraints). Treat the old look as evidence about the product, not as a style to polish.

Distinguish deliberate brand from accidental default. A violet gradient that came with a starter template is not brand unless the user says it is. A strange colour that appears on the logo, the packaging and the storefront probably is.

## When to ask

Ask only when the answer changes the design and nothing in the project answers it. The usual candidates:

- The audience is ambiguous in a way that changes the direction (consumers or procurement teams?).
- Real material is missing: photos, real numbers, real quotes, the actual product UI.
- Whether this is a refinement or a redesign.
- Taste anchors (above), for any new surface or redesign.

Ask them together, once, with your assumed answer for each so the user can just confirm (when the person asks to be shown sites, one more round to point at them). What is decided without asking is listed as an assumption, such as "the phone number stays off the site". The recommended answer follows the request: never recommend dropping an ask or a staple of the anchors without naming the cost, and when something has a risk, recommend the version that removes the risk and keeps the thing (a CV with the phone number removed; a photo the person provides). Everything else goes into the brief as a stated assumption.

## Output

A short product summary (eight lines at most) that opens the Direction Brief: what, who, situation, primary journey, position, brand status (preserve / extend / create), surface type, intended feeling.
