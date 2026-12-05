# Components

Components are where an identity either holds or falls apart. Every component should look like it came from the same hand: same shape language, same depth model, same type roles, same state behaviour. Cards, radius, icons and shadows are all fine when they help grouping, usability or the identity.

## The component language

Decide once, record in DESIGN.md, apply everywhere:

- **Shape:** a radius scale with roles (for example 0 for structural panels, 4 for controls, 8 for floating layers), or a deliberate single value. Square, soft and pill shapes each say something; pick from the brief.
- **Depth:** how elevation is expressed: borders, surface lightness steps, shadows, or a combination. Shadows, if used, have a consistent light direction, an offset and a soft blur, and grow with elevation.
- **Lines:** border widths and when to use a border versus space versus a surface change.
- **Sizing:** control heights (for example 32 compact, 40 default, 48 large), consistent padding, icon sizes tied to the type scale.
- **Iconography:** one set, one stroke weight, one size scale; icons aid recognition and never replace a needed label.
- **Voice:** labels name actions ("Save changes", not "Submit"); errors name the problem and the way out.

## States

Every interactive component designs all of its states, not only the resting one:

- default, hover, active/pressed, focus, disabled, loading, selected/checked, error, read-only;
- for data components: empty, loading (skeletons shaped like the real content), partial, error with retry, no results with a way forward.

### Focus

Every interactive element has a visible keyboard focus state using `:focus-visible`, defined in this file only. Requirements: at least 3:1 contrast against adjacent colours (color.md), not removed without a replacement, not hidden by overflow, and consistent across components. Focus order follows visual order.

## Component notes

- **Navigation:** derive from the information architecture. Marketing sites: few top-level items, a clear primary action. Apps: persistent navigation (sidebar or top tabs) with the current location obvious, collapsible on smaller screens. Mobile: a real menu, with focus trapped while open and Escape to close.
- **Header and footer:** the header orients; the footer closes the page with useful content (contact, key links, legal), not a link dump.
- **Buttons:** a clear hierarchy (primary, secondary, tertiary/text, destructive). One primary action per view or region.
- **Forms and inputs:** visible labels (placeholders are not labels), helper text where needed, inline validation after the user leaves a field, errors next to the field and summarised for long forms, sensible input types and autocomplete attributes.
- **Tables:** see data-products.md.
- **Cards:** for things that are objects (a product, a booking, a document). Whole-card links have one accessible name; nested interactive elements inside a link are avoided.
- **Tabs:** for switching views of the same context; keyboard arrow navigation; selected tab clearly marked.
- **Modals:** only when the task needs interruption or protected focus. Focus moves in, is trapped, and returns to the trigger; Escape closes; the page behind is inert.
- **Drawers and side panels:** for detail views and secondary tasks that keep the context visible.
- **Filters and search:** show active filters and a clear way to reset; search shows what was searched and handles no results helpfully.
- **Notifications:** toasts for transient confirmations (with an accessible live region); inline banners for persistent states; never toasts for errors the user must act on.
- **Tooltips:** for supplementary information only; reachable by keyboard focus; never the only place essential information lives.

## Verify on render

- Capture or inspect hover, focus and open states of the main controls, not only the resting page.
- Tab through the key flow: focus is always visible and the order makes sense.
- Every component in the screenshots shares the same radius, border and depth vocabulary.
- Empty, loading and error states exist for every data-backed region and look designed.
