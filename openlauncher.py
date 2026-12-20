#!/usr/bin/env python3
"""OpenLauncher for macOS: pick an E-Sys and a psdzdata, import E-Sys versions (folders, archives, Windows
installers), browse the community cheat codes, and start E-Sys with labels. Start it with OpenLauncher.app (or:
python3 openlauncher.py).

Not affiliated with or endorsed by BMW AG. Based on OpenLauncher from Open CAFD Map
(github.com/shamair28/OpenCAFDMap, MIT)."""
import os
import queue
import subprocess
import sys
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from tkinter import font as tkfont

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(ROOT, "ocm"))
import config  # noqa: E402
import esys  # noqa: E402
import installs  # noqa: E402
import cheats  # noqa: E402
import pipeline  # noqa: E402
import updater  # noqa: E402
import appicon  # noqa: E402

VERSION = config.app_version()          # '' for a source checkout
C = {"bg": "#1e1e20", "side": "#2a2a2d", "line": "#3a3a3d", "line2": "#333336", "head": "#262628",
     "text": "#f5f5f7", "muted": "#a1a1a6", "soft": "#c7c7cc", "btn": "#3a3a3d", "btn_hi": "#46464a",
     "btn_line": "#4a4a4e", "accent": "#0a84ff", "accent_hi": "#409cff", "sel": "#1d3250", "good": "#30d158",
     "warn": "#ff9f0a", "field": "#2c2c2f", "panel": "#242426", "radio": "#8e8e93", "off": "#48484c"}
DISCLAIMER = "Not affiliated with or endorsed by BMW AG. BMW and E-Sys are trademarks of BMW AG."
COLS = (24, 190, 120, 0, 160)            # radio, version, date, location (stretches), last column
LOG = os.path.join(installs.SUPPORT, "openlauncher-activity.log")


def short_path(p, keep=2):
    """'~/…/KIS hacking/psdzdata': the last parts of a path (or all of it if it's shorter than keep characters)."""
    p = p.replace(os.path.expanduser("~"), "~")
    if isinstance(keep, int) and keep > 10:
        return p if len(p) <= keep else "…/" + "/".join(p.split("/")[-3:])
    parts = p.split("/")
    return p if len(parts) <= keep + 1 else "…/" + "/".join(parts[-keep:])


def font(size=13, weight="normal", mono=False):
    fam = "Menlo" if mono else tkfont.nametofont("TkDefaultFont").actual("family")
    return (fam, size, weight)


def rounded(cv, x0, y0, x1, y1, r, **kw):
    pts = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1, x0, y1,
           x0, y1 - r, x0, y0 + r, x0, y0]
    return cv.create_polygon(pts, smooth=True, **kw)


class Button(tk.Canvas):
    """A rounded button: kind 'primary' (blue), 'ghost' (outlined) or 'plain'."""

    def __init__(self, parent, text, command, kind="ghost", size=13, pad=(14, 7), icon=None, bg=None):
        self.bgc = bg or parent.cget("bg")
        super().__init__(parent, bg=self.bgc, highlightthickness=0, bd=0, cursor="hand2")
        self.command, self.kind, self.size, self.pad, self.icon = command, kind, size, pad, icon
        self.enabled, self.hover = True, False
        self.text = text
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<ButtonRelease-1>", self._click)
        self.draw()

    def configure_text(self, text):
        self.text = text
        self.draw()

    def set_enabled(self, on):
        self.enabled = on
        self.configure(cursor="hand2" if on else "arrow")
        self.draw()

    def _set_hover(self, on):
        self.hover = on
        self.draw()

    def _click(self, _):
        if self.enabled and self.command:
            self.command()

    def draw(self):
        self.delete("all")
        f = font(self.size, "bold" if self.kind == "primary" else "normal")
        label = (self.icon + "  " if self.icon else "") + self.text
        w = tkfont.Font(font=f).measure(label) + 2 * self.pad[0]
        h = self.size + 2 * self.pad[1] + 6
        self.configure(width=w, height=h)
        if self.kind == "primary":
            fill = (C["accent_hi"] if self.hover else C["accent"]) if self.enabled else C["btn"]
            outline, fg = fill, "#ffffff" if self.enabled else "#8e8e93"
        else:
            fill = C["btn_hi"] if self.hover and self.enabled else C["btn"]
            outline, fg = C["btn_line"], C["text"] if self.enabled else "#8e8e93"
        rounded(self, 1, 1, w - 1, h - 1, 9, fill=fill, outline=outline)
        self.create_text(w / 2, h / 2, text=label, fill=fg, font=f)


class Switch(tk.Canvas):
    def __init__(self, parent, value, command):
        super().__init__(parent, width=40, height=24, bg=parent.cget("bg"), highlightthickness=0, cursor="hand2")
        self.value, self.command = value, command
        self.bind("<ButtonRelease-1>", lambda e: self.toggle())
        self.draw()

    def toggle(self):
        self.value = not self.value
        self.draw()
        self.command(self.value)

    def draw(self):
        self.delete("all")
        rounded(self, 1, 1, 39, 23, 11, fill=C["good"] if self.value else C["off"], outline="")
        x = 18 if self.value else 3
        self.create_oval(x, 3, x + 18, 21, fill="#ffffff", outline="")


class Radio(tk.Canvas):
    def __init__(self, parent):
        super().__init__(parent, width=18, height=18, bg=parent.cget("bg"), highlightthickness=0)

    def draw(self, on, bg):
        self.configure(bg=bg)
        self.delete("all")
        if on:
            self.create_oval(1, 1, 17, 17, fill=C["accent"], outline=C["accent"])
            self.create_oval(6, 6, 12, 12, fill="#ffffff", outline="")
        else:
            self.create_oval(2, 2, 16, 16, outline=C["radio"], width=1.5)


class Table(tk.Frame):
    """A small bordered list with radio buttons (E-Sys versions, psdzdata folders)."""

    def __init__(self, parent, headers, on_pick, on_double=None, on_menu=None):
        super().__init__(parent, bg=C["line"], padx=1, pady=1)
        self.on_pick, self.on_double, self.on_menu = on_pick, on_double, on_menu
        self.inner = tk.Frame(self, bg=C["bg"])
        self.inner.pack(fill="both", expand=True)
        head = tk.Frame(self.inner, bg=C["head"])
        head.pack(fill="x")
        self._grid(head)
        for i, h in enumerate(headers):
            tk.Label(head, text=h.upper(), bg=C["head"], fg=C["muted"], font=font(10, "bold"), anchor="w"
                     ).grid(row=0, column=i + 1, sticky="w", pady=7)
        self.rows = []
        self.empty = tk.Label(self.inner, bg=C["bg"], fg=C["muted"], font=font(12), pady=16)

    @staticmethod
    def _grid(fr):
        fr.columnconfigure(0, minsize=14 + COLS[0])
        for i, w in enumerate(COLS[1:], start=1):
            fr.columnconfigure(i, minsize=w, weight=1 if w == 0 else 0)
        fr.columnconfigure(len(COLS), minsize=10)

    def fill(self, items, selected, empty_text):
        """items: dicts with key, title, sub, c2, c3, c4, c4color."""
        for r in self.rows:
            r.destroy()
        self.rows = []
        self.empty.pack_forget()
        if not items:
            self.empty.configure(text=empty_text)
            self.empty.pack(fill="x")
        for it in items:
            on = it["key"] == selected
            bg = C["sel"] if on else C["bg"]
            tk.Frame(self.inner, bg=C["line2"], height=1).pack(fill="x")
            row = tk.Frame(self.inner, bg=bg, pady=9, cursor="hand2")
            row.pack(fill="x")
            self._grid(row)
            radio = Radio(row)
            radio.draw(on, bg)
            radio.grid(row=0, column=0, rowspan=2, sticky="e", padx=(0, 6))
            tk.Label(row, text=it["title"], bg=bg, fg=C["text"], font=font(13, "bold"), anchor="w", width=1
                     ).grid(row=0, column=1, sticky="we", padx=(0, 10))
            tk.Label(row, text=it["sub"], bg=bg, fg=C["muted"], font=font(11), anchor="w", width=1
                     ).grid(row=1, column=1, sticky="we", padx=(0, 10))
            tk.Label(row, text=it["c2"], bg=bg, fg=C["soft"], font=font(12), anchor="w"
                     ).grid(row=0, column=2, rowspan=2, sticky="w")
            tk.Label(row, text=it["c3"], bg=bg, fg=C["soft"], font=font(12), anchor="w", width=1
                     ).grid(row=0, column=3, rowspan=2, sticky="we", padx=(0, 12))
            tk.Label(row, text=it["c4"], bg=bg, fg=it.get("c4color", C["soft"]), font=font(12, "bold"), anchor="w"
                     ).grid(row=0, column=4, rowspan=2, sticky="w")
            for w in [row] + row.winfo_children():
                w.bind("<Button-1>", lambda e, k=it["key"]: self.on_pick(k))
                if self.on_double:
                    w.bind("<Double-Button-1>", lambda e, k=it["key"]: self.on_double(k))
                if self.on_menu:
                    for ev in ("<Button-2>", "<Button-3>", "<Control-Button-1>"):
                        w.bind(ev, lambda e, k=it["key"]: self.on_menu(k, e))
            self.rows.append(row)
        # separators are destroyed with the rows on the next fill
        self.rows += [w for w in self.inner.winfo_children() if isinstance(w, tk.Frame) and w.cget("height") == 1]


class OpenLauncher(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("OpenLauncher")
        appicon.apply(self)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{min(1180, sw - 40)}x{min(780, sh - 90)}")
        self.minsize(min(980, sw - 40), min(640, sh - 90))
        self.configure(bg=C["bg"])
        self._style()
        self.cfg = config.load()
        self.q = queue.Queue()
        self.busy = False
        self.esys_items, self.psdz_items = [], []
        self.codes, self.code_rows = None, []
        self._build()
        self.show_page(sys.argv[sys.argv.index("--page") + 1] if "--page" in sys.argv else "esys")
        self.refresh_lists()
        self.after(100, self._drain)
        self.after(800, lambda: self.check_updates(silent=True))
        self.after(1200, lambda: self.check_launcher(silent=True))
        self.after(1500, self.refresh_definitions)

    # ---------------------------------------------------------------- look
    def _style(self):
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure("Treeview", background=C["bg"], fieldbackground=C["bg"], foreground=C["text"],
                     bordercolor=C["line"], lightcolor=C["bg"], darkcolor=C["bg"], rowheight=30, font=font(12))
        st.map("Treeview", background=[("selected", C["accent"])], foreground=[("selected", "#ffffff")])
        st.configure("Treeview.Heading", background=C["head"], foreground=C["muted"], relief="flat",
                     bordercolor=C["line"], lightcolor=C["head"], darkcolor=C["head"], font=font(10, "bold"))
        st.map("Treeview.Heading", background=[("active", C["head"])])
        st.configure("Vertical.TScrollbar", background=C["btn"], troughcolor=C["bg"], bordercolor=C["bg"],
                     arrowcolor=C["muted"], lightcolor=C["btn"], darkcolor=C["btn"], gripcount=0)
        st.configure("Horizontal.TProgressbar", background=C["accent"], troughcolor=C["off"], bordercolor=C["off"],
                     lightcolor=C["accent"], darkcolor=C["accent"])

    def label(self, parent, text="", size=13, weight="normal", fg=None, **kw):
        return tk.Label(parent, text=text, bg=parent.cget("bg"), fg=fg or C["text"], font=font(size, weight),
                        anchor="w", justify="left", **kw)

    # ---------------------------------------------------------------- layout
    def _build(self):
        side = tk.Frame(self, bg=C["side"], width=228)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)
        tk.Frame(self, bg=C["line"], width=1).pack(side="left", fill="y")
        brand = tk.Frame(side, bg=C["side"], padx=16, pady=18)
        brand.pack(fill="x")
        try:
            small = os.path.join(ROOT, "assets", "openlauncher-40.png")
            self._logo = tk.PhotoImage(file=small)
            tk.Label(brand, image=self._logo, bg=C["side"]).pack(side="left", padx=(0, 10))
        except tk.TclError:
            pass
        bt = tk.Frame(brand, bg=C["side"])
        bt.pack(side="left")
        self.label(bt, "OpenLauncher", 14, "bold").pack(anchor="w")
        self.label(bt, "for macOS", 11, fg=C["muted"]).pack(anchor="w")
        self.nav = {}
        for key, text in (("esys", "E-Sys"), ("cheats", "Cheat codes"), ("settings", "Settings")):
            b = tk.Label(side, text="   " + text, bg=C["side"], fg=C["text"], font=font(13), anchor="w", pady=7,
                         cursor="hand2")
            b.pack(fill="x", padx=10, pady=1)
            b.bind("<Button-1>", lambda e, k=key: self.show_page(k))
            self.nav[key] = b
        foot = tk.Frame(side, bg=C["side"], padx=16, pady=14)
        foot.pack(side="bottom", fill="x")
        self.label(foot, f"OpenLauncher {VERSION}".strip(), 11, fg=C["muted"]).pack(anchor="w")
        self.label(foot, DISCLAIMER, 10, fg=C["muted"], wraplength=176).pack(anchor="w", pady=(2, 0))

        main = tk.Frame(self, bg=C["bg"])
        main.pack(side="left", fill="both", expand=True)
        status = tk.Frame(main, bg=C["bg"])
        status.pack(side="bottom", fill="x")
        tk.Frame(status, bg=C["line2"], height=1).pack(fill="x")
        self.status = self.label(status, "Ready.", 11, fg=C["muted"], padx=28, pady=8, cursor="hand2")
        self.status.pack(fill="x")
        self.status.bind("<Button-1>", lambda e: os.path.exists(LOG) and config.open_path(LOG))
        self.pages = {k: tk.Frame(main, bg=C["bg"]) for k in self.nav}
        self._build_esys(self.pages["esys"])
        self._build_cheats(self.pages["cheats"])
        self._build_settings(self.pages["settings"])

    def show_page(self, key):
        for k, p in self.pages.items():
            p.pack_forget()
            on = k == key
            self.nav[k].configure(bg=C["accent"] if on else C["side"], fg="#ffffff" if on else C["text"],
                                  font=font(13, "bold" if on else "normal"))
        self.pages[key].pack(fill="both", expand=True)
        if key == "cheats" and self.codes is None:
            self.load_cheats()

    def _heading(self, parent, text, button=None, size=22, pady=(22, 14)):
        row = tk.Frame(parent, bg=C["bg"])
        row.pack(fill="x", padx=28, pady=pady)
        self.label(row, text, size, "bold").pack(side="left")
        if button:
            Button(row, *button[:2], icon="+").pack(side="right")
        return row

    # ---------------------------------------------------------------- E-Sys page
    def _build_esys(self, page):
        self._heading(page, "E-Sys", ("Import…", self.import_dialog))
        self.t_esys = Table(page, ("Version", "Released", "Location", "With this psdzdata"), self.pick_esys,
                            on_double=lambda k: (self.pick_esys(k), self.start_esys()), on_menu=self.esys_menu)
        self.t_esys.pack(fill="x", padx=28)
        self.label(page, "Right-click a row for Show in Finder and Remove.", 11, fg=C["muted"]
                   ).pack(fill="x", padx=28, pady=(8, 0))
        self._heading(page, "psdzdata", ("Add…", self.add_psdz), size=17, pady=(18, 12))
        self.t_psdz = Table(page, ("Version", "Data up to", "Recommended E-Sys", "Status"), self.pick_psdz,
                            on_menu=self.psdz_menu)
        self.t_psdz.pack(fill="x", padx=28)
        bar = tk.Frame(page, bg=C["bg"])
        bar.pack(side="bottom", fill="x", padx=28, pady=(10, 16))
        right = tk.Frame(bar, bg=C["bg"])
        right.pack(side="right", anchor="s")
        self.btn_launch = Button(right, "Launch E-Sys", self.start_esys, kind="primary", size=14, pad=(22, 9),
                                 icon="▶")
        self.btn_launch.pack(anchor="e")
        self.combo = self.label(right, "", 11, fg=C["muted"])
        self.combo.pack(anchor="e", pady=(6, 0))
        left = tk.Frame(bar, bg=C["bg"])
        left.pack(side="left", fill="x", expand=True, anchor="s", padx=(0, 16))
        self.advice = self.label(left, "", 12, fg=C["warn"], wraplength=520)
        self.advice.pack(anchor="w")
        self.btn_switch = Button(left, "", None, size=12, pad=(12, 5))

    def refresh_lists(self):
        self.esys_items = installs.esys_list(self.cfg)
        self.psdz_items = installs.psdz_list(self.cfg)
        e_sel = self._sel_esys()
        p_sel = self._sel_psdz()
        fit_color = {"good": C["good"], "ok": C["soft"], "old": C["warn"], "bad": C["warn"], "unknown": C["soft"]}
        rows = []
        for e in self.esys_items:
            f = installs.fit(e, p_sel)
            rows.append({"key": e["path"], "title": e["name"], "sub": e["how"], "c2": e["released"],
                         "c3": short_path(e["path"], 60),
                         "c4": e["problem"] or installs.FIT_TEXT[f], "c4color": fit_color[f]})
        self.t_esys.fill(rows, e_sel["path"] if e_sel else None,
                         "No E-Sys yet. Import… adds an E-Sys folder, archive or Windows installer.")
        rows = []
        for p in self.psdz_items:
            sub = " · ".join(x for x in (p["kind"], short_path(p["path"])) if x)
            rows.append({"key": p["path"], "title": p["name"], "sub": sub, "c2": p["until"],
                         "c3": installs.recommended(p) or "—", "c4": p["problem"] or "Ready",
                         "c4color": C["warn"] if p["problem"] else C["soft"]})
        self.t_psdz.fill(rows, p_sel["path"] if p_sel else None,
                         "No psdzdata yet. Add… picks your psdzdata folder.")
        text, level, better = installs.advice(e_sel, p_sel, self.esys_items)
        self.advice.configure(text=text, fg=C["warn"] if level == "warn" else C["soft"])
        self.btn_switch.pack_forget()
        if better:
            self.btn_switch.command = lambda: self.pick_esys(better["path"])
            self.btn_switch.configure_text(f"Use {better['name']}")
            self.btn_switch.pack(anchor="w", pady=(6, 0))
        ready = bool(e_sel and e_sel["ok"] and p_sel and p_sel["ok"])
        self.btn_launch.set_enabled(ready and not self.busy)
        self.combo.configure(text=f"{e_sel['name'] if e_sel else 'No E-Sys'} with "
                                  f"{p_sel['name'] if p_sel else 'no psdzdata'}")

    def _sel_esys(self):
        cur = os.path.realpath(self.cfg.get("esys_dir") or "")
        for e in self.esys_items:
            if os.path.realpath(e["path"]) == cur:
                return e
        ok = [e for e in self.esys_items if e["ok"]]
        return ok[0] if ok else (self.esys_items[0] if self.esys_items else None)

    def _sel_psdz(self):
        cur = os.path.realpath(config.psdzdata_dir(self.cfg) or "")
        for p in self.psdz_items:
            if os.path.realpath(p["path"]) == cur:
                return p
        ok = [p for p in self.psdz_items if p["ok"]]
        return ok[0] if ok else (self.psdz_items[0] if self.psdz_items else None)

    def save(self):
        config.save(self.cfg)

    def pick_esys(self, path):
        self.cfg["esys_dir"] = path
        self.save()
        self.refresh_lists()

    def pick_psdz(self, path):
        self.cfg["psdzdata_dir"] = path
        self.save()
        self.refresh_lists()

    def _menu(self, event, entries):
        m = tk.Menu(self, tearoff=0)
        for text, cmd in entries:
            if text == "-":
                m.add_separator()
            else:
                m.add_command(label=text, command=cmd)
        m.tk_popup(event.x_root, event.y_root)

    def esys_menu(self, path, event):
        e = next((x for x in self.esys_items if x["path"] == path), None)
        if not e:
            return
        entries = [("Show in Finder", lambda: subprocess.run(["open", "-R", path])), ("-", None),
                   ("Remove from list", lambda: self.remove_esys(e, False))]
        if e["managed"]:
            entries.append(("Move to Trash…", lambda: self.remove_esys(e, True)))
        self._menu(event, entries)

    def remove_esys(self, e, trash):
        if trash and not messagebox.askyesno(
                "Move to Trash", f"Move {e['name']} to the Trash?\n\n{e['path']}\n\nThis is the copy OpenLauncher "
                                 "made when you imported it. You can get it back from the Trash."):
            return
        try:
            installs.remove_esys(self.cfg, e["path"], trash=trash)
        except OSError as ex:
            messagebox.showerror("Move to Trash", str(ex))
            return
        self.save()
        self.write(f"{e['name']} " + ("moved to the Trash." if trash else "removed from the list."))
        self.refresh_lists()

    def psdz_menu(self, path, event):
        self._menu(event, [("Show in Finder", lambda: subprocess.run(["open", "-R", path])), ("-", None),
                           ("Remove from list", lambda: self.remove_psdz(path))])

    def remove_psdz(self, path):
        installs.remove_psdz(self.cfg, path)
        self.save()
        self.write("psdzdata removed from the list (the folder itself is untouched).")
        self.refresh_lists()

    def add_psdz(self):
        p = filedialog.askdirectory(title="Choose a psdzdata folder")
        if not p:
            return
        roots = installs.add_psdz(self.cfg, p)
        good = [r for r in roots if installs.is_psdz(r)]
        if good:
            self.cfg["psdzdata_dir"] = good[0]
        self.save()
        self.write(f"psdzdata added: {roots[0]}" + ("" if good else " (no swe/cafd folder in it)"))
        self.refresh_lists()

    # ---------------------------------------------------------------- import
    def import_dialog(self):
        d = tk.Toplevel(self, bg="#2c2c2f", padx=22, pady=20)
        d.title("Import E-Sys")
        d.transient(self)
        d.resizable(False, False)
        self.label(d, "Import E-Sys", 16, "bold").pack(anchor="w")
        body = tk.Frame(d, bg="#2c2c2f")
        body.pack(fill="both", expand=True, pady=(12, 0))
        self.label(body, "Every E-Sys version can be added; each one gets its own row.", 12, fg=C["muted"]
                   ).pack(anchor="w", pady=(0, 12))
        grid = tk.Frame(body, bg="#2c2c2f")
        grid.pack(fill="x")
        choices = (("Folder", "An E-Sys folder copied from Windows", "folder"),
                   ("Archive", ".zip, .7z or .rar with E-Sys inside", "file"),
                   ("Installer", "The Windows E-Sys setup .exe", "file"))
        for i, (title, help_, kind) in enumerate(choices):
            card = tk.Frame(grid, bg="#353538", padx=12, pady=10, cursor="hand2", highlightthickness=1,
                            highlightbackground=C["btn_line"])
            card.grid(row=0, column=i, padx=(0 if i == 0 else 8, 0), sticky="nsew")
            grid.columnconfigure(i, weight=1, uniform="c")
            t = self.label(card, title, 13, "bold")
            t.pack(anchor="w")
            h = self.label(card, help_, 11, fg=C["muted"], wraplength=150)
            h.pack(anchor="w", pady=(4, 0))
            for w in (card, t, h):
                w.bind("<Button-1>", lambda e, k=kind, tt=title: self._import_pick(d, body, k, tt))
        foot = tk.Frame(d, bg="#2c2c2f")
        foot.pack(fill="x", pady=(16, 0))
        self._imp_close = Button(foot, "Cancel", d.destroy, bg="#2c2c2f")
        self._imp_close.pack(side="right")
        d.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - d.winfo_width()) // 2
        d.geometry(f"+{x}+{self.winfo_rooty() + 40}")
        d.grab_set()

    def _import_pick(self, d, body, kind, title):
        if kind == "folder":
            src = filedialog.askdirectory(parent=d, title="Choose an E-Sys folder")
        else:
            types = ([("Windows installer", "*.exe *.msi"), ("All files", "*")] if title == "Installer" else
                     [("Archives", "*.zip *.7z *.rar *.tar *.gz *.tgz *.xz"), ("All files", "*")])
            src = filedialog.askopenfilename(parent=d, title=f"Choose an E-Sys {title.lower()}", filetypes=types)
        if not src:
            return
        for w in body.winfo_children():
            w.destroy()
        self.label(body, os.path.basename(src.rstrip("/")), 13, "bold").pack(anchor="w")
        bar = ttk.Progressbar(body, mode="indeterminate", length=500)
        bar.pack(fill="x", pady=(10, 6))
        bar.start(12)
        step = self.label(body, "Starting…", 11, fg=C["muted"], wraplength=500)
        step.pack(anchor="w")
        self._imp_close.set_enabled(False)

        def done(added, err):
            bar.stop()
            bar.destroy()
            self._imp_close.set_enabled(True)
            self._imp_close.configure_text("Done" if added else "Close")
            if err:
                step.configure(text=err, fg=C["warn"])
                self.write(f"Import failed: {err}")
                return
            names = ", ".join(installs.esys_entry(a)["name"] for a in added)
            step.configure(text=f"Found {names}. It's in the list, ready to start.", fg=C["text"])
            self.cfg["esys_dir"] = added[0]
            self.save()
            self.refresh_lists()

        def work():
            try:
                added = installs.import_source(self.cfg, src, out=lambda s: self.q.put(
                    lambda s=s: (step.configure(text=s), self.write(s))))
                self.q.put(lambda: done(added, ""))
            except (installs.ImportFailed, OSError, ValueError) as e:
                self.q.put(lambda e=e: done([], str(e)))
        threading.Thread(target=work, daemon=True).start()

    # ---------------------------------------------------------------- cheat codes
    def _build_cheats(self, page):
        head = self._heading(page, "Cheat codes", pady=(22, 10))
        self.cheat_count = self.label(head, "", 12, fg=C["muted"])
        self.cheat_count.pack(side="left", padx=12, pady=(6, 0))
        bar = tk.Frame(page, bg=C["bg"])
        bar.pack(fill="x", padx=28, pady=(0, 10))
        box = tk.Frame(bar, bg=C["field"], highlightthickness=1, highlightbackground="#3f3f43", padx=8)
        box.pack(side="left")
        self.label(box, "⌕", 13, fg=C["muted"]).pack(side="left")
        self.q_var = tk.StringVar()
        ent = tk.Entry(box, textvariable=self.q_var, bg=C["field"], fg=C["text"], insertbackground=C["text"],
                       relief="flat", font=font(13), width=28, highlightthickness=0)
        ent.pack(side="left", ipady=5, padx=(4, 0))
        self.q_var.trace_add("write", lambda *_: self.filter_cheats())
        self.chip_bar = tk.Frame(bar, bg=C["bg"])
        self.chip_bar.pack(side="left", padx=(10, 0))
        self.ecu = ""
        split = tk.Frame(page, bg=C["line"], padx=1, pady=1)
        split.pack(fill="both", expand=True, padx=28, pady=(0, 18))
        inner = tk.Frame(split, bg=C["bg"])
        inner.pack(fill="both", expand=True)
        aside = tk.Frame(inner, bg=C["panel"], width=320, padx=16, pady=16)
        aside.pack(side="right", fill="y")
        aside.pack_propagate(False)
        tk.Frame(inner, bg=C["line"], width=1).pack(side="right", fill="y")
        lst = tk.Frame(inner, bg=C["bg"])
        lst.pack(side="left", fill="both", expand=True)
        self.tree = ttk.Treeview(lst, columns=("ecu", "series"), show="tree headings", selectmode="browse")
        self.tree.heading("#0", text="  CODE", anchor="w")
        self.tree.heading("ecu", text="ECU", anchor="w")
        self.tree.heading("series", text="SERIES", anchor="w")
        self.tree.column("#0", width=380, stretch=True)
        self.tree.column("ecu", width=120, stretch=False)
        self.tree.column("series", width=120, stretch=False)
        vs = ttk.Scrollbar(lst, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        vs.pack(side="right", fill="y")
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.show_code())
        self.c_title = self.label(aside, "", 15, "bold", wraplength=286)
        self.c_title.pack(anchor="w")
        self.c_meta = tk.Label(aside, bg=C["panel"], fg=C["soft"], font=font(12), justify="left", anchor="w")
        self.c_meta.pack(anchor="w", pady=(10, 0))
        self.label(aside, "SET IN THE CAFD", 10, "bold", fg=C["muted"]).pack(anchor="w", pady=(14, 6))
        self.c_fn = tk.Frame(aside, bg=C["panel"])
        self.c_fn.pack(fill="x")
        self.c_copy = Button(aside, "Copy values", self.copy_code, bg=C["panel"])
        self.c_copy.pack(anchor="w", pady=(12, 0))
        self.label(aside, "In E-Sys: read the coding data, right-click the CAFD of this ECU, Edit FDL, and set "
                          "these values. With labels on, the names appear in E-Sys too.", 11, fg=C["muted"],
                   wraplength=286).pack(anchor="w", pady=(12, 0))

    def load_cheats(self):
        self.codes = cheats.load(self.cfg)
        self.cheat_count.configure(text=f"{len(self.codes):,} codes from the community cheat sheets")
        for w in self.chip_bar.winfo_children():
            w.destroy()
        self.chips = {}
        for e in [""] + cheats.ecus(self.codes, 6):
            b = Button(self.chip_bar, e or "All", lambda e=e: self.set_ecu(e), size=11, pad=(10, 4))
            b.pack(side="left", padx=(0, 6))
            self.chips[e] = b
        self.filter_cheats()

    def set_ecu(self, e):
        self.ecu = e
        self.filter_cheats()

    def filter_cheats(self):
        if self.codes is None:
            return
        for k, b in self.chips.items():
            b.kind = "primary" if k == self.ecu else "ghost"
            b.draw()
        self.code_rows = cheats.search(self.codes, self.q_var.get(), self.ecu)
        self.tree.delete(*self.tree.get_children())
        for i, r in enumerate(self.code_rows[:3000]):
            self.tree.insert("", "end", iid=str(i), text="  " + r["d"], values=(r["ecu"], r["series"]))
        if self.code_rows:
            self.tree.selection_set("0")
        else:
            self.show_code()

    def show_code(self):
        sel = self.tree.selection()
        r = self.code_rows[int(sel[0])] if sel and self.code_rows else None
        for w in self.c_fn.winfo_children():
            w.destroy()
        self.c_copy.configure_text("Copy values")
        if not r:
            self.c_title.configure(text="No codes match. Try another word.")
            self.c_meta.configure(text="")
            return
        self.c_title.configure(text=r["d"])
        meta = [("ECU", r["ecu"] + (f"  (CAFD {r['cafd']})" if r["cafd"] else "")), ("Series", r["series"]),
                ("Author", r["author"])]
        self.c_meta.configure(text="\n".join(f"{k:<9} {v}" for k, v in meta if v.strip()))
        for g, name, val, where in r["fn"][:8]:
            card = tk.Frame(self.c_fn, bg=C["bg"], padx=10, pady=8, highlightthickness=1,
                            highlightbackground=C["line"])
            card.pack(fill="x", pady=(0, 6))
            tk.Label(card, text=f"group {g} · {where}", bg=C["bg"], fg=C["muted"], font=font(10, mono=True),
                     anchor="w").pack(anchor="w")
            tk.Label(card, text=f"{name or 'value'} = {val}", bg=C["bg"], fg=C["text"], font=font(11, mono=True),
                     anchor="w", wraplength=260, justify="left").pack(anchor="w")
        if len(r["fn"]) > 8:
            self.label(self.c_fn, f"+ {len(r['fn']) - 8} more (Copy values has them all)", 11, fg=C["muted"]
                       ).pack(anchor="w")

    def copy_code(self):
        sel = self.tree.selection()
        if not sel or not self.code_rows:
            return
        self.clipboard_clear()
        self.clipboard_append(cheats.as_text(self.code_rows[int(sel[0])]))
        self.c_copy.configure_text("Copied")

    # ---------------------------------------------------------------- settings
    def _section(self, parent, title):
        outer = tk.Frame(parent, bg=C["line"], padx=1, pady=1)
        outer.pack(fill="x", pady=(0, 16))
        inner = tk.Frame(outer, bg=C["bg"])
        inner.pack(fill="both")
        tk.Label(inner, text=title, bg=C["head"], fg=C["text"], font=font(13, "bold"), anchor="w", padx=14,
                 pady=8).pack(fill="x")
        return inner

    def _row(self, sec):
        tk.Frame(sec, bg=C["line2"], height=1).pack(fill="x")
        row = tk.Frame(sec, bg=C["bg"], padx=14, pady=9)
        row.pack(fill="x")
        return row

    def _build_settings(self, page):
        self._heading(page, "Settings", pady=(22, 12))
        body = tk.Frame(page, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=28)
        sec = self._section(body, "Folders")
        row = self._row(sec)
        self.label(row, "E-Sys data", 13, "bold", width=14).pack(side="left")
        self.data_lbl = self.label(row, "", 12, fg=C["soft"])
        self.data_lbl.pack(side="left", fill="x", expand=True)
        Button(row, "Choose…", self.choose_data, size=12, pad=(12, 4)).pack(side="right")
        self._show_data()

        sec = self._section(body, "When E-Sys starts")
        opts = (("launch_labels", "Labels in E-Sys", "Readable names for CAFD functions and values"),
                ("launch_mac_dialogs", "Finder file dialogs", "Open and save with macOS panels"),
                ("launch_mac_menubar", "Menu bar at the top", "E-Sys menus in the Mac menu bar"),
                ("launch_backup", "FA / SVT backup", "Keep a copy of every FA and SVT read from the car"),
                ("esys_language", "E-Sys in English", "Off: E-Sys uses its own language setting"))
        for key, title, help_ in opts:
            row = self._row(sec)
            txt = tk.Frame(row, bg=C["bg"])
            txt.pack(side="left", fill="x", expand=True)
            self.label(txt, title, 13, "bold").pack(anchor="w")
            self.label(txt, help_, 11, fg=C["muted"]).pack(anchor="w")
            val = self.cfg.get(key) == "en" if key == "esys_language" else bool(self.cfg.get(key, True))
            Switch(row, val, lambda v, k=key: self.set_option(k, v)).pack(side="right")

        sec = self._section(body, "Updates")
        row = self._row(sec)
        self.label(row, "Labels & cheat codes", 13, "bold", width=20).pack(side="left")
        self.defs_lbl = self.label(row, "", 12, fg=C["soft"])
        self.defs_lbl.pack(side="left", fill="x", expand=True)
        self.btn_defs = Button(row, "Check now", self.defs_clicked, size=12, pad=(12, 4))
        self.btn_defs.pack(side="right")
        row = self._row(sec)
        self.label(row, "OpenLauncher", 13, "bold", width=20).pack(side="left")
        self.app_lbl = self.label(row, "", 12, fg=C["soft"])
        self.app_lbl.pack(side="left", fill="x", expand=True)
        self.btn_app = Button(row, "Check now", self.app_clicked, size=12, pad=(12, 4))
        self.btn_app.pack(side="right")
        self.defs_state, self.app_state, self.app_new = "check", "check", None
        self.set_defs_state("check")
        self.set_app_state("check")

    def _show_data(self):
        self.data_lbl.configure(text=config.esys_home(self.cfg).replace(os.path.expanduser("~"), "~"))

    def choose_data(self):
        p = filedialog.askdirectory(title="Choose E-Sys's data folder (CAF, FA, SVT, …)",
                                    initialdir=config.esys_home(self.cfg))
        if p:
            self.cfg["esys_data_dir"] = p
            self.save()
            self._show_data()
            self.write(f"E-Sys data folder: {p}")

    def set_option(self, key, on):
        self.cfg[key] = ("en" if on else "") if key == "esys_language" else on
        if key == "launch_labels":
            self.cfg["launch_on_demand"] = on
        self.save()
        self.write("Saved. It applies from the next E-Sys start.")

    # ---------------------------------------------------------------- updates
    def set_defs_state(self, state, available=None):
        self.defs_state = state
        cur = updater.installed().get("version", "?")
        text = {"check": f"{cur}", "current": f"{cur} · up to date", "busy": f"{cur} · checking…",
                "available": f"{cur} · {available} available"}[state]
        self.defs_lbl.configure(text=text)
        self.btn_defs.configure_text("Update now" if state == "available" else "Check now")
        self.btn_defs.set_enabled(state != "busy")

    def defs_clicked(self):
        if self.defs_state == "available":
            self.do_update()
        else:
            self.check_updates()

    def check_updates(self, silent=False):
        if self.busy:
            return
        self.set_defs_state("busy")

        def work():
            try:
                cur, new, avail = updater.check(self.cfg)
                self.q.put(lambda: self.set_defs_state("available" if avail else "current", new))
            except updater.UpdateError as e:
                self.q.put(lambda: self.set_defs_state("check"))
                if not silent:
                    self.q.put(f"Update check: {e}")
        threading.Thread(target=work, daemon=True).start()

    def do_update(self):
        if self.busy:
            return
        self.busy = True
        self.set_defs_state("busy")

        def work():
            try:
                if updater.update(self.cfg, self.q.put):
                    pipeline.refresh(self.q.put)
                self.q.put(lambda: self.set_defs_state("current"))
                self.q.put(lambda: setattr(self, "codes", None))
            except (updater.UpdateError, pipeline.StepFailed) as e:
                self.q.put(f"Update failed: {e}")
                self.q.put(lambda: self.set_defs_state("check"))
            self.q.put(None)
        threading.Thread(target=work, daemon=True).start()

    def refresh_definitions(self):
        """After an update: re-apply the installed names to definitions made by an older version."""
        if self.busy or not pipeline.needs_refresh():
            return
        self.busy = True

        def work():
            try:
                pipeline.refresh(self.q.put)
            except Exception as e:  # noqa: BLE001
                self.q.put(f"Applying names failed: {e}")
            self.q.put(None)
        threading.Thread(target=work, daemon=True).start()

    def set_app_state(self, state, available=None):
        self.app_state = state
        cur = updater.launcher_installed() or "source checkout"
        if state == "available":
            self.app_new = available
        text = {"check": cur, "current": f"{cur} · up to date", "busy": f"{cur} · checking…",
                "available": f"{cur} · {available} available"}[state]
        self.app_lbl.configure(text=text)
        self.btn_app.configure_text("Download" if state == "available" else "Check now")
        self.btn_app.set_enabled(state != "busy")

    def app_clicked(self):
        if self.app_state == "available":
            if messagebox.askyesno("Update OpenLauncher", f"OpenLauncher {self.app_new} is available. The download "
                                   "page opens in your browser; replace OpenLauncher.app with the new one. Your "
                                   "settings and E-Sys list are kept.\n\nOpen the download page?"):
                try:
                    updater.launcher_update(self.cfg, self.write, version=self.app_new)
                except (updater.UpdateError, OSError) as e:
                    messagebox.showerror("Update OpenLauncher", str(e))
        else:
            self.check_launcher()

    def check_launcher(self, silent=False):
        if updater.launcher_blocker(self.cfg):
            return
        self.set_app_state("busy")

        def work():
            try:
                cur, new, avail = updater.launcher_check()
                self.q.put(lambda: self.set_app_state("available" if avail else "current", new))
            except (updater.UpdateError, OSError, subprocess.SubprocessError) as e:
                self.q.put(lambda: self.set_app_state("check"))
                if not silent:
                    self.q.put(f"OpenLauncher update check: {e}")
        threading.Thread(target=work, daemon=True).start()

    # ---------------------------------------------------------------- start E-Sys
    def start_esys(self):
        e, p = self._sel_esys(), self._sel_psdz()
        if not (e and e["ok"] and p and p["ok"]) or self.busy:
            return
        if esys_running() and not messagebox.askyesno(
                "E-Sys is already running", "An E-Sys window is already open. Two E-Sys windows can get in each "
                                            "other's way. Start another one anyway?"):
            return
        self.cfg["esys_dir"], self.cfg["psdzdata_dir"] = e["path"], p["path"]
        self.save()
        cfg = dict(self.cfg)
        try:
            esys.check_esys(cfg)
        except SystemExit as ex:
            messagebox.showerror("Launch E-Sys", str(ex))
            return
        self.btn_launch.set_enabled(False)
        self.write(f"Starting {e['name']} with {p['name']}…")

        def work():
            try:
                if esys.option(cfg, "launch_labels"):
                    esys.prepare(cfg, self.q.put)
                pr = esys.launch(cfg)
                self.q.put(f"{e['name']} is running with {p['name']}.")
                self.q.put(lambda: self.refresh_lists())
                for _ in range(90):
                    if pr.poll() is not None:
                        if pr.returncode:
                            self.q.put(f"E-Sys stopped during startup (exit {pr.returncode}): "
                                       + " | ".join(esys.log_tail(cfg, 3)))
                        else:
                            self.q.put("E-Sys closed.")
                        break
                    time.sleep(1)
            except SystemExit as ex:
                self.q.put(f"Couldn't start E-Sys: {ex}")
            except Exception as ex:  # noqa: BLE001
                self.q.put(f"Couldn't start E-Sys: {type(ex).__name__}: {ex}")
            self.q.put(lambda: self.refresh_lists())
        threading.Thread(target=work, daemon=True).start()

    # ---------------------------------------------------------------- status
    def write(self, line):
        line = str(line).strip()
        if not line:
            return
        try:
            os.makedirs(os.path.dirname(LOG), exist_ok=True)
            with open(LOG, "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + line + "\n")
        except OSError:
            pass
        self.status.configure(text=line if len(line) < 160 else line[:157] + "…")

    def _drain(self):
        try:
            while True:
                item = self.q.get_nowait()
                if callable(item):
                    item()
                elif item is None:
                    self.busy = False
                    self.refresh_lists()
                else:
                    self.write(item)
        except queue.Empty:
            pass
        self.after(100, self._drain)


def esys_running():
    try:
        return subprocess.run(["pgrep", "-f", "com.bmw.esys.gui|esys/bootstrap.js"], capture_output=True,
                              timeout=10).returncode == 0
    except Exception:  # noqa: BLE001
        return False


if __name__ == "__main__":
    OpenLauncher().mainloop()
