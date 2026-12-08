"""PDF-Schwärztool: Text fest mit schwarzen Blöcken überdecken und drucken."""
import base64
import os
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import pymupdf as fitz
from redact import BLACK, DPI, WHITE, list_printers, redact_and_flatten, send_to_printer

MIN_RECT_PIXELS = 3


class PrinterDialog(tk.Toplevel):
    def __init__(self, parent, printers):
        super().__init__(parent)
        self.title("Drucker wählen")
        self.result = None
        self.transient(parent)
        self.grab_set()
        ttk.Label(self, text="Drucker für den Ausdruck der geschwärzten Datei:").pack(
            padx=12, pady=(12, 6)
        )
        self.listbox = tk.Listbox(self, width=50, height=min(10, max(3, len(printers))))
        for p in printers:
            self.listbox.insert(tk.END, p)
        self.listbox.pack(padx=12, pady=6)
        self.listbox.selection_set(0)
        frame = ttk.Frame(self)
        frame.pack(padx=12, pady=(0, 12))
        ttk.Button(frame, text="Drucken", command=self.ok).pack(side=tk.LEFT, padx=4)
        ttk.Button(frame, text="Abbrechen", command=self.destroy).pack(side=tk.LEFT, padx=4)
        self.bind("<Return>", lambda e: self.ok())
        self.bind("<Escape>", lambda e: self.destroy())
        self.listbox.bind("<Double-Button-1>", lambda e: self.ok())
        self.wait_window()

    def ok(self):
        selection = self.listbox.curselection()
        if selection:
            self.result = self.listbox.get(selection[0])
        self.destroy()


class RedactorApp:
    def __init__(self, root):
        self.root = root
        root.title("PDF Schwärzen")
        root.geometry("1000x1100")

        self.doc = None
        self.path = None
        self.page_no = 0
        self.zoom = 1.0
        self.rects = {}
        self.photo = None
        self.draw_start = None
        self.preview_id = None
        self.color_var = tk.StringVar(value="Schwarz")

        toolbar = ttk.Frame(root, padding=6)
        toolbar.pack(side=tk.TOP, fill=tk.X)
        ttk.Button(toolbar, text="PDF öffnen", command=self.open_pdf).pack(side=tk.LEFT, padx=2)
        ttk.Label(toolbar, text="Farbe:").pack(side=tk.LEFT, padx=(12, 2))
        ttk.Radiobutton(
            toolbar, text="Schwarz", value="Schwarz", variable=self.color_var
        ).pack(side=tk.LEFT, padx=2)
        ttk.Radiobutton(
            toolbar, text="Weiß (Inhalt entfernen)", value="Weiß", variable=self.color_var
        ).pack(side=tk.LEFT, padx=2)
        ttk.Button(toolbar, text="< Seite", command=lambda: self.change_page(-1)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(toolbar, text="Seite >", command=lambda: self.change_page(1)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(toolbar, text="Block rückgängig", command=self.undo_rect).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(toolbar, text="Seite säubern", command=self.clear_page).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(toolbar, text="−", width=3, command=lambda: self.set_zoom(self.zoom * 0.8)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(toolbar, text="+", width=3, command=lambda: self.set_zoom(self.zoom * 1.25)).pack(
            side=tk.LEFT, padx=2
        )
        ttk.Button(toolbar, text="Einpassen", command=self.fit_zoom).pack(side=tk.LEFT, padx=2)
        ttk.Button(
            toolbar, text="Schwärzen & Speichern", command=lambda: self.save_redacted(False)
        ).pack(side=tk.LEFT, padx=(16, 2))
        ttk.Button(
            toolbar, text="Schwärzen & Drucken", command=lambda: self.save_redacted(True)
        ).pack(side=tk.LEFT, padx=2)

        self.status = ttk.Label(root, text="Bitte ein PDF öffnen.", padding=(8, 2))
        self.status.pack(side=tk.BOTTOM, fill=tk.X)

        frame = ttk.Frame(root)
        frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)
        self.canvas = tk.Canvas(frame, bg="gray50", highlightthickness=0)
        vsb = ttk.Scrollbar(frame, orient=tk.VERTICAL, command=self.canvas.yview)
        hsb = ttk.Scrollbar(frame, orient=tk.HORIZONTAL, command=self.canvas.xview)
        self.canvas.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        frame.rowconfigure(0, weight=1)
        frame.columnconfigure(0, weight=1)

        self.canvas.bind("<ButtonPress-1>", self.on_press)
        self.canvas.bind("<B1-Motion>", self.on_drag)
        self.canvas.bind("<ButtonRelease-1>", self.on_release)
        root.bind("<Control-z>", lambda e: self.undo_rect())
        root.bind("<Left>", lambda e: self.change_page(-1))
        root.bind("<Right>", lambda e: self.change_page(1))
        root.bind("<Configure>", self.on_resize)

    def open_pdf(self):
        path = filedialog.askopenfilename(
            title="PDF öffnen",
            filetypes=[("PDF-Dateien", "*.pdf"), ("Alle Dateien", "*.*")],
        )
        if not path:
            return
        self.load_pdf(path)

    def load_pdf(self, path):
        try:
            doc = fitz.open(path)
        except Exception as exc:
            messagebox.showerror("Fehler", f"PDF konnte nicht geöffnet werden:\n{exc}")
            return
        self.doc = doc
        self.path = path
        self.page_no = 0
        self.rects = {}
        self.fit_zoom()
        self.render_page()

    def fit_zoom(self):
        if not self.doc:
            return
        page = self.doc[self.page_no]
        width = max(self.canvas.winfo_width(), 600)
        self.zoom = min(1.0, (width - 20) / max(page.rect.width, 1))

    def set_zoom(self, zoom):
        if not self.doc:
            return
        self.zoom = max(0.1, min(6.0, zoom))
        self.render_page()

    def on_resize(self, event):
        if not self.doc:
            return
        page = self.doc[self.page_no]
        needed = page.rect.width * self.zoom + 40
        if needed < event.width and self.zoom < 1.0:
            self.fit_zoom()
            self.render_page()

    def change_page(self, delta):
        if not self.doc:
            return
        new_no = self.page_no + delta
        if 0 <= new_no < self.doc.page_count:
            self.page_no = new_no
            self.render_page()

    def canvas_to_pdf(self, x, y):
        cx = self.canvas.canvasx(x)
        cy = self.canvas.canvasy(y)
        return cx / self.zoom, cy / self.zoom

    def on_press(self, event):
        if not self.doc:
            return
        self.draw_start = self.canvas_to_pdf(event.x, event.y)

    def current_color(self):
        return WHITE if self.color_var.get() == "Weiß" else BLACK

    def on_drag(self, event):
        if not self.draw_start:
            return
        x0, y0 = self.canvas.canvasx(self.draw_start[0] * self.zoom), self.canvas.canvasy(
            self.draw_start[1] * self.zoom
        )
        if self.preview_id:
            self.canvas.delete(self.preview_id)
        color = self.current_color()
        self.preview_id = self.canvas.create_rectangle(
            x0, y0, self.canvas.canvasx(event.x), self.canvas.canvasy(event.y),
            outline="gray40" if color == WHITE else "black",
            fill="white" if color == WHITE else "black",
            stipple="gray50", width=1,
        )

    def on_release(self, event):
        if not self.draw_start:
            return
        x0, y0 = self.draw_start
        x1, y1 = self.canvas_to_pdf(event.x, event.y)
        self.draw_start = None
        if self.preview_id:
            self.canvas.delete(self.preview_id)
            self.preview_id = None
        rect = fitz.Rect(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
        if rect.width * self.zoom < MIN_RECT_PIXELS or rect.height * self.zoom < MIN_RECT_PIXELS:
            return
        self.rects.setdefault(self.page_no, []).append((rect, self.current_color()))
        self.draw_rects()

    def draw_rects(self):
        self.canvas.delete("rect")
        for rect, color in self.rects.get(self.page_no, []):
            self.canvas.create_rectangle(
                rect.x0 * self.zoom,
                rect.y0 * self.zoom,
                rect.x1 * self.zoom,
                rect.y1 * self.zoom,
                outline="gray40" if color == WHITE else "black",
                fill="white" if color == WHITE else "black",
                tags="rect",
            )

    def render_page(self):
        if not self.doc:
            return
        page = self.doc[self.page_no]
        pix = page.get_pixmap(matrix=fitz.Matrix(self.zoom, self.zoom), alpha=False)
        png = pix.tobytes("png")
        self.photo = tk.PhotoImage(data=base64.b64encode(png).decode())
        self.canvas.delete("all")
        self.canvas.create_image(0, 0, anchor=tk.NW, image=self.photo)
        self.canvas.configure(scrollregion=(0, 0, pix.width, pix.height))
        self.draw_rects()
        blocks = len(self.rects.get(self.page_no, []))
        self.status.config(
            text=(
                f"{os.path.basename(self.path)}  |  Seite {self.page_no + 1} von "
                f"{self.doc.page_count}  |  Blöcke auf dieser Seite: {blocks}  |  "
                "Blöcke aufziehen (Farbe oben wählbar), Strg+Z = rückgängig"
            )
        )

    def undo_rect(self):
        page_rects = self.rects.get(self.page_no)
        if page_rects:
            page_rects.pop()
            self.render_page()

    def clear_page(self):
        if self.page_no in self.rects:
            del self.rects[self.page_no]
            self.render_page()

    def save_redacted(self, then_print):
        if not self.doc:
            messagebox.showwarning("Hinweis", "Bitte zuerst ein PDF öffnen.")
            return
        total = sum(len(v) for v in self.rects.values())
        if total == 0:
            messagebox.showwarning("Hinweis", "Es wurden noch keine Blöcke gezogen.")
            return
        if then_print:
            printers = list_printers()
            if not printers:
                messagebox.showerror(
                    "Fehler", "Keine Drucker gefunden. Bitte Drucker prüfen oder neu starten."
                )
                return
            dialog = PrinterDialog(self.root, printers)
            printer = dialog.result
            if not printer:
                return
        base = os.path.splitext(os.path.basename(self.path))[0]
        out_path = filedialog.asksaveasfilename(
            title="Geschwärztes PDF speichern",
            defaultextension=".pdf",
            initialfile=f"{base}_geschwaerzt.pdf",
            filetypes=[("PDF-Dateien", "*.pdf")],
        )
        if not out_path:
            return
        try:
            data = redact_and_flatten(self.doc.tobytes(), self.rects, dpi=DPI)
            with open(out_path, "wb") as fh:
                fh.write(data)
        except Exception as exc:
            messagebox.showerror("Fehler", f"Speichern fehlgeschlagen:\n{exc}")
            return
        self.rects = {}
        self.render_page()
        if then_print:
            if send_to_printer(out_path, printer):
                messagebox.showinfo(
                    "Drucken", f'Datei wurde an "{printer}" übergeben:\n{out_path}'
                )
            else:
                messagebox.showerror(
                    "Fehler",
                    f'Übergabe an "{printer}" fehlgeschlagen. Datei manuell drucken:\n{out_path}',
                )
        else:
            messagebox.showinfo("Fertig", f"Geschwärztes PDF gespeichert:\n{out_path}")


def main():
    root = tk.Tk()
    try:
        style = ttk.Style()
        if "vista" in style.theme_names():
            style.theme_use("vista")
    except Exception:
        pass
    app = RedactorApp(root)
    if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]):
        root.update_idletasks()
        app.load_pdf(sys.argv[1])
    root.mainloop()


if __name__ == "__main__":
    main()
