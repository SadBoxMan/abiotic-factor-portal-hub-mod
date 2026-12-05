"""The game's own portals on the locked slots (LuciDin, 5 Dec): the Cabin (B-3) is a HOME PORTAL; Stone Garden (A-1) and Torii (A-2) read
[REDACTED], on the PORTAL HUB tab's tiles and in the PROFILES preview. The real editor, window hidden.
Run:  python tools\\PortalHubConfig\\tests\\test_locked_slots.py
"""
import os
import shutil
import sys
import tempfile
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import PortalHubConfig as gui  # noqa: E402
import hubdata as hd  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
checks = fails = 0


def check(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print("FAIL:", what)


def card_texts(app, slot):
    c = app.cards[slot]
    return [c.itemcget(i, "text") for i in c.find_all() if c.type(i) == "text"]


check(sorted(hd.LOCKED_SLOTS) == ["A-1", "A-2", "B-3"], "the locked slots are A-1, A-2 and B-3")
check(gui.locked_note("B-3") == "Home Portal" and gui.locked_note("A-1") == gui.locked_note("A-2") == "[REDACTED]",
      "the note: Home Portal for the Cabin, [REDACTED] for Stone Garden and Torii")
gui.DEMO_HIDDEN_FILE = os.path.join(tempfile.mkdtemp(prefix="crd053-locked-"), "demo-designs-hidden.txt")
with tempfile.TemporaryDirectory() as d:
    scripts = os.path.join(d, "AbioticFactor", "Binaries", "Win64", "ue4ss", "Mods", "PortalHub", "Scripts")
    os.makedirs(scripts)
    shutil.copy(os.path.join(REPO, "mod", "PortalHub", "Scripts", "config.example.lua"), os.path.join(scripts, "config.example.lua"))
    root = tk.Tk()
    root.withdraw()
    app = gui.App(root, os.path.join(scripts, "config.lua"))
    root.update()
    b3, a1, a2 = card_texts(app, "B-3"), card_texts(app, "A-1"), card_texts(app, "A-2")
    check("Cabin" in b3 and "HOME PORTAL" in b3 and "[REDACTED]" not in b3, "B-3's tile: Cabin, HOME PORTAL")
    check("Stone Garden" in a1 and "[REDACTED]" in a1 and "HOME PORTAL" not in a1, "A-1's tile: Stone Garden, [REDACTED]")
    check("Torii" in a2 and "[REDACTED]" in a2 and "HOME PORTAL" not in a2, "A-2's tile: Torii, [REDACTED]")
    app.show_tab("profiles")
    root.update()
    cells = {s: [w.cget("text") for w in labs] for s, (_, labs) in app.pr_cells.items()}
    check(cells["B-3"][2] == "Home Portal" and cells["A-1"][2] == cells["A-2"][2] == "[REDACTED]", "the PROFILES preview says the same")
    root.destroy()

print(f"{checks} checks, {checks - fails} passed, {fails} failed")
sys.exit(1 if fails else 0)
