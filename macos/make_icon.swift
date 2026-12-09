import AppKit
import CoreGraphics
import Foundation

guard CommandLine.arguments.count >= 2 else {
    fputs("Usage: swift make_icon.swift <output.iconset>\n", stderr)
    exit(1)
}

let iconsetURL = URL(fileURLWithPath: CommandLine.arguments[1])
try FileManager.default.createDirectory(at: iconsetURL, withIntermediateDirectories: true)

func renderIcon(size: Int) -> Data {
    let s = CGFloat(size)
    let u = s / 1024.0
    let rep = NSBitmapImageRep(
        bitmapDataPlanes: nil,
        pixelsWide: size,
        pixelsHigh: size,
        bitsPerSample: 8,
        samplesPerPixel: 4,
        hasAlpha: true,
        isPlanar: false,
        colorSpaceName: .deviceRGB,
        bytesPerRow: 0,
        bitsPerPixel: 0
    )!

    NSGraphicsContext.saveGraphicsState()
    let nsCtx = NSGraphicsContext(bitmapImageRep: rep)!
    NSGraphicsContext.current = nsCtx
    let ctx = nsCtx.cgContext

    // Flip to top-left origin for intuitive schematic coordinates
    ctx.translateBy(x: 0, y: s)
    ctx.scaleBy(x: 1, y: -1)

    // macOS icon squircle inset
    let pad = 92 * u
    let cardRect = CGRect(x: pad, y: pad, width: s - pad * 2, height: s - pad * 2)
    let corner = 190 * u
    let squircle = CGPath(roundedRect: cardRect, cornerWidth: corner, cornerHeight: corner, transform: nil)

    // Subtle drop shadow
    ctx.saveGState()
    ctx.setShadow(offset: CGSize(width: 0, height: 18 * u), blur: 34 * u, color: NSColor(calibratedWhite: 0, alpha: 0.28).cgColor)
    ctx.setFillColor(NSColor(calibratedRed: 0.07, green: 0.18, blue: 0.27, alpha: 1.0).cgColor)
    ctx.addPath(squircle)
    ctx.fillPath()
    ctx.restoreGState()

    // Clip interior to squircle
    ctx.saveGState()
    ctx.addPath(squircle)
    ctx.clip()

    // Off-white Beck paper sheet interior with navy header band
    ctx.setFillColor(NSColor(calibratedRed: 0.98, green: 0.99, blue: 0.99, alpha: 1.0).cgColor)
    ctx.fill(cardRect)

    // Pale-blue schematic River Clyde diagonal
    let river = CGMutablePath()
    river.move(to: CGPoint(x: 70 * u, y: 740 * u))
    river.addLine(to: CGPoint(x: 560 * u, y: 740 * u))
    river.addLine(to: CGPoint(x: 960 * u, y: 340 * u))
    ctx.setLineCap(.round)
    ctx.setLineJoin(.round)
    ctx.setStrokeColor(NSColor(calibratedRed: 0.52, green: 0.76, blue: 0.90, alpha: 1.0).cgColor)
    ctx.setLineWidth(98 * u)
    ctx.addPath(river)
    ctx.strokePath()
    ctx.setStrokeColor(NSColor(calibratedRed: 0.84, green: 0.94, blue: 0.98, alpha: 1.0).cgColor)
    ctx.setLineWidth(80 * u)
    ctx.addPath(river)
    ctx.strokePath()

    // Subway Orange octilinear loop arc
    let subway = CGMutablePath()
    subway.move(to: CGPoint(x: 240 * u, y: 290 * u))
    subway.addLine(to: CGPoint(x: 640 * u, y: 290 * u))
    subway.addLine(to: CGPoint(x: 760 * u, y: 410 * u))
    subway.addLine(to: CGPoint(x: 760 * u, y: 810 * u))
    ctx.setStrokeColor(NSColor(calibratedRed: 0.93, green: 0.52, blue: 0.11, alpha: 1.0).cgColor)
    ctx.setLineWidth(50 * u)
    ctx.addPath(subway)
    ctx.strokePath()

    // Argyle Green octilinear line
    let argyle = CGMutablePath()
    argyle.move(to: CGPoint(x: 220 * u, y: 830 * u))
    argyle.addLine(to: CGPoint(x: 470 * u, y: 580 * u))
    argyle.addLine(to: CGPoint(x: 470 * u, y: 170 * u))
    ctx.setStrokeColor(NSColor(calibratedRed: 0.03, green: 0.53, blue: 0.41, alpha: 1.0).cgColor)
    ctx.setLineWidth(52 * u)
    ctx.addPath(argyle)
    ctx.strokePath()

    // North Clyde Blue octilinear line
    let clydeBlue = CGMutablePath()
    clydeBlue.move(to: CGPoint(x: 110 * u, y: 490 * u))
    clydeBlue.addLine(to: CGPoint(x: 610 * u, y: 490 * u))
    clydeBlue.addLine(to: CGPoint(x: 880 * u, y: 760 * u))
    ctx.setStrokeColor(NSColor(calibratedRed: 0.09, green: 0.40, blue: 0.67, alpha: 1.0).cgColor)
    ctx.setLineWidth(54 * u)
    ctx.addPath(clydeBlue)
    ctx.strokePath()

    // Fused white London Tube "stadium" interchange at center
    let pA = CGPoint(x: 470 * u, y: 490 * u)
    let pB = CGPoint(x: 635 * u, y: 325 * u)

    // Black outer stadium casing
    ctx.setStrokeColor(NSColor(calibratedRed: 0.08, green: 0.10, blue: 0.13, alpha: 1.0).cgColor)
    ctx.setLineWidth(98 * u)
    ctx.move(to: pA)
    ctx.addLine(to: pB)
    ctx.strokePath()

    ctx.setFillColor(NSColor(calibratedRed: 0.08, green: 0.10, blue: 0.13, alpha: 1.0).cgColor)
    ctx.fillEllipse(in: CGRect(x: pA.x - 80 * u, y: pA.y - 80 * u, width: 160 * u, height: 160 * u))
    ctx.fillEllipse(in: CGRect(x: pB.x - 74 * u, y: pB.y - 74 * u, width: 148 * u, height: 148 * u))

    // White fused interior
    ctx.setStrokeColor(NSColor.white.cgColor)
    ctx.setLineWidth(48 * u)
    ctx.move(to: pA)
    ctx.addLine(to: pB)
    ctx.strokePath()

    ctx.setFillColor(NSColor.white.cgColor)
    ctx.fillEllipse(in: CGRect(x: pA.x - 50 * u, y: pA.y - 50 * u, width: 100 * u, height: 100 * u))
    ctx.fillEllipse(in: CGRect(x: pB.x - 45 * u, y: pB.y - 45 * u, width: 90 * u, height: 90 * u))

    // Crisp navy inner border around squircle
    ctx.setStrokeColor(NSColor(calibratedRed: 0.07, green: 0.18, blue: 0.27, alpha: 1.0).cgColor)
    ctx.setLineWidth(28 * u)
    ctx.addPath(squircle)
    ctx.strokePath()

    ctx.restoreGState()
    NSGraphicsContext.restoreGraphicsState()

    return rep.representation(using: .png, properties: [:])!
}

let specs: [(String, Int)] = [
    ("icon_16x16.png", 16),
    ("icon_16x16@2x.png", 32),
    ("icon_32x32.png", 32),
    ("icon_32x32@2x.png", 64),
    ("icon_128x128.png", 128),
    ("icon_128x128@2x.png", 256),
    ("icon_256x256.png", 256),
    ("icon_256x256@2x.png", 512),
    ("icon_512x512.png", 512),
    ("icon_512x512@2x.png", 1024),
]

for (name, px) in specs {
    let data = renderIcon(size: px)
    try data.write(to: iconsetURL.appendingPathComponent(name))
}
