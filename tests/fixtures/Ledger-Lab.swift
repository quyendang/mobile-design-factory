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
    var surface: Color { dark ? Color(red: 0.10980, green: 0.10980, blue: 0.11765) : Color(red: 1.00000, green: 1.00000, blue: 1.00000) }
    var ink: Color { dark ? Color(red: 1.00000, green: 1.00000, blue: 1.00000) : Color(red: 0.00000, green: 0.00000, blue: 0.00000) }
    var secondary: Color { dark ? Color(red: 0.78039, green: 0.78039, blue: 0.80000) : Color(red: 0.38431, green: 0.38431, blue: 0.40784) }
    var accent: Color { dark ? Color(red: 0.63137, green: 0.73333, blue: 1.00000) : Color(red: 0.15294, green: 0.27843, blue: 0.73333) }
    var negative: Color { dark ? Color(red: 1.00000, green: 0.66667, blue: 0.57647) : Color(red: 0.69412, green: 0.23137, blue: 0.15686) }
}

extension Flow {
    func screen(_ id: String) -> Step? { screens.first { $0.id == id } }
    func spec(_ step: Step) -> ComponentSpec { style.components[step.id] ?? ComponentSpec() }
}

extension ComponentSpec {
    var hasScene: Bool { header == "grove" || header == "landscape" }
}

struct Landscape: View {
    let dark: Bool
    var body: some View {
        Canvas { context, size in
            let w = size.width, h = size.height
            func color(_ day: UInt32, _ night: UInt32) -> Color {
                let hex = dark ? night : day
                return Color(red: Double(hex >> 16) / 255, green: Double((hex >> 8) & 255) / 255,
                             blue: Double(hex & 255) / 255)
            }
            func point(_ x: CGFloat, _ y: CGFloat) -> CGPoint { .init(x: x*w, y: y*h) }
            let sky = [color(0x95CFCD,0x092536),color(0xFAE4B4,0x35596B),color(0xFDB982,0x88787C)]
            context.fill(Path(CGRect(origin: .zero, size: size)),with: .linearGradient(
                Gradient(colors: sky),startPoint: .zero,endPoint: point(0,0.64)))
            let sun = point(0.695,0.32), r = min(w,h)*0.135
            for scale in [1.54,1.22,1.0] as [CGFloat] {
                let radius = scale*r
                let disk = CGRect(x:sun.x-radius,y:sun.y-radius,width:2*radius,height:2*radius)
                context.fill(Path(ellipseIn: disk), with: .color(color(0xFFF4C6,0xF8F4E4).opacity(scale==1 ? 1 : 0.18)))
            }
            for i in 0..<4 {
                var bird=Path()
                let x = 0.33 + CGFloat(i)*0.047, y = 0.18 + CGFloat((i*3)%4)*0.026
                bird.move(to: point(x,y))
                bird.addQuadCurve(to: point(x+0.013,y+0.013),control:point(x+0.01,y))
                bird.addQuadCurve(to: point(x+0.029,y),control:point(x+0.019,y))
                context.stroke(bird,with:.color(color(0x446D68,0xCEDFE2)),lineWidth:1.15)
            }
            func ridge(_ coords: [(CGFloat,CGFloat)], _ tint: Color) {
                var p=Path()
                p.move(to:point(0,1))
                for (x,y) in coords { p.addLine(to:point(x,y)) }
                p.addLine(to:point(1,1))
                p.closeSubpath()
                context.fill(p,with:.color(tint))
            }
            ridge([(0,0.38),(0.17,0.3),(0.31,0.45),(0.4,0.41),(0.47,0.34),(0.51,0.37),(0.55,0.33),(0.7,0.5),(0.83,0.34),(1,0.42)],color(0xA4BAA1,0x506977))
            ridge([(0,0.24),(0.17,0.38),(0.23,0.39),(0.46,0.6),(0.54,0.58),(0.59,0.54),(0.73,0.48),(0.8,0.39),(1,0.28)],color(0x638F83,0x294B53))
            ridge([(0,0.48),(0.12,0.5),(0.22,0.54),(0.37,0.64),(0.49,0.65),(0.57,0.61),(0.69,0.57),(0.91,0.51),(1,0.41)],color(0x357769,0x173E43))
            var water=Path()
            water.move(to:point(0.61,0.63))
            water.addCurve(to:point(0.39,0.77),control1:point(0.84,0.7),control2:point(0.22,0.67))
            water.addCurve(to:point(0.54,1),control1:point(0.56,0.86),control2:point(0.88,0.86))
            water.addLine(to:point(0.17,1))
            water.addCurve(to:point(0.305,0.78),control1:point(0.7,0.9),control2:point(0.36,0.86))
            water.addCurve(to:point(0.61,0.63),control1:point(0.22,0.67),control2:point(0.8,0.69))
            context.fill(water,with:.linearGradient(Gradient(colors:[color(0xFFE4AA,0xB5D3D3),color(0x86C9BB,0x4D8192)]),startPoint:point(0,0.62),endPoint:point(0,1)))
            func tree(_ x:CGFloat,_ base:CGFloat,_ height:CGFloat,_ tint:Color) {
                var p=Path()
                let center=point(x,base)
                for j in 0..<6 {
                    let span=height*(0.06+CGFloat(j)*0.018)
                    let top=center.y-height*(1-0.124*CGFloat(j))
                    p.move(to:CGPoint(x:center.x,y:top))
                    p.addLine(to:CGPoint(x:center.x-span,y:top+height*0.3))
                    p.addLine(to:CGPoint(x:center.x+span,y:top+height*0.3))
                    p.closeSubpath()
                }
                context.fill(p,with:.color(tint))
                context.fill(Path(CGRect(x:center.x-height*0.012,y:center.y-height*0.22,width:height*0.024,height:height*0.22)),with:.color(tint))
            }
            for i in 0..<87 {
                let x=CGFloat(i)/86
                let edge=abs(x-0.5)*2
                let base=0.63+edge*0.035
                let length=h*(0.04+edge*0.13)*CGFloat(5+(i*47)%11)/15
                tree(x,base,length,color(0x357769,0x173E43))
            }
            let pine=color(0x134F43,0x0B302E)
            ridge([(0,0.68),(0.24,0.84),(0.42,0.92),(0.5,1),(0.6,0.94),(0.79,0.77),(1,0.67)],pine)
            for i in 0..<28 {
                let x=CGFloat(i)/70
                let height=(0.44-x)*h*CGFloat(4+i*31%9)/9
                tree(x,0.75+x*0.6,height,pine)
                tree(1-x,0.72+x*0.64,height*0.84,pine)
            }
            let front=color(0x083B33,0x061F21)
            for x in [0.02,0.115,0.19,0.805,0.94,0.995] as [CGFloat] {
                tree(x,1.05,h*(0.34+abs(0.5-x)*0.55+0.13*sin(x*48)),front)
            }
        }
    }
}

struct Grove: View {
    let dark: Bool
    var body: some View {
        Canvas { context, size in
            let w = size.width, h = size.height
            func color(_ day: UInt32, _ night: UInt32) -> Color {
                let hex = dark ? night : day
                return Color(red: Double(hex >> 16) / 255, green: Double((hex >> 8) & 255) / 255,
                             blue: Double(hex & 255) / 255)
            }
            func disk(_ x: CGFloat, _ y: CGFloat, _ r: CGFloat, _ tint: Color) {
                context.fill(Path(ellipseIn:CGRect(x:x-r,y:y-r,width:2*r,height:2*r)),with:.color(tint))
            }
            let top = color(0x9FD4C9,0x132D41)
            let horizon = color(0xFFE8BD,0x50737A)
            context.fill(Path(CGRect(origin:.zero,size:size)),with:.linearGradient(
                Gradient(colors:[top,horizon]),startPoint:.zero,endPoint:.init(x:0,y:h*0.6)))
            disk(w*0.47,h*0.34,h*0.13,color(0xFFF8D3,0xD5EFDC))
            for i in 0..<3 {
                let y = h*(0.45+CGFloat(i)*0.12)
                let x = i==1 ? w*0.45 : -w*0.45
                let land = [color(0xABC897,0x3C6265),color(0x77A47C,0x244D4F),color(0x4A8A62,0x133D38)]
                context.fill(Path(ellipseIn:CGRect(x:x,y:y,width:1.68*w,height:1.6*h)),with:.color(land[i]))
            }
            var path=Path()
            path.move(to:.init(x:w*0.49,y:h*0.64))
            path.addCurve(to:.init(x:w*0.63,y:h),control1:.init(x:w*0.36,y:h*0.8),control2:.init(x:w*0.7,y:h*0.74))
            path.addLine(to:.init(x:w*0.29,y:h))
            path.addCurve(to:.init(x:w*0.49,y:h*0.64),control1:.init(x:w*0.74,y:h*0.83),control2:.init(x:w*0.24,y:h*0.8))
            context.fill(path,with:.color(color(0xF1C68C,0x638779)))
            for i in 0..<5 {
                for side in [1,-1] as [CGFloat] {
                    let distance = CGFloat(i*i)*0.026+0.115
                    let x = w*(0.5+side*distance)
                    let y = h*(0.61+distance*0.86)
                    let r = h*distance*0.87
                    let bark=color(0x544333,0x112626)
                    let leaf=color(0x175942,0x0A292B)
                    let lit=color(0x31805A,0x17423B)
                    let crown=y-1.68*r
                    context.fill(Path(ellipseIn:CGRect(x:x-r*1.3,y:y-r*0.15,width:r*2.6,height:r*0.26)),with:.color(leaf.opacity(0.6)))
                    context.fill(Path(CGRect(x:x-r*0.09,y:crown,width:0.18*r,height:1.68*r)),with:.color(bark))
                    disk(x,crown,r,leaf)
                    disk(x-r*0.48,crown+0.05*r,0.62*r,leaf)
                    disk(x+r*0.46,crown-0.11*r,0.61*r,leaf)
                    disk(x-side*0.34*r,crown-0.41*r,r*0.72,lit)
                    for j in 0..<12 {
                        let angle = CGFloat(j)*2.4
                        let spread = r*CGFloat(2+j%5)/7
                        disk(x+cos(angle)*spread,crown+sin(angle)*spread,r*0.078,
                             j.isMultiple(of:2) ? color(0xFFC763,0xD9934D) : color(0xFA8051,0xB76943))
                    }
                }
            }
        }
    }
}

import Charts

struct BalanceChart: View {
    let actions: [Flow.Step.Action]
    let values: [Int]
    let spec: ComponentSpec
    let paint: Palette

    var body: some View {
        VStack(alignment: .leading, spacing: 16) {
            HStack(alignment: .firstTextBaseline) {
                Text(spec.caption ?? "").font(.headline)
                Spacer()
                Text(spec.unit ?? "").font(.subheadline).foregroundStyle(paint.secondary)
            }
            Chart {
                RuleMark(y: .value("Mốc", 0)).foregroundStyle(Color.secondary)
                ForEach(values.indices, id: \.self) { i in
                    let amount = values[i]
                    let tint = amount < 0 ? paint.negative : paint.accent
                    BarMark(x: .value("Mã", actions[i].label),
                            y: .value(spec.unit ?? "", amount), width: .ratio(0.5))
                    .cornerRadius(5)
                    .foregroundStyle(tint.gradient)
                    .annotation(position: amount < 0 ? .bottom : .top) {
                        Text(amount, format: .number.sign(strategy: .always()))
                            .font(.subheadline.bold().monospacedDigit()).foregroundStyle(tint)
                    }
                }
            }
            .chartYScale(range: .plotDimension(startPadding: 30, endPadding: 30))
            .chartYAxis {
                AxisMarks(values: .automatic(desiredCount: 4)) {
                    AxisGridLine()
                    AxisValueLabel().foregroundStyle(paint.secondary)
                }
            }
            .chartXAxis { AxisMarks { AxisValueLabel().foregroundStyle(paint.secondary).font(.caption.bold()) } }
            .frame(height: 214)
        }.padding(.vertical, 10)
    }
}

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
                        Button("Bỏ lưu", systemImage: "bookmark.slash", role: .destructive) { remove(route.id) }
                    }
            }
        }
        .overlay {
            if routes.isEmpty {
                ContentUnavailableView("Chưa có tuyến đã lưu", systemImage: "bookmark")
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

@main
struct LabApp: App {
    private let flow = try! JSONDecoder().decode(Flow.self, from: Data(base64Encoded: "eyJpZCI6InJhbmsiLCJuYW1lIjoiWOG6v3AgaOG6oW5nIiwidGhlc2lzIjoixJDhu41jIHThu6sgbeG7qWMgdMOhYyDEkeG7mW5nIGzhu5tuIG5o4bqldCB4deG7kW5nIG5o4buPIG5o4bqldC4iLCJhdWRpZW5jZSI6Ik5nxrDhu51pIG114buRbiBoaeG7g3UgYmnhur9uIMSR4buZbmcgdHJvbmcgZGFuaCBt4bulYyIsInRhc2siOiJUw6xtIG3DoyB0w6FjIMSR4buZbmcgbeG6oW5oIG5o4bqldCB2w6AgeGVtIG3hu6ljIHRoYXkgxJHhu5VpLiIsIm5hdmlnYXRpb24iOiJEYW5oIHPDoWNoIOKGkiBr4bq/dCBxdeG6oyIsImludGVyYWN0aW9uIjoiWGVtIHRoZW8gxJHhu5kgbOG7m24gdHV54buHdCDEkeG7kWkiLCJzdHJlbmd0aHMiOiJOaOG6rW4gcmEgbcOjIGThuqtuIMSR4bqndSBuZ2F5LiIsInRyYWRlb2ZmcyI6IlPhu5EgdMSDbmcgdsOgIGdp4bqjbSB4ZW4ga+G6vS4iLCJjb25zdHJhaW50cyI6IkThu68gbGnhu4d1IGdp4bqjIGzhuq1wIHRoZW8gxJFp4buDbS4gS2jDtG5nIGPDsyBnacOhLCB0aW4gdOG7qWMgaGF5IGNodeG7l2kgdGjhu51pIGdpYW4uIiwiYWNjZXNzaWJpbGl0eSI6Ikdp4buvIG5ow6NuIGNo4buvIHbDoCB0aOG7qSB04buxIMSR4buNYy4gSOG7lyB0cuG7oyB0xINuZyBj4buhIGNo4buvLiIsInNjcmVlbnMiOlt7ImlkIjoicmFuayIsInRpdGxlIjoiVMOhYyDEkeG7mW5nIGjDtG0gbmF5IiwibGF5b3V0IjoibGlzdCIsImJvZHkiOiIzIG3DoyDCtyBY4bq/cCB0aGVvIMSR4buZIGzhu5tuIGJp4bq/biDEkeG7mW5nIiwiYWN0aW9ucyI6W3sibGFiZWwiOiJN4buYQyIsInRvIjoibW9jIiwiZGV0YWlsIjoiKzQyIMSRaeG7g20ifSx7ImxhYmVsIjoiTEFNIiwidG8iOiJsYW0iLCJkZXRhaWwiOiItMjcgxJFp4buDbSJ9LHsibGFiZWwiOiJTxqBOIiwidG8iOiJzb24iLCJkZXRhaWwiOiIrOSDEkWnhu4NtIn1dLCJyZWZzIjpbIndhdGNoIl0sInJhdGlvbmFsZSI6IlPhuq9wIHRoZW8gcXV5IHThuq9jIGPDsyB0cm9uZyBtw6Mgbmd14buTbi4ifSx7ImlkIjoibW9jIiwidGl0bGUiOiJN4buYQyIsImxheW91dCI6InJlc3VsdCIsImJvZHkiOiIrNDIgxJFp4buDbVxuSOG6oW5nIDEgdHJvbmcgMyBtw6MgdGhlbyDEkeG7mSBs4bubbiBiaeG6v24gxJHhu5luZy4gTcOjIG7DoHkgY8OzIHTDoWMgxJHhu5luZyBs4bubbiBuaOG6pXQuIiwiYWN0aW9ucyI6W10sInJlZnMiOlsic2hlZXQiXSwicmF0aW9uYWxlIjoiR2nhu68gZOG6pXUgdsOgIHRo4bupIGjhuqFuZyBj4bqhbmggbmhhdS4ifSx7ImlkIjoibGFtIiwidGl0bGUiOiJMQU0iLCJsYXlvdXQiOiJyZXN1bHQiLCJib2R5IjoiLTI3IMSRaeG7g21cbkjhuqFuZyAyIHRyb25nIDMgbcOjIHRoZW8gxJHhu5kgbOG7m24gYmnhur9uIMSR4buZbmcuIE3hu5hDIGPDsyB0w6FjIMSR4buZbmcgbOG7m24gaMahbi4iLCJhY3Rpb25zIjpbXSwicmVmcyI6WyJzaGVldCJdLCJyYXRpb25hbGUiOiJHaeG7ryBk4bqldSB2w6AgdGjhu6kgaOG6oW5nIGPhuqFuaCBuaGF1LiJ9LHsiaWQiOiJzb24iLCJ0aXRsZSI6IlPGoE4iLCJsYXlvdXQiOiJyZXN1bHQiLCJib2R5IjoiKzkgxJFp4buDbVxuSOG6oW5nIDMgdHJvbmcgMyBtw6MgdGhlbyDEkeG7mSBs4bubbiBiaeG6v24gxJHhu5luZy4gTeG7mEMgY8OzIHTDoWMgxJHhu5luZyBs4bubbiBoxqFuLiIsImFjdGlvbnMiOltdLCJyZWZzIjpbInNoZWV0Il0sInJhdGlvbmFsZSI6Ikdp4buvIGThuqV1IHbDoCB0aOG7qSBo4bqhbmcgY+G6oW5oIG5oYXUuIn1dLCJ0ZXN0UGF0aCI6WzBdLCJzdHlsZSI6eyJsaWdodCI6IiMyNzQ3QkIiLCJkYXJrIjoiI0ExQkJGRiIsInNwYWNlIjoyMCwicm93Ijo2LCJzeW1ib2wiOiJjaGFydC5iYXIueGF4aXMiLCJyZXNldCI6IlhlbSBi4bqjbmcgeOG6v3AgaOG6oW5nIiwiYnJhbmQiOiJMZWRnZXIiLCJ0eXBlZmFjZSI6ImRlZmF1bHQiLCJyYWRpdXMiOjEwLCJjb21wb25lbnRzIjp7InJhbmsiOnsiaGVhZGVyIjoiYmFsYW5jZSIsInJvdyI6InJhbmsiLCJ2YWx1ZXMiOls0MiwtMjcsOV0sInVuaXQiOiLEkWnhu4NtIiwiY2FwdGlvbiI6IlTDoWMgxJHhu5luZyBow7RtIG5heSIsIm5hdmlnYXRpb25UaXRsZSI6IkRhbmggbeG7pWMiLCJzZWN0aW9uVGl0bGUiOiJY4bq/cCBo4bqhbmcifSwibW9jIjp7ImhlYWRlciI6InZhbHVlIiwicHJlc2VudGF0aW9uIjoiaW5zcGVjdGlvbiJ9LCJsYW0iOnsiaGVhZGVyIjoidmFsdWUiLCJwcmVzZW50YXRpb24iOiJpbnNwZWN0aW9uIn0sInNvbiI6eyJoZWFkZXIiOiJ2YWx1ZSIsInByZXNlbnRhdGlvbiI6Imluc3BlY3Rpb24ifX0sInN1cmZhY2UiOlsiI0ZGRkZGRiIsIiMxQzFDMUUiXSwiaW5rIjpbIiMwMDAwMDAiLCIjRkZGRkZGIl0sInNlY29uZGFyeSI6WyIjNjI2MjY4IiwiI0M3QzdDQyJdLCJuZWdhdGl2ZSI6WyIjQjEzQjI4IiwiI0ZGQUE5MyJdfX0=")!)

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
