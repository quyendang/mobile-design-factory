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
