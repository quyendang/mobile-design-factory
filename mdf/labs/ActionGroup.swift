struct ActionGroup: View {
    let step: Flow.Step
    let flow: Flow
    let paint: Palette
    var isSaved = false
    let open: (Flow.Step) -> Void
    @Environment(\.dynamicTypeSize) private var type
    private var spec: ComponentSpec { flow.spec(step) }

    var body: some View {
        ForEach(step.actions.indices, id: \.self) { i in
            let item = step.actions[i]
            if let target = flow.screen(item.to), let mode = flow.spec(target).presentation {
                if mode == "saved" {
                    Button { open(target) } label: {
                        Label(isSaved ? target.title : item.label, systemImage: isSaved ? "bookmark.fill" : "bookmark")
                            .font(.headline).foregroundStyle(paint.surface)
                            .frame(maxWidth: .infinity, minHeight: 28)
                    }
                    .modifier(ProminentAction())
                    .accessibilityIdentifier("choice." + String(i))
                } else {
                    Button { open(target) } label: {
                        row(item, index: i).contentShape(Rectangle())
                    }.buttonStyle(.plain).accessibilityIdentifier("choice." + String(i))
                }
            } else {
                NavigationLink(value: item.to) { row(item, index: i) }
                    .accessibilityIdentifier("choice." + String(i))
            }
        }
    }

    @ViewBuilder private func row(_ action: Flow.Step.Action, index: Int) -> some View {
        if step.layout == "compare", let route = flow.screen(action.to), flow.spec(route).metrics != nil {
            RouteRow(route: route, spec: flow.spec(route), dark: paint.dark)
        } else {
            HStack(spacing: 12) {
                if spec.row == "duration", let values = spec.values {
                    DurationDial(minutes: values[index], tint: paint.accent)
                } else if spec.row == "rank" {
                    Text((index+1).formatted()).font(.body.monospacedDigit())
                        .foregroundStyle(paint.secondary).frame(minWidth: 22)
                        .accessibilityLabel("Hạng " + String(index+1))
                }
                let vertical = type.isAccessibilitySize || !["rank","duration"].contains(spec.row ?? "")
                let layout = vertical ? AnyLayout(VStackLayout(alignment: .leading, spacing: 4))
                                      : AnyLayout(HStackLayout(spacing: 8))
                layout {
                    Text(action.label).font(spec.row == "rank" ? .headline : .body)
                        .frame(maxWidth: .infinity, alignment: .leading)
                    if let detail = action.detail, !detail.isEmpty {
                        if spec.row == "rank" {
                            Text(detail).monospacedDigit().font(.headline)
                                .foregroundStyle((spec.values?[index] ?? 0) < 0 ? paint.negative : paint.accent)
                        } else {
                            Text(detail).foregroundStyle(paint.secondary)
                        }
                    }
                }
            }
            .fixedSize(horizontal: false, vertical: true)
            .frame(minHeight: 44)
            .padding(.vertical, flow.style.row / 2)
        }
    }
}

private struct ProminentAction: ViewModifier {
    @ViewBuilder func body(content: Content) -> some View {
        if #available(iOS 26.0, *) {
            content.buttonStyle(.glassProminent).controlSize(.large)
        } else {
            content.buttonStyle(.borderedProminent).controlSize(.large).buttonBorderShape(.capsule)
        }
    }
}

private struct DurationDial: View {
    let minutes: Int
    let tint: Color
    var body: some View {
        Gauge(value: Double(minutes), in: 0...60) {
            Image(systemName: "figure.walk")
        } currentValueLabel: {
            Image(systemName: "figure.walk").foregroundStyle(tint)
        }
        .gaugeStyle(.accessoryCircularCapacity)
        .tint(tint)
        .accessibilityHidden(true)
    }
}
