import SwiftUI

struct Trail: Identifiable {
    let name: String
    let minutes: Int
    let distance: String
    let climb: Int
    var id: String { name }
}

let trails = [
    Trail(name: "Bờ sông", minutes: 24, distance: "2,1 km", climb: 8),
    Trail(name: "Vườn cây", minutes: 30, distance: "2,6 km", climb: 12),
    Trail(name: "Đồi thông", minutes: 48, distance: "3,4 km", climb: 95)
]

@main
struct TrailsApp: App {
    var body: some Scene { WindowGroup { TrailListView() } }
}

struct TrailListView: View {
    var body: some View {
        NavigationStack {
            List(trails) { trail in
                NavigationLink(destination: TrailDetailView(trail: trail)) {
                    Text(trail.name)
                }
            }
            .navigationTitle("Chọn tuyến")
        }
    }
}

struct TrailDetailView: View {
    let trail: Trail
    @State private var saved = false
    var body: some View {
        Form {
            Text(trail.distance)
            Text("\(trail.minutes) phút")
            Text("Leo dốc \(trail.climb) m")
            Button(saved ? "Đã lưu" : "Lưu tuyến") { saved.toggle() }
                .accessibilityIdentifier("trail.save")
        }.navigationTitle(trail.name)
    }
}
