import SwiftUI

struct Holding: Identifiable {
    let id: String
    let change: Int
}

struct PortfolioView: View {
    let holdings: [Holding]
    var body: some View {
        List(holdings.sorted { abs($0.change) > abs($1.change) }) { item in
            LabeledContent(item.id, value: item.change.formatted())
        }.navigationTitle("Portfolio impact")
    }
}
