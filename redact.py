"""Schwärzungs-Kernlogik: Text entfernen und Seiten rastern (ohne GUI-Abhängigkeiten)."""
import os
import subprocess

import pymupdf as fitz

DPI = 200
BLACK = (0, 0, 0)
WHITE = (1, 1, 1)


def redact_and_flatten(src_bytes, rects_by_page, dpi=DPI):
    doc = fitz.open(stream=src_bytes, filetype="pdf")
    for pno, rects in rects_by_page.items():
        if pno >= doc.page_count or not rects:
            continue
        page = doc[pno]
        for item in rects:
            if isinstance(item, fitz.Rect):
                rect, color = item, BLACK
            else:
                rect, color = item
            page.add_redact_annot(fitz.Rect(rect), fill=color, text_color=color)
        page.apply_redactions()
    out = fitz.open()
    mat = fitz.Matrix(dpi / 72.0, dpi / 72.0)
    for page in doc:
        pix = page.get_pixmap(matrix=mat, alpha=False)
        new_page = out.new_page(width=page.rect.width, height=page.rect.height)
        new_page.insert_image(new_page.rect, pixmap=pix)
    return out.tobytes(garbage=4, deflate=True)


def list_printers():
    if os.name != "nt":
        return []
    import ctypes

    class PRINTER_INFO_4W(ctypes.Structure):
        _fields_ = [
            ("pPrinterName", ctypes.c_wchar_p),
            ("pServerName", ctypes.c_wchar_p),
            ("Attributes", ctypes.c_ulong),
        ]

    winspool = ctypes.WinDLL("winspool.drv", use_last_error=True)
    flags = 0x2 | 0x4
    needed = ctypes.c_ulong(0)
    returned = ctypes.c_ulong(0)
    winspool.EnumPrintersW(flags, None, 4, None, 0, ctypes.byref(needed), ctypes.byref(returned))
    if needed.value == 0:
        return []
    buf = ctypes.create_string_buffer(needed.value)
    if not winspool.EnumPrintersW(
        flags, None, 4, buf, needed.value, ctypes.byref(needed), ctypes.byref(returned)
    ):
        return []
    infos = ctypes.cast(buf, ctypes.POINTER(PRINTER_INFO_4W))
    return [infos[i].pPrinterName for i in range(returned.value)]


def send_to_printer(path, printer):
    if os.name == "nt":
        import ctypes

        ret = ctypes.windll.shell32.ShellExecuteW(0, "printto", path, f'"{printer}"', None, 0)
        return ret > 32
    try:
        subprocess.run(
            ["lpr", "-P", printer, path],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except Exception:
        return False
