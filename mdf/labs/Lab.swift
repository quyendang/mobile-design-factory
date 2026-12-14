@main
struct LabApp: App {
    private let flow = try! JSONDecoder().decode(Flow.self, from: Data(base64Encoded: "MDF_PAYLOAD")!)

    var body: some Scene {
        WindowGroup { LabNavigation(flow: flow) }
    }
}

struct LabNavigation: View {
    let flow: Flow
    @Environment(\.dynamicTypeSize) private var type
    @State private var stack = [String]()
    @State private var presented: Flow.Step?
    @State private var savedIDs = Set<String>()
    @Environment(\.colorScheme) private var scheme
    private var paint: Palette { Palette(dark: scheme == .dark) }

    var body: some View {
        NavigationStack(path: $stack) {
            page(flow.screens[0])
                .navigationDestination(for: String.self) { key in
                    if let step = flow.screen(key) { page(step) }
                }
        }
        .sheet(item: $presented) { result in
            let presentation = flow.spec(result).presentation
            NavigationStack {
                if presentation == "saved" {
                    SavedRoutes(routes: flow.screens.filter { savedIDs.contains($0.id) },
                                flow: flow, paint: paint, remove: { savedIDs.remove($0) })
                        .navigationTitle(result.title)
                        .toolbar {
                            ToolbarItem(placement: .confirmationAction) {
                                Button("Xong") {
                                    stack.removeAll()
                                    presented = nil
                                }.accessibilityIdentifier("reset")
                            }
                        }
                } else {
                    ValueDetail(step: result, paint: paint)
                        .navigationTitle(result.title)
                        .navigationBarTitleDisplayMode(.inline)
                        .toolbar {
                            ToolbarItem(placement: .cancellationAction) {
                                Button("Đóng", systemImage: "xmark") { presented = nil }
                                    .accessibilityIdentifier("reset")
                            }
                        }
                }
            }
            .presentationDetents(type.isAccessibilitySize ? [.large] : [.medium, .large])
            .presentationDragIndicator(.visible)
            .tint(paint.accent)
        }
        .tint(paint.accent)
        .sensoryFeedback(.success, trigger: savedIDs.count) { old, new in new > old }
    }

    private func page(_ step: Flow.Step) -> some View {
        StepView(step: step, flow: flow, paint: paint, isSaved: savedIDs.contains(step.id),
                 open: { result in
                     if flow.spec(result).presentation == "saved" { savedIDs.insert(step.id) }
                     presented = result
                 }, reset: { stack.removeAll() })
        .toolbar {
            if step.id == flow.screens.first?.id,
               let collection = flow.screens.first(where: { flow.spec($0).presentation == "saved" }) {
                ToolbarItem(placement: .topBarTrailing) {
                    Button(collection.title, systemImage: savedIDs.isEmpty ? "bookmark" : "bookmark.fill") {
                        presented = collection
                    }.accessibilityIdentifier("collection")
                }
            }
        }
    }
}

struct StepView: View {
    let step: Flow.Step
    let flow: Flow
    let paint: Palette
    let isSaved: Bool
    let open: (Flow.Step) -> Void
    let reset: () -> Void
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @State private var showChart = true
    @Environment(\.dynamicTypeSize) private var type
    private var spec: ComponentSpec { flow.spec(step) }
    private var isChart: Bool { spec.header == "balance" && !type.isAccessibilitySize }

    var body: some View {
        List {
            if !type.isAccessibilitySize && step.layout != "compare" && spec.hasScene {
                SceneArt(spec: spec, dark: paint.dark)
                    .frame(height: spec.metrics == nil ? 190 : 218)
                    .listRowInsets(EdgeInsets())
                    .listRowBackground(Color.clear)
            }
            if isChart, showChart, let values = spec.values {
                BalanceChart(actions: step.actions, values: values, spec: spec, paint: paint)
                    .accessibilityIdentifier("chart.plot")
            }
            if let metrics = spec.metrics {
                Section {
                    ForEach(metrics, id: \.label) { metric in
                        LabeledContent {
                            Text(metric.value).monospacedDigit().foregroundStyle(paint.secondary)
                        } label: {
                            Label(metric.label, systemImage: metric.icon)
                        }.frame(minHeight: 44)
                    }
                }
            }
            if step.layout == "result" {
                if let body = step.body { Text(body) }
                Button(flow.style.reset, action: reset).accessibilityIdentifier("reset")
            } else if spec.row != "primary" {
                Section {
                    ActionGroup(step: step, flow: flow, paint: paint, open: open)
                } header: {
                    if let title = spec.sectionTitle {
                        Text(title).font(.system(.title3, design: flow.style.design, weight: .bold)).foregroundStyle(Color.primary).textCase(nil)
                    }
                } footer: {
                    if let note = step.body, spec.metrics == nil { Text(note).foregroundStyle(paint.secondary) }
                }
            } else if let body = step.body, spec.metrics == nil {
                Text(body)
            }
        }
        .listStyle(.insetGrouped)
        .navigationTitle(spec.navigationTitle ?? step.title)
        .navigationBarTitleDisplayMode(.large)
        .toolbar {
            if isChart {
                ToolbarItem(placement: .topBarTrailing) {
                    Button(showChart ? "Ẩn biểu đồ" : "Hiện biểu đồ",
                           systemImage: showChart ? "chart.bar.fill" : "chart.bar") {
                        withAnimation(reduceMotion ? nil : .default) { showChart.toggle() }
                    }.accessibilityIdentifier("chart.visibility")
                }
            }
        }
        .safeAreaInset(edge: .bottom) {
            if spec.row == "primary" {
                ActionGroup(step: step, flow: flow, paint: paint, isSaved: isSaved, open: open)
                    .padding(.horizontal, flow.style.space)
                    .padding(.vertical, 10)
            }
        }
    }
}
