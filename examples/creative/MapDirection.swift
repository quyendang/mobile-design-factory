import SwiftUI
import MapKit
import Charts

struct Route: Identifiable, Hashable {
    let id: String
    let name: String
    let minutes: Int
    let km: Double
    let climb: Int
    let points: [[Double]]
    let profile: [Double]
    var coordinates: [CLLocationCoordinate2D] { points.map { CLLocationCoordinate2D(latitude: $0[0], longitude: $0[1]) } }
    static func == (a: Route, b: Route) -> Bool { a.id == b.id }
    func hash(into h: inout Hasher) { h.combine(id) }
}

let routes = [
    Route(id: "river", name: "Bờ sông", minutes: 24, km: 2.1, climb: 8,
          points: [[21.0545, 105.8200], [21.0560, 105.8240], [21.0590, 105.8270], [21.0620, 105.8290]],
          profile: [2, 3, 3, 4, 3, 5, 6, 5, 4, 4]),
    Route(id: "garden", name: "Vườn cây", minutes: 30, km: 2.6, climb: 12,
          points: [[21.0480, 105.8320], [21.0500, 105.8360], [21.0530, 105.8350], [21.0545, 105.8390], [21.0520, 105.8420]],
          profile: [4, 5, 7, 9, 8, 10, 12, 9, 7, 6]),
    Route(id: "hill", name: "Đồi thông", minutes: 55, km: 4.4, climb: 96,
          points: [[21.0650, 105.8150], [21.0700, 105.8180], [21.0740, 105.8230], [21.0770, 105.8200], [21.0800, 105.8260]],
          profile: [10, 18, 30, 46, 62, 80, 96, 70, 40, 20]),
]

@main
struct MapDirectionLab: App {
    var body: some Scene { WindowGroup { MapRoot() } }
}

struct MapRoot: View {
    @State private var budget = 30.0
    @State private var path: [Route] = []
    @State private var detent: PresentationDetent = .fraction(0.45)
    private var fitting: [Route] { routes.filter { Double($0.minutes) <= budget } }
    private var focus: String? { path.last?.id }

    var body: some View {
        Map(initialPosition: .region(MKCoordinateRegion(center: CLLocationCoordinate2D(latitude: 21.059, longitude: 105.829),
                                                       span: MKCoordinateSpan(latitudeDelta: 0.045, longitudeDelta: 0.045)))) {
            ForEach(fitting) { route in
                MapPolyline(coordinates: route.coordinates)
                    .stroke(route.id == focus || focus == nil ? Color.orange : Color.orange.opacity(0.35),
                            style: StrokeStyle(lineWidth: route.id == focus ? 7 : 5, lineCap: .round, lineJoin: .round))
                if let start = route.coordinates.first {
                    Annotation(route.name, coordinate: start, anchor: .center) {
                        Text("\(route.minutes)")
                            .font(.system(.caption, design: .rounded, weight: .bold)).monospacedDigit()
                            .padding(.horizontal, 6).padding(.vertical, 3)
                            .background(.orange, in: .capsule).foregroundStyle(.white)
                    }
                }
            }
        }
        .mapStyle(.standard(elevation: .realistic, pointsOfInterest: .excludingAll))
        .sheet(isPresented: .constant(true)) {
            RouteSheet(budget: $budget, path: $path, fitting: fitting)
                .presentationDetents([.height(140), .fraction(0.45), .large], selection: $detent)
                .presentationBackgroundInteraction(.enabled(upThrough: .fraction(0.45)))
                .interactiveDismissDisabled()
        }
    }
}

struct RouteSheet: View {
    @Binding var budget: Double
    @Binding var path: [Route]
    let fitting: [Route]

    var body: some View {
        NavigationStack(path: $path) {
            List {
                Section {
                    HStack(alignment: .firstTextBaseline) {
                        Text("Đi trong").foregroundStyle(.secondary)
                        Text("\(Int(budget))").font(.system(.title, design: .rounded, weight: .semibold)).monospacedDigit()
                            .contentTransition(.numericText())
                        Text("phút").foregroundStyle(.secondary)
                    }
                    Slider(value: $budget, in: 15...60, step: 5) { Text("Thời gian") }
                        .accessibilityIdentifier("budget").accessibilityValue("\(Int(budget)) phút")
                }
                Section {
                    ForEach(fitting) { route in
                        NavigationLink(value: route) {
                            HStack(spacing: 14) {
                                VStack(spacing: 0) {
                                    Text("\(route.minutes)").font(.system(.title2, design: .rounded, weight: .semibold)).monospacedDigit()
                                    Text("phút").font(.caption2).foregroundStyle(.secondary)
                                }
                                .frame(minWidth: 44)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(route.name).font(.headline)
                                    Text("\(route.km.formatted(.number.precision(.fractionLength(1)))) km · leo \(route.climb) m")
                                        .font(.subheadline).foregroundStyle(.secondary).monospacedDigit()
                                }
                            }
                            .accessibilityElement(children: .combine)
                        }
                        .accessibilityIdentifier("route.\(route.id)")
                    }
                } header: {
                    Text("\(fitting.count) tuyến vừa thời gian")
                }
            }
            .accessibilityIdentifier("screen.start")
            .listStyle(.plain)
            .navigationTitle("Tuyến gần Hồ Tây")
            .navigationBarTitleDisplayMode(.inline)
            .navigationDestination(for: Route.self) { RouteCard(route: $0) }
        }
    }
}

struct RouteCard: View {
    let route: Route
    @State private var saved = false

    var body: some View {
        List {
            Section {
                HStack(spacing: 28) {
                    metric("\(route.minutes)", "phút")
                    metric(route.km.formatted(.number.precision(.fractionLength(1))), "km")
                    metric("\(route.climb)", "m leo")
                }
                .padding(.vertical, 4)
            }
            Section("Độ cao") {
                Chart(Array(route.profile.enumerated()), id: \.offset) { point in
                    AreaMark(x: .value("Đoạn", point.offset), y: .value("Mét", point.element))
                        .foregroundStyle(.orange.opacity(0.2)).interpolationMethod(.catmullRom)
                    LineMark(x: .value("Đoạn", point.offset), y: .value("Mét", point.element))
                        .foregroundStyle(.orange).interpolationMethod(.catmullRom)
                }
                .chartXAxis(.hidden)
                .chartYAxis { AxisMarks(position: .leading, values: .automatic(desiredCount: 3)) { value in
                    AxisGridLine(); AxisValueLabel { if let m = value.as(Double.self) { Text("\(Int(m)) m") } }
                } }
                .frame(height: 120)
                .accessibilityLabel("Độ cao dọc tuyến, cao nhất \(route.climb) mét")
            }
        }
        .accessibilityIdentifier("screen.\(route.id)")
        .listStyle(.plain)
        .navigationTitle(route.name)
        .navigationBarTitleDisplayMode(.inline)
        .safeAreaInset(edge: .bottom) {
            HStack(spacing: 12) {
                Button(saved ? "Đã lưu" : "Lưu", systemImage: saved ? "bookmark.fill" : "bookmark") { saved.toggle() }
                    .buttonStyle(.bordered).accessibilityIdentifier("save")
                Button("Bắt đầu đi", systemImage: "figure.walk") {}
                    .buttonStyle(.borderedProminent).accessibilityIdentifier("start-walk")
            }
            .tint(.orange)
            .controlSize(.large)
            .padding(.horizontal).padding(.bottom, 8)
        }
        .sensoryFeedback(.success, trigger: saved) { _, new in new }
    }

    private func metric(_ value: String, _ unit: String) -> some View {
        VStack(alignment: .leading, spacing: 0) {
            Text(value).font(.system(.title2, design: .rounded, weight: .semibold)).monospacedDigit()
            Text(unit).font(.caption).foregroundStyle(.secondary)
        }
        .accessibilityElement(children: .combine)
    }
}
