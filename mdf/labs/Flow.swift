import SwiftUI

struct Flow: Decodable {
    struct Step: Decodable, Identifiable {
        struct Action: Decodable {
            let label: String
            let detail: String?
            let to: String
        }
        let id, title, layout: String
        let body: String?
        let actions: [Action]
    }
    let screens: [Step]
    let style: LabStyle
}

struct ComponentSpec: Decodable {
    struct Metric: Decodable {
        let label, value, icon: String
    }
    var navigationTitle, sectionTitle, presentation: String?
    var metrics: [Metric]?
    var header: String?
    var row: String?
    var values: [Int]?
    var unit: String?
    var caption: String?
    var symbol: String?
}

struct LabStyle: Decodable {
    let brand, symbol, reset, typeface: String
    let space, row, radius: CGFloat
    let components: [String: ComponentSpec]
    var design: Font.Design {
        switch typeface {
        case "serif": .serif
        case "rounded": .rounded
        default: .default
        }
    }
}

struct Palette {
    let dark: Bool
    var surface: Color { dark ? MDF_SURFACE_DARK : MDF_SURFACE_LIGHT }
    var ink: Color { dark ? MDF_INK_DARK : MDF_INK_LIGHT }
    var secondary: Color { dark ? MDF_SECONDARY_DARK : MDF_SECONDARY_LIGHT }
    var accent: Color { dark ? MDF_ACCENT_DARK : MDF_ACCENT_LIGHT }
    var negative: Color { dark ? MDF_NEGATIVE_DARK : MDF_NEGATIVE_LIGHT }
}

extension Flow {
    func screen(_ id: String) -> Step? { screens.first { $0.id == id } }
    func spec(_ step: Step) -> ComponentSpec { style.components[step.id] ?? ComponentSpec() }
}

extension ComponentSpec {
    var hasScene: Bool { header == "grove" || header == "landscape" }
}
