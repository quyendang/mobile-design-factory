# iOS control choice · SwiftUI

Read this before writing creative source and before the control audit. Choose by **intent and data type first**, appearance last. Use the system control when it fits the product need. Write a custom control only for real UX value or product identity, and give the reason in `customReason`. Never redraw a system control with shapes, icons and text.

Respect the project's deployment target (see `framework-profile.json`; the lab builds for iOS 18.0). Wrap newer APIs in `if #available`. Do not assume the newest OS.

Official sources: [HIG components](https://developer.apple.com/design/human-interface-guidelines/components) · [SwiftUI controls](https://developer.apple.com/documentation/swiftui/controls-and-indicators) · [Accessibility](https://developer.apple.com/design/human-interface-guidelines/accessibility). Confirm details there; this table is a starting point, not the authority.

| Intent · data | System control | Notes and states |
|---|---|---|
| Binary setting that applies immediately | `Toggle` | on, off, disabled. Not for actions. Use a checkmark row in a selection list instead of many toggles. |
| One of 2–5 peer views or filters | `Picker` + `.pickerStyle(.segmented)` | selected, disabled. Short labels. Not for navigation between app sections (use `TabView`). |
| One of many options | `Picker` (menu or `.navigationLink` style), `List` with checkmark | Menu for under ~7 options inline, navigation-link list for long sets. |
| Continuous value in a range | `Slider` | min/max labels, step, `accessibilityValue` with units. |
| Small integer change | `Stepper` | bounds, disabled at limits. Do not build −/+ circles plus chips. |
| Date or time | `DatePicker` (`.compact`, `.graphical`, `.wheel`) | Compact inline in forms; graphical for date-first tasks. |
| Free text | `TextField`, `SecureField`, `TextEditor` | `.textContentType`, `.keyboardType`, `.submitLabel`, `@FocusState`. Test keyboard and focus. |
| Search | `.searchable` | Scopes with `searchScopes`, suggestions with `searchSuggestions`. Not a custom field in the header. |
| Primary action of a screen | Toolbar `.primaryAction` or `.confirmationAction`; `Button` `.borderedProminent` when the action is the screen's purpose | Do not make every action a full-width pill. One prominent action per view at most. |
| Secondary actions on an item | `.contextMenu`, `.swipeActions`, `Menu` | Long press and swipe have VoiceOver custom actions automatically. |
| Destructive confirmation | `.confirmationDialog`, `Button(role: .destructive)` | Alerts only for important, rare interruptions. |
| Drill-down navigation | `NavigationStack` + `NavigationLink(value:)` | System back, large titles on top-level lists. No hand-drawn back arrows. |
| App sections | `TabView` | 3–5 tabs, persistent. Not a segmented control. |
| Focused subtask or detail | `.sheet` + `presentationDetents` | Drag indicator, `.large` at accessibility sizes. `.fullScreenCover` only for immersive tasks. |
| Grouped data | `List` (`.insetGrouped`, `.plain`), `Section`, `LabeledContent` | Rows, not cards. Do not wrap every section in a rounded card. |
| Progress | `ProgressView` (linear or circular), `Gauge` | Determinate when the fraction is known. |
| Status or count | `.badge` on tab or row, `Label` | Use badges sparingly. |
| Empty state | `ContentUnavailableView` | Title, symbol, one action at most. |
| Charts | Swift Charts (`LineMark`, `BarMark`, `AreaMark`, `SectorMark`) | Axis labels, `accessibilityLabel` summary, a scale that suits each series. |
| Feedback | `.sensoryFeedback` | Simulator cannot verify haptics: mark them `unverified` in the journey. |
| Icons | SF Symbols via `Label` and `Image(systemName:)` | Decorative icons are `accessibilityHidden`. Avoid an icon on every row. |

## Every control needs

Semantic purpose, the API used, `system` or `custom`, reference evidence (reference ids), the platform convention, interaction states (normal, pressed, selected, disabled, focused, loading as relevant), accessibility behavior, any known limitation, and a `customReason` for custom controls.

## Journey contract

Give each screen's root `.accessibilityIdentifier("screen.<id>")` and each tested control a stable identifier. Before each `screenshot` the test asserts `screen.<id>` exists. Steps: `screenshot, tap, longPress, swipe, drag, type, adjust (slider 0..1), expect (exists, label), back, keyboard, unverified`. Use `unverified` for anything the Simulator cannot prove (haptics, sensors, real network).
