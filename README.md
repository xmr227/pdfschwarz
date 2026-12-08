# PDF Schwärzen

Windows-Programm zum echten Schwärzen von PDFs: Sie ziehen mit der Maus schwarze Blöcke über
Text, und die Blöcke werden **fest in das Dokument eingebrannt** – der Text unter einem Block
wird vollständig entfernt und die Seiten werden in Bilder umgewandelt. Beim Drucken kann
darum nichts mehr „durchscheinen" oder verloren gehen (das Problem des PDF24-Drucks bleibt
hier ausgeschlossen).

## Installation (einmalig)

1. Python 3 installieren: https://www.python.org/downloads/ (beim Setup
   „Add python.exe to PATH" ankreuzen).
2. Doppelklick auf **`install.bat`** (installiert die benötigte Bibliothek PyMuPDF)
   – oder manuell im Terminal: `pip install pymupdf`

## Start

Doppelklick auf **`start.bat`** (oder `py -3 pdfschwaerzen.py`).

## Bedienung

1. **PDF öffnen** – das Dokument wird angezeigt (Pfeiltasten oder „< Seite"/„Seite >"
   zum Blättern, +/−/„Einpassen" für die Ansichtsgröße).
2. Mit der Maus ein Rechteck über den Text ziehen → Block in der oben gewählten Farbe.
   Wiederholen für jede Schwärzung. „Block rückgängig" (Strg+Z) bzw. „Seite säubern"
   korrigieren.

   **Farbwahl:** *Schwarz* überdeckt sichtbar (klassische Schwärzung). *Weiß* eignet
   sich, um Inhalte auf weißem Hintergrund **unsichtbar zu entfernen** – auch hier wird
   der Text samt Bildinhalt komplett aus der Seite gebannt, es bleibt nur eine weiße
   Fläche.
3. **Schwärzen & Speichern** – speichert eine neue Datei `…_geschwaerzt.pdf` im
   gewählten Ordner.
4. **Schwärzen & Drucken** – speichert die Datei und schickt sie direkt an den im
   Dialog gewählten Windows-Drucker.

Die Originaldatei bleibt dabei unverändert; das Programm arbeitet intern auf einer Kopie.

## Warum die Schwärzung beim Drucken sicher ist

- Der Text unter jedem Block wird mit `apply_redactions()` **aus dem PDF entfernt**
  (nicht nur überdeckt) – auch Kopieren/Verschieben des Textlayers bringt nichts zurück.
- Anschließend werden alle Seiten bei 200 dpi **in Bilder gerastert**. Der Drucker
  bekommt also genau das Bild, das Sie sehen: schwarze Blöcke inklusive.

## Tests

```
python tests/test_redact.py
```

Erzeugt ein Test-PDF, schwärzt es und prüft, dass der Text entfernt ist und der Block
schwarz gedruckt wird.
