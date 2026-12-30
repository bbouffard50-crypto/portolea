// Texte d'un PDF (PDFKit, macOS) : swift etl/pdf_texte.swift fichier.pdf — pour relire les documents officiels (D148 lot 4).
import Foundation
import PDFKit

let args = CommandLine.arguments
guard args.count >= 2, let doc = PDFDocument(url: URL(fileURLWithPath: args[1])) else { exit(2) }
guard let texte = doc.string else { exit(1) }
print(texte)
