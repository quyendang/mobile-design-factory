import SwiftUI
import Charts

struct Route: Identifiable, Hashable {
    let id: String
    let name: String
    let minutes: Int
    let km: Double
    let climb: Int
    let profile: [Double]
}

let routes = [
    Route(id: "river", name: "Bờ sông", minutes: 24, km: 2.1, climb: 8, profile: [2, 3, 3, 4, 3, 5, 6, 5, 4, 4]),
    Route(id: "garden", name: "Vườn cây", minutes: 30, km: 2.6, climb: 12, profile: [4, 5, 7, 9, 8, 10, 12, 9, 7, 6]),
    Route(id: "hill", name: "Đồi thông", minutes: 55, km: 4.4, climb: 96, profile: [10, 18, 30, 46, 62, 80, 96, 70, 40, 20]),
]

@main
struct TrailsLab: App {
    var body: some Scene { WindowGroup { RootView() } }
}

struct RootView: View {
    @State private var budget = 30.0
    @State private var saved = Set<String>()
    @State private var showSaved = false
    private var fitting: [Route] { routes.filter { Double($0.minutes) <= budget } }

    var body: some View {
        NavigationStack {
            List {
                Section {
                    LabeledContent("Thời gian bạn có") {
                        Text("\(Int(budget)) phút").monospacedDigit().contentTransition(.numericText())
                    }
                    Slider(value: $budget, in: 15...60, step: 5) {
                        Text("Thời gian")
                    } minimumValueLabel: {
                        Text("15").font(.caption).foregroundStyle(.secondary)
                    } maximumValueLabel: {
                        Text("60").font(.caption).foregroundStyle(.secondary)
                    }
                    .accessibilityIdentifier("budget")
                    .accessibilityValue("\(Int(budget)) phút")
                } footer: {
                    Text("Chỉ hiện tuyến đi hết trong khoảng thời gian này.")
                }
                if !fitting.isEmpty {
                    Section("\(fitting.count) tuyến phù hợp") {
                        ForEach(fitting) { route in
                            NavigationLink(value: route) {
                                RouteRow(route: route, isSaved: saved.contains(route.id))
                            }
                            .accessibilityIdentifier("route.\(route.id)")
                        }
                    }
                }
            }
            .accessibilityIdentifier("screen.start")
            .overlay(alignment: .bottom) {
                if fitting.isEmpty {
                    ContentUnavailableView("Chưa có tuyến ngắn như vậy", systemImage: "figure.walk",
                                           description: Text("Kéo thanh thời gian sang phải."))
                        .accessibilityIdentifier("empty.routes")
                        .padding(.bottom, 120)
                }
            }
            .animation(.default, value: fitting)
            .navigationTitle("Đi bộ")
            .navigationDestination(for: Route.self) { RouteDetail(route: $0, saved: $saved) }
            .toolbar {
                ToolbarItem(placement: .topBarTrailing) {
                    Button("Đã lưu", systemImage: saved.isEmpty ? "bookmark" : "bookmark.fill") { showSaved = true }
                        .accessibilityIdentifier("open-saved")
                }
            }
            .sheet(isPresented: $showSaved) { SavedSheet(saved: $saved) }
        }
    }
}

struct RouteRow: View {
    let route: Route
    let isSaved: Bool

    var body: some View {
        HStack(spacing: 16) {
            VStack(alignment: .leading, spacing: 2) {
                HStack(spacing: 6) {
                    Text(route.name).font(.body.weight(.semibold))
                    if isSaved { Image(systemName: "bookmark.fill").font(.caption).foregroundStyle(.tint) }
                }
                Text("\(route.minutes) phút · \(route.km.formatted(.number.precision(.fractionLength(1)))) km")
                    .font(.subheadline).foregroundStyle(.secondary).monospacedDigit()
            }
            Spacer()
            Chart(Array(route.profile.enumerated()), id: \.offset) { point in
                LineMark(x: .value("Đoạn", point.offset), y: .value("Độ cao", point.element))
                    .interpolationMethod(.catmullRom)
            }
            .chartXAxis(.hidden).chartYAxis(.hidden)
            .chartYScale(domain: 0...100)
            .frame(width: 64, height: 28)
            .accessibilityHidden(true)
        }
        .padding(.vertical, 4)
        .accessibilityElement(children: .combine)
    }
}

struct RouteDetail: View {
    let route: Route
    @Binding var saved: Set<String>
    private var isSaved: Bool { saved.contains(route.id) }

    var body: some View {
        List {
            Section {
                Chart(Array(route.profile.enumerated()), id: \.offset) { point in
                    AreaMark(x: .value("Đoạn", point.offset), y: .value("Độ cao", point.element))
                        .foregroundStyle(.tint.opacity(0.18))
                        .interpolationMethod(.catmullRom)
                    LineMark(x: .value("Đoạn", point.offset), y: .value("Độ cao", point.element))
                        .interpolationMethod(.catmullRom)
                }
                .chartXAxis(.hidden)
                .chartYAxis { AxisMarks(position: .leading, values: .automatic(desiredCount: 3)) }
                .frame(height: 140)
                .accessibilityLabel("Độ cao dọc tuyến, cao nhất \(route.climb) mét")
            } header: {
                Text("Độ cao")
            }
            Section {
                LabeledContent("Thời gian", value: "\(route.minutes) phút")
                LabeledContent("Quãng đường", value: "\(route.km.formatted(.number.precision(.fractionLength(1)))) km")
                LabeledContent("Leo dốc", value: "\(route.climb) m")
            }
            .monospacedDigit()
        }
        .accessibilityIdentifier("screen.\(route.id)")
        .navigationTitle(route.name)
        .toolbar {
            ToolbarItem(placement: .primaryAction) {
                Button(isSaved ? "Bỏ lưu" : "Lưu", systemImage: isSaved ? "bookmark.fill" : "bookmark") {
                    if isSaved { saved.remove(route.id) } else { saved.insert(route.id) }
                }
                .accessibilityIdentifier("save")
            }
        }
        .sensoryFeedback(.success, trigger: isSaved) { _, new in new }
    }
}

struct SavedSheet: View {
    @Binding var saved: Set<String>
    @Environment(\.dismiss) private var dismiss

    var body: some View {
        NavigationStack {
            List {
                ForEach(routes.filter { saved.contains($0.id) }) { route in
                    RouteRow(route: route, isSaved: false)
                        .accessibilityIdentifier("saved.\(route.id)")
                        .swipeActions {
                            Button("Bỏ lưu", systemImage: "bookmark.slash", role: .destructive) { saved.remove(route.id) }
                                .accessibilityIdentifier("unsave")
                        }
                }
            }
            .accessibilityIdentifier("screen.saved-garden")
            .overlay {
                if saved.isEmpty {
                    ContentUnavailableView("Chưa lưu tuyến nào", systemImage: "bookmark")
                        .accessibilityIdentifier("empty.saved")
                }
            }
            .navigationTitle("Đã lưu")
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { Button("Xong") { dismiss() } }
        }
        .presentationDetents([.medium, .large])
    }
}
