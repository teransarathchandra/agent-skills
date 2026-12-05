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
8. **Intended feeling.** Two or three concrete words tied to the use scene ("steady, exact, unhurried"), never generic ones like clean, modern or premium.

## Surface types

The surface decides what success looks like. Classify the surface being designed, not the company: a developer tool's pricing page is marketing; a fashion house's returns form is a tool.

| Surface | User's job | Design priority | Typical failure |
|---|---|---|---|
| Marketing / brand site | Decide, believe, act | Narrative, a memorable first viewport, real proof, one clear action | Template sections of interchangeable claims |
| Content / editorial | Read, understand | Measure, hierarchy, reading rhythm, navigation between pieces | Decoration competing with text |
| Commerce | Find, compare, buy | Product imagery, scannable listings, price and option clarity, trust at checkout | Brand theatre that slows buying |
| Tool / internal app | Complete a task, repeatedly | Efficiency, consistency, keyboard paths, predictable states | Marketing visuals inside working screens |
| Dashboard / analytics | Monitor, notice, investigate | Information hierarchy, density with legibility, honest data | Big KPI cards and decorative charts |
| Software product (SaaS app) | Learn, then work in it daily | Clear information architecture, a coherent component language, onboarding and empty states | Landing-page styling applied to the app shell |

A product often has several surfaces. Each gets its own priority inside one shared identity.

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

Ask them together, once, with your assumed answer for each so the user can just confirm. Everything else goes into the brief as a stated assumption.

## Output

A short product summary (eight lines at most) that opens the Direction Brief: what, who, situation, primary journey, position, brand status (preserve / extend / create), surface type, intended feeling.
