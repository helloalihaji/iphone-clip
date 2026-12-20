import AppKit
import CoreImage

let urlString = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "http://localhost:8989"
let outPath = CommandLine.arguments.count > 2 ? CommandLine.arguments[2] : "iphone-clip/qr.png"

guard let filter = CIFilter(name: "CIQRCodeGenerator") else { exit(1) }
filter.setValue(urlString.data(using: .utf8), forKey: "inputMessage")
filter.setValue("M", forKey: "inputCorrectionLevel")

guard let ciImage = filter.outputImage?.transformed(by: CGAffineTransform(scaleX: 10, y: 10)) else { exit(1) }
let rep = NSCIImageRep(ciImage: ciImage)
let nsImage = NSImage(size: rep.size)
nsImage.addRepresentation(rep)

if let tiff = nsImage.tiffRepresentation,
   let bitmap = NSBitmapImageRep(data: tiff),
   let png = bitmap.representation(using: .png, properties: [:]) {
    try? png.write(to: URL(fileURLWithPath: outPath))
    print("QR generated at \(outPath)")
}
