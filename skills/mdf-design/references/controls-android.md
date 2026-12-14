# Android creative lab

Choose a control by the task. Use the fixed Compose Material 3 lab with minSdk 26. Respect system bars with Scaffold insets, use user-scalable text, and check dark theme and font scaling. Check each icon-only action for a spoken name and a 48 dp touch target. Test enabled, disabled, selected and error states where applicable.

| Task | Compose control | Verification |
|---|---|---|
| Navigate back | [TopAppBar](https://developer.android.com/develop/ui/compose/components/app-bars) with IconButton and AutoMirrored ArrowBack | Match system Back and avoid duplicate titles |
| Commit a change | [Button](https://developer.android.com/develop/ui/compose/components/button) | Check result and disabled state |
| Edit text | [OutlinedTextField](https://developer.android.com/develop/ui/compose/text/user-input) | Verify visible label and keyboard |
| Change a setting | [Switch](https://developer.android.com/develop/ui/compose/components/switch) | One semantic toggle per row |

Submit JSON via stdin to `mdf prototype --engine creative`. Supply 1–40 flat .kt files up to 400 KB total, exactly one `@Composable fun MdfApp()`, no package or Activity. Use Compose, AndroidX Activity and pure Kotlin imports. The fixed activity supplies Modifier, Box, setContent and testTagsAsResourceId. Never submit Gradle files, file or network access, reflection or native loading. Use original Compose drawing for visuals. SwiftUI image helpers are unavailable. Include controls with actual API names, states, conventions, a11y and reasons for custom controls. Include applications for mapped reference principles.

Use Modifier.testTag("screen.ID") on one visible node per screenshot and unique test tags on action targets. Start with a screenshot. Supported actions are tap, longPress, swipe, drag, type, adjust, back, keyboard, expect, screenshot and unverified. For type use ASCII letters, numbers, spaces, dots, commas, underscores and hyphens. Type taps the field and appends text. Expect checks tag existence and optional exact text or content description. Adjust taps a horizontal fraction. Follow actions with explicit assertions. Record unsupported behavior such as TalkBack announcements in unverified. See [Compose testing and UI Automator](https://developer.android.com/develop/ui/compose/testing/interoperability).

Use `mdf render --avd-home DIR --avd MDF-NAME` with an isolated AVD. For managed builds use the local Gradle workflow on the generated lab and pass --apk-sha256 for that exact debug APK. Use `mdf variant` for further configurations and inspect every image in `mdf check --packet`.
