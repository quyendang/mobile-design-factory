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
