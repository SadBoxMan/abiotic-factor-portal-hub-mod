"""The author's demo designs in the config tool (CRD-053): Mods\\PortalHub\\Presets\\demo-designs.lua, the file the hub reads beside the
player's designs.lua. The tool lists them in every look list (after the player's own) and in the Designer under DEMO DESIGNS, read only
(DUPE makes an own copy; no edit, rename or delete), never flags them as missing (slot look, PROFILES preview of P3), lets a design of the
player's own with the same name hide the demo one (as the hub does), and never writes demo-designs.lua. The Designer's DEMO DESIGNS
switch hides them from the lists (a tool setting; LuciDin, 1 Dec). The real editor, window hidden.
Run:  python tools\\PortalHubConfig\\tests\\test_demo_designs.py
"""
import os
import re
import shutil
import sys
import tempfile
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import PortalHubConfig as gui  # noqa: E402
import profiles as pf  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
PRESETS = os.path.join(REPO, "tools", "PortalHubConfig", "presets")
DEMO_SRC = os.path.join(PRESETS, "demo-designs.lua")
P3 = os.path.join(PRESETS, "pack3-custom-portal-demo.lua")
checks = fails = 0


def check(cond, what):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print("FAIL:", what)


def rb(path):
    with open(path, "rb") as f:
        return f.read()


def game(d, demo=True, config=None, designs=None):
    """A mock install: Scripts (config.lua, designs.lua) and Presets (demo-designs.lua). Returns config.lua's path."""
    hub = os.path.join(d, "AbioticFactor", "Binaries", "Win64", "ue4ss", "Mods", "PortalHub")
    os.makedirs(os.path.join(hub, "Scripts"))
    os.makedirs(os.path.join(hub, "Presets"))
    if demo:
        shutil.copy(DEMO_SRC, os.path.join(hub, "Presets", "demo-designs.lua"))
    cl = os.path.join(hub, "Scripts", "config.lua")
    if config:
        shutil.copy(config, cl)
    if designs is not None:
        with open(os.path.join(hub, "Scripts", "designs.lua"), "wb") as f:
            f.write(designs.encode("utf-8"))
    return cl


DEMO_NAMES = re.findall(r'^    \["([^"]+)"\] = \{', open(DEMO_SRC, encoding="utf-8").read(), re.M)
check(len(DEMO_NAMES) == 9, "the repo's demo-designs.lua has the nine demo designs")
MALL_BLOCK = open(DEMO_SRC, encoding="utf-8").read().split('["DEMO: Mall Door"] = {', 1)[-1].split("\n    },", 1)[0]
check('scene = "TC_Portal_Warehouse",' in MALL_BLOCK,
      "DEMO: Mall Door names its Mall scene, so it keeps the Mall now new designs start on Facility offices (CRD-055, LuciDin 1 Dec)")
answers = []
HIDE_DIR = tempfile.mkdtemp(prefix="crd053-hide-")
gui.DEMO_HIDDEN_FILE = os.path.join(HIDE_DIR, "PortalHubConfig", "demo-designs-hidden.txt")     # never the player's own setting
gui.ask = lambda *a, **k: answers.pop(0)
gui.ask_text = lambda parent, title, msg, initial, chk: None

# 1. P3 as config.lua, the demo file in Presets, no designs.lua of the player's
with tempfile.TemporaryDirectory() as d:
    cl = game(d, config=P3)
    demo_path = os.path.join(os.path.dirname(os.path.dirname(cl)), "Presets", "demo-designs.lua")
    demo_bytes = rb(demo_path)
    root = tk.Tk()
    root.withdraw()
    app = gui.App(root, cl)
    check(sorted(app.demo) == sorted(DEMO_NAMES) and app.demo_problem == "", "the tool reads the nine demo designs from Presets")
    check(all(app.any_design(n) is not None and app.any_design(n).demo for n in DEMO_NAMES), "any_design finds each demo design")
    p = app.portal("C-2")
    check(p is not None and p.design == "DEMO: Rift" and app.is_saved_design(p.design), "P3's C-2 uses DEMO: Rift, known to the tool")
    check(app.look_label("DEMO: Rift") == "DEMO: Rift   (demo design)", "the look label marks a demo design")
    check(app.look_label("Nowhere") .endswith("(ERR - design not found!)"), "a name in neither file is still flagged")
    app.select("C-2")
    root.update()
    labels = [it[0] for it in app.look_items()]
    check("Demo Designs" in labels and labels.index("Demo Designs") > labels.index("Custom Designs")
          and all(n in labels for n in DEMO_NAMES), "the look list has the demo designs under their own heading, after the player's")
    check(not any("not found" in str(it[1] or "") for it in app.look_items()), "no look-list entry is flagged missing")
    # PROFILES: P3's preview has no missing-design warning
    app.show_tab("profiles")
    q3 = next(x for x in pf.quick_presets() if x.path.endswith("pack3-custom-portal-demo.lua"))
    app.pick_profile(q3.path)
    root.update()
    check(app.pr_warn.cget("text") == "", "the PROFILES preview of P3 flags no design as missing")
    cells = {s: labs[2].cget("text") for s, (_, labs) in app.pr_cells.items()}
    check("DEMO: Rift" in cells["C-2"], "the preview shows the demo design's name")
    # the Designer: DEMO DESIGNS, read only, DUPE only
    app.show_tab("designer")
    app.d_pick("DEMO: Geo Door")
    root.update()
    d = app.design()
    check(d is not None and d.demo and d.name == "DEMO: Geo Door", "a demo design can be picked in the Designer")
    rows = [w.cget("text") for w in app.d_list.inner.winfo_children() if isinstance(w, tk.Label)]
    check("DEMO DESIGNS" in rows, "the Designer list has a DEMO DESIGNS heading")
    check(app.d_dup_btn.enabled and not app.d_ren_btn.enabled and not app.d_del_btn.enabled, "a demo design: DUPE on, RENAME and DELETE off")
    check(not app.d_ring.enabled, "a demo design's settings are greyed out")
    check("Demo design" in app.d_info_tip.text and "DUPE" in app.d_info_tip.text, "its note says it comes with Portal Hub and how to copy it")
    tint = d.tint_hex
    app.d_pick_tint("#2EE65C")
    app.d_height_set(200)
    app.d_size_reset()
    app.d_rename()
    app.d_delete()
    check(d.tint_hex == tint and d.height is None and "DEMO: Geo Door" in app.demo, "no edit, rename or delete reaches a demo design")
    check(not app.designs.is_dirty(), "nothing to save after trying to edit a demo design")
    app.d_duplicate()
    mine = app.design()
    check(mine is not None and not mine.demo and mine.name == "DEMO: Geo Door copy" and app.designs.get(mine.name) is mine,
          "DUPE makes an own copy in designs.lua")
    check(mine.ring == "Door_Con" and mine.tint_hex == d.tint_hex, "the copy has the demo design's settings")
    check(app.d_ren_btn.enabled and app.d_ring.enabled, "the copy can be edited")
    # save: only designs.lua (with the copy); the demo file is untouched
    app.save()
    dl = os.path.join(os.path.dirname(cl), "designs.lua")
    saved = open(dl, encoding="utf-8").read()
    check('["DEMO: Geo Door copy"]' in saved and '["DEMO: Rift"]' not in saved, "saving writes the copy, never a demo design, to designs.lua")
    check(rb(demo_path) == demo_bytes, "demo-designs.lua is never written")
    root.destroy()

# 2. a design of the player's own with a demo design's name hides that demo design (as in the hub)
with tempfile.TemporaryDirectory() as d:
    cl = game(d, config=P3, designs='return {\n    ["DEMO: Rift"] = {\n        ring = "Round_Pri",\n    },\n}\n')
    root = tk.Tk()
    root.withdraw()
    app = gui.App(root, cl)
    check("DEMO: Rift" not in app.demo and len(app.demo) == 8, "the player's own DEMO: Rift hides the demo one")
    check(app.any_design("DEMO: Rift").ring == "Round_Pri" and app.look_label("DEMO: Rift") == "DEMO: Rift", "the player's own is used and shown")
    root.destroy()

# 3. no demo file (an older package): no demo designs, P3's names are flagged as before
with tempfile.TemporaryDirectory() as d:
    cl = game(d, demo=False, config=P3)
    root = tk.Tk()
    root.withdraw()
    app = gui.App(root, cl)
    check(app.demo == {} and app.demo_problem == "", "no demo file: no demo designs, no problem shown")
    check(app.look_label("DEMO: Rift").endswith("(ERR - design not found!)"), "no demo file: a demo name is flagged missing")
    labels = [it[0] for it in app.look_items()]
    check("Demo Designs" not in labels, "no demo file: no Demo Designs heading")
    root.destroy()

# 4. the DEMO DESIGNS switch (LuciDin, 1 Dec: "Tool can hide them"): a tool setting; the hub still draws them
with tempfile.TemporaryDirectory() as d:
    cl = game(d, config=P3)
    demo_path = os.path.join(os.path.dirname(os.path.dirname(cl)), "Presets", "demo-designs.lua")
    demo_bytes = rb(demo_path)
    cfg_bytes = rb(cl)
    root = tk.Tk()
    root.withdraw()
    app = gui.App(root, cl)
    app.show_tab("designer")
    root.update()
    check(app.d_demo_btn.enabled and app.d_demo_btn.cget("text") == "DEMO DESIGNS: SHOWN", "the switch is on the Designer, demo designs shown")
    app.d_pick("DEMO: Rift")
    app.d_toggle_demo()
    root.update()
    rows = [w.cget("text") for w in app.d_list.inner.winfo_children() if isinstance(w, tk.Label)]
    check(app.demo_hidden and app.d_demo_btn.cget("text") == "DEMO DESIGNS: HIDDEN", "the switch hides them")
    check("DEMO DESIGNS" not in rows and app.design_sel not in app.demo, "hidden: not in the Designer list, and a demo design is no longer selected")
    check(os.path.isfile(gui.DEMO_HIDDEN_FILE), "hidden is remembered (a file in the tool's settings folder)")
    app.select("A-4")                                   # P3's A-4 uses DEMO: Geo Arch
    labels = [it[0] for it in app.look_items()]
    check("DEMO: Geo Arch" in labels and "DEMO: Rift" not in labels, "hidden: a look list keeps only the demo design its slot uses")
    check(app.look_label("DEMO: Geo Arch").endswith("(demo design)") and app.is_saved_design("DEMO: Geo Arch"),
          "hidden: a portal that uses one is not flagged (the hub still draws it)")
    check(rb(cl) == cfg_bytes and rb(demo_path) == demo_bytes and not app.is_dirty(), "hiding changes no file but the tool's own setting")
    root.destroy()
    root = tk.Tk()
    root.withdraw()
    app = gui.App(root, cl)
    check(app.demo_hidden, "the next start remembers hidden")
    app.d_toggle_demo()
    check(not app.demo_hidden and not os.path.exists(gui.DEMO_HIDDEN_FILE) and "DEMO: Rift" in [it[0] for it in app.look_items()],
          "shown again: the setting file is gone and the lists have them")
    root.destroy()
with tempfile.TemporaryDirectory() as d:
    cl = game(d, demo=False, config=P3)
    root = tk.Tk()
    root.withdraw()
    app = gui.App(root, cl)
    app.d_toggle_demo()
    check(not app.d_demo_btn.enabled and not app.demo_hidden and not os.path.exists(gui.DEMO_HIDDEN_FILE),
          "no demo designs: the switch is greyed out and does nothing")
    root.destroy()
shutil.rmtree(HIDE_DIR, ignore_errors=True)

print(f"{checks} checks, {checks - fails} passed, {fails} failed")
sys.exit(1 if fails else 0)
