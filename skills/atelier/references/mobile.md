# Mobile apps

Native and cross-platform apps (SwiftUI or UIKit, Jetpack Compose, React Native or Expo, Flutter, Capacitor) get the whole workflow: the person's asks and anchors, three directions, a system, a build, an honest look at what rendered, a fresh critique. What changes is where the evidence comes from: `atelier.py capture` and `measure.js` read web pages, not a native screen. A mobile website or PWA is a website: use the web workflow at 390.

## Product, asks and anchors

The surface is "Mobile app" (product.md). Ask for two to four apps the person wishes theirs felt like; a store link or their own screenshots are enough. These screenshots stand in for the `atelier.py capture` that SKILL.md step 2 and direction.md require of web references: no live web capture is needed for an app's anchors. Save each anchor's screens in `review/references/<name>/` as PNGs (store screenshots, or screenshots the person sends) with a line on where they came from. Read genre, staples and energy off them as product.md says.

The platforms the app ships to are anchors it shares. Their conventions are staples, kept unless the brief says why not:

- **iOS (Human Interface Guidelines):** a tab bar of up to five destinations, a navigation stack with swipe back, sheets for focused tasks, large titles that collapse, system controls (switches, pickers, menus), the Dynamic Type scale.
- **Android (Material 3):** a navigation bar or rail, a top app bar, predictive back, bottom sheets, the type scale and shape scale, dynamic colour as a decision (adopt it, or say why the brand overrides it).
- **Cross-platform:** decide per platform or one shared look, and write the decision down. Shared look still uses each platform's back gesture, safe areas, system sheets and keyboard behaviour.

Mobile asks translate too: "native feel" means the platform's navigation, gestures, controls and haptics with no web-style substitutes; "fast" means the main task in the fewest taps, feedback within 100ms, skeletons rather than spinners; "smooth" means springs that follow the finger and can be interrupted.

## Direction

Write the brief and `review/directions.json` as for the web (direction.md). The direction board still renders faces and palettes. The pick is made from first-view sketches: each direction's key screen as a throwaway HTML page at 390×844 (and the dark variant when the app has one), whatever the app's stack, captured with `atelier.py capture` beside the anchors' screens (`atelier.py sheet`). A sketch is for choosing; the build is in the app's own code.

The contract's measured checks run on web captures only. For a native build, the picked entry is the reviewer's checklist: faces, palette roles, accent budget, type sizes, radii, motion stance, avoid and embrace lists.

## System in the platform's own mechanism

Tokens live where the platform expects them; components never hard-code a colour, size or font.

| Stack | Colour | Type | Shape and spacing |
|---|---|---|---|
| SwiftUI / UIKit | Asset-catalog colours with light and dark variants, named by role | A `Font` extension built on `.custom(_:size:relativeTo:)` so custom faces follow Dynamic Type | Constants in one file; `RoundedRectangle(cornerRadius:style: .continuous)` |
| Jetpack Compose | `MaterialTheme.colorScheme` (light and dark), or a `CompositionLocal` for extra roles | `Typography` in `sp`, never `dp` | `Shapes`, a spacing object |
| Flutter | `ColorScheme` in `ThemeData`, `ThemeExtension` for extra roles | `TextTheme`; respect `MediaQuery.textScalerOf` | `ThemeExtension` for radii and spacing |
| React Native / Expo | One theme module (or the project's Restyle, Unistyles, Tamagui or NativeWind) with light and dark | `allowFontScaling` left on; `maxFontSizeMultiplier` only where a layout truly cannot grow | Theme constants; `StyleSheet.create` |

Check every text and control colour pair with `atelier.py contrast FG BG …` before building; the thresholds are the web's (color.md).

## Composition and feel

- **Reach:** the primary action sits in the thumb zone (bottom half), one primary action per screen; destructive actions away from it.
- **Safe areas:** content clears the notch, the dynamic island, the home indicator and the keyboard; scrolling content may run under translucent bars, controls never.
- **Motion:** springs, not fixed durations (`.spring` in SwiftUI, `spring()` in Compose, `withSpring` in Reanimated, `SpringSimulation` in Flutter); transitions that keep a shared element (matched geometry, shared element transitions); gestures that track the finger and settle with its velocity. When motion is an ask, design it as a system (interaction.md).
- **Haptics:** to confirm a completed action, a selection change or an error, never as decoration (`UIImpactFeedbackGenerator` or `.sensoryFeedback`, `HapticFeedback`, `expo-haptics`).
- **Reduced motion:** honour the system setting (`accessibilityReduceMotion`, `AccessibilityInfo.isReduceMotionEnabled`, `MediaQuery.disableAnimations`, Android's animator duration scale): cross-fades instead of travel, no parallax, no looping motion.

## Accessibility, always

- Touch targets at least 44×44 pt on iOS and 48×48 dp on Android, the visible control or its hit area.
- Text grows to the largest accessibility size (iOS) and 200% font scale (Android) without truncation or overlap: layouts reflow, stacks turn vertical, nothing fixed-height holds text.
- Every control has a label, role or trait and state for VoiceOver and TalkBack; images carry a description or are hidden from them; focus order follows the reading order.
- Dark mode is designed, not inverted, when the app supports it.

## States

Each data screen gets its empty, loading, error and offline states; plus first run, permission denied (camera, location, notifications), long names and long translations, and the keyboard open over a form.

## Render and evidence

1. Run the app on a simulator or emulator, or a device. Capture each key screen and state at a small and a large phone, light and dark, and at the largest text size:
   - iOS: `xcrun simctl io booted screenshot review/passN/<device>-<screen>.png`; `xcrun simctl ui booted appearance dark`; `xcrun simctl ui booted content_size accessibility-extra-extra-extra-large`.
   - Android: `adb exec-out screencap -p > review/passN/<device>-<screen>.png`; `adb shell cmd uimode night yes`; `adb shell settings put system font_scale 2.0` (set it back to `1.0` after).
2. Reach states through the project's UI tests (XCUITest, Espresso or Compose tests, Maestro, Detox) when it has them; otherwise by hand, and name each capture for what it shows.
3. Audit with the platform's tools and report what ran: `performAccessibilityAudit()` in an XCUITest (iOS 17 and later) or Xcode's Accessibility Inspector; Espresso's `AccessibilityChecks` or Android's Accessibility Scanner.
4. When the app also builds for the web (Expo web, Flutter web, Capacitor), `atelier.py capture` of that build at 390 adds measured contrast, names and target sizes. Label it the web build, not the native rendering.
5. Put the build beside the anchors with `atelier.py sheet review/passN/*.png review/references/<name>/*.png --out review/passN/sheet.png`. Open every image before anyone judges it.

With no simulator, emulator or device, say "Not rendered on a device: no simulator available" in the report, review the code against this file, label that review code-only, and never describe a screen that was not seen.

## Critique and report

The fresh reviewer (critique.md) gets the device captures, the sheet beside the anchors, the asks, the brief and this file. Its rubric adds **Platform**: on each platform the app ships to, and only those, does it feel at home, or like a website in a phone frame? Measured findings come only from the platform audits and any web-build capture; everything else is the reviewer's judgment from the captures, and the report says which is which. Report the devices, OS versions, schemes and text sizes captured, and what was not.
