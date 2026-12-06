"""Portal Hub Config: pick a world and a look for each open slot of the portal room, then Save.

Run it with the packaged PortalHubConfig.exe (the P.H.C.T.), or with  python PortalHubConfig.py  (in the repo, PortalHubConfig.bat
starts either).
Python standard library only (Tkinter). Optional switches for testing:
  --config <file>      edit this file instead of looking for the installed mod (the install check is shown, not enforced)
  --game <folder>      check this game folder instead of looking through the Steam libraries
  --roundtrip <out>    read the config, write it to <out> unchanged, and exit
  --screenshot <png>   save pictures of each screen and exit (needs Pillow)
"""
from __future__ import annotations

import argparse
import ctypes
import dataclasses
import math
import os
import re
import struct
import subprocess
import sys
import tkinter as tk
import tkinter.font as tkfont
import zlib
from tkinter import colorchooser, filedialog

import hubdata as hd
import install_check as ic
import preview as pv
import profiles as pf
from luaconfig import (Design, DesignsFile, HubConfig, LuaError, Portal, World, demo_designs_path, fmt_num, read_demo_designs,
                       read_manual_exits)

APP = "Cordona Corporations Portal Hub Assistant Tool"
BASE_DIR = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
TOOL_DIR = os.path.dirname(sys.executable) if getattr(sys, "frozen", False) else BASE_DIR
ICON_DIR = os.path.join(BASE_DIR, "icons")
# The window icon: LuciDin's portal (his own art, CC0; CRD-059, 5 Dec: "Yes, title bar too"), the same file as the exe's icon. Beside this
# script in a source run; the exe build bundles it in _internal\ (tools\release\exe_build.py).
APP_ICON = os.path.join(BASE_DIR, "PortalHubConfig.ico")
# The scale preview's player: LuciDin's picture of the game's scientist (CRD-048, 16 Nov: "use this for the scientist reference"; game art,
# shipped with his OK), head to toe filling the picture. Missing = our own drawn silhouette (CC0) instead.
SCIENTIST_FILES = [os.path.join(TOOL_DIR, "assets", "scientist.png"), os.path.join(BASE_DIR, "assets", "scientist.png")]
# Still pictures of the looks and rings (the stills card, CRD-046, fills this folder; the editor only reads it): <look>.png,
# Geo_<Shape>_<Type>.png, M_Portal_<...>.png. Looked for beside the tool first, then inside a packaged exe.
PREVIEW_DIRS = [os.path.join(TOOL_DIR, "previews"), os.path.join(BASE_DIR, "previews")]
FORM_W = 410                # the Designer's form column (px before scaling)
STILL_MIN_W, STILL_MIN_H = 300, 300     # the Designer's preview box at least this big; it takes all the width and height the window leaves
SCALE_W, SCALE_H = 200, 300             # the scale preview: a tall narrow column
SETTINGS_FILE = os.path.join(os.environ.get("APPDATA", ""), "PortalHubConfig", "config-path.txt")
GAME_FILE = os.path.join(os.environ.get("APPDATA", ""), "PortalHubConfig", "game-path.txt")
# The author's demo designs are listed only for a config.lua made from P3, or where a portal uses one (CRD-060, LuciDin 6 Dec); the
# Designer's manual DEMO DESIGNS switch (1 Dec) is gone ("Remove it. There is already a "Dupe" button").
PROFILE_TRASH = None    # what deletes a profile's file: None = the Windows Recycle Bin (profiles.recycle); the tests set their own
PAD_ID_RX = re.compile(r"^[A-Za-z0-9_\-]+$")

MONO = "Consolas"
CARD_W = 176
# Dark mode: a night-shift control room in purple. Black glass, CRT panels, amber hazard tape.
T = dict(bg="#0d0a13", chassis="#141020", panel="#1a1529", line="#3b2f58", fg="#e2d6ff", dim="#9181bd",
         accent="#b583ff", on_accent="#140c20", hover="#2a2140", bad="#ff8a80", warn="#ffc266", good="#7df0b0",
         status_good="#7df0b0", status_bad="#ff8a80", head="#0d0a13", head_fg="#b583ff", head_dim="#9181bd",
         crt="#0b0812", crt_hi="#1a1329", crt_line="#1f1830", card="#1a1428", crt_fg="#e2d6ff", crt_dim="#9181bd",
         crt_good="#7df0b0", crt_bad="#ff8a80", crt_edge="#3b2f58", slot_off="#100c19", stripe="#ffc247", stripe_bg="#0d0a13")
S = 1.0            # screen scale: 1.0 at 96 DPI


def px(n):
    return int(round(n * S))


# The window is locked at the size the layout was made for (CRD-048; LuciDin, 16 Nov: "locked to a specific window size. The elements
# get a bit wonky when the window is maximized"; his pick 1320 x 780, raised to 790 high for the CRD-054 text, 30 Nov). On a screen
# whose work area can't hold it at the display scaling (a small laptop, 125-150% scaling), everything shrinks by one factor so nothing
# is cut off.
WINDOW_W, WINDOW_H = 1320, 790
FRAME_W, FRAME_H = 16, 40           # what Windows adds around the window (border, title bar), in pixels at 100%


def fit_scale(scale, work_w, work_h, w=WINDOW_W, h=WINDOW_H):
    """The screen scale to use: the display's own (scale) unless the window and its frame at that scale don't fit in the work area
    (work_w x work_h pixels, the screen without the taskbar); then the largest scale that fits. Never below 0.5."""
    k = min(1.0, work_w / ((w + FRAME_W) * scale), work_h / ((h + FRAME_H) * scale))
    return max(0.5, scale * k)


def work_area(root):
    """The screen's work area (without the taskbar) in pixels: Windows' own figure, else the whole screen less a taskbar's worth."""
    try:
        class RECT(ctypes.Structure):
            _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
        r = RECT()
        if ctypes.windll.user32.SystemParametersInfoW(0x30, 0, ctypes.byref(r), 0):      # SPI_GETWORKAREA
            return r.right - r.left, r.bottom - r.top
    except (AttributeError, OSError):
        pass
    return root.winfo_screenwidth(), root.winfo_screenheight() - 48


def font(size=10, bold=False):
    return (MONO, size, "bold") if bold else (MONO, size)


def text_width(widget, text, size=10, bold=False):
    return tkfont.Font(root=widget, family=MONO, size=size, weight="bold" if bold else "normal").measure(text)


def fit_text(widget, text, room, size, bold, smallest=7):
    """The largest font size from size down at which text fits in room pixels; the text is shortened only past smallest."""
    for sz in range(size, smallest - 1, -1):
        if text_width(widget, text, sz, bold) <= room:
            return text, sz
    while text and text_width(widget, text + "...", smallest, bold) > room:
        text = text[:-1]
    return text + "...", smallest


# ------------------------------------------------------------------ finding config.lua
# 1. the path remembered from last time, 2. the mod folder around this program, 3. the installed mod in a Steam library,
# 4. the copy of the mod in the repo, 5. a file picker.
REL_CONFIG = os.path.join("steamapps", "common", "AbioticFactor", "AbioticFactor", "Binaries", "Win64", "ue4ss", "Mods",
                          "PortalHub", "Scripts", "config.lua")


steam_libraries = ic.steam_libraries


def find_config():
    if os.path.exists(SETTINGS_FILE):
        with open(SETTINGS_FILE, encoding="utf-8-sig") as f:
            saved = f.read().strip()
        if saved and os.path.exists(saved):
            return saved
    d = TOOL_DIR
    for _ in range(4):
        for sub in (("PortalHub", "Scripts"), ("Mods", "PortalHub", "Scripts")):
            cand = os.path.join(d, *sub, "config.lua")
            if os.path.exists(cand):
                return cand
        d = os.path.dirname(d)
    for lib in steam_libraries():
        cand = os.path.join(lib, REL_CONFIG)
        if os.path.exists(cand):
            return cand
    repo = os.path.abspath(os.path.join(TOOL_DIR, "..", "..", "mod", "PortalHub", "Scripts", "config.lua"))
    return repo if os.path.exists(repo) else None


def remember_config(path):
    try:
        os.makedirs(os.path.dirname(SETTINGS_FILE), exist_ok=True)
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            f.write(path)
    except OSError:
        pass


# ------------------------------------------------------------------ the install check (install_check.py; read only)
def remembered(path_file):
    try:
        with open(path_file, encoding="utf-8-sig") as f:
            return f.read().strip() or None
    except OSError:
        return None


def remember_game(folder):
    try:
        os.makedirs(os.path.dirname(GAME_FILE), exist_ok=True)
        with open(GAME_FILE, "w", encoding="utf-8") as f:
            f.write(folder)
    except OSError:
        pass


def check_game(*first):
    """Find the game (the folders given first, then a remembered one, the remembered config, this program's folder,
    the Steam libraries) and check the hub's install there."""
    hints = [h for h in (*first, remembered(GAME_FILE), remembered(SETTINGS_FILE), TOOL_DIR) if h]
    return ic.check_install(ic.find_game(hints=hints))


def pick_game_folder(parent):
    """Ask for the game's folder. Returns the game folder, or None (with a message if the pick wasn't the game)."""
    picked = filedialog.askdirectory(parent=parent, mustexist=True,
                                     title="Pick Abiotic Factor's folder (Steam library\\steamapps\\common\\AbioticFactor)")
    if not picked:
        return None
    game = ic.game_folder_from(picked)
    if not game:
        ask(parent, APP, f"Hmm, that doesn't seem like Abiotic Factor's folder\n\n{os.path.normpath(picked)}\n\n"
                         "Pick the AbioticFactor folder in your Steam library (steamapps\\common\\AbioticFactor).", [("OK", 1)])
        return None
    remember_game(game)
    return game


INSTALL_COLOURS = {"ok": "status_good", "warn": "warn", "missing": "status_bad", "nogame": "status_bad"}
INSTALL_MARKS = {"ok": "INSTALLED", "warn": "CHECK", "missing": "MISSING", "nogame": "NO GAME"}


class InstallBar(tk.Frame):
    """The install check's status line: a mark, what was found and what to do, RE-CHECK and PICK GAME FOLDER."""

    def __init__(self, parent, on_recheck, on_pick):
        super().__init__(parent, bg=T["panel"], padx=px(12), pady=px(6), highlightthickness=1, highlightbackground=T["line"])
        self.mark = tk.Label(self, bg=T["panel"], font=font(9, True), width=10, anchor="w")
        self.mark.pack(side="left", anchor="n")
        Btn(self, "RE-CHECK", on_recheck, small=True).pack(side="right", anchor="n")
        self.pick = Btn(self, "PICK GAME FOLDER", on_pick, small=True)
        self.pick.pack(side="right", anchor="n", padx=px(6))
        self.text = LinkText(self, bg=T["panel"], font=font(9))
        self.text.pack(side="left", fill="x", expand=True, padx=(px(6), px(8)))
        self.tip = Tip(self.mark, "")

    def show(self, report):
        if report is None:
            self.mark.configure(text="NOT CHECKED", fg=T["dim"])
            self.text.show("Install check skipped.", T["fg"])
            return
        colour = T[INSTALL_COLOURS[report.state]]
        self.mark.configure(text=INSTALL_MARKS[report.state], fg=colour)
        self.text.show(report.text(), T["fg"] if report.state == "ok" else colour, report.links)
        self.tip.text = ("Game: " + report.game) if report.game else "No game folder found."


# ------------------------------------------------------------------ small widgets
class LinkText(tk.Text):
    """A label that wraps, as tall as its text, where each "(link)" opens its web page on a click. cget("text") gives the text."""

    def __init__(self, parent, bg, font):
        super().__init__(parent, bg=bg, font=font, width=1, height=1, wrap="word", bd=0, highlightthickness=0, padx=0, pady=0,
                         cursor="arrow", takefocus=0, state="disabled")
        self.shown = ""
        self.bind("<Configure>", lambda e: self.fit())

    def show(self, text, fg, links=()):
        self.shown = text
        self.configure(state="normal", fg=fg)
        self.delete("1.0", "end")
        parts = text.split("(link)")
        for i, part in enumerate(parts):
            self.insert("end", part)
            if i == len(parts) - 1:
                break
            if i < len(links):
                tag = f"link{i}"
                self.insert("end", "(link)", tag)
                self.tag_configure(tag, foreground=T["accent"], underline=True)
                self.tag_bind(tag, "<Button-1>", lambda e, u=links[i]: open_page(u))
                self.tag_bind(tag, "<Enter>", lambda e: self.configure(cursor="hand2"))
                self.tag_bind(tag, "<Leave>", lambda e: self.configure(cursor="arrow"))
            else:
                self.insert("end", "(link)")
        self.configure(state="disabled")
        self.fit()

    def fit(self):
        self.update_idletasks()
        n = self.count("1.0", "end", "displaylines")
        n = n[0] if isinstance(n, tuple) else (n or 1)
        if int(self.cget("height")) != n:
            self.configure(height=max(1, n))

    def cget(self, key):
        return self.shown if key == "text" else super().cget(key)


class Btn(tk.Label):
    def __init__(self, parent, text, command=None, primary=False, small=False, width=None):
        self.command, self.primary, self.enabled = command, primary, True
        super().__init__(parent, text=text, font=font(9 if small else 10, True), cursor="hand2", width=width,
                         padx=px(8 if small else 14), pady=px(3 if small else 7), highlightthickness=1)
        self.paint()
        self.bind("<Button-1>", lambda e: self.enabled and self.command and self.command())
        self.bind("<Enter>", lambda e: self.paint(True))
        self.bind("<Leave>", lambda e: self.paint())

    def paint(self, hot=False):
        if not self.enabled:
            self.configure(bg=T["panel"], fg=T["line"], highlightbackground=T["line"], cursor="arrow")
        elif self.primary:
            self.configure(bg=T["accent"], fg=T["on_accent"], highlightbackground=T["accent"], cursor="hand2")
        else:
            self.configure(bg=T["hover"] if hot else T["panel"], fg=T["fg"], highlightbackground=T["line"], cursor="hand2")

    def set_enabled(self, on):
        self.enabled = on
        self.paint()


class Segmented(tk.Frame):
    def __init__(self, parent, options, command, bg):
        super().__init__(parent, bg=bg)
        self.command, self.value, self.labels, self.enabled = command, None, {}, True
        for i, (label, value) in enumerate(options):
            w = tk.Label(self, text=label, font=font(9, True), padx=px(9), pady=px(5), cursor="hand2")
            w.pack(side="left", padx=(0 if i == 0 else 1, 0))
            w.bind("<Button-1>", lambda e, v=value: self.enabled and self.command(v))
            self.labels[value] = w

    def set(self, value):
        self.value = value
        for v, w in self.labels.items():
            on = v == value
            if not self.enabled:
                w.configure(bg=T["hover"] if on else T["panel"], fg=T["dim"] if on else T["line"], cursor="arrow")
            else:
                w.configure(bg=T["accent"] if on else T["panel"], fg=T["on_accent"] if on else T["fg"], cursor="hand2")

    def set_enabled(self, on):
        self.enabled = on
        self.set(self.value)


class Tip:
    """Hover help."""

    def __init__(self, widget, text, to_left=False):
        """to_left: the box ends at the widget's right edge (for a widget near the window's right side)."""
        self.widget, self.text, self.win, self.job, self.to_left = widget, text, None, None, to_left
        widget.bind("<Enter>", self.arm, add="+")
        widget.bind("<Leave>", self.hide, add="+")
        widget.bind("<Button-1>", self.hide, add="+")

    def arm(self, _):
        self.job = self.widget.after(350, self.show)

    def show(self):
        x = self.widget.winfo_rootx()
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + px(4)
        self.win = tk.Toplevel(self.widget)
        self.win.overrideredirect(True)
        box = tk.Label(self.win, text=self.text, bg=T["crt"], fg=T["crt_fg"], font=font(9), justify="left", wraplength=px(430),
                       padx=px(8), pady=px(5), highlightthickness=1, highlightbackground=T["crt_edge"])
        box.pack()
        if self.to_left:
            x += self.widget.winfo_width() - box.winfo_reqwidth()
        self.win.geometry(f"+{x}+{y}")

    def hide(self, _=None):
        if self.job:
            self.widget.after_cancel(self.job)
            self.job = None
        if self.win:
            self.win.destroy()
            self.win = None


class Field(tk.Frame):
    """A text box set into a CRT panel."""

    def __init__(self, parent, var=None, width=10, justify="left", on_change=None):
        super().__init__(parent, bg=T["crt"], highlightthickness=1, highlightbackground=T["crt_edge"], highlightcolor=T["accent"])
        self.var = var or tk.StringVar()
        self.entry = tk.Entry(self, textvariable=self.var, width=width, justify=justify, bd=0, font=font(10), bg=T["crt"],
                              fg=T["crt_fg"], insertbackground=T["crt_fg"], disabledbackground=T["crt"],
                              disabledforeground=T["crt_dim"], readonlybackground=T["crt"], selectbackground=T["accent"],
                              selectforeground=T["on_accent"], highlightthickness=0)
        self.entry.pack(fill="x", expand=True, padx=px(7), pady=px(5))
        if on_change:
            self.var.trace_add("write", lambda *_: on_change())

    def set_enabled(self, on):
        self.entry.configure(state="normal" if on else "disabled")

    def set_bad(self, bad):
        self.configure(highlightbackground=T["crt_bad"] if bad else T["crt_edge"])


class Stepper(tk.Frame):
    """A number with - and + beside it. Steps with the buttons, the arrow keys or the mouse wheel; can also be typed."""

    def __init__(self, parent, lo, hi, step, decimals, on_change, bg):
        super().__init__(parent, bg=bg)
        self.lo, self.hi, self.step, self.decimals, self.on_change = lo, hi, step, decimals, on_change
        self.guard = False
        self.minus = Btn(self, "-", lambda: self.nudge(-1), small=True)
        self.minus.pack(side="left")
        self.field = Field(self, width=5, justify="center", on_change=self.typed)
        self.field.pack(side="left", padx=px(3))
        self.plus = Btn(self, "+", lambda: self.nudge(1), small=True)
        self.plus.pack(side="left")
        self.field.entry.bind("<Up>", lambda e: self.nudge(1))
        self.field.entry.bind("<Down>", lambda e: self.nudge(-1))
        self.field.entry.bind("<MouseWheel>", lambda e: self.nudge(1 if e.delta > 0 else -1))
        self.field.entry.bind("<FocusOut>", lambda e: self.set(self.get()))

    def get(self):
        try:
            v = float(self.field.var.get())
            return min(self.hi, max(self.lo, v))
        except ValueError:
            return self.lo

    def set(self, v):
        self.guard = True
        self.field.var.set(f"{v:.{self.decimals}f}")
        self.guard = False

    def nudge(self, sign):
        self.set(min(self.hi, max(self.lo, round(self.get() + sign * self.step, 3))))
        self.on_change(self.get())

    def typed(self):
        if not self.guard:
            self.on_change(self.get())

    def set_enabled(self, on):
        self.field.set_enabled(on)
        self.minus.set_enabled(on)
        self.plus.set_enabled(on)


class Bar(tk.Canvas):
    """A thin scrollbar that takes the theme (Windows draws tk.Scrollbar itself)."""

    def __init__(self, parent, command, bg):
        super().__init__(parent, width=px(10), bg=bg, highlightthickness=0)
        self.command, self.first, self.last = command, 0.0, 1.0
        self.bind("<Configure>", lambda e: self.paint())
        self.bind("<Button-1>", self.drag)
        self.bind("<B1-Motion>", self.drag)

    def set(self, first, last):
        self.first, self.last = float(first), float(last)
        self.paint()

    def paint(self):
        self.delete("all")
        if self.last - self.first >= 0.999:
            return
        h = self.winfo_height()
        self.create_rectangle(px(2), self.first * h, px(8), self.last * h, fill=T["crt_dim"], outline="")

    def drag(self, e):
        self.command("moveto", e.y / max(1, self.winfo_height()) - (self.last - self.first) / 2)


class Scrolled(tk.Frame):
    """A frame that scrolls: put the content in .inner."""

    def __init__(self, parent, bg):
        super().__init__(parent, bg=bg)
        self.canvas = tk.Canvas(self, bg=bg, highlightthickness=0, bd=0, width=px(10), height=px(10))
        self.bar = Bar(self, self.canvas.yview, bg)
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        self.bar.pack(side="right", fill="y")
        self.inner = tk.Frame(self.canvas, bg=bg)
        self.win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.inner.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self.win, width=e.width))
        self.bind_wheel(self.canvas)

    def bind_wheel(self, widget):
        widget.bind("<MouseWheel>", self.wheel, add="+")

    def wheel(self, e):
        if self.bar.last - self.bar.first < 0.999:
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")
        return "break"


class Popup:
    """A dark, scrolling pop-up list with group headings. items: (heading, None, None) or (text, right text, value)."""
    ROW = 26
    VISIBLE = 13

    def __init__(self, anchor, items, on_pick, width, current=None):
        self.items, self.on_pick = items, on_pick
        self.win = tk.Toplevel(anchor)
        self.win.overrideredirect(True)
        self.win.configure(bg=T["crt_edge"])
        rows = min(len(items), self.VISIBLE)
        h = px(self.ROW) * rows + 2
        x, y = anchor.winfo_rootx(), anchor.winfo_rooty() + anchor.winfo_height() + px(2)
        if y + h > anchor.winfo_screenheight():
            y = anchor.winfo_rooty() - h - px(2)
        self.win.geometry(f"{width}x{h}+{x}+{y}")
        self.canvas = tk.Canvas(self.win, bg=T["crt"], highlightthickness=0, bd=0)
        self.bar = Bar(self.win, self.canvas.yview, T["crt"])
        self.canvas.configure(yscrollcommand=self.bar.set, scrollregion=(0, 0, width, px(self.ROW) * len(items)),
                              yscrollincrement=px(self.ROW))
        self.bar.pack(side="right", fill="y", pady=1, padx=(0, 1))
        self.canvas.pack(side="left", fill="both", expand=True, padx=(1, 0), pady=1)
        self.width = width
        self.hot = next((i for i, it in enumerate(items) if it[2] is not None and it[2] == current), None)
        self.paint()
        if self.hot is not None:
            self.canvas.yview_moveto(max(0, self.hot - 4) / max(1, len(items)))
        self.canvas.bind("<Motion>", self.motion)
        self.canvas.bind("<Button-1>", self.click)
        self.canvas.bind("<MouseWheel>", lambda e: self.canvas.yview_scroll(-2 if e.delta > 0 else 2, "units"))
        self.win.bind("<Escape>", lambda e: self.close())
        self.win.bind("<Up>", lambda e: self.step(-1))
        self.win.bind("<Down>", lambda e: self.step(1))
        self.win.bind("<Return>", lambda e: self.pick(self.hot))
        self.win.bind("<FocusOut>", lambda e: self.close())
        self.win.focus_force()

    def paint(self):
        c = self.canvas
        c.delete("all")
        row = px(self.ROW)
        for i, (text, right, value) in enumerate(self.items):
            y = i * row
            if value is None:
                c.create_rectangle(0, y, self.width, y + row, fill=T["crt_hi"], outline="")
                c.create_text(px(8), y + row / 2, text=text.upper(), anchor="w", fill=T["crt_dim"], font=font(9, True))
                continue
            hot = i == self.hot
            if hot:
                c.create_rectangle(0, y, self.width, y + row, fill=T["accent"], outline="")
            fg = T["on_accent"] if hot else T["crt_fg"]
            c.create_text(px(14), y + row / 2, text=text, anchor="w", fill=fg, font=font(10))
            if right:
                c.create_text(self.width - px(24), y + row / 2, text=right, anchor="e", fill=fg if hot else T["crt_dim"], font=font(9))

    def row_at(self, e):
        i = int(self.canvas.canvasy(e.y) // px(self.ROW))
        return i if 0 <= i < len(self.items) and self.items[i][2] is not None else None

    def motion(self, e):
        i = self.row_at(e)
        if i is not None and i != self.hot:
            self.hot = i
            self.paint()

    def click(self, e):
        self.pick(self.row_at(e))

    def step(self, d):
        i = 0 if self.hot is None else self.hot
        for _ in range(len(self.items)):
            i = (i + d) % len(self.items)
            if self.items[i][2] is not None:
                self.hot = i
                self.paint()
                self.canvas.yview_moveto(max(0, i - 4) / len(self.items))
                return

    def pick(self, i):
        if i is None:
            return
        value = self.items[i][2]
        self.close()
        self.on_pick(value)

    def close(self):
        try:
            self.win.destroy()
        except tk.TclError:
            pass


class Drop(tk.Frame):
    """A CRT-panel box that opens a Popup. items_fn gives the list when it opens."""

    def __init__(self, parent, items_fn, on_pick):
        super().__init__(parent, bg=T["crt"], highlightthickness=1, highlightbackground=T["crt_edge"], cursor="hand2")
        self.items_fn, self.on_pick, self.value, self.enabled = items_fn, on_pick, None, True
        self.label = tk.Label(self, bg=T["crt"], fg=T["crt_fg"], font=font(10), anchor="w", padx=px(7), pady=px(5))
        self.label.pack(side="left", fill="x", expand=True)
        self.arrow = tk.Label(self, text="▾", bg=T["crt"], fg=T["crt_fg"], font=font(10), padx=px(7))
        self.arrow.pack(side="right")
        for w in (self, self.label, self.arrow):
            w.bind("<Button-1>", lambda e: self.open())

    def open(self):
        if self.enabled:
            items = self.items_fn()
            rows = [text_width(self, t) + text_width(self, r or "", 9) + px(70) for t, r, v in items if v is not None]
            self.popup = Popup(self, items, self.on_pick, max([self.winfo_width()] + rows), self.value)

    def show(self, text, value=None):
        self.value = value
        self.label.configure(text=text)

    def set_enabled(self, on):
        self.enabled = on
        self.label.configure(fg=T["crt_fg"] if on else T["crt_dim"])
        self.arrow.configure(fg=T["crt_fg"] if on else T["crt_dim"])

    def set_bad(self, bad):
        self.configure(highlightbackground=T["crt_bad"] if bad else T["crt_edge"])


def scaled_image(root, path, size, background):
    """A PNG resized to size x size with a box filter, flattened onto background. (Tk itself only skips pixels.)"""
    src = tk.PhotoImage(master=root, file=path)
    w, h = src.width(), src.height()
    if w == size and h == size:
        return src
    rows = [r.split() for r in root.tk.splitlist(src.tk.call(src, "data", "-background", background))]
    px_rgb = [[(int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16)) for c in r] for r in rows]
    out = []
    for y in range(size):
        y0, y1 = y * h // size, max(y * h // size + 1, (y + 1) * h // size)
        line = []
        for x in range(size):
            x0, x1 = x * w // size, max(x * w // size + 1, (x + 1) * w // size)
            cells = [px_rgb[j][i] for j in range(y0, y1) for i in range(x0, x1)]
            n = len(cells)
            line.append("#{:02x}{:02x}{:02x}".format(*(sum(c[k] for c in cells) // n for k in range(3))))
        out.append("{" + " ".join(line) + "}")
    img = tk.PhotoImage(master=root, width=size, height=size)
    img.put(" ".join(out))
    return img


def no_symbol_image(root, size):
    """The red no-entry ring for the barred slots, drawn here: Tk can't read SVG, and this stays sharp at any screen scale."""
    samples = 4
    rows = bytearray()
    for y in range(size):
        rows.append(0)                                    # PNG filter byte
        for x in range(size):
            red = white = 0
            for sy in range(samples):
                for sx in range(samples):
                    dx = ((x + (sx + 0.5) / samples) / size - 0.5) * 265
                    dy = ((y + (sy + 0.5) / samples) / size - 0.5) * 265
                    r = math.hypot(dx, dy)
                    if r > 132.5:
                        continue
                    if r >= 105.87 or abs(dx - dy) / math.sqrt(2) <= 10.65:
                        red += 1
                    else:
                        white += 1
            n = red + white
            if n == 0:
                rows += bytes(4)
            else:
                mix = [(0xb7 * red + 0xff * white) // n, (0x1f * red + 0xff * white) // n, (0x2e * red + 0xff * white) // n]
                rows += bytes(mix + [255 * n // samples ** 2])

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    png = (bytes.fromhex("89504e470d0a1a0a") + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(rows))) + chunk(b"IEND", b""))
    return tk.PhotoImage(master=root, data=png, format="png")


def window_icon(root, ico=None):
    """The icon of the main window and every dialog opened after it (Tk's -default): LuciDin's portal from PortalHubConfig.ico
    (CRD-059). If the file is missing or Tk can't use it, a small portal ring drawn here, as before; never an error."""
    ico = APP_ICON if ico is None else ico
    try:
        with open(ico, "rb") as f:
            head = f.read(6)
        # an .ico starts 00 00 01 00 and its image count; Tk on Windows takes a broken file without an error, so look first
        if head[:4] == b"\x00\x00\x01\x00" and struct.unpack("<H", head[4:6])[0] > 0:
            root.iconbitmap(default=ico)
            root.window_icon = ico
            return
    except (OSError, tk.TclError, struct.error):
        pass
    n = 32
    img = tk.PhotoImage(master=root, width=n, height=n)
    rows = []
    for y in range(n):
        row = []
        for x in range(n):
            d = math.hypot(x - 15.5, y - 15.5)
            row.append("#c08bff" if 10 <= d <= 14.5 else "#ffc247" if d <= 5 else "#150f22")
        rows.append("{" + " ".join(row) + "}")
    img.put(" ".join(rows))
    root.iconphoto(True, img)
    root.window_icon = img


def dark_title_bar(win):
    """Windows only, and harmless where it isn't supported."""
    try:
        win.update_idletasks()
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(ctypes.c_int(1)), 4)
        rgb = int(T["head"][1:], 16)
        bgr = ctypes.c_int(((rgb & 0xff) << 16) | (rgb & 0xff00) | (rgb >> 16))
        ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(bgr), 4)
    except (AttributeError, OSError):
        pass


class Dialog(tk.Toplevel):
    def __init__(self, parent, title):
        super().__init__(parent)
        self.withdraw()
        self.title(title)
        self.configure(bg=T["chassis"])
        self.transient(parent)
        self.resizable(False, False)
        self.result = None
        self.bind("<Escape>", lambda e: self.close(None))
        self.protocol("WM_DELETE_WINDOW", lambda: self.close(None))
        self.body = tk.Frame(self, bg=T["chassis"], padx=px(18), pady=px(14))
        self.body.pack(fill="both", expand=True)

    def present(self, wait=True):
        self.update_idletasks()
        p = self.master
        x = p.winfo_rootx() + (p.winfo_width() - self.winfo_reqwidth()) // 2
        y = p.winfo_rooty() + (p.winfo_height() - self.winfo_reqheight()) // 3
        self.geometry(f"+{x}+{y}")
        self.deiconify()
        dark_title_bar(self)
        if wait:
            self.grab_set()
            self.wait_window()
        return self.result

    def close(self, result):
        self.result = result
        self.grab_release()
        self.destroy()


def ask(parent, title, text, buttons):
    """A themed message box. buttons: list of (label, value), the first is the main one."""
    d = Dialog(parent, title)
    tk.Label(d.body, text=text, bg=T["chassis"], fg=T["fg"], font=font(10), justify="left", wraplength=px(440)).pack(anchor="w")
    row = tk.Frame(d.body, bg=T["chassis"])
    row.pack(anchor="e", pady=(px(14), 0))
    for i, (label, value) in enumerate(buttons):
        Btn(row, label, lambda v=value: d.close(v), primary=i == 0).pack(side="left", padx=(px(6), 0))
    return d.present()


def ask_text(parent, title, text, initial, check):
    """A themed box with one text field. check(text) gives why it can't be used ("" = fine). Returns the text, or None (cancelled)."""
    d = Dialog(parent, title)
    tk.Label(d.body, text=text, bg=T["chassis"], fg=T["fg"], font=font(10), justify="left", wraplength=px(440)).pack(anchor="w")
    var = tk.StringVar(value=initial)
    box = Field(d.body, var, width=40)
    box.pack(fill="x", pady=(px(8), 0))
    msg = tk.Label(d.body, bg=T["chassis"], fg=T["bad"], font=font(9), anchor="w", justify="left", wraplength=px(440))
    msg.pack(fill="x", pady=(px(4), 0))

    def ok():
        why = check(var.get())
        if why:
            msg.configure(text=why)
            return
        d.close(var.get().strip())

    row = tk.Frame(d.body, bg=T["chassis"])
    row.pack(anchor="e", pady=(px(10), 0))
    Btn(row, "OK", ok, primary=True).pack(side="left", padx=(px(6), 0))
    Btn(row, "CANCEL", lambda: d.close(None)).pack(side="left", padx=(px(6), 0))
    box.entry.bind("<Return>", lambda e: ok())
    box.entry.focus_set()
    box.entry.selection_range(0, "end")
    return d.present()


def ask_profile(parent, title, text, check):
    """SAVE PROFILE's box (CRD-056): the profile's name, and who saves it (Personnel Name, role, a Defense Analyst's rank; all
    optional). check(name) gives why the profile name can't be used. Returns (name, author, role, rank), or None (cancelled)."""
    d = Dialog(parent, title)
    tk.Label(d.body, text=text, bg=T["chassis"], fg=T["fg"], font=font(10), justify="left", wraplength=px(440)).pack(anchor="w")
    var, who = tk.StringVar(), tk.StringVar()

    def label(host, words, top=8):
        tk.Label(host, text=words, bg=T["chassis"], fg=T["fg"], font=font(9, True), anchor="w").pack(fill="x", pady=(px(top), px(2)))

    label(d.body, "Profile Name", top=20)                # under the info text, a few lines down (LuciDin, 6 Dec)
    box = Field(d.body, var, width=40)
    box.pack(fill="x")

    label(d.body, "Personnel Name (optional)")
    who_box = Field(d.body, who, width=40)
    who_box.pack(fill="x")
    label(d.body, "Role (optional)")

    def pick_role(v):
        role.show(v, v)
        if v == pf.RANK_ROLE:
            ranks.pack(fill="x", after=role)
        else:
            ranks.pack_forget()

    role = Drop(d.body, lambda: [("(none)", "", "")] + [(r, "", r) for r in pf.ROLES], pick_role)
    role.pack(fill="x")
    role.show("", "")
    ranks = tk.Frame(d.body, bg=T["chassis"])            # shown for a Defense Analyst only
    label(ranks, "Rank")
    rank = Drop(ranks, lambda: [(r, "", r) for r in pf.RANKS], lambda v: rank.show(v, v))
    rank.pack(fill="x")
    rank.show(pf.RANKS[0], pf.RANKS[0])
    msg = tk.Label(d.body, bg=T["chassis"], fg=T["bad"], font=font(9), anchor="w", justify="left", wraplength=px(440))
    msg.pack(fill="x", pady=(px(4), 0))

    def ok():
        why = check(var.get()) or pf.author_problem(who.get())
        if why:
            msg.configure(text=why)
            return
        d.close((var.get().strip(), pf.clean_author(who.get()), role.value, rank.value if role.value == pf.RANK_ROLE else ""))

    row = tk.Frame(d.body, bg=T["chassis"])
    row.pack(anchor="e", pady=(px(10), 0))
    Btn(row, "OK", ok, primary=True).pack(side="left", padx=(px(6), 0))
    Btn(row, "CANCEL", lambda: d.close(None)).pack(side="left", padx=(px(6), 0))
    for f in (box, who_box):
        f.entry.bind("<Return>", lambda e: ok())
    box.entry.focus_set()
    return d.present()


def read_png(path):
    """(width, height, pixels) of an 8-bit, non-interlaced PNG (grey, grey + alpha, RGB, RGBA or palette), pixels a flat list of
    (r, g, b, a) rows top to bottom; None for anything else. Standard library only: Tk 8.6 can't hand out a pixel's alpha, and the ring
    stills are RGBA (the green keyed to alpha, CRD-047)."""
    try:
        with open(path, "rb") as f:
            data = f.read()
    except OSError:
        return None
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    pos, idat, plte, trns, head = 8, [], None, None, None
    while pos + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        pos += 12 + n
        if kind == b"IHDR":
            head = struct.unpack(">IIBBBBB", body)
        elif kind == b"PLTE":
            plte = body
        elif kind == b"tRNS":
            trns = body
        elif kind == b"IDAT":
            idat.append(body)
        elif kind == b"IEND":
            break
    if not head:
        return None
    w, h, depth, ctype, _, _, interlace = head
    chans = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(ctype)
    if depth != 8 or interlace or chans is None or (ctype == 3 and not plte):
        return None
    try:
        raw = zlib.decompress(b"".join(idat))
    except zlib.error:
        return None
    stride = w * chans
    if len(raw) < h * (stride + 1):
        return None
    prev = bytearray(stride)
    out = []
    for y in range(h):
        ft = raw[y * (stride + 1)]
        line = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for x in range(stride):                     # undo the row filter (PNG spec: None, Sub, Up, Average, Paeth)
            a = line[x - chans] if x >= chans else 0
            b = prev[x]
            if ft == 1:
                line[x] = (line[x] + a) & 255
            elif ft == 2:
                line[x] = (line[x] + b) & 255
            elif ft == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif ft == 4:
                c = prev[x - chans] if x >= chans else 0
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        row = []
        for x in range(w):
            v = line[x * chans:(x + 1) * chans]
            if ctype == 0:
                row.append((v[0], v[0], v[0], 255))
            elif ctype == 4:
                row.append((v[0], v[0], v[0], v[1]))
            elif ctype == 2:
                row.append((v[0], v[1], v[2], 255))
            elif ctype == 6:
                row.append((v[0], v[1], v[2], v[3]))
            else:
                k = v[0]
                row.append((plte[3 * k], plte[3 * k + 1], plte[3 * k + 2], trns[k] if trns and k < len(trns) else 255))
        out.append(row)
    return w, h, out


def still_image(root, path, w, h, hexv="", background="#000000", grow=True):
    """A still resized to fit w x h keeping its shape (box filter when it shrinks, bilinear when it grows; alpha-weighted), its RGB
    multiplied by the colour hexv ("" = as it is: grey), then drawn over background by its alpha. The game tints a grey ring the same way
    (grey x RGB). grow=False never makes it bigger than its own size. None if it can't be read."""
    png = read_png(path)
    if png is None:
        try:                                        # some other PNG: Tk reads it, without alpha (flattened onto the background)
            src = tk.PhotoImage(master=root, file=path)
        except tk.TclError:
            return None
        rows = [r.split() for r in root.tk.splitlist(src.tk.call(src, "data", "-background", background))]
        png = (src.width(), src.height(), [[(int(c[1:3], 16), int(c[3:5], 16), int(c[5:7], 16), 255) for c in r] for r in rows])
    iw, ih, px_rows = png
    f = min(w / iw, h / ih)
    if not grow:
        f = min(f, 1.0)
    tw, th = max(1, int(iw * f)), max(1, int(ih * f))
    tr, tg, tb = (int(hexv[i:i + 2], 16) / 255.0 for i in (1, 3, 5)) if hexv else (1.0, 1.0, 1.0)
    br, bg_, bb = (int(background[i:i + 2], 16) for i in (1, 3, 5))
    if f > 1.0:            # growing (CRD-048: the preview fills its box): bilinear, so a ring blown up stays smooth, not blocky
        return grown_image(root, iw, ih, px_rows, tw, th, (tr, tg, tb), (br, bg_, bb))
    step = max(1, min(iw // (2 * tw), ih // (2 * th)))      # very large pictures: sample every step-th pixel inside each box
    out = []
    for y in range(th):
        y0, y1 = y * ih // th, max(y * ih // th + 1, (y + 1) * ih // th)
        line = []
        for x in range(tw):
            x0, x1 = x * iw // tw, max(x * iw // tw + 1, (x + 1) * iw // tw)
            sr = sg = sb = sa = n = 0
            for j in range(y0, y1, step):
                row = px_rows[j]
                for i in range(x0, x1, step):
                    r, g, b, a = row[i]
                    sr += r * a
                    sg += g * a
                    sb += b * a
                    sa += a
                    n += 1
            if sa:
                r, g, b = sr / sa * tr, sg / sa * tg, sb / sa * tb          # the colour applies to the ring only, not to the background
            else:
                r = g = b = 0.0
            al = sa / (255.0 * n)
            line.append("#{:02x}{:02x}{:02x}".format(int(r * al + br * (1 - al) + 0.5), int(g * al + bg_ * (1 - al) + 0.5),
                                                     int(b * al + bb * (1 - al) + 0.5)))
        out.append("{" + " ".join(line) + "}")
    img = tk.PhotoImage(master=root, width=tw, height=th)
    img.put(" ".join(out))
    return img


def grown_image(root, iw, ih, px_rows, tw, th, tint, back):
    """still_image's growing path: each target pixel from the four source pixels around it (alpha-weighted), tinted, over back."""
    tr, tg, tb = tint
    br, bg_, bb = back
    pm = [[(r * a, g * a, b * a, a) for r, g, b, a in row] for row in px_rows]     # premultiplied: no dark fringe at the alpha's edge
    sx, sy = iw / tw, ih / th
    xs = []
    for x in range(tw):
        fx = min(max((x + 0.5) * sx - 0.5, 0.0), iw - 1.0)
        x0 = int(fx)
        xs.append((x0, min(x0 + 1, iw - 1), fx - x0))
    out = []
    for y in range(th):
        fy = min(max((y + 0.5) * sy - 0.5, 0.0), ih - 1.0)
        y0 = int(fy)
        wy = fy - y0
        r0, r1 = pm[y0], pm[min(y0 + 1, ih - 1)]
        line = []
        for x0, x1, wx in xs:
            a00, a01, a10, a11 = r0[x0], r0[x1], r1[x0], r1[x1]
            w00, w01, w10, w11 = (1 - wx) * (1 - wy), wx * (1 - wy), (1 - wx) * wy, wx * wy
            pr = a00[0] * w00 + a01[0] * w01 + a10[0] * w10 + a11[0] * w11
            pg = a00[1] * w00 + a01[1] * w01 + a10[1] * w10 + a11[1] * w11
            pb = a00[2] * w00 + a01[2] * w01 + a10[2] * w10 + a11[2] * w11
            pa = a00[3] * w00 + a01[3] * w01 + a10[3] * w10 + a11[3] * w11
            al = pa / 255.0
            if pa:
                r, g, b = pr / pa * tr, pg / pa * tg, pb / pa * tb
            else:
                r = g = b = 0.0
            line.append("#{:02x}{:02x}{:02x}".format(min(255, int(r * al + br * (1 - al) + 0.5)), min(255, int(g * al + bg_ * (1 - al) + 0.5)),
                                                     min(255, int(b * al + bb * (1 - al) + 0.5))))
        out.append("{" + " ".join(line) + "}")
    img = tk.PhotoImage(master=root, width=tw, height=th)
    img.put(" ".join(out))
    return img


def arch_points(x0, y0, x1, y1, gothic=False):
    """A closed outline of an arched door (round top) or a gothic arch (pointed, equilateral) filling x0..x1, y0 (top) .. y1 (bottom)."""
    r = (x1 - x0) / 2
    cx = x0 + r
    if not gothic:
        rise = min(r, y1 - y0)
        ys = y0 + rise
        arc = [(cx + r * math.cos(a), ys - rise * math.sin(a)) for a in (math.pi - k * math.pi / 16 for k in range(17))]
    else:
        full = math.sqrt(3) * r                          # an equilateral arch rises sqrt(3) x half its width
        rise = min(full, y1 - y0)
        ys, k = y0 + rise, rise / full
        left = [(x1 + 2 * r * math.cos(a), ys - k * 2 * r * math.sin(a)) for a in (math.pi - i * math.pi / 24 for i in range(9))]
        right = [(x0 + 2 * r * math.cos(a), ys - k * 2 * r * math.sin(a)) for a in (math.pi / 3 - i * math.pi / 24 for i in range(9))]
        arc = left + right
    pts = [x0, y1, x0, ys]
    for px_, py_ in arc:
        pts += [px_, py_]
    return pts + [x1, ys, x1, y1, x0, y1]


def scientist_image(root, h, background):
    """LuciDin's scientist picture, h pixels tall (its shape kept), its see-through background left see-through on the canvas (so the
    metre lines show behind it); its soft edge is blended over background. (photo, width) or (None, 0) when the picture isn't there."""
    path = next((p for p in SCIENTIST_FILES if os.path.isfile(p)), None)
    png = read_png(path) if path else None
    if png is None:
        return None, 0
    iw, ih, rows = png
    th = max(2, int(h))
    tw = max(1, round(iw * th / ih))
    img = still_image(root, path, tw, th, "", background)
    if img is None:
        return None, 0
    for y in range(img.height()):                 # the transparent background stays transparent (alpha read from the picture itself)
        sy = min(ih - 1, int((y + 0.5) * ih / img.height()))
        for x in range(img.width()):
            sx = min(iw - 1, int((x + 0.5) * iw / img.width()))
            if rows[sy][sx][3] < 64:
                img.transparency_set(x, y, True)
    return img, img.width()


def draw_scientist(c, x, top, h, fill, line):
    """Our own drawing (CC0) of a scientist in a lab coat with goggles and a clipboard, standing h pixels tall, feet centred on x.
    Proportions of about 7.5 heads; the coat reaches the knees."""
    u = h / 7.5                                               # one head
    def P(*pts):                                              # points in heads from the feet's centre, up = negative
        return [v for i in range(0, len(pts), 2) for v in (x + pts[i] * u, top + h - pts[i + 1] * u)]
    c.create_polygon(P(-0.55, 0, -0.15, 0, -0.12, 3.4, 0.12, 3.4, 0.15, 0, 0.55, 0, 0.45, 3.6, -0.45, 3.6), fill=fill, outline=line)   # legs
    c.create_polygon(P(-0.95, 2.4, 0.95, 2.4, 0.78, 6.05, 0.3, 6.35, -0.3, 6.35, -0.78, 6.05), fill=fill, outline=line)   # lab coat
    c.create_line(P(0, 6.3, 0, 2.5), fill=line)                                                        # the coat's opening
    c.create_polygon(P(-0.78, 6.05, -1.05, 4.0, -0.9, 3.75, -0.62, 5.6), fill=fill, outline=line)      # left arm, hanging
    c.create_polygon(P(0.78, 6.05, 1.0, 4.9, 0.55, 4.25, 0.62, 5.6), fill=fill, outline=line)          # right arm, bent
    c.create_polygon(P(0.3, 4.75, 0.95, 4.6, 0.95, 3.75, 0.3, 3.9), fill=line, outline=line)            # clipboard
    c.create_rectangle(P(-0.12, 6.35, 0.12, 6.6), fill=fill, outline=line)                             # neck
    c.create_oval(P(-0.42, 6.55, 0.42, 7.5), fill=fill, outline=line)                                  # head
    c.create_line(P(-0.42, 7.05, 0.42, 7.05), fill=line, width=max(1, int(u / 8)))                     # goggle strap
    c.create_oval(P(-0.32, 6.92, -0.04, 7.18), outline=line, width=max(1, int(u / 10)))                # goggles
    c.create_oval(P(0.04, 6.92, 0.32, 7.18), outline=line, width=max(1, int(u / 10)))


class EffectsDialog(Dialog):
    """One box per named part of a look (on = shown). OK saves the choice for that look."""

    def __init__(self, parent, app, path, label, hidden=None, on_ok=None):
        """hidden / on_ok: a saved design's own hidden parts and what to do with the new list (CRD-044); else config.lua's hideEmitters."""
        super().__init__(parent, "Effects - " + label)
        self.app, self.path, self.on_ok = app, path, on_ok
        name = hd.design_name(path)
        self.parts = hd.DESIGN_PARTS.get(name, [])
        hidden = app.cfg.hide.get(path, []) if hidden is None else hidden
        self.state = {p: p not in hidden for p in self.parts}
        self.boxes = {}
        tk.Label(self.body, text="Choose which Portal FX to turn off.", bg=T["chassis"], fg=T["dim"], font=font(10),
                 justify="left").pack(anchor="w", pady=(0, px(10)))
        panel = tk.Frame(self.body, bg=T["crt"], padx=px(10), pady=px(8), highlightthickness=1, highlightbackground=T["crt_edge"])
        panel.pack(fill="x")
        notes = hd.PART_NOTES.get(name, {})
        for p in self.parts:
            locked = p in hd.PROTECTED_PARTS
            suffix = "  (always on)" if locked else f"  ({notes[p]})" if p in notes else ""
            row = tk.Label(panel, bg=T["crt"], fg=T["crt_dim"] if locked else T["crt_fg"], font=font(10), anchor="w",
                           cursor="arrow" if locked else "hand2")
            row.suffix = suffix
            row.pack(fill="x", pady=px(1))
            self.boxes[p] = row
            if not locked:
                row.bind("<Button-1>", lambda e, q=p: self.flip(q))
        self.paint()
        tk.Label(self.body, text="-=EXPERIMENTAL=- Some parts may not respond to toggling", bg=T["chassis"], fg=T["dim"], font=font(9),
                 justify="left").pack(anchor="w", pady=(px(10), 0))
        row = tk.Frame(self.body, bg=T["chassis"])
        row.pack(fill="x", pady=(px(12), 0))
        Btn(row, "ALL ON", self.all_on).pack(side="left")
        Btn(row, "CANCEL", lambda: self.close(None)).pack(side="right")
        Btn(row, "OK", self.ok, primary=True).pack(side="right", padx=px(6))

    def paint(self):
        for p, row in self.boxes.items():
            on = p in hd.PROTECTED_PARTS or self.state[p]
            row.configure(text=("[x] " if on else "[ ] ") + p + row.suffix)

    def flip(self, p):
        self.state[p] = not self.state[p]
        self.paint()

    def all_on(self):
        for p in self.state:
            self.state[p] = True
        self.paint()

    def ok(self):
        off = [p for p in self.parts if not self.state[p] and p not in hd.PROTECTED_PARTS]
        if self.on_ok:
            self.on_ok(off)
        elif off:
            self.app.cfg.hide[self.path] = off
        else:
            self.app.cfg.hide.pop(self.path, None)
        self.close(True)


# ------------------------------------------------------------------ custom worlds: checks
def locked_note(slot):
    """The note under a locked slot's name (LuciDin, 5 Dec): the Cabin (B-3) is a "Home Portal"; Stone Garden and Torii (A-1, A-2) are
    "[REDACTED]". The slot tiles show it in capitals, the PROFILES preview as written."""
    return "Home Portal" if slot == "B-3" else "[REDACTED]"


def world_problems(worlds):
    """(errors, warnings) for each world. Errors block saving; warnings (origins that may overlap) are shown but allowed."""
    out = []
    path_rx = re.compile(r"^/[A-Za-z0-9_/\-]+[A-Za-z0-9_\-]$")
    for i, w in enumerate(worlds):
        err, warn = [], []
        if w.raw:
            out.append((err, warn))
            continue
        if not w.id:
            err.append("Enter a world ID.")
        elif not PAD_ID_RX.match(w.id):
            err.append("The world ID can use letters, numbers, _ and - only.")
        elif hd.is_reserved(w.id):
            err.append("IDs starting with hub_ are reserved for the hub's own portals.")
        elif hd.is_dlc(w.id):
            err.append("IDs starting with H_Garden or H_Japan are the game's DLC areas; pick your own.")
        elif w.id in hd.KNOWN_BY_ID:
            err.append("That ID is one of the game's own pads; pick your own.")
        elif any(k != i and o.id.lower() == w.id.lower() for k, o in enumerate(worlds)):
            err.append("Another world already uses this ID.")
        if not path_rx.match(w.asset):
            err.append("Loader Blueprint: enter its package path, like /Game/Mods/MyWorld/BP_MyWorldLoader (no dots, no spaces).")
        if not re.match(r"^[A-Za-z0-9_]+_C$", w.cls):
            err.append("Loader class should end in _C, like BP_MyWorldLoader_C.")
        if not path_rx.match(w.level):
            err.append("Level: enter the map's package path, like /Game/Mods/MyWorld/Maps/MyWorld_L0.")
        if any(hd.names_dlc_map(p) for p in (w.asset, w.cls, w.level)):
            err.append("The loader or level names a DLC area (H_Garden or H_Japan), which the hub refuses.")
        if w.bad:
            err.append(w.bad)
        else:
            if max(abs(w.origin[0]), abs(w.origin[1])) < 500000:
                warn.append("This origin is close to the Facility's own levels. Use a far one (1,000,000 or more).")
            for k, o in enumerate(worlds):
                if k == i or o.raw:
                    continue
                d = math.dist(w.origin, o.origin)
                other = o.id or "another world"
                if d < 1:
                    err.append(f"Same origin as '{other}': the two worlds would load on top of each other.")
                elif d < 100000:
                    warn.append(f"Only {d:,.0f} units from '{other}'. Worlds bigger than that would overlap.")
        out.append((err, warn))
    return out


def next_origin(worlds, skip=None):
    best = None
    for w in worlds:
        if w.raw or w is skip:
            continue
        if best is None or w.origin[0] > best[0]:
            best = w.origin
    return [1000000.0, 1200000.0, 0.0] if best is None else [best[0] + 200000.0, best[1], 0.0]


# ------------------------------------------------------------------ the app
class App:
    def __init__(self, root, path, install=None, gate=False):
        """install: the install check's report (None = not checked). gate: refuse to save while the hub isn't installed
        (off when the config was named with --config)."""
        self.root = root
        self.path = path
        self.install = install
        self.gate = gate
        self.images = {}
        self.guard = False
        self.sel = "A-3"
        self.tab = "room"
        self.world_i = -1
        self.cards = {}
        self.status_kind = "info"
        self.saved_note = ""
        self.design_sel = None
        self.profile_sel = None             # the PROFILES tab's selected file (CRD-053)
        self.load()
        self.build()
        self.refresh_all()

    def load(self):
        self.cfg = HubConfig(self.path)
        self.mhe_path = os.path.join(os.path.dirname(os.path.abspath(self.path)), "manual_exits.lua")
        self.mhe_spots, self.mhe_failsafe, self.mhe_problem = read_manual_exits(self.mhe_path)
        self.hum_vals = {"dynamic": self.cfg.hum_floor, "manual": self.cfg.hum_manual}
        self.world_i = 0 if self.cfg.worlds else -1
        # saved designs (CRD-044): designs.lua beside config.lua; one that can't be read is shown as such and never written
        self.designs_path = os.path.join(os.path.dirname(os.path.abspath(self.path)), "designs.lua")
        self.designs_problem = ""
        try:
            self.designs = DesignsFile(self.designs_path)
        except (LuaError, UnicodeDecodeError, OSError) as err:
            self.designs = DesignsFile(None)
            self.designs.path = None
            self.designs_problem = f"designs.lua can't be read, so it is left as it is and nothing is written to it: {err}"
        # the author's demo designs (CRD-053): Mods\PortalHub\Presets\demo-designs.lua, read only, the same file the hub reads beside
        # designs.lua; a design of the player's own with the same name wins (and hides the demo one), as in the hub
        demo, self.demo_problem = read_demo_designs(demo_designs_path(self.path))
        self.demo = {d.name: d for d in demo if self.designs.get(d.name) is None}
        self.demo_p3 = pf.from_preset(self.cfg.text)        # config.lua made from P3 (installer or Quick Preset): all demo designs listed
        names = self.designs.names() + self.listed_demo()
        if self.design_sel not in names:
            self.design_sel = names[0] if names else None

    # ------------- building
    def build(self):
        r = self.root
        r.configure(bg=T["bg"])
        self.stripe(r).pack(fill="x")
        head = tk.Frame(r, bg=T["head"], padx=px(18), pady=px(10))
        head.pack(fill="x")
        tk.Label(head, text="PORTAL HUB", bg=T["head"], fg=T["head_fg"], font=font(20, True)).pack(side="left")
        tk.Label(head, text="   CORDONA CORPORATIONS  //  Portal Room Assignments", bg=T["head"], fg=T["head_dim"], font=font(10)).pack(side="left", pady=(px(8), 0))
        self.path_label = tk.Label(head, bg=T["head"], fg=T["head_dim"], font=font(9), cursor="hand2")
        self.path_label.pack(side="right", pady=(px(8), 0))
        self.path_label.bind("<Button-1>", lambda e: self.choose_file())
        Tip(self.path_label, "The config.lua being edited. Click to pick a different one.")
        self.install_bar = InstallBar(r, self.recheck, self.pick_game)
        self.install_bar.pack(fill="x", padx=px(16), pady=(px(2), 0))

        tabs = tk.Frame(r, bg=T["bg"], padx=px(16))
        tabs.pack(fill="x", pady=(px(8), 0))
        self.tab_btns = {}
        for key, text in (("room", "PORTAL HUB"), ("designer", "PORTAL DESIGNER"), ("exits", "M.H.E."), ("worlds", "CUSTOM WORLDS"),
                          ("profiles", "PROFILES")):
            w = tk.Label(tabs, text=text, font=font(10, True), padx=px(14), pady=px(6), cursor="hand2")
            w.pack(side="left")
            w.bind("<Button-1>", lambda e, k=key: self.show_tab(k))
            self.tab_btns[key] = w

        self.page_host = tk.Frame(r, bg=T["chassis"])
        self.page_host.pack(fill="both", expand=True, padx=px(16))
        self.room = tk.Frame(self.page_host, bg=T["chassis"], padx=px(14), pady=px(12))
        self.worlds_page = tk.Frame(self.page_host, bg=T["chassis"], padx=px(14), pady=px(12))
        self.exits_page = tk.Frame(self.page_host, bg=T["chassis"], padx=px(14), pady=px(12))
        self.designer_page = tk.Frame(self.page_host, bg=T["chassis"], padx=px(14), pady=px(12))
        self.profiles_page = tk.Frame(self.page_host, bg=T["chassis"], padx=px(14), pady=px(12))
        self.build_board()
        self.build_inspector()
        self.build_designer()
        self.build_hub_exits()
        self.build_worlds()
        self.build_profiles()
        self.build_footer()
        self.show_tab("room")

    def stripe(self, parent):
        h = px(7)
        c = tk.Canvas(parent, height=h, highlightthickness=0, bg=T["stripe_bg"])
        for x in range(-px(20), 4000, px(22)):
            c.create_polygon(x, h, x + h, 0, x + h + px(11), 0, x + px(11), h, fill=T["stripe"], outline="")
        return c

    def build_board(self):
        board = tk.Frame(self.room, bg=T["chassis"])
        board.pack(side="left", anchor="n")
        for r, row in enumerate(hd.ROWS):
            lab = tk.Label(board, text=row, bg=T["chassis"], fg=T["dim"], font=font(16, True), width=2)
            lab.grid(row=r, column=0)
            Tip(lab, {"A": "Level A", "B": "Level B", "C": "Level C"}[row])
            for col in range(4):
                slot = f"{row}-{col + 1}"
                c = tk.Canvas(board, width=px(CARD_W), height=px(148), highlightthickness=0, bg=T["chassis"], cursor="hand2")
                c.grid(row=r, column=col + 1, padx=px(4), pady=px(4))
                c.bind("<Button-1>", lambda e, s=slot: self.select(s))
                self.cards[slot] = c

    def section(self, parent, text, tip=None):
        w = tk.Label(parent, text=text, bg=T["panel"], fg=T["dim"], font=font(8, True), anchor="w")
        w.pack(fill="x", pady=(px(9), px(2)))
        if tip:
            Tip(w, tip)
        return w

    def build_inspector(self):
        side = tk.Frame(self.room, bg=T["panel"], padx=px(14), pady=px(12), highlightthickness=1, highlightbackground=T["line"], width=px(470))
        side.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
        side.pack_propagate(False)
        self.side = side
        top = tk.Frame(side, bg=T["panel"])
        top.pack(fill="x")
        self.slot_title = tk.Label(top, bg=T["panel"], fg=T["fg"], font=font(15, True))
        self.slot_title.pack(side="left")
        self.on_btn = tk.Label(top, font=font(9, True), padx=px(8), pady=px(2), cursor="hand2")
        self.on_btn.pack(side="right")
        self.on_btn.bind("<Button-1>", lambda e: self.toggle_slot())
        Tip(self.on_btn, "Power this Portal Pad. When turned off, portal gets disconnected.")

        self.locked_note = tk.Label(side, bg=T["panel"], fg=T["dim"], font=font(10), justify="left", anchor="w", wraplength=px(430))
        self.form = tk.Frame(side, bg=T["panel"])
        f = self.form
        self.section(f, "DESTINATION", "The destination this Portal Pad sends personnel to (the MyTeleporterID). ID must match destination anteverse exactly. "
                                       "Choose a known Anteverse, or choose \"Advanced Destination\" if you know of any undocumented Anteverses. Proper clearance needed for Restricted Anteverses.")
        self.dest = Drop(f, self.dest_items, self.pick_dest)
        self.dest.pack(fill="x")
        self.pad_row = tk.Frame(f, bg=T["panel"])
        tk.Label(self.pad_row, text="PAD ID ", bg=T["panel"], fg=T["dim"], font=font(8, True)).pack(side="left")
        self.pad_var = tk.StringVar()
        self.pad = Field(self.pad_row, self.pad_var, on_change=self.pad_typed)
        self.pad.pack(side="left", fill="x", expand=True)
        self.section(f, "PORTAL LABEL", "Optional, name is used for Mod Log in the case of errors")
        self.name_var = tk.StringVar()
        self.name = Field(f, self.name_var, on_change=self.name_typed)
        self.name.pack(fill="x")
        self.section(f, "PORTAL DESIGN", "How does the portal look? Portal Components for base game portals can be triggered on and off, "
                                         "or you can design a portal through the Portal Designer.")
        row = tk.Frame(f, bg=T["panel"])
        row.pack(fill="x")
        self.look = Drop(row, self.look_items, self.pick_look)
        self.look.pack(side="left", fill="x", expand=True)
        self.fx = Btn(row, "PORTAL FX", self.open_effects)
        self.fx.pack(side="left", padx=(px(6), 0))
        Tip(self.fx, "Enable/Disable portal effect components. Only applicable to \"Base-Game\" portals.")
        self.section(f, "PAD LIGHT", "The color of the Hub Pad's detail light. Choose from a ROYGBIV swatch or choose your own specific color. "
                                     "Brightness above 2 could lead to overly bright lights (2 is \"Twice-as-Bright\" or 200% brightness). Can go as low as 10% (0.1)")
        sw = tk.Frame(f, bg=T["panel"])
        sw.pack(fill="x")
        self.swatches = {}
        for label, hexv in [("Default Color", "")] + hd.LIGHT_PRESETS:
            w = tk.Label(sw, text="-" if not hexv else "", bg=hexv or T["crt"], fg=T["crt_fg"], width=2, font=font(9), highlightthickness=2, cursor="hand2")
            w.pack(side="left", padx=(0, px(3)))
            w.bind("<Button-1>", lambda e, h=hexv: self.pick_light(h))
            Tip(w, label)
            self.swatches[hexv] = w
        self.custom_sw = tk.Label(sw, text="...", bg=T["panel"], fg=T["fg"], width=3, font=font(9, True), highlightthickness=2, cursor="hand2")
        self.custom_sw.pack(side="left")
        self.custom_sw.bind("<Button-1>", lambda e: self.pick_custom_light())
        Tip(self.custom_sw, "Advanced...")
        self.bright = Stepper(sw, 0.1, 20, 0.1, 1, self.bright_set, T["panel"])
        self.bright.pack(side="right")

        head = tk.Frame(f, bg=T["panel"])
        head.pack(fill="x", pady=(px(9), px(2)))
        lab = tk.Label(head, text="EXIT MODE", bg=T["panel"], fg=T["dim"], font=font(8, True))
        lab.pack(side="left")
        Tip(lab, "How personnel return to the Portal Hub.")
        self.buff_btn = Btn(head, "", self.toggle_manual_buffs, small=True)
        self.buff_btn.pack(side="right")
        Tip(self.buff_btn, "Allow the M.H.E. to grant exit bonuses that the \"True Exits\" of Anteverses give (if any is given).")
        # CRD-040: shown only for GATE Arch Defense and Some Distant Shore, whose portal sickness the game never lifts
        self.force_btn = Btn(head, "", self.toggle_force_complete, small=True)
        Tip(self.force_btn, "Allow curing of Portal Sickness for otherwise uncurable worlds. Saved on a per-world basis.")
        self.exit_seg = Segmented(f, hd.EXIT_PICKER, self.pick_exit, T["panel"])
        self.exit_seg.pack(anchor="w")
        for m, w in self.exit_seg.labels.items():
            Tip(w, hd.EXIT_MODE_HELP[m])
        self.exit_note = tk.Label(f, bg=T["panel"], fg=T["dim"], font=font(9), anchor="w", justify="left", wraplength=px(430))
        self.exit_note.pack(fill="x", pady=(px(4), 0))
        self.force_note = tk.Label(f, text=hd.FORCE_COMPLETE_WARNING, bg=T["panel"], fg=T["warn"], font=font(9), anchor="w",
                                   justify="left", wraplength=px(430))

    def build_designer(self):
        """PORTAL DESIGNER (CRD-044): saved designs on the left, the form in the middle, the still and the scale preview on the right."""
        page = self.designer_page
        self.d_problem = tk.Label(page, bg=T["chassis"], fg=T["warn"], font=font(9, True), anchor="w", justify="left", wraplength=px(1200))
        main = tk.Frame(page, bg=T["chassis"])
        main.pack(fill="both", expand=True)
        self.d_main = main
        left = tk.Frame(main, bg=T["chassis"], width=px(250))
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        lab = tk.Label(left, text="CUSTOM DESIGN LIST", bg=T["chassis"], fg=T["dim"], font=font(8, True), anchor="w")
        lab.pack(fill="x", pady=(0, px(2)))
        Tip(lab, "Clicking \"Save Changes\" also saves portal designs to designs.lua")
        host = tk.Frame(left, bg=T["crt"], highlightthickness=1, highlightbackground=T["crt_edge"])
        host.pack(fill="both", expand=True)
        self.d_list = Scrolled(host, T["crt"])
        self.d_list.pack(fill="both", expand=True)
        grid = tk.Frame(left, bg=T["chassis"])
        grid.pack(fill="x", pady=(px(8), 0))
        self.d_new_btn = Btn(grid, "NEW", self.d_new, primary=True)
        self.d_dup_btn = Btn(grid, "DUPLICATE", self.d_duplicate)      # "DUPE" until 1.11 (LuciDin, 6 Dec)
        self.d_ren_btn = Btn(grid, "RENAME", self.d_rename)
        self.d_del_btn = Btn(grid, "DELETE", self.d_delete)
        for i, b in enumerate((self.d_new_btn, self.d_dup_btn, self.d_ren_btn, self.d_del_btn)):
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=(0 if i % 2 == 0 else px(6), 0), pady=(0 if i < 2 else px(6), 0))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # CRD-048 ("They're far too small in-editor"): four columns: the designs, the form at a fixed width, the preview taking all the
        # width and height left, the scale preview as a tall narrow column (a standing scientist next to a standing portal)
        f = tk.Frame(main, bg=T["panel"], padx=px(14), pady=px(10), highlightthickness=1, highlightbackground=T["line"], width=px(FORM_W))
        f.pack(side="left", fill="y", padx=(px(12), 0))
        f.pack_propagate(False)
        self.d_form = f
        self.d_title = tk.Label(f, bg=T["panel"], fg=T["fg"], font=font(15, True), anchor="w")
        self.d_title.pack(fill="x")
        self.d_used = tk.Label(f, bg=T["panel"], fg=T["dim"], font=font(9), anchor="w", justify="left", wraplength=px(FORM_W - 34))
        self.d_used.pack(fill="x")
        self.section(f, "Base", "Choose a base design!")
        self.d_ring = Drop(f, self.d_ring_items, self.d_pick_ring)
        self.d_ring.pack(fill="x")
        self.section(f, "Window (if applicable)", "Some portals allow for a window effect (i.e. The Mall's portal effect), this can be chosen here")
        self.d_interior = Drop(f, self.d_interior_items, self.d_pick_interior)
        self.d_interior.pack(fill="x")
        self.section(f, "SIZE  WIDTH x HEIGHT  (METRES)", "The size of the portal. Scientist for Scale")
        row = tk.Frame(f, bg=T["panel"])
        row.pack(fill="x")
        self.d_size = []
        for i, axis in enumerate(("W", "H")):
            tk.Label(row, text=axis, bg=T["panel"], fg=T["dim"], font=font(9, True)).pack(side="left", padx=(0 if i == 0 else px(10), px(3)))
            st = Stepper(row, 0.1, 20.0, 0.05, 2, lambda v, k=i: self.d_size_set(k, v), T["panel"])
            st.pack(side="left")
            self.d_size.append(st)
        self.d_size_reset_btn = Btn(row, "STARTING SIZE", self.d_size_reset, small=True)
        self.d_size_reset_btn.pack(side="left", padx=(px(10), 0))
        Tip(self.d_size_reset_btn, "Reset the size to the default size")
        self.section(f, "COLOUR", "Color of Portal Base. ROYGBIV gives in-game previews, custom colors do not. Default color is grayscale.")
        sw = tk.Frame(f, bg=T["panel"])
        sw.pack(fill="x")
        self.d_swatches = {}
        for label, hexv in [("Gray", "")] + hd.LIGHT_PRESETS:
            w = tk.Label(sw, text="", bg=hexv or "#8c8c8c", fg=T["crt_fg"], width=2, font=font(9), highlightthickness=2, cursor="hand2")
            w.pack(side="left", padx=(0, px(3)))
            w.bind("<Button-1>", lambda e, h=hexv: self.d_pick_tint(h))
            Tip(w, label)
            self.d_swatches[hexv] = w
        self.d_custom_sw = tk.Label(sw, text="...", bg=T["panel"], fg=T["fg"], width=3, font=font(9, True), highlightthickness=2, cursor="hand2")
        self.d_custom_sw.pack(side="left")
        self.d_custom_sw.bind("<Button-1>", lambda e: self.d_custom_tint())
        Tip(self.d_custom_sw, "Advanced Color Theory")
        self.section(f, "PORTAL WINDOW SCENE", "What Scene is shown via the Portal's \"window\". Support for custom scenes TBD, "
                                              "not all portal types support windows/scenes")
        self.d_scene = Drop(f, self.d_scene_items, self.d_pick_scene)
        self.d_scene.pack(fill="x")
        self.section(f, "HEIGHT ABOVE THE PAD  (CM)", "How high up the center of the portal sits (the \"-\" is the center in the preview). "
                                                     "Anteverses with M.H.E.'s carry their Hub counterpart's height (this can be desynced if needed)")
        row = tk.Frame(f, bg=T["panel"])
        row.pack(fill="x")
        self.d_height = Stepper(row, 0, 500, 1, 0, self.d_height_set, T["panel"])
        self.d_height.pack(side="left")
        self.d_height_auto = Btn(row, "Reset Portal Delta", self.d_height_reset, small=True)
        self.d_height_auto.pack(side="left", padx=(px(8), 0))
        self.d_height_tip = Tip(self.d_height_auto, "")          # filled per design (d_height_text)
        self.d_height_note = tk.Label(f, bg=T["panel"], fg=T["dim"], font=font(9), anchor="w")
        self.d_height_note.pack(fill="x", pady=(px(2), 0))
        row = tk.Frame(f, bg=T["panel"])
        row.pack(fill="x", pady=(px(4), 0))
        self.d_mhe_btn = Btn(row, "", self.d_mhe_toggle, small=True)
        self.d_mhe_btn.pack(side="left")
        Tip(self.d_mhe_btn, "The height on this portal's Manual Hub Exit (MHE): the same as the portal, or its own.")
        self.d_mhe = Stepper(row, 0, 500, 1, 0, self.d_mhe_set, T["panel"])
        self.d_mhe.pack(side="left", padx=(px(8), 0))
        self.d_empty = tk.Label(main, text="ERR - No Designs Saved\n\nTo make your custom portal design, click NEW. Try out the different settings!",
                                bg=T["panel"], fg=T["dim"], font=font(10), justify="left", padx=px(20), pady=px(20), wraplength=px(520),
                                highlightthickness=1, highlightbackground=T["line"], anchor="nw")

        right = tk.Frame(main, bg=T["chassis"])
        right.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
        self.d_right = right
        scale = tk.Frame(right, bg=T["panel"], padx=px(10), pady=px(10), highlightthickness=1, highlightbackground=T["line"], width=px(SCALE_W + 22))
        scale.pack(side="right", fill="y", padx=(px(12), 0))
        scale.pack_propagate(False)
        self.section(scale, "SCALE PREVIEW", "Scale of Portal compared to the average member of GATE Facility personnel. This state-of-the-art preview "
                                             "will dynamically shift and alter so you can see your changes in realtime!")
        self.d_scale_cv = tk.Canvas(scale, width=px(SCALE_W), height=px(SCALE_H), bg=T["crt"], highlightthickness=1, highlightbackground=T["crt_edge"])
        self.d_scale_cv.pack()
        self.d_scale_txt = tk.Label(scale, bg=T["panel"], fg=T["dim"], font=font(8), anchor="w", justify="left", wraplength=px(SCALE_W))
        self.d_scale_txt.pack(fill="x")
        still = tk.Frame(right, bg=T["panel"], padx=px(12), pady=px(10), highlightthickness=1, highlightbackground=T["line"])
        still.pack(side="left", fill="both", expand=True)
        self.section(still, "Design Preview", "How your new portal will look when deployed! Note that we only support previews of Monochrome and ROYGBIV. "
                                              "Advanced Portal Color Theory will need to be tested on-site.")
        self.d_still_note = tk.Label(still, bg=T["panel"], fg=T["dim"], font=font(8), anchor="w", justify="left", wraplength=px(STILL_MIN_W))
        self.d_still_note.pack(side="bottom", fill="x", pady=(px(4), 0))
        self.d_still = tk.Canvas(still, width=px(STILL_MIN_W), height=px(STILL_MIN_H), bg="#000000", highlightthickness=1, highlightbackground=T["crt_edge"])
        self.d_still.pack(fill="both", expand=True)
        self.d_still.bind("<Configure>", lambda e: self.d_still_resized())
        # Windows' own "info" glyph (a circled i) from its icon font
        self.d_info = tk.Label(still, text="\ue946", font=("Segoe MDL2 Assets", -px(18)), bg="#000000", fg=T["accent"], cursor="question_arrow", bd=0)
        self.d_info_tip = Tip(self.d_info, "", to_left=True)      # the design's note (d_fill); the icon shows only when there is one
        still.bind("<Configure>", lambda e: [w.configure(wraplength=max(px(STILL_MIN_W), e.width - px(28))) for w in (self.d_still_note,)])
        self.d_still_size = None
        self.d_images = {}

    def build_hub_exits(self):
        p = self.exits_page
        box = tk.Frame(p, bg=T["panel"], padx=px(14), pady=px(10), highlightthickness=1, highlightbackground=T["line"])
        box.pack(fill="both", expand=True)
        lab = tk.Label(box, text="MANUAL HUB EXITS (MHE)", bg=T["panel"], fg=T["dim"], font=font(8, True), anchor="w")
        lab.pack(fill="x")
        Tip(lab, "Spots are recorded in manual_exits.lua next to config.lua (read only here). Switching one off writes mhe = { [pad] = false } into config.lua.")
        tk.Label(box, text="An MHE is an exit portal placed inside an Anteverse that leads back to the Portal Hub.\n"
                           "It can lead to the following:\n"
                           "The Anteverse's Portal Hub Pad\n"
                           "The Failsafe Location (Entrance Gate to the Portal Hub)\n\n"
                           "All currently documented Cascade Facility Anteverses have M.H.E.s scouted by our Portal Exploration Team. These "
                           "M.H.E.'s can be switched off at the Portal Hub Operator's discretion.", bg=T["panel"], fg=T["fg"], font=font(9), anchor="w", justify="left",
                 wraplength=px(1100)).pack(fill="x", pady=(px(2), px(6)))
        self.mhe_note = tk.Label(box, bg=T["panel"], fg=T["warn"], font=font(9, True), anchor="w", justify="left", wraplength=px(1100))
        host = tk.Frame(box, bg=T["crt"], highlightthickness=1, highlightbackground=T["crt_edge"])
        host.pack(fill="both", expand=True)
        self.mhe_list = Scrolled(host, T["crt"])
        self.mhe_list.pack(fill="both", expand=True)
        self.failsafe_note = tk.Label(box, bg=T["panel"], fg=T["dim"], font=font(9), anchor="w", justify="left")
        self.failsafe_note.pack(fill="x", pady=(px(6), 0))

    def build_worlds(self):
        p = self.worlds_page
        tk.Label(p, text="Connect a world that ships its own pak. Each world gets an ID; a hub portal uses that ID as its destination.",
                 bg=T["chassis"], fg=T["dim"], font=font(10), anchor="w").pack(fill="x", pady=(0, px(8)))
        self.worlds_locked = tk.Label(p, text="The worlds section of config.lua uses a layout this editor can't read, so it is left exactly as written. Edit it in config.lua.",
                                      bg=T["chassis"], fg=T["fg"], font=font(10), anchor="w", justify="left", wraplength=px(900))
        self.worlds_main = tk.Frame(p, bg=T["chassis"])
        self.worlds_main.pack(fill="both", expand=True)
        left = tk.Frame(self.worlds_main, bg=T["chassis"], width=px(250))
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        host = tk.Frame(left, bg=T["crt"], highlightthickness=1, highlightbackground=T["crt_edge"])
        host.pack(fill="both", expand=True)
        self.world_list = Scrolled(host, T["crt"])
        self.world_list.pack(fill="both", expand=True)
        row = tk.Frame(left, bg=T["chassis"])
        row.pack(fill="x", pady=(px(8), 0))
        Btn(row, "ADD WORLD", self.add_world, primary=True).pack(side="left", fill="x", expand=True)
        self.del_btn = Btn(row, "REMOVE", self.remove_world)
        self.del_btn.pack(side="left", fill="x", expand=True, padx=(px(6), 0))

        right = tk.Frame(self.worlds_main, bg=T["panel"], padx=px(14), pady=px(10), highlightthickness=1, highlightbackground=T["line"])
        right.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
        self.world_form = right

        def cap(text, hint=None):
            w = tk.Label(right, text=text, bg=T["panel"], fg=T["dim"], font=font(8, True), anchor="w")
            w.pack(fill="x", pady=(px(8), px(2)))
            if hint:
                Tip(w, hint)

        self.w_vars = {k: tk.StringVar() for k in ("id", "asset", "cls", "level")}
        cap("WORLD ID", "You choose this. A hub portal's destination must be exactly this text. Letters, numbers, _ and - only.")
        self.w_id = Field(right, self.w_vars["id"], on_change=self.world_edited)
        self.w_id.pack(fill="x")
        cap("LOADER BLUEPRINT (PACKAGE PATH)", "The Blueprint in your pak that streams your map in, e.g. /Game/Mods/MyWorld/BP_MyWorldLoader")
        self.w_asset = Field(right, self.w_vars["asset"], on_change=self.asset_edited)
        self.w_asset.pack(fill="x")
        cap("LOADER CLASS", "Filled in for you: the Blueprint's name plus _C.")
        self.w_cls = Field(right, self.w_vars["cls"], on_change=self.class_edited)
        self.w_cls.pack(fill="x")
        cap("LEVEL (MAP PACKAGE PATH)", "Your map, e.g. /Game/Mods/MyWorld/Maps/MyWorld_L0. Used to tell when the level has finished loading.")
        self.w_level = Field(right, self.w_vars["level"], on_change=self.world_edited)
        self.w_level.pack(fill="x")
        cap("ORIGIN  (X, Y, Z)", "Where the world is loaded. Keep it far from the Facility, and different for every world.")
        row = tk.Frame(right, bg=T["panel"])
        row.pack(fill="x")
        self.w_nums = []
        for _ in range(3):
            n = Field(row, width=11, justify="center", on_change=self.world_edited)
            n.pack(side="left", padx=(0, px(6)))
            self.w_nums.append(n)
        self.suggest = Btn(row, "SUGGEST", self.suggest_origin, small=True)
        self.suggest.pack(side="left")
        cap("ARRIVAL PAD  (X, Y, FLOOR Z, YAW)  OPTIONAL", "The pad players arrive at and return through, relative to the origin. Leave all four blank "
                                                           "to leave it out: the loader Blueprint's ArriveSpot is used if it has one, else 0, 0, 0, 0.")
        row = tk.Frame(right, bg=T["panel"])
        row.pack(fill="x")
        for _ in range(4):
            n = Field(row, width=11, justify="center", on_change=self.world_edited)
            n.pack(side="left", padx=(0, px(6)))
            self.w_nums.append(n)
        self.w_inputs = [self.w_id, self.w_asset, self.w_cls, self.w_level] + self.w_nums
        self.w_extras = tk.Label(right, bg=T["panel"], fg=T["dim"], font=font(9), anchor="w", justify="left", wraplength=px(640))
        self.w_extras.pack(fill="x", pady=(px(8), 0))
        self.w_msg = tk.Label(right, bg=T["panel"], fg=T["dim"], font=font(10, True), anchor="w", justify="left", wraplength=px(640))
        self.w_msg.pack(fill="x", pady=(px(4), 0))
        self.w_empty = tk.Label(self.worlds_main, text="No custom worlds yet.\n\nClick ADD WORLD to connect a world from your own pak.\n"
                                                       "The test-world walkthrough shows how to build one: docs/test-world-walkthrough.html",
                                bg=T["panel"], fg=T["dim"], font=font(10), justify="left", padx=px(20), pady=px(20),
                                highlightthickness=1, highlightbackground=T["line"], anchor="nw")

    # ------------- PROFILES tab (CRD-053, LuciDin 28 Nov): Quick Presets at the top, then the player's own profiles and backups;
    # the list on the left, the portal assignments of the selected one on the right. Loading writes config.lua (after the backup offer).
    def build_profiles(self):
        p = self.profiles_page
        tk.Label(p, text="Want to quickly switch between Slot Assignments? Using our Patent-Denied-But-Pending-A-Third-Time Portal Profiling "
                         "System, Portal Hub personnel can swiftly switch between Hub assignments on the fly! You can also choose between our "
                         "presets for a quick look at the capabilities of the Hub!",
                 bg=T["chassis"], fg=T["dim"], font=font(10), anchor="w", justify="left", wraplength=px(1200)).pack(fill="x", pady=(0, px(6)))
        main = tk.Frame(p, bg=T["chassis"])
        main.pack(fill="both", expand=True)
        left = tk.Frame(main, bg=T["chassis"], width=px(300))
        left.pack(side="left", fill="y")
        left.pack_propagate(False)
        host = tk.Frame(left, bg=T["crt"], highlightthickness=1, highlightbackground=T["crt_edge"])
        host.pack(fill="both", expand=True)
        self.profile_list = Scrolled(host, T["crt"])
        self.profile_list.pack(fill="both", expand=True)
        btns = tk.Frame(left, bg=T["chassis"])
        btns.pack(fill="x", pady=(px(8), 0))
        b = Btn(btns, "SAVE PROFILE", self.save_as_profile)
        b.grid(row=0, column=0, sticky="ew")
        Tip(b, "Save the current assignments as a profile. Carries assignments and designs chosen for each slot")
        self.pr_backup = Btn(btns, "BACKUP", self.backup_config)          # CRD-060, LuciDin 6 Dec: right of SAVE PROFILE
        self.pr_backup.grid(row=0, column=1, sticky="ew", padx=(px(6), 0))
        Tip(self.pr_backup, "Back up your current slot assignments (config.lua) to Backups.")
        btns.columnconfigure(0, weight=1)
        btns.columnconfigure(1, weight=1)

        right = tk.Frame(main, bg=T["panel"], padx=px(14), pady=px(10), highlightthickness=1, highlightbackground=T["line"])
        right.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
        head = tk.Frame(right, bg=T["panel"])
        head.pack(fill="x")
        self.pr_load = Btn(head, "LOAD PROFILE", self.load_selected_profile, primary=True)
        self.pr_load.pack(side="right", anchor="n")
        Tip(self.pr_load, "Load the chosen profile into your Hub. You will be asked if you wish to save your current slot assignments as a backup.")
        self.pr_why = tk.Label(head, bg=T["panel"], fg=T["dim"], font=font(8), anchor="e", justify="right", wraplength=px(430))
        self.pr_why.pack(side="right", anchor="n", padx=(0, px(10)))
        names = tk.Frame(head, bg=T["panel"])
        names.pack(side="left", fill="x", expand=True)
        self.pr_title = tk.Label(names, bg=T["panel"], fg=T["fg"], font=font(14, True), anchor="w")
        self.pr_title.pack(fill="x")
        self.pr_kind = tk.Label(names, bg=T["panel"], fg=T["dim"], font=font(8, True), anchor="w")
        self.pr_kind.pack(fill="x")
        self.pr_about = tk.Label(right, bg=T["panel"], fg=T["fg"], font=font(9), anchor="w", justify="left", wraplength=px(900))
        self.pr_about.pack(fill="x", pady=(px(2), px(6)))
        lab = tk.Label(right, text="PORTAL ASSIGNMENTS", bg=T["panel"], fg=T["dim"], font=font(8, True), anchor="w")
        lab.pack(fill="x")
        grid = tk.Frame(right, bg=T["panel"])
        grid.pack(fill="x", pady=(px(2), 0))
        self.pr_cells = {}
        for r, row in enumerate(hd.ROWS):
            for c in range(4):
                slot = f"{row}-{c + 1}"
                cell = tk.Frame(grid, bg=T["crt"], padx=px(8), pady=px(3), highlightthickness=1, highlightbackground=T["crt_edge"])
                cell.grid(row=r, column=c, sticky="nsew", padx=(0, px(6)), pady=(0, px(5)))
                labs = [tk.Label(cell, bg=T["crt"], anchor="w", justify="left", font=font(f, b), wraplength=px(200))
                        for f, b in ((8, True), (10, True), (8, False))]
                for w in labs:
                    w.pack(fill="x")
                self.pr_cells[slot] = (cell, labs)
            grid.grid_rowconfigure(r, weight=1)
        for c in range(4):
            grid.grid_columnconfigure(c, weight=1, uniform="pr")
        self.pr_notes = tk.Label(right, bg=T["panel"], fg=T["dim"], font=font(9), anchor="w", justify="left", wraplength=px(800))
        self.pr_notes.pack(fill="x", pady=(px(4), 0))
        self.pr_warn = tk.Label(right, bg=T["panel"], fg=T["warn"], font=font(9, True), anchor="w", justify="left", wraplength=px(800))
        self.pr_warn.pack(fill="x", pady=(px(4), 0))

    def all_profiles(self):
        """(section title, [Profile]) in the tab's order."""
        return [("QUICK PRESETS", pf.quick_presets()), ("CUSTOM PROFILES", pf.saved_profiles(self.path)), ("BACKUPS", pf.backups(self.path))]

    def selected_profile(self):
        allp = [x for _, items in self.all_profiles() for x in items]
        return next((x for x in allp if x.path == self.profile_sel), allp[0] if allp else None)

    def refresh_profiles(self):
        if not hasattr(self, "profile_list"):
            return
        host = self.profile_list.inner
        for child in host.winfo_children():
            child.destroy()
        sel = self.selected_profile()
        self.profile_sel = sel.path if sel else None
        empty = {"CUSTOM PROFILES": "No Custom Profiles found... yet",
                 "BACKUPS": "No Profile Backups found... yet", "QUICK PRESETS": "ERR - Presets missing! :["}
        for title, items in self.all_profiles():
            head = tk.Label(host, text=title, bg=T["crt"], fg=T["crt_dim"], font=font(8, True), anchor="w", padx=px(8), pady=px(4))
            head.pack(fill="x", pady=(px(4), 0))
            self.profile_list.bind_wheel(head)
            if not items:
                w = tk.Label(host, text=empty[title], bg=T["crt"], fg=T["crt_dim"], font=font(8), anchor="w", justify="left",
                             padx=px(14), wraplength=px(260))
                w.pack(fill="x")
                self.profile_list.bind_wheel(w)
            for x in items:
                hot = sel is not None and x.path == sel.path
                bg = T["accent"] if hot else T["crt"]
                r = tk.Frame(host, bg=bg, cursor="hand2", padx=px(14), pady=px(3))
                r.pack(fill="x")
                a = tk.Label(r, text=x.title, bg=bg, fg=T["on_accent"] if hot else T["crt_fg"], font=font(10), anchor="w")
                a.pack(fill="x")
                widgets = [r, a]
                if x.needs and pf.missing_paks(x, self.path):
                    b = tk.Label(r, text="REQ. CUSTOM WORLD DEMO", bg=bg, fg=T["on_accent"] if hot else T["warn"], font=font(8), anchor="w")
                    b.pack(fill="x")
                    widgets.append(b)
                for w in widgets:
                    w.bind("<Button-1>", lambda e, k=x.path: self.pick_profile(k))
                    self.profile_list.bind_wheel(w)
                if x.kind != "quick":                       # CRD-060: an X on hover deletes a custom profile or a backup
                    self.profile_x(r, widgets, x, hot)
        self.draw_profile_preview(sel)

    def profile_x(self, row, widgets, x, hot):
        """The X that a custom profile's or backup's row shows while the pointer is over it (LuciDin, 6 Dec)."""
        bg = T["accent"] if hot else T["crt"]
        fg = T["on_accent"] if hot else T["bad"]
        kill = tk.Label(row, text="x", bg=bg, fg=fg, font=font(9, True), cursor="hand2", padx=px(5), pady=0,      # a lowercase x in a box
                        highlightthickness=1, highlightbackground=fg, highlightcolor=fg)
        kill.bind("<Button-1>", lambda e, p=x: self.delete_profile(p))
        Tip(kill, "Delete (to the Recycle Bin)")
        row.x_label = kill

        def show(_e=None):
            kill.place(relx=1.0, rely=0.5, anchor="e")
            kill.lift()

        def hide(_e=None):
            def check():
                try:
                    px_, py_ = row.winfo_pointerxy()
                    under = row.winfo_containing(px_, py_)
                except (tk.TclError, KeyError):
                    under = None
                if under is None or not (str(under) == str(row) or str(under).startswith(str(row) + ".")):
                    kill.place_forget()
            row.after(30, check)

        for w in widgets + [kill]:
            w.bind("<Enter>", show, add="+")
            w.bind("<Leave>", hide, add="+")
        self.profile_list.bind_wheel(kill)

    def delete_profile(self, x):
        """The row's X: a custom profile or a backup goes to the Windows Recycle Bin, after a question (CRD-060). config.lua is never
        touched (a loaded profile is a copy)."""
        why = pf.deletable(x, self.path)
        if why:
            self.status.configure(fg=T["status_bad"], text=f"Can't delete {x.title}: {why}")
            return
        what = "backup" if x.kind == "backup" else "profile"
        if not ask(self.root, f"Delete {what}", f"Delete the {what} {x.title}? It goes to the Windows Recycle Bin, so you can still get it "
                                                "back from there.", [("DELETE", 1), ("CANCEL", 0)]):
            return
        try:
            pf.delete_profile(x, self.path, PROFILE_TRASH)
        except OSError as err:
            self.status.configure(fg=T["status_bad"], text=f"Could not delete {x.title}: {err}")
            return
        if self.profile_sel == x.path:
            self.profile_sel = None
        self.refresh_profiles()
        self.status.configure(fg=T["status_good"], text=f"Moved the {what} {x.title} to the Recycle Bin.")

    def backup_config(self):
        """BACKUP (CRD-060): config.lua as it is on disk, byte for byte, to Scripts\\Backups\\config-backup-<date>-<time>.lua."""
        if not os.path.isfile(self.path) or os.path.basename(self.path).lower() == pf.EXAMPLE_NAME:
            self.status.configure(fg=T["status_bad"], text="There is no config.lua to back up yet: save your changes first.")
            return
        try:
            saved = pf.make_backup(self.path)
        except OSError as err:
            self.status.configure(fg=T["status_bad"], text=f"Could not back up config.lua: {err}")
            return
        self.profile_sel = saved
        self.refresh_profiles()
        extra = " Your unsaved changes here are not in it." if self.is_dirty() else ""
        self.status.configure(fg=T["status_good"], text=f"Backed up config.lua to Backups\\{os.path.basename(saved)}.{extra}")

    def pick_profile(self, path):
        self.profile_sel = path
        self.refresh_profiles()

    def profile_block(self, x):
        """Why the selected profile can't be loaded now ('' = it can)."""
        if x is None:
            return "ERR - DATA_NOT_READABLE"
        blocked = self.save_blocked()
        if blocked:
            return blocked
        miss = pf.missing_paks(x, self.path)
        if miss:
            return ("ERR - Custom World Demo not downloaded/properly installed.\n"
                    "%d of %d files not found! Please ensure they are installed to Content\\Paks\\~mods" % (len(miss), len(x.needs)))
        return ""

    def profile_kind(self, x):
        """The small line under the profile's title: a preset's maker, your profile's name and who saved it, or a backup's date (from its
        file name)."""
        if x is None:
            return ""
        if x.kind == "quick":
            return f"QUICK PRESET // {x.author or pf.PRESET_BY}"
        if x.kind == "profile":
            who = pf.byline(x.author, x.role, x.rank)
            return f"{x.title} // {who}" if who else x.title
        m = re.search(r"(\d{4}-\d{2}-\d{2})-\d{4}(-\d+)?\.lua$", x.path)
        return f"BACKUP // {m.group(1) if m else os.path.basename(x.path)}"

    def draw_profile_preview(self, x):
        cfg, problem = pf.summary(x.path) if x else (None, "")
        self.pr_title.configure(text=x.title if x else "ERR - No Profiles Found")
        self.pr_kind.configure(text=self.profile_kind(x))
        self.pr_about.configure(text=(x.about if x and x.about else ""))
        notes, warn = [], []
        for slot, (cell, labs) in self.pr_cells.items():
            locked = slot in hd.LOCKED_SLOTS
            p = cfg.portals.get(slot) if cfg else None
            on = bool(p and p.enabled and p.destination.strip())
            bg = T["slot_off"] if locked or not on else T["crt"]
            cell.configure(bg=bg)
            if locked:
                texts = (slot, hd.LOCKED_SLOTS[slot][0], locked_note(slot))
                cols = (T["crt_dim"],) * 3
            elif not on:
                texts = (slot, "null", "")
                cols = (T["crt_dim"],) * 3
            else:
                dest = p.destination.strip()
                world = self.world_title(dest)
                custom = any(w.id == dest for w in cfg.worlds)
                look = self.look_label(p.design) if p.design else "Default"
                if p.design and not p.design.startswith("/") and self.any_design(p.design) is None:
                    warn.append(f"ERR - Design {p.design} in {slot} is not documented, defaulting to default Portal Design!")
                mode = "custom world" if custom else hd.EXIT_LABEL.get(p.exits or hd.DEFAULT_EXIT_MODE, p.exits or "")
                texts = (slot, world, f"Design: {look.split('   (')[0]}\nExit Mode: {mode}")
                cols = (T["crt_dim"], T["crt_fg"], T["crt_dim"])
            for w, s, c in zip(labs, texts, cols):
                w.configure(text=s, bg=bg, fg=c)
        if cfg is not None:
            used = [p for p in cfg.portals.values() if p.enabled and p.destination.strip()]
            own = {w.id for w in cfg.worlds}
            notes.append(f"Slots Used: {len(used)} / {len(hd.SLOT_IDS) - len(hd.LOCKED_SLOTS)}")
            notes.append(f"Custom Worlds: {sum(p.destination.strip() in own for p in used)} / {len(self.cfg.worlds)}")
            notes.append(f"M.H.E.'s Disabled: {len(cfg.mhe_off)} / {len(self.mhe_spots)}")
            notes.append(f"Curing Portal Sickness?: {'yes' if any(p.force_complete for p in used) else 'no'}")
        elif x is not None:
            warn.append(f"ERR - Chosen config file unable to be read (Reason: {problem})")
        why = self.profile_block(x) if cfg is not None else "ERR - DATA_NOT_READABLE"
        self.pr_notes.configure(text="\n".join(notes))
        self.pr_warn.configure(text="\n".join(warn))
        self.pr_load.set_enabled(not why)
        self.pr_why.configure(text=why, fg=T["warn"] if why else T["dim"])

    def load_selected_profile(self):
        x = self.selected_profile()
        why = self.profile_block(x)
        if why or not self.pr_load.enabled:
            return
        self.commit_focus()
        # one question, LOAD / CANCEL (CRD-060, LuciDin 6 Dec); backups are the BACKUP button's now
        q = f"Overwrite your current profile with {x.title}?" + ("\n\nYour unsaved changes here will be lost." if self.is_dirty() else "")
        if not ask(self.root, "Load profile", q, [("LOAD", 1), ("CANCEL", 0)]):
            return
        try:
            saved = pf.load_profile(x, self.path)
        except (OSError, LuaError) as err:
            self.status.configure(fg=T["status_bad"], text=f"Could not load {x.title}: {err}")
            return
        self.do_reload()
        self.saved_note = (f"Loaded {x.title} into config.lua" + (f" (backup: Backups\\{os.path.basename(saved)})" if saved else "")
                           + ". Restart the game to apply (for a quick try: Ctrl+O, Restart All Mods).")
        self.update_state()

    def save_as_profile(self):
        self.commit_focus()
        probs = self.problems()
        if probs:
            ask(self.root, "Save as profile", "Fix these first:\n\n" + "\n".join(probs), [("OK", 1)])
            return
        got = ask_profile(self.root, "Save as profile", "Name this profile. It is saved as Scripts\\Profiles\\<name>.lua with the setup as it is "
                                                        "in the editor now (unsaved changes too; your designs stay in designs.lua).",
                          pf.name_problem)
        if not got:
            return
        name, author, role, rank = got
        path = pf.profile_path(self.path, name)
        if os.path.exists(path) and not ask(self.root, "Save as profile", f"A profile called {name} exists. Replace it?",
                                            [("REPLACE", 1), ("CANCEL", 0)]):
            return
        try:
            pf.save_profile(self.path, name, self.cfg.render(), author, role, rank)
        except (OSError, ValueError, LuaError) as err:
            self.status.configure(fg=T["status_bad"], text=f"Could not save the profile: {err}")
            return
        self.profile_sel = path
        self.refresh_profiles()
        self.status.configure(fg=T["status_good"], text=f"Saved the profile {name} (Scripts\\Profiles\\{name}.lua).")


    def build_footer(self):
        foot = tk.Frame(self.root, bg=T["bg"], padx=px(16), pady=px(8))
        foot.pack(fill="x")
        row = tk.Frame(foot, bg=T["bg"])
        row.pack(fill="x")
        lab = tk.Label(row, text="PORTAL ACOUSTICS", bg=T["bg"], fg=T["fg"], font=font(9, True))
        lab.pack(side="left", padx=(0, px(6)))
        Tip(lab, "Ambient Portal Hum")
        self.hum_seg = Segmented(row, (("DYNAMIC", "dynamic"), ("MANUAL", "manual"), ("GAME DEFAULT", "default")), self.set_hum_mode, T["bg"])
        self.hum_seg.pack(side="left")
        self.hum_step = Stepper(row, 0, 100, 1, 0, self.hum_changed, T["bg"])
        self.hum_step.pack(side="left", padx=(px(10), 0))
        self.hum_unit = tk.Label(row, text="%", bg=T["bg"], fg=T["fg"], font=font(10, True))
        self.hum_unit.pack(side="left", padx=(px(4), 0))
        self.hum_hint = tk.Label(row, bg=T["bg"], fg=T["fg"], font=font(8), anchor="w", justify="left")
        self.hum_hint.pack(side="left", padx=(px(10), 0))
        self.save_btn = Btn(row, "SAVE CHANGES", self.save, primary=True)
        self.save_btn.pack(side="right")
        b = Btn(row, "OPEN FOLDER", self.open_folder)
        b.pack(side="right", padx=px(6))
        Btn(row, "RELOAD", self.reload).pack(side="right")
        self.status = tk.Label(foot, bg=T["bg"], fg=T["fg"], font=font(9, True), anchor="w", justify="left")
        self.status.pack(fill="x", pady=(px(5), 0))
        foot.bind("<Configure>", lambda e: self.status.configure(wraplength=e.width - px(30)))

    # ------------- slot cards
    def icon_for(self, dest):
        known = hd.KNOWN_BY_ID.get(dest)
        if not known:
            return None
        slug = known[3]
        if slug not in self.images:
            img = None
            path = os.path.join(ICON_DIR, slug + ".png")
            if os.path.exists(path):
                try:
                    img = scaled_image(self.root, path, px(64), T["card"])
                except tk.TclError:
                    img = None
            self.images[slug] = img
        return self.images[slug]

    def portal(self, slot):
        p = self.cfg.portals.get(slot)
        return p if p is not None and p.enabled else None

    def world_title(self, dest):
        known = hd.KNOWN_BY_ID.get(dest)
        return known[2] if known else dest

    def draw_card(self, slot):
        c = self.cards[slot]
        c.delete("all")
        W, H = px(CARD_W), px(148)
        selected = slot == self.sel and self.tab == "room"
        if slot in hd.LOCKED_SLOTS:
            c.create_rectangle(0, 0, W - 1, H - 1, fill=T["slot_off"], outline=T["accent"] if selected else T["line"], width=3 if selected else 1)
            for x in range(-H, W, px(14)):
                c.create_line(x, H, x + H, 0, fill=T["line"])
            c.create_rectangle(px(10), px(8), px(62), px(30), fill=T["slot_off"], outline="")
            c.create_text(px(14), px(19), text=slot, anchor="w", fill=T["dim"], font=font(13, True))
            if slot in hd.NO_ENTRY_SLOTS:
                if "no-symbol" not in self.images:
                    self.images["no-symbol"] = no_symbol_image(self.root, px(64))
                c.create_image(W / 2, px(66), image=self.images["no-symbol"])
            c.create_rectangle(px(10), px(104), W - px(10), px(138), fill=T["slot_off"], outline="")
            c.create_text(W / 2, px(113), text=hd.LOCKED_SLOTS[slot][0], fill=T["dim"], font=font(10, True))
            c.create_text(W / 2, px(128), text=locked_note(slot).upper(), fill=T["dim"], font=font(8))
            return
        p = self.portal(slot)
        if p is None:
            c.create_rectangle(1, 1, W - 2, H - 2, fill=T["slot_off"], outline=T["accent"] if selected else T["line"], dash=() if selected else (4, 4), width=3 if selected else 1)
            c.create_text(px(14), px(19), text=slot, anchor="w", fill=T["dim"], font=font(13, True))
            c.create_text(W / 2, px(84), text="dest_null", fill=T["dim"], font=font(10))
            return
        c.create_rectangle(0, 0, W - 1, H - 1, fill=T["card"], outline="")
        for y in range(px(3), H - 1, px(3)):               # CRT scan lines
            c.create_line(1, y, W - 1, y, fill=T["crt_line"])
        bad = self.dest_problem(p)
        c.create_rectangle(1, 1, W - 2, H - 2, outline=T["crt_bad"] if bad else T["accent"] if selected else T["crt_edge"], width=3 if selected or bad else 1)
        c.create_text(px(14), px(19), text=slot, anchor="w", fill=T["crt_fg"], font=font(13, True))
        c.create_oval(W - px(22), px(13), W - px(12), px(23), fill=T["crt_bad"] if bad else T["crt_good"], outline="")
        img = self.icon_for(p.destination)
        if img is not None:
            c.create_image(W / 2, px(66), image=img)
        else:
            tint = self.card_tint(p.design)
            r = px(29)
            x, y = W / 2, px(66)
            c.create_oval(x - r, y - r, x + r, y + r, outline=tint, width=3)
            c.create_oval(x - r + px(6), y - r + px(6), x + r - px(6), y + r - px(6), outline=tint, dash=(3, 3))
            words = re.sub(r"^The ", "", p.name or self.world_title(p.destination) or "?").split()
            code = (words[0][0] + words[1][0] if len(words) > 1 else words[0][:2]).upper() if words else "?"
            c.create_text(x, y, text=code, fill=tint, font=font(13, True))
        name = p.name or self.world_title(p.destination) or "ERR - No Dest!"
        room = W - px(12)
        shown, size = fit_text(c, name, room, 10, True)
        c.create_text(W / 2, px(116), text=shown, fill=T["crt_fg"], font=font(size, True))
        shown, size = fit_text(c, p.destination or "please assign world", room, 8, False)
        c.create_text(W / 2, px(132), text=shown, fill=T["crt_dim"], font=font(size))

    def card_tint(self, value):
        """The ring colour on a slot card: a design's tint, else its look's tint; a game look's own tint."""
        d = self.any_design(value) if self.is_saved_design(value) else None
        if d is not None:
            return d.tint_hex or "#B4B4B4"                 # a design with no colour is grey, as in the game
        return hd.LOOK_TINTS.get(hd.design_name(value), T["crt_fg"])

    def dest_problem(self, p):
        d = p.destination.strip()
        if not PAD_ID_RX.match(d):
            return "no valid destination pad ID (letters, numbers, _ and - only)"
        if hd.is_reserved(d):
            return "one of the hub's own pads (hub_...) as its destination, which isn't allowed"
        return ""

    # ------------- selection and the side panel
    def select(self, slot):
        self.commit_focus()
        old, self.sel = self.sel, slot
        self.draw_card(old)
        self.draw_card(slot)
        self.refresh_inspector()

    def commit_focus(self):
        self.root.focus_set()

    def refresh_inspector(self):
        self.guard = True
        slot = self.sel
        self.slot_title.configure(text="SLOT " + slot)
        locked = hd.LOCKED_SLOTS.get(slot)
        self.locked_note.pack_forget()
        self.form.pack_forget()
        if locked:
            self.on_btn.configure(text=" ACCESS DENIED ", bg=T["panel"], fg=T["dim"])
            pad_id = locked[1] if slot == "B-3" else "REDACTED"    # only the Cabin's shows: it isn't a DLC world (LuciDin, 29 Nov)
            self.locked_note.configure(text=f"Anteverse Designation: {locked[0]}\nInternal Database ID: {pad_id}\n\n"
                                            "INSUFFICIENT CLEARANCE TO ASSIGN PORTAL SLOT")
            self.locked_note.pack(fill="x", pady=(px(14), 0))
            self.guard = False
            return
        p = self.portal(slot)
        on = p is not None
        self.on_btn.configure(text=" ON " if on else " OFF ", bg=T["accent"] if on else T["crt"], fg=T["on_accent"] if on else T["crt_dim"])
        self.form.pack(fill="both", expand=True)
        p = p or self.cfg.portals.get(slot) or Portal(slot=slot, enabled=False)
        self.dest.set_enabled(True)
        self.show_dest(p)
        self.name_var.set(p.name)
        self.name.set_enabled(on)
        self.show_look(p)
        self.look.set_enabled(on)
        self.fx.set_enabled(on)
        self.bright.set(p.brightness)
        self.bright.set_enabled(on)
        self.show_light(p)
        self.guard = False
        self.show_exits(p if on else None)

    def show_dest(self, p):
        d = p.destination
        known = hd.KNOWN_BY_ID.get(d)
        custom_world = any(w.id == d for w in self.cfg.worlds)
        self.pad_row.pack_forget()
        if known:
            self.dest.show(f"{known[2]}   {d}", d)
        elif custom_world:
            self.dest.show(f"{d}   custom world", d)
        elif d or getattr(p, "typing", False):
            self.dest.show("Advanced Destination", "__custom__")
            self.pad_var.set(d)
            self.pad_row.pack(fill="x", pady=(px(4), 0), after=self.dest)
        else:
            self.dest.show("Choose Anteverse", None)
        bad = self.portal(p.slot) is not None and bool(self.dest_problem(p))
        self.dest.set_bad(bad)
        self.pad.set_bad(bad)

    def listed_demo(self):
        """The demo designs the lists show (CRD-060): all for a config.lua made from P3, else only those a portal uses (never hide a look
        a slot has)."""
        if self.demo_p3:
            return list(self.demo)
        used = {p.design for p in self.cfg.portals.values() if p.design}
        return [n for n in self.demo if n in used]

    def any_design(self, name):
        """A saved design of the player's own, else one of the author's demo designs (CRD-053), else None."""
        return self.designs.get(name) or self.demo.get(name)

    def is_saved_design(self, value):
        """A portal's design value that names one of the saved designs or the demo designs (not a game look's path)."""
        return bool(value) and not value.startswith("/") and self.any_design(value) is not None

    def look_label(self, value):
        if value in self.demo:
            return value + "   (demo design)"
        if self.is_saved_design(value):
            return value
        if value and not value.startswith("/"):
            return value + "   (ERR - design not found!)"
        return next((l for l, path in hd.DESIGNS if path == value), "Custom: " + value)

    def show_look(self, p):
        self.look.show(self.look_label(p.design), p.design)
        self.look.set_bad(self.portal(p.slot) is not None and bool(p.design) and not p.design.startswith("/") and not self.is_saved_design(p.design))
        if self.is_saved_design(p.design):
            self.fx.configure(text="GOTO DESIGNER")
            return
        n = len(self.cfg.hide.get(p.design, []))
        self.fx.configure(text=f"PORTAL FX ({n} OFF)" if n else "PORTAL FX")

    def show_light(self, p):
        hexv = p.light_hex.upper()
        preset = hexv in self.swatches
        for h, w in self.swatches.items():
            w.configure(highlightbackground=T["accent"] if h == hexv else T["line"], highlightcolor=T["accent"])
        if preset:
            self.custom_sw.configure(bg=T["panel"], fg=T["fg"], highlightbackground=T["line"])
        else:
            self.custom_sw.configure(bg=hexv, fg=T["on_accent"], highlightbackground=T["accent"])

    def active(self):
        return self.portal(self.sel)

    def toggle_slot(self):
        slot = self.sel
        if slot in hd.LOCKED_SLOTS:
            return
        p = self.cfg.portals.get(slot)
        if p is None:
            self.cfg.portals[slot] = Portal(slot=slot)
        elif p.enabled:
            self.cfg.wipe_portal(slot)          # off = wiped: world, exit mode, look and light all go (author's ruling)
        else:
            p.enabled = True
        self.changed(slot, inspector=True)

    def ensure_on(self):
        p = self.cfg.portals.get(self.sel)
        if p is None:
            p = self.cfg.portals[self.sel] = Portal(slot=self.sel)
        p.enabled = True
        return p

    def dest_items(self):
        items, group = [], None
        for g, pid, world, _icon, _look in hd.DESTINATIONS:
            if g != group:
                items.append((g, None, None))
                group = g
            items.append((world, pid, pid))
        mine = [w.id for w in self.cfg.worlds if w.id]
        if mine:
            items.append(("Other Worlds", None, None))
            items += [(w, "custom world", w) for w in mine]
        items.append(("Custom", None, None))
        items.append(("Advanced Destination", "enter the world's Pad ID", "__custom__"))
        return items

    def pick_dest(self, value):
        p = self.ensure_on()
        if value == "__custom__":
            p.destination = ""
            p.name = ""
            p.typing = True
            self.changed(p.slot, inspector=True)
            self.pad.entry.focus_set()
            return
        p.destination = value
        p.typing = False
        if value not in hd.FORCE_COMPLETE_DESTS:
            p.force_complete = False                        # only those two worlds have the switch: no leftover in the file
        if any(w.id == value for w in self.cfg.worlds):     # custom worlds always return to the hub: no exit mode
            p.exits, p.manual_buffs = "", False
        else:                                               # every base-game world pick starts at M.H.E. (CRD-034)
            p.exits = hd.PICK_EXIT_MODE
        known = hd.KNOWN_BY_ID.get(value)
        if known:                       # a world brings its name and the look the game uses for it
            p.name = known[2]
            p.design = hd.design_path(known[4])
        else:
            p.name = value
        self.changed(p.slot, inspector=True)

    def pad_typed(self):
        if self.guard or not self.active():
            return
        self.active().destination = self.pad_var.get().strip()
        self.active().typing = True
        p = self.active()
        if p.destination not in hd.FORCE_COMPLETE_DESTS:
            p.force_complete = False
        if self.is_custom_world(p.destination):
            p.exits, p.manual_buffs = "", False
        elif p.destination and not p.exits:                 # a typed pad with no mode yet: GAME, as a portal with no exits
            p.exits = hd.DEFAULT_EXIT_MODE
        bad = bool(self.dest_problem(p))
        self.dest.set_bad(bad)
        self.pad.set_bad(bad)
        self.show_exits(p)
        self.changed(p.slot)

    def name_typed(self):
        if not self.guard and self.active():
            self.active().name = self.name_var.get()
            self.changed(self.sel)

    def design_family(self, name):
        """The note beside a saved design in the look list, by its ring (LuciDin, 29 Nov): the Designer's own grouping."""
        r = hd.parse_ring(self.any_design(name).ring)
        if r is None:
            return "design"
        if r[0] == "geo":
            return "Geo"
        return "Special" if r[1] in hd.SPECIAL_TYPES else "Cascade"

    def look_items(self):
        """The game's looks, then the saved designs (CRD-044). A design picked here is written as design = "Name"."""
        items = [("Cascade Designs", None, None)] + [(label, None, path) for label, path in hd.DESIGNS]
        p = self.active()
        if p and p.design.startswith("/") and not any(path == p.design for _, path in hd.DESIGNS):
            items.append(("Custom: " + p.design, None, p.design))       # a path from a hand-edited config: keep it
        names = self.designs.names()
        items.append(("Custom Designs", None, None))
        items += [(n, self.design_family(n), n) for n in names]
        shown = self.listed_demo()
        if p and p.design in self.demo and p.design not in shown:
            shown = [p.design]                              # hidden, but this slot uses it: keep it in the list
        if shown:                                           # the author's demo designs (CRD-053), after the player's own
            items.append(("Demo Designs", None, None))
            items += [(n, self.design_family(n), n) for n in shown]
        if p and p.design and not p.design.startswith("/") and p.design not in names and p.design not in self.demo:
            items.append((p.design, "ERR - design not found in designs.lua", p.design))    # a name from a hand-edited config: keep it
        if not names:
            items.append(("Create a design in the PORTAL DESIGNER", None, "__designer__"))
        return items

    def pick_look(self, path):
        if path == "__designer__":
            self.show_tab("designer")
            return
        p = self.active()
        p.design = path
        self.changed(p.slot, inspector=True)

    def open_effects(self):
        p = self.active()
        if not p:
            return
        if self.is_saved_design(p.design):              # a design's parts are set in the designer
            self.design_sel = p.design
            self.show_tab("designer")
            return
        label = next((l for l, path in hd.DESIGNS if path == p.design), p.design)
        if not hd.DESIGN_PARTS.get(hd.design_name(p.design)):
            ask(self.root, "Effects", "No FX found for this portal", [("OK", 1)])
            return
        if EffectsDialog(self.root, self, p.design, label).present():
            self.changed(p.slot, inspector=True)

    def pick_light(self, hexv):
        p = self.active()
        if p:
            p.light_hex = hexv
            self.show_light(p)
            self.changed(p.slot)

    def pick_custom_light(self):
        p = self.active()
        if not p:
            return
        _, hexv = colorchooser.askcolor(color=p.light_hex or None, parent=self.root, title="Advanced Color Theory")
        if hexv:
            self.pick_light(hexv.upper())

    def bright_set(self, v):
        if not self.guard and self.active():
            self.active().brightness = v
            self.changed(self.sel)

    # ------------- exit modes (side panel)
    def is_custom_world(self, dest):
        return any(w.id == dest for w in self.cfg.worlds)

    def show_exits(self, p):
        dest = p.destination.strip() if p else ""
        custom = bool(p) and self.is_custom_world(dest)
        self.exit_seg.set_enabled(bool(p) and bool(dest) and not custom)
        self.exit_seg.set(p.exits if p and dest and not custom else "")
        manual = bool(p) and p.exits == "manual" and not custom
        self.buff_btn.configure(text="BUFFS ON" if p and p.manual_buffs else "BUFFS OFF")
        self.buff_btn.set_enabled(manual)
        warn = False
        if not p:
            text = "ERR - Slot is currently OFF"
        elif custom:
            text = "Undocumented Anteverses lead back to the Hub. Custom Cascade Facility exits for undocumented Anteverses are not available at this time."
        elif not dest:
            text = "ERR - Destination Needed"
        elif not p.exits:
            text = hd.EXIT_MODE_HELP[hd.DEFAULT_EXIT_MODE]
        else:
            text = hd.EXIT_MODE_HELP[p.exits]
            if manual and dest and dest not in self.mhe_spots:
                text += f"\nERR - No M.H.E. found for {self.world_title(dest)} yet (manual_exits.lua). GAME Exit Method will be used."
                warn = True
        self.exit_note.configure(text=text, fg=T["warn"] if warn else T["dim"])
        self.show_force(p)

    # ------------- forced completion (side panel, CRD-040)
    def force_shown(self, p):
        return bool(p) and p.destination.strip() in hd.FORCE_COMPLETE_DESTS and not self.is_custom_world(p.destination.strip())

    def show_force(self, p):
        if self.force_shown(p):
            self.force_btn.configure(text="Cure Portal Sickness ON" if p.force_complete else "Cure Portal Sickness OFF")
            if not self.force_btn.winfo_manager():
                self.force_btn.pack(side="right", padx=(0, px(6)))      # packed after BUFFS: sits to its left
            if not self.force_note.winfo_manager():
                self.force_note.pack(fill="x", pady=(px(2), 0), after=self.exit_note)
        else:
            self.force_btn.pack_forget()
            self.force_note.pack_forget()

    def toggle_force_complete(self):
        p = self.active()
        if self.force_shown(p):
            p.force_complete = not p.force_complete
            self.show_force(p)
            self.changed(p.slot)

    def pick_exit(self, mode):
        p = self.active()
        if not p:
            return
        p.exits = mode
        if mode != "manual":
            p.manual_buffs = False              # only read with M.H.E.: no leftover in the file
        self.show_exits(p)
        self.changed(p.slot)

    def toggle_manual_buffs(self):
        p = self.active()
        if p and p.exits == "manual":
            p.manual_buffs = not p.manual_buffs
            self.show_exits(p)
            self.changed(p.slot)

    # ------------- portal designer tab (CRD-044)
    def design(self):
        return self.any_design(self.design_sel) if self.design_sel else None

    def d_users(self, name):
        """The slots whose portal uses a saved design."""
        return [s for s in hd.SLOT_IDS if self.portal(s) and self.portal(s).design == name]

    def d_editable(self):
        return not self.designs_problem

    def refresh_designer(self):
        names = self.designs.names()
        if self.design_sel in self.demo and self.design_sel not in self.listed_demo():     # a demo design no longer listed: pick another
            self.design_sel = names[0] if names else (self.listed_demo() or [None])[0]
        self.tab_btns["designer"].configure(text=f"PORTAL DESIGNER  {len(names)}" if names else "PORTAL DESIGNER")
        self.d_problem.pack_forget()
        if self.designs_problem:
            self.d_problem.configure(text=self.designs_problem)
            self.d_problem.pack(fill="x", pady=(0, px(6)), before=self.d_main)
        self.d_rows()
        d = self.design()
        ok = self.d_editable()
        self.d_new_btn.set_enabled(ok)
        for b in (self.d_dup_btn, self.d_ren_btn, self.d_del_btn):
            b.set_enabled(ok and d is not None and (b is self.d_dup_btn or not d.demo))     # a demo design: DUPLICATE only (CRD-053)
        if d is None:
            self.d_form.pack_forget()
            self.d_right.pack_forget()
            self.d_empty.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
            return
        self.d_empty.pack_forget()
        self.d_form.pack(side="left", fill="y", padx=(px(12), 0))
        self.d_right.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
        self.d_fill(d)
        self.d_draw()

    def d_rows(self):
        host = self.d_list.inner
        for child in host.winfo_children():
            child.destroy()
        demo_head = bool(self.listed_demo())
        for name in self.designs.names() + self.listed_demo():
            d = self.any_design(name)
            if d.demo and demo_head:                        # the author's demo designs (CRD-053) under their own heading, read only
                head = tk.Label(host, text="DEMO DESIGNS", bg=T["crt"], fg=T["crt_dim"], font=font(8, True), anchor="w", padx=px(8), pady=px(4))
                head.pack(fill="x", pady=(px(4), 0))
                self.d_list.bind_wheel(head)
                demo_head = False
            hot = name == self.design_sel
            bg = T["accent"] if hot else T["crt"]
            row = tk.Frame(host, bg=bg, cursor="hand2", padx=px(8), pady=px(4))
            row.pack(fill="x")
            dot = tk.Label(row, text="●", bg=bg, fg=self.card_tint(name), font=font(9))
            dot.pack(side="left", padx=(0, px(6)))
            txt = tk.Frame(row, bg=bg)
            txt.pack(side="left", fill="x", expand=True)
            users = self.d_users(name)
            sub = ("ERR - Insufficient Clearance to edit" if d.raw else hd.ring_label(d.ring)) + (f"  |  {', '.join(users)}" if users else "")
            a = tk.Label(txt, text=name, bg=bg, fg=T["on_accent"] if hot else T["crt_fg"], font=font(10), anchor="w")
            b = tk.Label(txt, text=sub, bg=bg, fg=T["on_accent"] if hot else T["crt_dim"], font=font(8), anchor="w")
            a.pack(fill="x")
            b.pack(fill="x")
            for widget in (row, dot, txt, a, b):
                widget.bind("<Button-1>", lambda e, k=name: self.d_pick(k))
                self.d_list.bind_wheel(widget)

    def d_fill(self, d):
        """Put a design's values in the form (no change is made here)."""
        self.guard = True
        on = self.d_editable() and not d.raw and not d.demo
        known = hd.parse_ring(d.ring) is not None
        self.d_title.configure(text=d.name)
        users = self.d_users(d.name)
        self.d_used.configure(text=("Used by " + ", ".join(users) + "." if users else "No slot uses this design yet!")
                              + (f"  Also in designs.lua, kept as written: {', '.join(d.extras)}." if d.extras else ""))
        r = hd.parse_ring(d.ring)
        geo = bool(r) and r[0] == "geo"
        if geo:
            self.d_ring.show("Geo " + hd.GEO_SHAPE_LABELS[r[1]], "Geo:" + r[1])
            self.d_interior.show(hd.GEO_TYPE_LABELS[r[2]], r[2])
        else:
            self.d_ring.show(hd.ring_label(d.ring), d.ring)
            self.d_interior.show("Geo rings only" if known else "", None)
        self.d_interior.set_enabled(on and geo)
        self.d_ring.set_enabled(on)
        self.d_ring.set_bad(not known)
        w, hh = pv.ring_dims(d) if known else (1.0, 1.0)
        self.d_size[0].set(w)
        self.d_size[1].set(hh)
        for st in self.d_size:
            st.set_enabled(on and known)
        self.d_size_reset_btn.set_enabled(on and known)
        tint = d.tint_hex.upper()
        colour_on = on and hd.ring_takes_colour(d.ring)
        for k, w2 in self.d_swatches.items():
            w2.configure(highlightbackground=T["accent"] if k == tint else T["line"], cursor="hand2" if colour_on else "arrow")
        # the first box shows what "no colour" is on this ring: grey, or a type's own default (Black Hole black, CRD-048)
        self.d_swatches[""].configure(bg={"BlackHole": "#000000", "Tiny": "#ffffff", "Rift": "#ffffff", "LightningSphere": "#30a8ff"}.get(d.ring, "#8c8c8c"))
        if tint and tint not in self.d_swatches:
            self.d_custom_sw.configure(bg=tint, fg=T["on_accent"], highlightbackground=T["accent"])
        else:
            self.d_custom_sw.configure(bg=T["panel"], fg=T["fg"] if on else T["line"], highlightbackground=T["line"])
        takes = hd.ring_takes_scene(d.ring)
        self.d_scene.show(hd.SCENE_LABELS.get(d.scene, d.scene) if d.scene else (hd.OLD_NO_SCENE_LABEL if takes else "ERR - No Window available for chosen options"), d.scene)
        self.d_scene.set_enabled(on and takes)
        h = pv.design_height(d) if known else hd.RING_LIFT_CM + 50
        self.d_height.set(h)
        self.d_height.set_enabled(on and known)
        self.d_height_auto.set_enabled(on and d.height is not None)
        self.d_height_text(d)
        self.d_mhe_btn.configure(text="MHE: OWN HEIGHT" if d.mhe_height is not None else "MHE: SAME HEIGHT")
        self.d_mhe_btn.set_enabled(on and known)
        self.d_mhe.set(d.mhe_height if d.mhe_height is not None else h)
        self.d_mhe.set_enabled(on and d.mhe_height is not None)
        notes = []
        if d.demo:
            notes.append("Demo design: it comes with Portal Hub (Presets\\demo-designs.lua) and can't be changed here. DUPLICATE makes your own "
                         "copy to change.")
        if d.raw:
            notes.append("ERR - The P.H.C.T. is unable to parse the data on this design. Manual editing required in designs.lua!")
        if not known:
            notes.append("ERR - Undocumented Portal Base")
        elif hd.parse_ring(d.ring)[0] == "geo":
            notes.append("Geo Portals were created by Cordona Corp's Perforation Research Team and subsequently named by the Geology Department. "
                         "To use our patented Portal Designs, ensure that the PortalHubLooks_P module is installed in the correct Paks folder "
                         "(default is Content\\Paks\\~mods).")
        elif d.ring == "Rift":
            notes.append("Due to the instability of Rifts, we at Cordona Corp decided to make our own unstable crack in space and time, NOW WITH "
                         "COLOR! Unfortunately, only the actual crack itself carries our patented Portal Color Theory, the rest of the smoke and "
                         "sparks remain out of our reach (so far).")
        elif d.ring in hd.TYPE_NOTES:
            notes.append(hd.TYPE_NOTES[d.ring])
            if d.ring in hd.TYPE_SPHERES:
                notes.append("Width and Height will remain linked for this type")
        self.d_info_tip.hide()
        self.d_info_tip.text = "\n".join(notes)
        if notes:
            self.d_info.place(in_=self.d_still, relx=1.0, x=-px(6), y=px(6), anchor="ne")
            self.d_info.lift()
        else:
            self.d_info.place_forget()
        self.guard = False

    def d_pick(self, name):
        self.commit_focus()
        self.design_sel = name
        self.refresh_designer()

    def d_changed(self, refill=True):
        """After any edit of the shown design: its cards, the list, the previews, the save state."""
        d = self.design()
        if d is not None:
            for s in self.d_users(d.name):
                self.draw_card(s)
            if refill:
                self.d_fill(d)
            self.d_height_text(d)
        self.d_rows()
        self.d_draw()
        self.update_state()

    def d_height_text(self, d):
        """The Portal Delta (cm from the pad to the portal's bottom; LuciDin, 30 Nov): the note shows the design's current one, the
        reset button's tooltip the one its base starts with."""
        half = pv.ring_dims(d)[1] * 50 if hd.parse_ring(d.ring) is not None else 50
        usual = pv.design_height(dataclasses.replace(d, height=None))
        now = d.height if d.height is not None else usual
        self.d_height_note.configure(text=f"Portal Delta: {round(now - half)} cm")
        self.d_height_tip.text = ("Difference between the top of the portal pad and the bottom of the portal, changes based on chosen "
                                  f"portal base (For this portal: {round(usual - half)} cm)")

    def d_unique(self, base):
        taken = {n.lower() for n in self.designs.names() + list(self.demo)}
        name, k = base, 2
        while name.lower() in taken:
            name = f"{base} {k}"
            k += 1
        return name

    def d_new(self):
        if not self.d_editable():
            return
        first = f"{hd.GEO_SHAPES[0][0]}_{hd.GEO_TYPES[1][0]}"             # Arch_Col: a ring to start from
        d = self.designs.add(Design(name=self.d_unique("New design"), ring=first, size=list(hd.ring_size(first)), scene=hd.DEFAULT_SCENE))
        self.design_sel = d.name
        self.refresh_designer()
        self.update_state()

    def d_duplicate(self):
        d = self.design()
        if d is None or not self.d_editable() or d.raw:
            return
        new = self.designs.add(d.copy(self.d_unique((d.name + " copy")[:hd.DESIGN_NAME_MAX])))
        self.design_sel = new.name
        self.refresh_designer()
        self.update_state()

    def d_rename(self):
        d = self.design()
        if d is None or not self.d_editable() or d.demo:
            return
        others = [n for n in self.designs.names() + list(self.demo) if n != d.name]
        new = ask_text(self.root, "Rename design", f"A new name for '{d.name}'. Portals that use it follow the new name.", d.name,
                       lambda t: hd.design_name_problem(t, others))
        if not new or new == d.name:
            return
        old = d.name
        d.name = new
        for p in self.cfg.portals.values():          # every portal that used the old name follows (config.lua is written on save)
            if p.design == old:
                p.design = new
        self.design_sel = new
        for s in hd.SLOT_IDS:
            self.draw_card(s)
        self.refresh_designer()
        self.update_state()

    def d_delete(self):
        d = self.design()
        if d is None or not self.d_editable() or d.demo:
            return
        users = self.d_users(d.name)
        q = f"Delete the design '{d.name}'? This can't be undone once saved."
        if users:
            q += (f"\n\n{', '.join(users)} {'uses' if len(users) == 1 else 'use'} it; {'it' if len(users) == 1 else 'they'} will show "
                  "the Default Portal look instead.")
        if not ask(self.root, "Delete design", q, [("DELETE", 1), ("CANCEL", 0)]):
            return
        for p in self.cfg.portals.values():
            if p.design == d.name:
                p.design = hd.DEFAULT_DESIGN
        names = self.designs.names()
        i = names.index(d.name)
        self.designs.remove(d.name)
        names = self.designs.names()
        self.design_sel = names[min(i, len(names) - 1)] if names else None
        for s in users:
            self.draw_card(s)
        self.refresh_designer()
        self.refresh_inspector()
        self.update_state()

    def d_height_set(self, v):
        d = self.design()
        if self.guard or d is None or d.raw or d.demo:
            return
        d.height = v
        self.d_height_auto.set_enabled(True)
        if d.mhe_height is None:
            self.guard = True
            self.d_mhe.set(v)
            self.guard = False
        self.d_changed(refill=False)

    def d_height_reset(self):
        d = self.design()
        if d is None or d.raw or d.demo:
            return
        d.height = None
        self.d_changed()

    def d_mhe_toggle(self):
        d = self.design()
        if d is None or d.raw or d.demo:
            return
        d.mhe_height = None if d.mhe_height is not None else pv.design_height(d)
        self.d_changed()

    def d_mhe_set(self, v):
        d = self.design()
        if self.guard or d is None or d.raw or d.demo or d.mhe_height is None:
            return
        d.mhe_height = v
        self.d_changed(refill=False)

    def d_ring_items(self):
        """The RING list (LuciDin, 16 Nov): the game's portals, then the Geo series (one entry per shape; INTERIOR picks its type), then
        Special. A Geo entry's value is "Geo:<Shape>"."""
        items = [("Cascade", None, None)]
        items += [(label, "%g x %g m" % hd.ring_size(name), name) for name, label, _, _ in hd.GAME_RINGS]
        items += [(hd.TYPE_LABELS[n], "%g x %g m" % hd.TYPE_SIZE[n], n) for n in hd.GAME_PORTAL_TYPES]
        items.append(("Geo", None, None))
        items += [(f"Geo {slabel}", f"{w:g} x {h:g} m", "Geo:" + s) for s, slabel, w, h in hd.GEO_SHAPES]
        items.append(("Special", None, None))
        items += [(hd.TYPE_LABELS[n], "%g m across" % hd.TYPE_SIZE[n][0], n) for n in hd.SPECIAL_TYPES]
        return items

    def d_interior_items(self):
        return [("Interior", None, None)] + [(tlabel, what, t) for t, tlabel, what in hd.GEO_TYPES]

    def d_pick_interior(self, t):
        d = self.design()
        r = hd.parse_ring(d.ring) if d is not None else None
        if d is None or d.raw or d.demo or not r or r[0] != "geo" or not t:
            return
        self.d_pick_ring(f"{r[1]}_{t}")

    def d_pick_ring(self, ring):
        d = self.design()
        if d is None or d.raw or d.demo or not ring:
            return
        if ring.startswith("Geo:"):          # a Geo shape from the RING list: its current interior if it already is a Geo ring
            cur = hd.parse_ring(d.ring)
            ring = ring[4:] + "_" + (cur[2] if cur and cur[0] == "geo" else hd.GEO_DEFAULT_TYPE)
        old, new = hd.parse_ring(d.ring), hd.parse_ring(ring)
        same_shape = bool(d.size) and old is not None and new is not None and old[0] == new[0] == "geo" and old[1] == new[1]
        d.ring = ring
        if not same_shape:
            d.size = list(hd.ring_size(ring))       # another ring starts at its own size; another type of the same Geo shape keeps the size
        if not hd.ring_takes_scene(ring):
            d.scene = ""
        elif not d.scene:
            d.scene = hd.DEFAULT_SCENE              # a ring with a window starts on Facility offices (CRD-055)
        if not hd.ring_takes_colour(ring):
            d.tint_hex = ""                         # a ring that takes no colour (none since CRD-050)
        self.d_changed()

    def d_size_set(self, i, v):
        d = self.design()
        if self.guard or d is None or d.raw or d.demo or hd.parse_ring(d.ring) is None:
            return
        size = list(pv.ring_dims(d))
        size[i] = v
        if d.ring in hd.TYPE_SPHERES:
            size = [v, v]                           # a sphere is round: width and height together
        d.size = size
        self.d_changed(refill=False)

    def d_size_reset(self):
        d = self.design()
        if d is None or d.raw or d.demo or hd.parse_ring(d.ring) is None:
            return
        d.size = list(hd.ring_size(d.ring))
        self.d_changed()

    def d_pick_tint(self, hexv):
        d = self.design()
        if d is None or d.raw or d.demo or (hexv and not hd.ring_takes_colour(d.ring)):
            return
        d.tint_hex = hexv.upper()
        self.d_changed()

    def d_custom_tint(self):
        d = self.design()
        if d is None or d.raw or d.demo:
            return
        _, hexv = colorchooser.askcolor(color=d.tint_hex or None, parent=self.root, title="Base Color")
        if hexv:
            self.d_pick_tint(hexv)

    def d_scene_items(self):
        return [("Scene", None, None)] + [(label, name, name) for name, label in hd.SCENES]       # no "ring's own scene" (CRD-055)

    def d_pick_scene(self, scene):
        d = self.design()
        if d is None or d.raw or d.demo or not hd.ring_takes_scene(d.ring):
            return
        d.scene = scene
        self.d_changed()

    # ------------- previews
    def preview_names(self, d):
        """The still files that picture a design's ring in its colour, in the order tried (hubdata.ring_preview)."""
        return hd.ring_preview(d.ring, d.tint_hex)[0]

    def preview_file(self, d):
        for name in self.preview_names(d):
            for folder in PREVIEW_DIRS:
                path = os.path.join(folder, name)
                if os.path.isfile(path):
                    return path
        return None

    def d_still_resized(self):
        """The still box changed size (the window was resized): draw the still again at the new size."""
        c = self.d_still
        size = (c.winfo_width(), c.winfo_height())
        if size == self.d_still_size or min(size) < 20:
            return
        self.d_still_size = size
        d = self.design()
        if d is not None:
            self.draw_still(d)

    def still_box(self):
        c = self.d_still
        w, h = c.winfo_width(), c.winfo_height()
        if w < 20 or h < 20:                      # not drawn yet: the box's requested size
            w, h = int(c.cget("width")), int(c.cget("height"))
        return w, h

    def d_draw(self):
        d = self.design()
        if d is None:
            return
        self.draw_still(d)
        self.draw_scale(d)

    def draw_still(self, d):
        c = self.d_still
        c.delete("all")
        W, H = self.still_box()
        path = self.preview_file(d)
        names, what = hd.ring_preview(d.ring, d.tint_hex)
        img = None
        if path:
            key = (path, W, H)
            if key not in self.d_images:          # the game's own picture as it is (never tinted here, CRD-048), over black, filling the box
                self.d_images[key] = still_image(self.root, path, W - px(4), H - px(4), "", "#000000")    # (LuciDin's proof of concept, 16 Nov)
            img = self.d_images[key]
        if img is not None:
            c.create_image(W / 2, H / 2, image=img)
            colour = hd.preset_name(d.tint_hex)
            if what == "custom":
                note = f"{os.path.basename(path)}, {hd.CUSTOM_COLOUR_NOTE}"
            elif what == "preset" and os.path.basename(path) == names[0]:
                note = f"{os.path.basename(path)}, {colour}"
            elif what == "preset":
                note = f"{os.path.basename(path)}, ERR - No Documented colors for this portal type!"
            else:
                note = f"{os.path.basename(path)}, Monochrome"
            self.d_still_note.configure(text=note)
            return
        tint = self.card_tint(d.name)
        r, cy = px(40), H / 2 - px(8)
        c.create_oval(W / 2 - r * 0.7, cy - r, W / 2 + r * 0.7, cy + r, outline=tint, width=3)
        c.create_oval(W / 2 - r * 0.55, cy - r * 0.85, W / 2 + r * 0.55, cy + r * 0.85, outline=tint, dash=(3, 3))
        c.create_text(W / 2, H - px(10), text="ERR - No visual record of this portal type exists", fill=T["crt_dim"], font=font(9, True))
        names = self.preview_names(d)
        self.d_still_note.configure(text=("SUBERR - Search for " + " or ".join(names) + " in previews folder yielded no results" if names
                                              else "Choose a Portal Base Design"))

    def draw_scale(self, d):
        c = self.d_scale_cv
        c.delete("all")
        if hd.parse_ring(d.ring) is None:
            self.d_scale_txt.configure(text="ERR - No Portal Base loaded")
            return
        W, H = px(SCALE_W), px(SCALE_H)
        ext = pv.extent(d)
        lay = pv.layout(ext, hd.PLAYER_HEIGHT_CM, W, H, margin=px(14), top_room=px(40))
        s = lay.scale
        for m in range(0, 10):                                          # a line every metre
            y = lay.floor - m * s
            if y < px(20):
                break
            c.create_line(0, y, W, y, fill=T["crt_line"], dash=() if m == 0 else (2, 4))
            if m:
                c.create_text(W - px(4), y - px(1), text=f"{m} m", anchor="se", fill=T["crt_dim"], font=font(7))
        c.create_line(0, lay.floor, W, lay.floor, fill=T["crt_edge"], width=2)
        c.create_rectangle(lay.pad[0], lay.floor - max(2, s * 0.08), lay.pad[1], lay.floor, fill=T["crt_hi"], outline=T["crt_edge"])   # the pad
        x0, y0, x1, y1 = lay.portal
        tint = self.card_tint(d.name)
        if ext.shape == "rect":
            c.create_rectangle(x0, y0, x1, y1, outline=tint, width=2, tags="ring")
        elif ext.shape in ("arch", "gothic"):
            c.create_line(arch_points(x0, y0, x1, y1, ext.shape == "gothic"), fill=tint, width=2, tags="ring")
        else:
            c.create_oval(x0, y0, x1, y1, outline=tint, width=2, tags="ring")
        cx = (x0 + x1) / 2
        c.create_line(cx - px(5), (y0 + y1) / 2, cx + px(5), (y0 + y1) / 2, fill=T["crt_dim"])   # the centre (its height)
        feet, top, ph = lay.person
        key = ("scientist", int(ph))
        if key not in self.d_images:
            self.d_images[key] = scientist_image(self.root, ph, T["crt"])[0]
        if self.d_images[key] is not None:           # LuciDin's picture of the game's scientist, feet on the floor line, 1.92 m tall
            c.create_image(feet, lay.floor, image=self.d_images[key], anchor="s", tags="player")
        else:
            draw_scientist(c, feet, top, ph, T["crt_hi"], T["crt_fg"])
        c.create_text(px(6), px(6), text=f"Employee {hd.PLAYER_HEIGHT_CM / 100:.2f} m", anchor="nw", fill=T["crt_fg"], font=font(8))
        c.create_text(px(6), px(21), text=f"Portal {ext.width:.2f} x {ext.height:.2f} m", anchor="nw", fill=tint, font=font(8))   # under it: the column is narrow (CRD-048)
        self.d_scale_txt.configure(text=f"-=Portal Specs=-\nPortal Base: {'Geo ' if d.ring and hd.parse_ring(d.ring)[0] == 'geo' else ''}{hd.ring_label(d.ring).split(': ', 1)[-1]}\n"
                                        f"Portal Height (Center): {round(ext.centre * 100)} cm\nPortal Delta: {round(ext.bottom * 100)} cm\n\n"
                                        "NOTE: The Portal Pad is represented by the thin rectangle at the bottom of the preview area")

    # ------------- hub exits tab
    def mhe_rows(self):
        """(title, pad id) for every base-game world in the list, then any other world manual_exits.lua or mhe names."""
        rows = [(d[2], d[1]) for d in hd.DESTINATIONS]
        seen = {pad for _, pad in rows}
        for pad in sorted(set(self.mhe_spots) | self.cfg.mhe_off):
            if pad not in seen and not self.is_custom_world(pad):
                rows.append((hd.home_title(pad) or pad, pad))
                seen.add(pad)
        return rows

    def mhe_status(self, pad):
        """What the MHE of a world does now, in words."""
        if pad not in self.mhe_spots:
            return "ERR - M.H.E. not found!"
        if pad in self.cfg.mhe_off:
            return "M.H.E. OFF"
        portals = [self.portal(s) for s in hd.SLOT_IDS if self.portal(s) and self.portal(s).destination.strip() == pad]
        manual = [q.slot for q in portals if q.exits == "manual"]
        others = [q.slot for q in portals if q.exits != "manual"]
        if manual:
            return f"M.H.E. connects to {manual[0]}"
        if others:
            return f"Connects to {others[0]}"
        if hd.home_title(pad):
            return "Connects to Home World"
        return "ERR - No Hub Connection, using Failsafe Exit"

    def toggle_mhe(self, pad):
        if not self.cfg.mhe_editable:
            return
        if pad in self.cfg.mhe_off:
            self.cfg.mhe_off.discard(pad)
        elif pad in self.mhe_spots:
            self.cfg.mhe_off.add(pad)
        self.refresh_hub_exits()
        self.update_state()

    def refresh_hub_exits(self):
        notes = []
        if self.mhe_problem:
            notes.append(self.mhe_problem + ".")
        if not self.cfg.mhe_editable:
            notes.append("The mhe section of config.lua uses a layout this editor can't read, so it is left exactly as written. Edit it in config.lua.")
        self.mhe_note.pack_forget()
        if notes:
            self.mhe_note.configure(text="  ".join(notes))
            self.mhe_note.pack(fill="x", pady=(0, px(6)), before=self.mhe_list.master)
        host = self.mhe_list.inner
        for child in host.winfo_children():
            child.destroy()
        for title, pad in self.mhe_rows():
            recorded = pad in self.mhe_spots
            off = pad in self.cfg.mhe_off
            row = tk.Frame(host, bg=T["crt"], padx=px(8), pady=px(3))
            row.pack(fill="x")
            if recorded or off:
                on = recorded and not off
                sw = tk.Label(row, text=" ON " if on else " OFF ", width=5, font=font(9, True),
                              bg=T["accent"] if on else T["crt_hi"], fg=T["on_accent"] if on else T["crt_dim"],
                              cursor="hand2" if self.cfg.mhe_editable else "arrow")
                sw.bind("<Button-1>", lambda e, k=pad: self.toggle_mhe(k))
            else:
                sw = tk.Label(row, text=" -- ", width=5, font=font(9, True), bg=T["crt"], fg=T["line"])
            sw.pack(side="left", padx=(0, px(10)))
            name = tk.Label(row, text=title, bg=T["crt"], fg=T["crt_fg"] if recorded else T["crt_dim"], font=font(10), anchor="w", width=28)
            name.pack(side="left")
            shown_id = "REDACTED" if hd.is_dlc(pad) else pad    # Stone Garden's and Torii's IDs stay hidden (LuciDin, 30 Nov)
            tk.Label(row, text=shown_id, bg=T["crt"], fg=T["crt_dim"], font=font(9), anchor="w", width=24).pack(side="left")
            status = self.mhe_status(pad)
            col = T["crt_good"] if recorded and not off else T["crt_dim"]
            tk.Label(row, text=status, bg=T["crt"], fg=col, font=font(9), anchor="w").pack(side="left", fill="x", expand=True)
            for w in [row] + list(row.winfo_children()):
                self.mhe_list.bind_wheel(w)
        if self.mhe_failsafe:
            x, y, z, yaw = self.mhe_failsafe
            self.failsafe_note.configure(text=f"Failsafe Exit: recorded at {fmt_num(x)}, {fmt_num(y)}, {fmt_num(z)} facing {fmt_num(yaw)} (manual_exits.lua).")
        else:
            self.failsafe_note.configure(text="Failsafe Exit: not recorded in manual_exits.lua.")

    # ------------- custom worlds tab
    def world_rows(self):
        host = self.world_list.inner
        for child in host.winfo_children():
            child.destroy()
        problems = world_problems(self.cfg.worlds)
        for i, w in enumerate(self.cfg.worlds):
            hot = i == self.world_i
            bg = T["accent"] if hot else T["crt"]
            row = tk.Frame(host, bg=bg, cursor="hand2", padx=px(8), pady=px(4))
            row.pack(fill="x")
            err, warn = problems[i]
            col = T["crt_dim"] if w.raw else T["crt_bad"] if err else T["warn"] if warn else T["crt_good"]
            dot = tk.Label(row, text="●", bg=bg, fg=col, font=font(9))
            dot.pack(side="left", padx=(0, px(6)))
            txt = tk.Frame(row, bg=bg)
            txt.pack(side="left", fill="x", expand=True)
            sub = "kept as written" if w.raw else w.level.rsplit("/", 1)[-1] if w.level else "not finished"
            a = tk.Label(txt, text=w.id or "(new world)", bg=bg, fg=T["on_accent"] if hot else T["crt_fg"], font=font(10), anchor="w")
            b = tk.Label(txt, text=sub, bg=bg, fg=T["on_accent"] if hot else T["crt_dim"], font=font(8), anchor="w")
            a.pack(fill="x")
            b.pack(fill="x")
            for widget in (row, dot, txt, a, b):
                widget.bind("<Button-1>", lambda e, k=i: self.pick_world(k))
                self.world_list.bind_wheel(widget)

    def pick_world(self, i):
        self.commit_focus()
        self.world_i = i
        self.refresh_worlds()

    def current_world(self):
        return self.cfg.worlds[self.world_i] if 0 <= self.world_i < len(self.cfg.worlds) else None

    def refresh_worlds(self):
        n = len(self.cfg.worlds)
        self.tab_btns["worlds"].configure(text=f"CUSTOM WORLDS  {n}" if self.cfg.worlds_editable else "CUSTOM WORLDS  (view)")
        if not self.cfg.worlds_editable:
            self.worlds_main.pack_forget()
            self.worlds_locked.pack(fill="x")
            return
        self.world_rows()
        w = self.current_world()
        self.del_btn.set_enabled(w is not None)
        if w is None:
            self.world_form.pack_forget()
            self.w_empty.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
            return
        self.w_empty.pack_forget()
        self.world_form.pack(side="left", fill="both", expand=True, padx=(px(12), 0))
        self.guard = True
        self.w_vars["id"].set(w.id)
        self.w_vars["asset"].set(w.asset)
        self.w_vars["cls"].set(w.cls)
        self.w_vars["level"].set(w.level)
        for k in range(3):
            self.w_nums[k].var.set(fmt_num(w.origin[k]))
        for k in range(4):
            self.w_nums[3 + k].var.set("" if w.arrive is None else fmt_num(w.arrive[k]))
        for c in self.w_inputs:
            c.set_enabled(not w.raw)
        self.suggest.set_enabled(not w.raw)
        self.guard = False
        self.w_extras.configure(text=("Also set in config.lua, kept as written: " + ", ".join(w.extras)) if w.extras else "")
        self.world_message()

    def world_message(self):
        w = self.current_world()
        if w is None:
            return
        err, warn = world_problems(self.cfg.worlds)[self.world_i]
        if w.raw:
            self.w_msg.configure(fg=T["dim"], text="This entry uses a layout the editor can't read. It is kept exactly as written; edit it in config.lua.")
        elif err:
            self.w_msg.configure(fg=T["bad"], text=err[0])
        elif warn:
            self.w_msg.configure(fg=T["warn"], text=warn[0])
        else:
            self.w_msg.configure(fg=T["good"], text="Looks good.")

    def read_world_form(self):
        w = self.current_world()
        if w is None or w.raw:
            return
        w.id = self.w_vars["id"].get().strip()
        w.asset = self.w_vars["asset"].get().strip()
        w.cls = self.w_vars["cls"].get().strip()
        w.level = self.w_vars["level"].get().strip()
        w.bad = ""
        texts = [n.var.get().strip() for n in self.w_nums]
        try:
            origin = [float(t) for t in texts[:3]]
            if any(texts[3:]):
                arrive = [float(t or 0) for t in texts[3:]]
            else:
                arrive = None
            w.origin, w.arrive = origin, arrive
        except ValueError:
            w.bad = "Origin and arrival values must be numbers."

    def world_edited(self):
        if self.guard:
            return
        self.read_world_form()
        self.world_rows()
        self.world_message()
        self.update_state()

    def class_edited(self):
        if not self.guard and self.current_world():
            self.current_world().class_auto = False
        self.world_edited()

    def asset_edited(self):
        """Typing the Blueprint's path fills in its class (name + _C) until the class is edited by hand."""
        w = self.current_world()
        if self.guard or w is None:
            return
        self.world_edited()
        if not w.cls or w.class_auto:
            seg = w.asset.rsplit("/", 1)[-1]
            self.guard = True
            self.w_vars["cls"].set(seg + "_C" if seg else "")
            self.guard = False
            w.class_auto = bool(seg)
            self.world_edited()

    def suggest_origin(self):
        w = self.current_world()
        if w is None:
            return
        o = next_origin(self.cfg.worlds, w)
        self.guard = True
        for k in range(3):
            self.w_nums[k].var.set(fmt_num(o[k]))
        self.guard = False
        self.world_edited()

    def add_world(self):
        n, new = 1, "myworld_start"
        ids = {w.id.lower() for w in self.cfg.worlds}
        while new in ids:
            n += 1
            new = f"myworld{n}_start"
        self.cfg.worlds.append(World(id=new, origin=next_origin(self.cfg.worlds), class_auto=True))
        self.world_i = len(self.cfg.worlds) - 1
        self.refresh_worlds()
        self.update_state()
        self.w_id.entry.focus_set()
        self.w_id.entry.selection_range(0, "end")

    def remove_world(self):
        w = self.current_world()
        if w is None:
            return
        users = [p.slot for p in self.cfg.portals.values() if p.enabled and p.destination == w.id]
        q = f"Remove the world '{w.id}'?"
        if users:
            q += f"\n\nPortal {', '.join(users)} still leads to it. That portal will have nothing to load until you pick another destination."
        if ask(self.root, "Remove world", q, [("REMOVE", 1), ("CANCEL", 0)]):
            self.cfg.worlds.pop(self.world_i)
            self.world_i = min(self.world_i, len(self.cfg.worlds) - 1)
            self.refresh_worlds()
            self.update_state()

    # ------------- volume
    def set_hum_mode(self, mode):
        self.cfg.hum_mode = mode
        self.hum_seg.set(mode)
        numeric = mode in self.hum_vals
        self.hum_step.pack_forget()
        self.hum_unit.pack_forget()
        if numeric:
            self.hum_step.pack(side="left", padx=(px(10), 0), after=self.hum_seg)
            self.hum_unit.pack(side="left", padx=(px(4), 0), after=self.hum_step)
            self.hum_step.set(self.hum_vals[mode])
        self.hum_hint.configure(text={"dynamic": "Each portal added lowers the volume by an equal amount based\non the amount here (won't go lower than this amount)",
                                      "manual": "Standardize the Portal Hub Ambience to this amount",
                                      "default": "Default sound levels (WARNING: A \"full\" Hub\ncan get quite loud!)"}[mode])
        self.update_state()

    def hum_changed(self, v):
        mode = self.cfg.hum_mode
        if mode in self.hum_vals:
            self.hum_vals[mode] = int(round(v))
            self.cfg.hum_floor, self.cfg.hum_manual = self.hum_vals["dynamic"], self.hum_vals["manual"]
            self.update_state()

    # ------------- state
    def changed(self, slot, inspector=False):
        self.draw_card(slot)
        if inspector:
            self.refresh_inspector()
        self.update_state()

    def problems(self):
        out = []
        by_kind = {}
        for slot in hd.SLOT_IDS:
            p = self.portal(slot)
            if p and self.dest_problem(p):
                by_kind.setdefault(self.dest_problem(p), []).append(slot)
        for why, slots in by_kind.items():
            if why.startswith("no"):
                out.append(f"ERR - {', '.join(slots)} enabled with no valid Destination/Pad ID. Please enter a valid Pad ID!")
            else:
                out.append(f"ERR - {', '.join(slots)} {'links' if len(slots) == 1 else 'link'} to a Restricted Area. Insufficient Clearance, "
                           "please choose another Destination")
        problems = world_problems(self.cfg.worlds)
        bad = [w.id or "(new world)" for w, (err, _) in zip(self.cfg.worlds, problems) if err]
        if bad:
            out.append(f"Custom worlds need fixing: {', '.join(bad)}.")
        return out

    def save_blocked(self):
        """Why saving is refused by the install check, or ''. Only when the hub's files are missing; a hub switched off in
        mods.txt or an old UE4SS is a warning only (the config can be edited while the player fixes that)."""
        if self.gate and self.install is not None and not self.install.hub_installed:
            return "ERR - Portal Hub Assignment Tool master mod not found! Please install first!"
        return ""

    def dlc_note(self):
        """A warning for portals that lead into a DLC area (CRD-033): the hub opens them only where the session owns that DLC (the game's
        own check, in game); the editor can't know that, so it allows them and says so."""
        slots = [s for s in hd.SLOT_IDS if self.portal(s) and hd.is_dlc(self.portal(s).destination)]
        if not slots:
            return ""
        return (f"{', '.join(slots)} {'leads' if len(slots) == 1 else 'lead'} to a DLC/Restricted Area. Portal Hub Operator (Host) must have "
                "DLC properly downloaded in order to use these areas.")

    def designs_dirty(self):
        return not self.designs_problem and self.designs.is_dirty()

    def is_dirty(self):
        return self.cfg.is_dirty() or self.designs_dirty()

    def update_state(self):
        probs = self.problems()
        blocked = self.save_blocked()
        self.save_btn.set_enabled(not probs and not blocked)
        dirty = self.is_dirty() if not probs else True
        note = self.dlc_note()
        if blocked:
            self.status.configure(fg=T["status_bad"], text="Can't save: " + blocked)
        elif probs:
            self.status.configure(fg=T["status_bad"], text="Can't save yet: " + "  ".join(probs))
        elif dirty:
            self.saved_note = ""
            self.status.configure(fg=T["warn"] if note else T["fg"], text="Unsaved changes." + (" " + note if note else ""))
        elif self.saved_note:
            self.status.configure(fg=T["status_good"], text=self.saved_note)
        else:
            self.status.configure(fg=T["fg"], text="No changes.")

    def refresh_all(self):
        self.path_label.configure(text=self.short_path())
        self.install_bar.show(self.install)
        for slot in hd.SLOT_IDS:
            self.draw_card(slot)
        self.refresh_inspector()
        self.refresh_designer()
        self.refresh_hub_exits()
        self.refresh_worlds()
        self.refresh_profiles()
        self.set_hum_mode(self.cfg.hum_mode)

    def short_path(self):
        p = self.path
        return p if len(p) < 60 else "..." + p[-57:]

    def show_tab(self, key):
        self.commit_focus()
        self.tab = key
        for k, w in self.tab_btns.items():
            on = k == key
            w.configure(bg=T["chassis"] if on else T["bg"], fg=T["fg"] if on else T["dim"])
        self.room.pack_forget()
        self.designer_page.pack_forget()
        self.exits_page.pack_forget()
        self.worlds_page.pack_forget()
        self.profiles_page.pack_forget()
        {"room": self.room, "designer": self.designer_page, "exits": self.exits_page, "worlds": self.worlds_page,
         "profiles": self.profiles_page}[key].pack(fill="both", expand=True)
        if key == "room":
            self.refresh_inspector()
        elif key == "designer":
            self.refresh_designer()
        elif key == "exits":
            self.refresh_hub_exits()
        elif key == "profiles":
            self.refresh_profiles()

    # ------------- file actions
    # ------------- install check
    def recheck(self, game=None):
        """Check the install again: the given game folder, else the one checked last, then the usual places."""
        self.install = check_game(game, self.install.game if self.install else None, None if self.gate else self.path)
        new = self.install.config_path
        if self.gate and new and os.path.normcase(os.path.abspath(new)) != os.path.normcase(os.path.abspath(self.path)):
            # the installed hub's config is another file than the one open (another game folder was picked): edit that one
            if not self.is_dirty() or ask(self.root, APP, f"Switch to the Portal Hub config in that game folder?\n\n{new}\n\n"
                                                              "Your unsaved changes here are dropped.", [("SWITCH", 1), ("STAY", 0)]):
                self.path = new
                self.do_reload()
                return
        self.install_bar.show(self.install)
        self.update_state()

    def pick_game(self):
        game = pick_game_folder(self.root)
        if game:
            self.recheck(game)

    def save(self):
        if not self.save_btn.enabled or self.save_blocked():
            return
        self.commit_focus()
        if self.cfg.changed_on_disk():
            choice = ask(self.root, "config.lua changed", "config.lua was changed by something else since it was loaded.\n\n"
                                                          "Reload loads the config as written, or you can Overwrite to the current config.",
                         [("RELOAD", "reload"), ("OVERWRITE", "write"), ("CANCEL", None)])
            if choice is None:
                return
            if choice == "reload":
                self.do_reload()
                return
        if self.designs_dirty() and self.designs.changed_on_disk():
            choice = ask(self.root, "designs.lua changed", "designs.lua was changed by something else since it was loaded.\n\n"
                                                            "Reload loads the config as written, or you can Overwrite to the current config.",
                         [("RELOAD", "reload"), ("OVERWRITE", "write"), ("CANCEL", None)])
            if choice is None:
                return
            if choice == "reload":
                self.do_reload()
                return
        for p in self.cfg.portals.values():
            if p.enabled and not p.name.strip():
                p.name = self.world_title(p.destination.strip())
            if p.enabled:
                p.destination = p.destination.strip()
        n = sum(p.enabled for p in self.cfg.portals.values())
        w = len(self.cfg.worlds)
        k = len(self.designs.names())
        try:
            wrote_designs = self.designs_dirty()
            if wrote_designs:
                self.designs.save()              # first: the portals saved next may name a new or renamed design
            self.cfg.save()
            self.do_reload()
            self.saved_note = (f"Saved {n} portal(s)" + (f", {w} custom world(s)" if w else "") + (f" and {k} design(s) (designs.lua)" if wrote_designs else "")
                               + ". Restart the game to apply or use the \"Restart All Mods\" option in the UE4SS GUI Console (must be "
                                 "enabled via ue4ss ini)")
            self.update_state()
        except (OSError, LuaError) as err:
            self.status.configure(fg=T["status_bad"], text=f"Could not save: {err}")

    def do_reload(self):
        sel, world = self.sel, self.world_i
        self.load()
        self.sel = sel
        if 0 <= world < len(self.cfg.worlds):
            self.world_i = world
        self.saved_note = ""
        self.refresh_all()
        self.update_state()

    def reload(self):
        if self.is_dirty() and not ask(self.root, "Reload", "Drop your unsaved changes and read config.lua and designs.lua again?", [("RELOAD", 1), ("CANCEL", 0)]):
            return
        self.do_reload()

    def open_folder(self):
        subprocess.Popen(["explorer.exe", "/select,", os.path.normpath(self.path)])

    def choose_file(self):
        picked = pick_config(self.root)
        if picked:
            try:
                HubConfig(picked)
            except (LuaError, UnicodeDecodeError) as err:
                ask(self.root, APP, f"That file can't be read as a Portal Hub config:\n\n{err}", [("OK", 1)])
                return
            self.path = picked
            remember_config(picked)
            self.do_reload()

    def on_close(self):
        if self.is_dirty():
            choice = ask(self.root, APP, "Save your changes to config.lua?", [("SAVE", "save"), ("DON'T SAVE", "drop"), ("CANCEL", None)])
            if choice is None:
                return
            if choice == "save":
                if not self.save_btn.enabled:
                    return
                self.save()
        self.root.destroy()


class Gate:
    """Shown instead of the editor while the hub isn't installed: what is missing, what to do, RE-CHECK, PICK GAME FOLDER.
    Nothing is read or written here; once a check finds the hub, on_ready(report) builds the editor."""

    def __init__(self, root, report, on_ready):
        self.root, self.report, self.on_ready = root, report, on_ready
        self.frame = tk.Frame(root, bg=T["bg"])
        self.frame.pack(fill="both", expand=True)
        App.stripe(None, self.frame).pack(fill="x")
        head = tk.Frame(self.frame, bg=T["head"], padx=px(18), pady=px(10))
        head.pack(fill="x")
        tk.Label(head, text="PORTAL HUB", bg=T["head"], fg=T["head_fg"], font=font(20, True)).pack(side="left")
        tk.Label(head, text="   CORDONA CORPORATIONS  //  install check", bg=T["head"], fg=T["head_dim"], font=font(10)).pack(side="left", pady=(px(8), 0))
        body = tk.Frame(self.frame, bg=T["chassis"], padx=px(24), pady=px(20))
        body.pack(fill="both", expand=True, padx=px(16), pady=(px(8), px(16)))
        self.mark = tk.Label(body, bg=T["chassis"], font=font(16, True), anchor="w")
        self.mark.pack(fill="x")
        self.headline = LinkText(body, bg=T["chassis"], font=font(11, True))
        self.headline.pack(fill="x", pady=(px(8), 0))
        self.steps = tk.Label(body, bg=T["chassis"], fg=T["fg"], font=font(10), anchor="w", justify="left")
        self.steps.pack(fill="x", pady=(px(10), 0))
        self.where = tk.Label(body, bg=T["chassis"], fg=T["dim"], font=font(9), anchor="w", justify="left")
        self.where.pack(fill="x", pady=(px(14), 0))
        tk.Label(body, text="This tool only reads the game folder; it never installs, downloads or changes UE4SS or mod files.",
                 bg=T["chassis"], fg=T["dim"], font=font(9), anchor="w").pack(fill="x", pady=(px(4), 0))
        row = tk.Frame(body, bg=T["chassis"])
        row.pack(fill="x", pady=(px(18), 0))
        Btn(row, "RE-CHECK", self.recheck, primary=True).pack(side="left")
        Btn(row, "PICK GAME FOLDER", self.pick).pack(side="left", padx=px(8))
        Btn(row, "QUIT", root.destroy).pack(side="right")
        # the download pages open in the player's browser only on a click; the tool itself never downloads anything
        if ic.PORTAL_HUB_NEXUS_URL:
            Btn(row, "PORTAL HUB PAGE", lambda: open_page(ic.PORTAL_HUB_NEXUS_URL)).pack(side="right", padx=px(8))
        Btn(row, "UE4SS PAGE", lambda: open_page(ic.UE4SS_NEXUS_URL)).pack(side="right", padx=(px(8), 0))
        body.bind("<Configure>", lambda e: [w.configure(wraplength=e.width - px(50)) for w in (self.steps, self.where)])
        self.show()

    def show(self):
        r = self.report
        colour = T[INSTALL_COLOURS[r.state]]
        self.mark.configure(text=INSTALL_MARKS[r.state], fg=colour)
        self.headline.show(r.headline, colour, r.links)
        self.steps.configure(text="\n".join(f"{i}. {t}" for i, t in enumerate(r.todo, 1)))
        lines = [f"Game folder: {r.game}" if r.game else "Game folder: not found (looked in the Steam libraries)."]
        if r.ue4ss:
            lines.append(f"UE4SS: {r.ue4ss['text']} in {r.ue4ss_dir}")
        if r.hub_dir:
            lines.append(f"PortalHub: {r.hub_dir}")
        self.where.configure(text="\n".join(lines))

    def recheck(self, game=None):
        self.report = check_game(game, self.report.game)
        if self.report.hub_installed:
            self.frame.destroy()
            self.on_ready(self.report)
        else:
            self.show()

    def pick(self):
        game = pick_game_folder(self.root)
        if game:
            self.recheck(game)


def open_page(url):
    import webbrowser
    webbrowser.open(url)


def pick_config(parent):
    return filedialog.askopenfilename(parent=parent, title="Find the Portal Hub mod's config.lua (Mods\\PortalHub\\Scripts\\config.lua)",
                                      filetypes=[("config.lua", "config.lua"), ("Lua files", "*.lua")]) or None


def screenshots(root, app, base):
    from PIL import ImageGrab
    stem = base[:-4] if base.endswith(".png") else base

    def grab(win, name):
        win.update()
        root.after(300, root.quit)
        root.mainloop()
        win.update()
        x, y, w, h = win.winfo_rootx(), win.winfo_rooty(), win.winfo_width(), win.winfo_height()
        ImageGrab.grab((x, y, x + w, y + h), all_screens=True).save(stem + name)

    root.attributes("-topmost", True)
    app.select("A-4")
    app.pick_dest("train_start")
    app.pick_exit("manual")
    app.refresh_inspector()
    app.update_state()
    grab(root, ".png")
    app.dest.open()
    root.update()
    app.dest.popup.canvas.yview_moveto(1)
    pop = app.dest.popup.win
    pop.attributes("-topmost", True)
    grab(pop, "_dropdown.png")
    pop.destroy()
    d = EffectsDialog(root, app, hd.design_path("Niagara_Portal_SnowFlurry"), "SnowFlurry")
    d.present(wait=False)
    d.attributes("-topmost", True)
    grab(d, "_effects.png")
    d.destroy()
    app.show_tab("designer")
    grab(root, "_designer.png")
    app.show_tab("exits")
    grab(root, "_exits.png")
    app.show_tab("worlds")
    grab(root, "_worlds.png")
    app.show_tab("profiles")
    grab(root, "_profiles.png")
    root.destroy()


def main():
    global S
    ap = argparse.ArgumentParser(description=APP)
    ap.add_argument("--config")
    ap.add_argument("--game")
    ap.add_argument("--roundtrip")
    ap.add_argument("--screenshot")
    args = ap.parse_args()

    if args.roundtrip:
        path = args.config or find_config()
        HubConfig(path).save(args.roundtrip)
        return

    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass
    root = tk.Tk()
    root.withdraw()
    root.title(APP)
    S = root.winfo_fpixels("1i") / 96.0
    fit = fit_scale(S, *work_area(root))
    if fit < S:                     # too big for this screen at this scaling: the layout and its fonts shrink together
        root.tk.call("tk", "scaling", float(root.tk.call("tk", "scaling")) * fit / S)
        S = fit
    # The install check comes first. Without --config the editor opens only on an installed hub's own config.lua;
    # with --config (testing) the check is shown but doesn't stop saving.
    report = check_game(args.game, args.config)

    def open_editor(rep):
        path = args.config or rep.config_path
        if not args.config and not args.screenshot:
            remember_config(path)
        try:
            app = App(root, path, install=rep, gate=not args.config)
        except (LuaError, UnicodeDecodeError) as err:
            root.deiconify()
            ask(root, APP, f"config.lua can't be read, so nothing was changed:\n\n{path}\n\n{err}", [("OK", 1)])
            root.destroy()
            return None
        root.geometry(f"{px(WINDOW_W)}x{px(WINDOW_H)}")
        root.resizable(False, False)            # locked: no resize, no maximize (LuciDin, 16 Nov)
        root.protocol("WM_DELETE_WINDOW", app.on_close)
        return app

    window_icon(root)
    if args.config or report.hub_installed:
        app = open_editor(report)
        if app is None:
            return
    else:
        app = None
        root.geometry(f"{px(900)}x{px(520)}")
        Gate(root, report, open_editor)
    root.deiconify()
    dark_title_bar(root)
    root.update()
    if args.screenshot:
        if app:
            screenshots(root, app, args.screenshot)
        else:
            from PIL import ImageGrab
            root.attributes("-topmost", True)
            root.after(300, root.quit)
            root.mainloop()
            x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
            ImageGrab.grab((x, y, x + w, y + h), all_screens=True).save(args.screenshot)
            root.destroy()
        return
    root.mainloop()


if __name__ == "__main__":
    main()
