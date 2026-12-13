struct SceneArt: View {
    let spec: ComponentSpec
    let dark: Bool
    var body: some View {
        Group {
            if spec.header == "grove" { Grove(dark: dark) }
            else { Landscape(dark: dark) }
        }.clipped().accessibilityHidden(true)
    }
}

struct RouteRow: View {
    let route: Flow.Step
    let spec: ComponentSpec
    let dark: Bool
    @Environment(\.dynamicTypeSize) private var type

    var body: some View {
        HStack(spacing: 14) {
            if !type.isAccessibilitySize && spec.hasScene {
                SceneArt(spec: spec, dark: dark).frame(width: 76, height: 76)
                    .clipShape(.rect(cornerRadius: 12))
            }
            VStack(alignment: .leading, spacing: 5) {
                Text(route.title).font(.headline)
                if let metrics = spec.metrics {
                    ForEach(metrics.prefix(1), id: \.label) { first in
                        Text(first.value).font(.subheadline.weight(.medium)).foregroundStyle(.tint)
                    }
                    let layout = type.isAccessibilitySize
                        ? AnyLayout(VStackLayout(alignment: .leading, spacing: 6))
                        : AnyLayout(HStackLayout(spacing: 12))
                    layout {
                        ForEach(metrics.dropFirst(), id: \.label) { metric in
                            HStack(spacing: 4) {
                                Image(systemName: metric.icon)
                                Text(metric.value)
                            }.accessibilityElement(children: .ignore)
                                .accessibilityLabel(metric.label + " " + metric.value)
                        }
                    }.font(.footnote).foregroundStyle(Palette(dark: dark).secondary)
                }
            }.monospacedDigit()
        }
        .fixedSize(horizontal: false, vertical: true)
        .padding(.vertical, 6)
        .accessibilityElement(children: .combine)
        .accessibilityIdentifier("route." + route.id)
    }
}

struct SavedRoutes: View {
    let routes: [Flow.Step]
    let flow: Flow
    let paint: Palette
    let remove: (String) -> Void

    var body: some View {
        List {
            ForEach(routes) { route in
                RouteRow(route: route, spec: flow.spec(route), dark: paint.dark)
                    .swipeActions {
                        Button("Remove from saved", systemImage: "bookmark.slash", role: .destructive) { remove(route.id) }
                    }
            }
        }
        .overlay {
            if routes.isEmpty {
                ContentUnavailableView("No saved walks yet", systemImage: "bookmark")
            }
        }
    }
}

struct ValueDetail: View {
    let step: Flow.Step
    let paint: Palette

    var body: some View {
        let parts = (step.body ?? "").split(separator: "\n", maxSplits: 1)
        ScrollView {
            VStack(spacing: 14) {
                if let value = parts.first {
                    let loss = value.hasPrefix("-") || value.hasPrefix("−")
                    Image(systemName: loss ? "arrow.down.right.circle.fill" : "arrow.up.right.circle.fill")
                        .font(.largeTitle).symbolRenderingMode(.hierarchical)
                        .foregroundStyle(loss ? paint.negative : paint.accent)
                        .accessibilityHidden(true)
                    Text(String(value)).font(.largeTitle.bold().monospacedDigit())
                        .foregroundStyle(loss ? paint.negative : paint.accent)
                }
                if parts.count == 2 {
                    Text(String(parts[1])).font(.body).foregroundStyle(paint.secondary)
                }
            }.multilineTextAlignment(.center).padding(24).frame(maxWidth: .infinity)
        }
    }
}
