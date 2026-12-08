# Interaction and motion

Motion should communicate: feedback that an action registered, where something came from or went, what changed, what relates to what. Motion that only shows effort is noise. The result should feel responsive and deliberate.

## What motion is for

- **Feedback:** a button press, a toggle, a saved state. Immediate (under ~100ms to start).
- **Orientation:** a panel sliding from the side it lives on, a menu growing from its trigger, a view transition that keeps a shared element.
- **State change:** content updating, a row being added or removed, a value changing.
- **Hierarchy and attention:** used sparingly, to draw the eye to one thing that just became important.
- **Character:** unless motion is an ask (next bullet), at most a single deliberate set piece that expresses the concept (a first-viewport entrance, a signature interaction). Optional, and never copied onto every section.
- **When motion is an ask:** if the person asked for it (animated, smooth, parallax, 3D), motion is part of the identity, not garnish. Design it as a system: smooth scrolling, scroll-linked layers, how each section enters, how type and images respond to the pointer, a first-view set piece. The rules below still hold: transform and opacity, interruptible, content readable before any script, and reduced motion taking it away. Its contract stance is `motion: "expressive"` ([contract.md](contract.md)), so the capture does not flag what was asked for. "One set piece" is the default for a product nobody asked to move, not a cap on what the person asked for.

## Timing and easing

- Small UI feedback: 100–200ms. Panels, menus, drawers: 200–300ms. Larger view transitions: 300–500ms. Longer only for a deliberate character moment.
- Ease-out for things entering (they arrive and settle), ease-in for things leaving, ease-in-out for things moving on screen. Avoid linear motion for UI.
- Name a small set of duration and easing tokens and use only those.
- Animate `transform` and `opacity` by default; avoid animating layout properties (width, height, top, left) and avoid `transition: all`.

## Interruption

Interactions must be interruptible: a second click, a hover-out, or navigation away cancels or reverses cleanly. Never block input while an animation runs. Never hide content until an animation finishes: the page must read fully before any script runs, and motion only adds to it.

## Reduced motion

Respect `prefers-reduced-motion: reduce`, defined in this file only: remove non-essential motion, replace movement with an instant change or a simple fade, and stop auto-playing or looping animation. Essential feedback still occurs, just without travel. Content and functionality are identical with motion reduced and with scripting off.

## Interaction feedback beyond motion

- Hover tells the user something is interactive; it is never the only way to discover a function (touch has no hover).
- Pressed and loading states for any action that takes time; disable double submission.
- Optimistic updates where safe, with a visible undo for destructive actions instead of a confirmation dialog when undo is possible.
- Cursor, selection colour, caret colour and scrollbars belong to the design too; theme them from the palette when it matters to the identity.

## Verify on render

- Capture after motion settles; an element caught mid-animation is not a finding about layout.
- Emulate reduced motion (browser setting or Playwright `reducedMotion: 'reduce'`) and capture once: nothing is missing or invisible.
- Trigger the main interactions and confirm feedback appears, and that rapid repeated input does not break state.
