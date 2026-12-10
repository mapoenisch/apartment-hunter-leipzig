// Texterkennung für Bilder über Apples Vision-Framework (Deutsch + Englisch).
// Aufruf: ocr <bilddatei>  → erkannter Text auf stdout
import Foundation
import Vision
import AppKit

guard CommandLine.arguments.count > 1,
      let bild = NSImage(contentsOfFile: CommandLine.arguments[1]),
      let cg = bild.cgImage(forProposedRect: nil, context: nil, hints: nil) else {
    FileHandle.standardError.write("Bild konnte nicht geladen werden\n".data(using: .utf8)!)
    exit(1)
}
let anfrage = VNRecognizeTextRequest()
anfrage.recognitionLevel = .accurate
anfrage.recognitionLanguages = ["de-DE", "en-US"]
anfrage.usesLanguageCorrection = true
do {
    try VNImageRequestHandler(cgImage: cg).perform([anfrage])
} catch {
    FileHandle.standardError.write("\(error)\n".data(using: .utf8)!)
    exit(1)
}
for zeile in anfrage.results ?? [] {
    if let text = zeile.topCandidates(1).first?.string { print(text) }
}
