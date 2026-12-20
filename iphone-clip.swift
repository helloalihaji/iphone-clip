import AppKit
import Foundation

let clipsDir = FileManager.default.temporaryDirectory.appendingPathComponent("iphone-clips")
try? FileManager.default.createDirectory(at: clipsDir, withIntermediateDirectories: true)

struct ClipResult {
    let kind: String
    let summary: String
    let bytes: Int
}

func isLikelyImage(_ data: Data) -> Bool {
    if data.count < 8 { return false }
    let bytes = [UInt8](data.prefix(12))
    if bytes.starts(with: [0x89, 0x50, 0x4E, 0x47]) { return true } // PNG
    if bytes.starts(with: [0xFF, 0xD8, 0xFF]) { return true } // JPEG
    if bytes.starts(with: [0x47, 0x49, 0x46, 0x38]) { return true } // GIF
    if bytes.starts(with: [0x52, 0x49, 0x46, 0x46]) && bytes.count >= 12 && bytes[8] == 0x57 && bytes[9] == 0x45 { return true } // WebP
    if bytes.count >= 12 && bytes[4] == 0x66 && bytes[5] == 0x74 && bytes[6] == 0x79 && bytes[7] == 0x70 {
        let brand = String(bytes: bytes[8..<12], encoding: .ascii) ?? ""
        if ["heic", "heix", "hevc", "mif1", "msf1", "avif"].contains(brand.lowercased()) {
            return true
        }
    }
    if bytes.starts(with: [0x49, 0x49, 0x2A, 0x00]) || bytes.starts(with: [0x4D, 0x4D, 0x00, 0x2A]) { return true } // TIFF
    return false
}

func notifyMac(title: String, message: String) {
    let p1 = Process()
    p1.executableURL = URL(fileURLWithPath: "/usr/bin/afplay")
    p1.arguments = ["/System/Library/Sounds/Pop.aiff"]
    try? p1.run()

    let p2 = Process()
    p2.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
    p2.arguments = [
        "-e", "on run argv",
        "-e", "display notification (item 2 of argv) with title (item 1 of argv)",
        "-e", "end run",
        title,
        message
    ]
    try? p2.run()
}

func copyToPasteboard(data: Data, filename: String?, mimeType: String?) -> ClipResult {
    let pb = NSPasteboard.general
    let mime = (mimeType ?? "").lowercased()
    let ext = (filename as NSString?)?.pathExtension.lowercased() ?? ""
    let imageExts: Set<String> = ["png", "jpg", "jpeg", "heic", "heif", "webp", "gif", "tiff", "tif", "bmp"]

    // 1. Image -> put PNG + TIFF directly on macOS NSPasteboard so Cmd+V pastes image everywhere
    if mime.hasPrefix("image/") || imageExts.contains(ext) || isLikelyImage(data) {
        if let image = NSImage(data: data) {
            pb.clearContents()
            var wrotePNG = false
            if let tiff = image.tiffRepresentation,
               let rep = NSBitmapImageRep(data: tiff),
               let pngData = rep.representation(using: .png, properties: [:]) {
                pb.setData(pngData, forType: .png)
                pb.setData(tiff, forType: .tiff)
                let outURL = clipsDir.appendingPathComponent("latest-screenshot.png")
                try? pngData.write(to: outURL)
                wrotePNG = true
            }
            if !wrotePNG {
                pb.writeObjects([image])
            }
            let w = Int(image.size.width)
            let h = Int(image.size.height)
            let summary = "Image (\(w)×\(h)) ready for Cmd+V"
            notifyMac(title: "📋 iPhone → Mac Clipboard", message: summary)
            return ClipResult(kind: "image", summary: summary, bytes: data.count)
        }
    }

    // 2. Rich Text (RTF from iOS Clipboard / Safari / Telegram / Notes) -> put RTF + String on NSPasteboard
    let isRTF = ext == "rtf" || mime.contains("rtf") || (data.count >= 5 && String(data: data.prefix(5), encoding: .ascii) == "{\\rtf")
    if isRTF, let attr = NSAttributedString(rtf: data, documentAttributes: nil) {
        let plain = attr.string
        if !plain.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            pb.clearContents()
            pb.setData(data, forType: .rtf)
            pb.setString(plain, forType: .string)
            let preview = String(plain.trimmingCharacters(in: .whitespacesAndNewlines).prefix(48)).replacingOccurrences(of: "\n", with: " ")
            let summary = "Text: \(preview)"
            notifyMac(title: "📋 iPhone → Mac Clipboard", message: summary)
            return ClipResult(kind: "text", summary: summary, bytes: data.count)
        }
    }

    // 3. Plain text / URL (even if Content-Type is application/octet-stream from iOS Shortcuts)
    let textExts: Set<String> = ["", "txt", "text", "md", "json", "csv", "url", "webloc"]
    if textExts.contains(ext) {
        if let text = String(data: data, encoding: .utf8), !text.contains("\0") {
            let trimmed = text.trimmingCharacters(in: .whitespacesAndNewlines)
            if !trimmed.isEmpty {
                pb.clearContents()
                pb.setString(text, forType: .string)
                let preview = String(trimmed.prefix(48)).replacingOccurrences(of: "\n", with: " ")
                let summary = "Text: \(preview)"
                notifyMac(title: "📋 iPhone → Mac Clipboard", message: summary)
                return ClipResult(kind: "text", summary: summary, bytes: data.count)
            }
        }
    }

    // 4. Any other File (PDF, ZIP, video, etc.) -> save file and put NSURL on Pasteboard so Cmd+V pastes the file
    let rawName = (filename?.isEmpty == false) ? filename! : "iphone-file-\(Int(Date().timeIntervalSince1970))"
    let cleanName = (rawName as NSString).lastPathComponent
    let fileURL = clipsDir.appendingPathComponent(cleanName)
    try? FileManager.default.removeItem(at: fileURL)
    try? data.write(to: fileURL)

    pb.clearContents()
    pb.writeObjects([fileURL as NSURL])
    let summary = "File: \(cleanName) ready for Cmd+V"
    notifyMac(title: "📁 iPhone File → Mac Clipboard", message: summary)
    return ClipResult(kind: "file", summary: summary, bytes: data.count)
}

let args = CommandLine.arguments
let fnArg: String? = args.count > 1 ? args[1] : nil
let mimeArg: String? = args.count > 2 ? args[2] : nil
let inputData = FileHandle.standardInput.readDataToEndOfFile()

if inputData.isEmpty {
    fputs("No input received on stdin.\n", stderr)
    exit(1)
}

let result = copyToPasteboard(data: inputData, filename: fnArg, mimeType: mimeArg)
print("OK: [\(result.kind)] \(result.summary) (\(result.bytes) bytes)")
