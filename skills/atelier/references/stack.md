# Stack and libraries

"Modern" is mostly behaviour: a date picker that understands ranges and keyboards, a toast that can be undone, a table that sorts, filters and stays fast with 10,000 rows, a dialog that traps focus, motion that tells you where something went. Mature libraries give you that behaviour, tested across browsers and assistive technology, far better than hand-rolled code. Their **look** is the risk: a library's default theme is a style nobody chose, and some defaults are now the most recognisable AI tells of all.

The rule: **take behaviour from libraries, take the look from the Direction Brief.**

This catalogue ages. Before adding anything, check that the package is maintained (recent releases, open issues being answered), its licence, its bundle size, and that it supports the project's framework version and rendering mode (SSR, static, client-only).

## Contents

- Install policy
- Platform first
- Framework choice (new projects only)
- Default kit for new apps and dashboards
- Headless primitives
- Catalogue by job
- Motion libraries
- Effect libraries
- Default-theme tells
- Verify

## Install policy

- **Existing project:** use what it already has. A new dependency needs a reason tied to the brief (a behaviour the platform and current deps cannot give) and the user's OK. Propose it as: package, purpose, licence, approximate size, alternative considered.
- **New project, person present:** propose the stack (framework plus the packages below that the brief needs) in the direction step and get an OK with the direction.
- **Unattended run:** may create a new project and install packages only inside a new, empty project folder it was asked to build in. Never add dependencies to an existing project unattended; describe them in the report instead.
- Never add a library for something the platform already does well (next section). Never add two libraries for one job.
- Record every library and why in DESIGN.md under Decisions.

## Platform first

Modern browsers now do much of what libraries used to. Prefer these when the support target allows:

| Need | Platform feature |
|---|---|
| Modal dialog | `<dialog>` with `showModal()` (focus trap, Escape, inert background) |
| Popovers, menus, toggletips | `popover` attribute; CSS anchor positioning where supported |
| Disclosure, accordions | `<details>` / `<summary>` (including exclusive `name` groups) |
| Component-level responsive layout | container queries |
| Parent-aware styling | `:has()` |
| Page and state transitions | View Transitions API |
| Scroll-linked effects | scroll-driven animations (`animation-timeline`) |
| Colour systems | `oklch()`, `color-mix()`, `light-dark()` |
| Typography polish | `text-wrap: balance / pretty`, `font-variant-numeric`, variable fonts |
| Formatting numbers, dates, relative time, lists | `Intl.NumberFormat`, `DateTimeFormat`, `RelativeTimeFormat`, `ListFormat` |
| Lazy media, aspect ratios | `loading="lazy"`, `aspect-ratio`, `<picture>` |

Native `<input type="date">` is acceptable in simple forms and on phones, where it opens the OS picker. It looks unfinished on desktop in a designed product: use a picker library there when dates are central to the task (bookings, scheduling, ranges).

## Framework choice (new projects only)

| Product | Sensible default | Why |
|---|---|---|
| Marketing, editorial, brand site | Astro (or plain HTML/CSS) with interactive islands | Fast, content-first, ships little JS |
| App, dashboard, internal tool | React + Vite (client) or Next.js (needs SSR, auth, routing at scale) | Largest ecosystem of accessible primitives |
| Team already on Vue / Svelte | Nuxt / SvelteKit with the equivalents below | Follow the team |

Styling: Tailwind with the brief's tokens as the theme (never the default palette), or CSS modules / plain CSS custom properties. Use `clsx` + `tailwind-merge` or `cva` for variants only when the component count justifies it.

## Default kit for new apps and dashboards

"Platform first" covers simple, static needs. It is not a reason to hand-roll interactive components that libraries do better. A new React app or dashboard starts from this kit, and each item that the brief's tasks touch is used unless the brief states a specific reason not to:

- headless primitives for dialogs, sheets, menus, popovers, tooltips, tabs, select and combobox (Radix, React Aria Components or Base UI);
- a real date or date-range picker wherever users choose dates (react-day-picker or React Aria); never substitute plain dropdowns or unstyled native inputs on desktop;
- TanStack Table for any table users sort, filter or select in; TanStack Virtual when rows can exceed a few hundred;
- Sonner for transient confirmations and undo;
- cmdk for a command palette where users have more than a handful of actions;
- a form library with schema validation where there are forms with more than three fields.

"Not worth the weight" is not a reason on its own for these: they are small next to their behaviour and accessibility. Valid reasons are things like an existing equivalent in the project, a framework the library does not support, or a performance budget the brief states. Record each skipped item and its reason in DESIGN.md.

## Headless primitives

Accessible behaviour, no look. The foundation of a custom component language.

- **React:** Radix Primitives, React Aria Components (Adobe; strongest accessibility and internationalisation, includes date and time fields), Base UI, Ark UI, Headless UI.
- **Vue:** Reka UI, Ark UI. **Svelte:** Bits UI, Melt UI, Ark UI.
- **shadcn/ui** (and shadcn-vue, shadcn-svelte) is copy-in code on top of these primitives. A good starting point, provided every token, radius, shadow, spacing and font is replaced with the brief's. Its default theme must never ship (see Default-theme tells).
- Avoid styled suites (MUI, Ant Design, Chakra, Mantine defaults, Bootstrap) unless the project already uses one; they impose a recognisable look and fighting it costs more than starting headless.

## Catalogue by job

Pick only what the brief's tasks need.

| Job | Options (React unless noted) | Notes |
|---|---|---|
| Date and range pickers | react-day-picker; React Aria DatePicker / DateRangePicker | Style days, ranges, disabled dates (closed seasons) from tokens |
| Date maths, time zones | date-fns (+ date-fns-tz), Day.js; `Intl` for display | Explicit time zones in multi-region products |
| Forms and validation | React Hook Form or TanStack Form, with Zod or Valibot schemas | One schema for client and server messages |
| Specialised inputs | input-otp (codes), react-number-format (money, masks), react-phone-number-input | Masks must not fight paste and autofill |
| Select, combobox, autocomplete | Radix Select, React Aria ComboBox, Downshift | Searchable when there are more than ~10 options |
| Command palette | cmdk, kbar | Apps and dashboards with many actions |
| Keyboard shortcuts | react-hotkeys-hook, tinykeys | Show them in a `?` overlay and in tooltips |
| Toasts | Sonner | Undo actions inside; never for errors that need action |
| Drawers and sheets | primitives' Dialog as a side sheet; Vaul for mobile drag-to-close (check maintenance) | |
| Tooltips, popovers, hover cards | primitives | Tooltips also on keyboard focus |
| Data tables | TanStack Table (+ TanStack Virtual for long lists); AG Grid for spreadsheet-grade grids (commercial licence for advanced features) | Style headers, density, sorting from tokens |
| Virtualised lists | TanStack Virtual, react-virtuoso | Logs, feeds, large tables |
| Server state, loading states | TanStack Query, SWR | Drives skeletons, stale indicators, retries |
| URL state (filters, tabs) | nuqs, or the router's search params | Shareable views |
| Charts | Recharts, visx, Observable Plot, ECharts, uPlot (dense time series) | Follow data-products.md and the dataviz skill; restyle every default |
| Maps | MapLibre GL (with react-map-gl), deck.gl for large datasets | Custom map style matching the palette |
| Drag and drop | dnd-kit, Pragmatic drag and drop | Keyboard alternative required |
| File upload | react-dropzone, Uppy | Progress, errors, retry |
| Rich text | Tiptap, Lexical | Only when users author formatted content |
| Code and markdown display | Shiki, react-markdown | Theme from tokens |
| Image galleries, lightbox | Embla (carousel), yet-another-react-lightbox | Carousels hide content; prefer a grid unless the brief needs one |
| Theme switching | next-themes, or `light-dark()` + a data attribute | No flash of the wrong theme |
| Fonts | Fontsource, `next/font` | Self-host; see typography.md |
| Icons | one set: Phosphor, Tabler, Lucide, Heroicons, Iconoir, or custom | Choose stroke and size from the brief; Lucide at defaults is the most common AI default |

## Motion libraries

- **Motion** (formerly Framer Motion, React and vanilla) for layout transitions, shared elements, gestures, exit animations.
- **AutoAnimate** for small list add/remove polish with one line.
- **GSAP** (with ScrollTrigger) for orchestrated set pieces, timelines and scroll-linked motion the platform cannot do; now free to use.
- **Lottie / Rive** for authored illustrations that move (Rive for interactive state machines).
- **three.js / React Three Fiber / OGL** when the concept is genuinely spatial or the person asked for 3D; load it after the first paint, with a still image without WebGL or with reduced motion.
- Smooth-scroll libraries (Lenis and similar) change how scrolling feels for everyone; use when the concept or the person's asks depend on it (smooth, parallax), and keep native behaviour with reduced motion.

All motion follows interaction.md, including reduced-motion fallbacks.

## Effect libraries

Collections of ready-made flashy components (animated gradient borders, spotlight cards, particle and aurora backgrounds, marquee logo walls, "shiny" text, 3D tilt cards; for example Aceternity UI, Magic UI, tsParticles presets) are template effects. They are where many AI-generated pages get their look. Use one only when the brief names that exact effect as its signature, rebuild it in the brief's materials, and use it once.

## Default-theme tells

A library left at its defaults is recognisable on sight. Before the render step, check and replace:

- shadcn/ui default: zinc or slate greys, `rounded-md` / `rounded-xl` everywhere, the stock button heights and focus ring, card-with-border-and-shadow layout, Inter or Geist at default sizes.
- Lucide icons at the default 24px and 2px stroke next to text of any size.
- Recharts or Chart.js defaults: blue first series, grey gridlines on every axis, default tooltip box, legend at the bottom.
- Tremor and dashboard kits: the KPI-card grid with sparklines (patterns.md).
- MUI, Ant, Bootstrap: their elevation shadows, primary blue, and component proportions.
- Sonner, react-day-picker, cmdk at default CSS.

Every library component in the screenshots must look like it belongs to the Direction Brief's component language (components.md), not to the library's demo site.

## Verify

- Every installed package is listed in DESIGN.md with its reason.
- No library ships its default theme (check the screenshots against the tells above).
- Keyboard pass through every library component: open, navigate, select, close, focus returns.
- Run an automated accessibility check (`@axe-core/playwright` or the browser's Lighthouse) once per pass when available, and fix what it reports.
- Build output size is reasonable for the product; nothing heavy loads on a page that does not use it.
