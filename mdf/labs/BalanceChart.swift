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
                RuleMark(y: .value("Baseline", 0)).foregroundStyle(Color.secondary)
                ForEach(values.indices, id: \.self) { i in
                    let amount = values[i]
                    let tint = amount < 0 ? paint.negative : paint.accent
                    BarMark(x: .value("Symbol", actions[i].label),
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
