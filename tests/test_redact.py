"""Prüft, dass geschwärzter Text wirklich entfernt ist und die Blöcke schwarz bleiben."""
import os
import sys

import pymupdf as fitz

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from redact import WHITE, redact_and_flatten

SRC_TEXT = "STRENG GEHEIM-42"
OTHER_TEXT = "sichtbarer Text"
WHITE_TEXT = "WEISS WEG-99"
BLOCK = fitz.Rect(60, 85, 260, 110)
WHITE_BLOCK = fitz.Rect(60, 240, 260, 265)


def build_source_pdf():
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 100), SRC_TEXT, fontsize=14)
    page.insert_text((72, 200), OTHER_TEXT, fontsize=14)
    page.insert_text((72, 255), WHITE_TEXT, fontsize=14)
    return doc.tobytes()


def test_redaction_removes_text_from_layer():
    doc = fitz.open(stream=build_source_pdf(), filetype="pdf")
    page = doc[0]
    page.add_redact_annot(BLOCK, fill=(0, 0, 0), text_color=(0, 0, 0))
    page.apply_redactions()
    text = page.get_text()
    assert SRC_TEXT not in text, "geschwärzter Text ist noch im Textlayer vorhanden"
    assert OTHER_TEXT in text, "unberührter Text wurde versehentlich entfernt"


def test_white_block_removes_text_and_stays_white():
    result = redact_and_flatten(build_source_pdf(), {0: [(WHITE_BLOCK, WHITE)]})
    check = fitz.open(stream=result, filetype="pdf")
    text = check[0].get_text()
    assert WHITE_TEXT not in text, "Text unter weißem Block ist noch vorhanden"
    assert OTHER_TEXT not in text, "Ausgabe ist nicht gerastert"

    pix = check[0].get_pixmap(dpi=96)
    scale = 96 / 72.0
    mid = (WHITE_BLOCK.tl + WHITE_BLOCK.br) / 2
    assert pix.pixel(int(mid.x * scale), int(mid.y * scale)) == (255, 255, 255), (
        "Blockmitte ist nicht weiß"
    )
    black_pix = check[0].get_pixmap(dpi=96)
    black_mid = (BLOCK.tl + BLOCK.br) / 2
    assert black_pix.pixel(int(black_mid.x * scale), int(black_mid.y * scale)) == (255, 255, 255), (
        "ohne schwarzen Block darf hier nichts schwarz sein"
    )


def test_mixed_colors():
    result = redact_and_flatten(build_source_pdf(), {0: [BLOCK, (WHITE_BLOCK, WHITE)]})
    check = fitz.open(stream=result, filetype="pdf")
    text = check[0].get_text()
    assert SRC_TEXT not in text and WHITE_TEXT not in text
    pix = check[0].get_pixmap(dpi=96)
    scale = 96 / 72.0
    black_mid = (BLOCK.tl + BLOCK.br) / 2
    white_mid = (WHITE_BLOCK.tl + WHITE_BLOCK.br) / 2
    assert pix.pixel(int(black_mid.x * scale), int(black_mid.y * scale)) == (0, 0, 0)
    assert pix.pixel(int(white_mid.x * scale), int(white_mid.y * scale)) == (255, 255, 255)


def test_output_is_rasterized_and_black():
    result = redact_and_flatten(build_source_pdf(), {0: [BLOCK]})
    check = fitz.open(stream=result, filetype="pdf")
    assert check[0].get_text().strip() == "", "Ausgabe ist nicht gerastert, Textlayer noch da"

    pix = check[0].get_pixmap(dpi=96)
    scale = 96 / 72.0
    mid = (BLOCK.tl + BLOCK.br) / 2
    assert pix.pixel(int(mid.x * scale), int(mid.y * scale)) == (0, 0, 0), "Blockmitte ist nicht schwarz"
    assert pix.pixel(int(60 * scale), int(400 * scale)) != (0, 0, 0), "Seite außerhalb des Blocks ist schwarz"


if __name__ == "__main__":
    test_redaction_removes_text_from_layer()
    test_output_is_rasterized_and_black()
    test_white_block_removes_text_and_stays_white()
    test_mixed_colors()
    print("OK: Text entfernt, Blöcke schwarz/weiß korrekt, Ausgabe gerastert.")
