# Consistency across screens

Use the creative engine for SwiftUI and Compose. For new multi-screen product flows with at least five distinct screens start with `--consistency` and `--identity`. Preserve current options when resuming. Keep initial direction exploration focused on the same representative task screens. Apply the rules to the full journey only, after selection. For smaller flows the full creative payload can opt in by supplying consistency directly.

## Author the shared rules

Read the selected direction, product-identity.json when available, existing design system and explicit product constraints. Name concrete color roles including dark mode, type styles and scaling, spacing, reusable components and one product-specific identity cue. Reuse theme values and native components from shared code. Do not hard-code individual screens to match a screenshot. Keep the same meaning for colors and states. Let the task determine composition. A comparison might need a scale, a detail needs hierarchy, and a saved collection should reuse recognizable rows. Account for empty, exceptional and large text states.

Include `consistency` beside files, journey and controls in the full prototype. See [a five-screen example](trails-consistency.json). The anchor is a captured screen ID representative of the product. Rules contains five nonempty strings named color, typography, spacing, components and identity. Screens maps every distinct screenshot ID to task, layout (a lowercase hyphenated layout family), cue and controls (array of declared control IDs). Describe what should be visible. Use truthful layout families even when intentionally shared. Keep personal notes and private sources out of the packet.

When extending this run, read consistency.json. Preserve the anchor, rules and prior screen coverage. Add the new screens to the journey and describe their cues. The first specification for each screen remains available for comparison. Use rerun selection only for an intentional redefinition of the product. For a separate project or run, use the existing product's approved rules as input when available. There is no automatic cross-project transfer.

## Review

After native rendering, use `mdf check --packet`. Inspect every listed runtime image. Compare within the same render using consistency.compareTo. Compare typography, colors, spacing, components, identity cues and layout against the rules and the assigned frame. Distinguish deliberate task differences and Dynamic Type adaptations from drift. Check sharedLayout, changed, identicalPixels and similarStructure hints visually. Similar edge density is a heuristic. Reuse of a familiar control is often correct.

The independent critic or human includes a consistency object inside every frames entry. Use comparedTo (exact paired filename), observation (specific comparison of both screens) and drift (array of affected axes from consistency.axes, empty if aligned). Each frame with drift also needs a localized design issue with a rect using its own pixels. A major or blocking issue goes through the normal refinement gate. A minor issue is recorded. Never manufacture approval or judge accessibility from screenshots alone.
