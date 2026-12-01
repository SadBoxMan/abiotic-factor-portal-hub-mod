"""The PROFILES tab (CRD-053, LuciDin 28 Nov): the Quick Presets, the player's profiles and the backups; loading writes config.lua
(never config.example.lua) after the backup offer when config.lua holds a setup of its own; SAVE AS PROFILE; Preset 4 needs the
World A-D paks (a real check). The logic in profiles.py first, then the real editor driven with its window hidden.
Run:  python tools\\PortalHubConfig\\tests\\test_profiles.py
"""
import datetime
import os
import shutil
import sys
import tempfile
import tkinter as tk

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import PortalHubConfig as gui  # noqa: E402
import profiles as pf  # noqa: E402
from luaconfig import HubConfig  # noqa: E402

REPO = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
EXAMPLE = os.path.join(REPO, "mod", "PortalHub", "Scripts", "config.example.lua")
PRESETS = os.path.join(REPO, "tools", "PortalHubConfig", "presets")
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


def game(d):
    """A mock game: <d>\\AbioticFactor\\Binaries\\Win64\\ue4ss\\Mods\\PortalHub\\Scripts with the shipped example; returns config.lua's path."""
    scripts = os.path.join(d, "AbioticFactor", "Binaries", "Win64", "ue4ss", "Mods", "PortalHub", "Scripts")
    os.makedirs(scripts)
    shutil.copy(EXAMPLE, os.path.join(scripts, "config.example.lua"))
    return os.path.join(scripts, "config.lua")


ONE = 'return {\n    portals = {\n        { slot = "A-3", name = "Flathill", destination = "fog_start", exits = "manual" },\n    },\n}\n'
NOW = datetime.datetime(2026, 11, 28, 14, 36)

# ------------------------------------------------------------------ the Quick Presets
q = pf.quick_presets()
check([x.title for x in q] == ["P1 - Grab-Bag", "P2 - Plot-Centric", "P3 - Portal Designer Demo", "P4 - Custom World Demo"],
      "four Quick Presets, in order, under the installer's names")
check(os.path.normcase(pf.PRESETS_DIR) == os.path.normcase(PRESETS), "the tool reads its presets from its own presets folder")
check(all(x.kind == "quick" and os.path.isfile(x.path) for x in q), "every Quick Preset is a file a player can copy by hand")
check(q[3].needs == pf.WORLD_PAKS and len(pf.WORLD_PAKS) == 12 and not any(x.needs for x in q[:3]), "only Preset 4 needs the World A-D paks")
check(q[0].about.startswith("A full suite of carefully curated Anteverses") and "To use it" not in q[0].about, "a preset's description comes from its header")
check("four brand new Anteverses" in q[3].about and "\n\n" in q[3].about, "Preset 4's description names its new worlds and keeps its blank line")
for x in q:
    cfg = HubConfig(path=None, text=rb(x.path).decode("utf-8"))
    check(not pf.is_blank(cfg), x.title + ": a preset is not blank")

# ------------------------------------------------------------------ blank, backup offer, names
with tempfile.TemporaryDirectory() as d:
    cl = game(d)
    check(pf.paks_dir(cl) == os.path.join(d, "AbioticFactor", "Content", "Paks", "~mods"), "the ~mods folder is found from config.lua's folder")
    check(pf.missing_paks(q[3], cl) == list(pf.WORLD_PAKS), "no World A-D paks: all twelve missing")
    os.makedirs(pf.paks_dir(cl))
    for f in pf.WORLD_PAKS[:-1]:
        open(os.path.join(pf.paks_dir(cl), f), "wb").close()
    check(pf.missing_paks(q[3], cl) == ["WorldD_P.utoc"], "one file short: that one is named")
    open(os.path.join(pf.paks_dir(cl), "WorldD_P.utoc"), "wb").close()
    check(pf.missing_paks(q[3], cl) == [] and pf.missing_paks(q[0], cl) == [], "all twelve there: nothing missing")

    check(pf.needs_backup(cl) == "", "no config.lua yet: nothing to back up")
    check(pf.is_blank(HubConfig(cl)), "the shipped example (no config.lua yet) is blank")
    shutil.copy(EXAMPLE, cl)
    check(pf.needs_backup(cl) == "", "a config.lua that is just the blank example: no backup offered")
    open(cl, "wb").write(ONE.encode())
    check(pf.needs_backup(cl) != "", "a config.lua with a portal of its own: the backup is offered")
    for change in ('humMode = "manual"', 'mhe = { train_start = false }', 'worlds = { w = { loaderAsset = "/Game/X" } }'):
        open(cl, "w", encoding="utf-8").write("return {\n    %s,\n}\n" % change)
        check(pf.needs_backup(cl) != "", "differs from the blank default (%s): the backup is offered" % change.split(" ")[0])
    open(cl, "w", encoding="utf-8").write("return { portals = { \n")
    check("can't be read" in pf.needs_backup(cl), "an unreadable config.lua is offered a backup too (it is kept as it is)")
    open(cl, "wb").write(ONE.encode())

    b1 = pf.backup_path(cl, "Preset 1 - Demo", NOW)
    check(os.path.basename(b1) == "config-before-preset-1-demo-2026-11-28-1436.lua" and os.path.dirname(b1) == os.path.join(os.path.dirname(cl), "Backups"),
          "the backup's name and folder: Scripts\\Backups\\config-before-<profile>-<date>-<time>.lua (LuciDin)")
    made = pf.make_backup(cl, "Preset 1 - Demo", NOW)
    check(made == b1 and rb(made) == rb(cl), "the backup is config.lua byte for byte")
    check(pf.needs_backup(cl) == "", "once backed up byte for byte, no second backup is offered")
    made2 = pf.make_backup(cl, "Preset 1 - Demo", NOW)
    check(made2.endswith("-1436-2.lua") and rb(made) == rb(made2), "a second backup in the same minute gets -2: never overwritten")
    check([x.kind for x in pf.backups(cl)] == ["backup", "backup"], "the backups are listed")

    for bad in ("", " ", "a/b", "..", "x" * 41, "CON", "nul.lua", "trailing.", "-dash"):
        check(pf.name_problem(bad) != "", "a bad profile name is refused: %r" % bad)
    for good in ("My room", "Story run (2)", "Builder_2", "LuciDin's"):
        check(pf.name_problem(good) == "", "a profile name is fine: %r" % good)
    sp = pf.save_profile(cl, "My room", ONE)
    check(sp == os.path.join(os.path.dirname(cl), "Profiles", "My room.lua") and rb(sp) == ONE.encode() and not rb(sp).startswith(b"\xef\xbb\xbf"),
          "SAVE AS PROFILE writes Scripts\\Profiles\\<name>.lua, UTF-8 without a BOM")
    check([x.title for x in pf.saved_profiles(cl)] == ["My room"], "the profile is listed under its name")
    try:
        pf.save_profile(cl, "Broken", "return { portals = {")
        check(False, "a profile that won't load back is refused")
    except Exception:
        check(not os.path.exists(pf.profile_path(cl, "Broken")), "a profile that won't load back is refused, nothing written")

    # loading: config.lua gets the preset's bytes; the example and designs.lua are untouched
    ex_before = rb(os.path.join(os.path.dirname(cl), "config.example.lua"))
    open(os.path.join(os.path.dirname(cl), "designs.lua"), "wb").write(b"return {}\n")
    saved = pf.load_profile(q[1], cl, backup=True, now=NOW)
    check(rb(cl) == rb(q[1].path), "loading writes the preset into config.lua, byte for byte")
    check(saved and rb(saved) == ONE.encode() and "plot-centric" in os.path.basename(saved), "the old config.lua went to Backups first")
    check(rb(os.path.join(os.path.dirname(cl), "config.example.lua")) == ex_before and rb(os.path.join(os.path.dirname(cl), "designs.lua")) == b"return {}\n",
          "loading never touches config.example.lua or designs.lua")
    check(pf.load_profile(q[0], cl, backup=False) is None and rb(cl) == rb(q[0].path), "loading without a backup")
    try:
        pf.load_profile(q[0], os.path.join(os.path.dirname(cl), "config.example.lua"))
        check(False, "the example is never written")
    except OSError:
        check(rb(os.path.join(os.path.dirname(cl), "config.example.lua")) == ex_before, "the tool refuses to write config.example.lua")
    bom = os.path.join(d, "bom.lua")
    open(bom, "wb").write(b"\xef\xbb\xbf" + ONE.encode())
    pf.load_profile(pf.Profile("profile", "bom", bom), cl)
    check(rb(cl) == ONE.encode(), "a profile with a BOM is written without it (the hub's Lua won't take one)")
    bad = os.path.join(d, "bad.lua")
    open(bad, "w").write("return { portals = {")
    keep = rb(cl)
    try:
        pf.load_profile(pf.Profile("profile", "bad", bad), cl, backup=True)
        check(False, "an unreadable profile is refused")
    except Exception:
        check(rb(cl) == keep, "an unreadable profile is refused and config.lua is left as it was")

# ------------------------------------------------------------------ the real editor, window hidden
with tempfile.TemporaryDirectory() as d:
    cl = game(d)
    open(cl, "wb").write(ONE.encode())
    root = tk.Tk()
    root.withdraw()
    answers = []
    asked = []

    def fake_ask(parent, title, msg, buttons):
        asked.append((title, msg, [b[0] for b in buttons]))
        return answers.pop(0)
    gui.ask = fake_ask
    texts = []
    gui.ask_text = lambda parent, title, msg, initial, chk: (lambda t: t if t is not None and not chk(t) else None)(texts.pop(0))
    app = gui.App(root, cl)
    check("profiles" in app.tab_btns and app.tab_btns["profiles"].cget("text") == "PROFILES", "the PROFILES tab is there")
    check(list(app.tab_btns)[-1] == "profiles", "PROFILES is the last tab")
    app.show_tab("profiles")
    root.update()
    secs = app.all_profiles()
    check([s for s, _ in secs] == ["QUICK PRESETS", "CUSTOM PROFILES", "BACKUPS"], "Quick Presets at the top, then the player's profiles, then the backups")
    check(app.selected_profile().title == "P1 - Grab-Bag", "the first Quick Preset is selected at first")
    check(app.pr_title.cget("text") == "P1 - Grab-Bag" and "A full suite" in app.pr_about.cget("text"), "the right side shows its name and description")
    cells = {s: [w.cget("text") for w in labs] for s, (_, labs) in app.pr_cells.items()}
    check(cells["A-1"][1] == "Stone Garden" and cells["A-1"][2] == "[REDACTED]", "the game's own portals are shown locked")
    demo = HubConfig(path=None, text=rb(q[0].path).decode("utf-8"))
    on = [s for s, p in demo.portals.items() if p.enabled and p.destination]
    check(all(cells[s][1] == app.world_title(demo.portals[s].destination) for s in on) and len(on) == 9,
          "every assignment of the preset is in the preview (9 worlds)")
    check(all(cells[s][2].endswith("\nExit Mode: M.H.E.") for s in on), "the preview shows each portal's look and exit mode")
    check(app.pr_load.enabled and app.pr_why.cget("text") == "", "Preset 1 can be loaded")

    # Preset 4 without the World A-D paks: greyed out, with the reason (a real check)
    app.pick_profile(q[3].path)
    root.update()
    check(not app.pr_load.enabled and "Custom World Demo" in app.pr_why.cget("text"), "Preset 4 can't be loaded without the World A-D paks")
    before = rb(cl)
    app.load_selected_profile()
    check(rb(cl) == before and not asked, "a disabled LOAD does nothing")
    os.makedirs(pf.paks_dir(cl))
    for f in pf.WORLD_PAKS:
        open(os.path.join(pf.paks_dir(cl), f), "wb").close()
    app.refresh_profiles()
    check(app.pr_load.enabled, "with the paks in ~mods, Preset 4 can be loaded")

    # load Preset 2 over a setup of his own: the backup is offered; BACK UP AND LOAD
    app.pick_profile(q[1].path)
    answers[:] = ["backup"]
    app.load_selected_profile()
    check(asked and asked[-1][0] == "Back up first?" and asked[-1][2] == ["BACK UP AND LOAD", "LOAD WITHOUT BACKUP", "CANCEL"],
          "a config.lua with a setup of its own: the backup question, three answers")
    check(rb(cl) == rb(q[1].path), "config.lua now holds Preset 2")
    bks = pf.backups(cl)
    check(len(bks) == 1 and rb(bks[0].path) == ONE.encode(), "the old config.lua is in Scripts\\Backups")
    check(app.cfg.text == rb(q[1].path).decode("utf-8") and not app.is_dirty(), "the editor shows the loaded preset, nothing unsaved")
    check("Loaded P2 - Plot-Centric into config.lua" in app.status.cget("text") and "Backups\\" in app.status.cget("text"), "the status line says so")
    check(not os.path.exists(os.path.join(os.path.dirname(cl), "designs.lua")), "loading wrote no designs.lua")

    # CANCEL leaves everything alone
    app.pick_profile(q[0].path)
    answers[:] = [None]
    app.load_selected_profile()
    check(rb(cl) == rb(q[1].path) and len(pf.backups(cl)) == 1, "CANCEL: config.lua and the backups unchanged")

    # the backup is listed and loads back; the loaded preset is already a byte-for-byte copy of a Quick Preset? no: it is not a backup
    app.refresh_profiles()
    check(len(app.all_profiles()[2][1]) == 1, "the backup is listed under BACKUPS")
    app.pick_profile(pf.backups(cl)[0].path)
    answers[:] = ["plain"]
    app.load_selected_profile()
    check(rb(cl) == ONE.encode(), "LOAD WITHOUT BACKUP: the backup is back in config.lua")

    # unsaved edits: asked first
    app.cfg.hum_mode = "manual"
    check(app.is_dirty(), "an unsaved edit")
    app.pick_profile(q[0].path)
    answers[:] = [0]
    app.load_selected_profile()
    check(asked[-1][0] == "Load profile" and "unsaved" in asked[-1][1] and rb(cl) == ONE.encode(), "unsaved edits: asked first; CANCEL keeps all")
    app.do_reload()

    # SAVE AS PROFILE: the editor's setup as it is, under the name typed
    app.cfg.hum_mode = "manual"
    texts[:] = ["My room"]
    app.save_as_profile()
    mine = pf.profile_path(cl, "My room")
    check(os.path.isfile(mine) and HubConfig(path=None, text=rb(mine).decode("utf-8")).hum_mode == "manual", "SAVE AS PROFILE keeps the unsaved edit too")
    check(rb(cl) == ONE.encode(), "SAVE AS PROFILE does not write config.lua")
    check(app.selected_profile().path == mine and app.all_profiles()[1][1][0].title == "My room", "the new profile is listed and selected")
    texts[:] = ["My room"]
    answers[:] = [0]
    app.save_as_profile()
    check(asked[-1][2] == ["REPLACE", "CANCEL"], "the same name again: asked before replacing")
    texts[:] = ["bad/name"]
    app.save_as_profile()
    check(len(pf.saved_profiles(cl)) == 1, "a refused name saves nothing")
    root.destroy()

# no config.lua yet (a fresh install, maybe with a preset as config.example.lua): loading asks only to confirm
with tempfile.TemporaryDirectory() as d:
    cl = game(d)
    root = tk.Tk()
    root.withdraw()
    asked.clear()
    gui.ask = fake_ask
    app = gui.App(root, cl)
    app.pick_profile(q[2].path)
    answers[:] = [1]
    app.load_selected_profile()
    check(asked and asked[-1][0] == "Load profile" and "Back up" not in asked[-1][1], "no config.lua yet: just a confirm, no backup question")
    check(rb(cl) == rb(q[2].path) and not pf.backups(cl), "config.lua created from Preset 3, no backup made")
    root.destroy()

# ------------------------------------------------------------------ the author's demo designs (CRD-053): read only, beside designs.lua
import luaconfig as lc  # noqa: E402
with tempfile.TemporaryDirectory() as d:
    cl = game(d)
    dp = lc.demo_designs_path(cl)
    check(dp == os.path.join(os.path.dirname(os.path.dirname(cl)), "Presets", "demo-designs.lua"),
          "the demo designs file is Mods\\PortalHub\\Presets\\demo-designs.lua, where the hub reads it")
    check(lc.read_demo_designs(dp) == ([], ""), "no demo file: no demo designs, no problem")
    os.makedirs(os.path.dirname(dp))
    demo_text = b'return {\n    ["Demo Arch"] = { ring = "Arch_Col", tint = { 0.2, 0.6, 1.0 } },\n    ["Demo Hole"] = { ring = "BlackHole" },\n}\n'
    open(dp, "wb").write(demo_text)
    got, why = lc.read_demo_designs(dp)
    check(why == "" and [x.name for x in got] == ["Demo Arch", "Demo Hole"] and all(x.demo for x in got) and got[0].ring == "Arch_Col",
          "the demo designs are read and marked demo")
    check(rb(dp) == demo_text, "reading never writes the demo file")
    open(dp, "wb").write(b"return { [\"Bad\"] = ")
    got, why = lc.read_demo_designs(dp)
    check(got == [] and why != "", "a broken demo file: no demo designs, and why")
    check(not lc.Design(name="x").demo, "a design of the player's own is not demo")

print(f"{checks} checks, {checks - fails} passed, {fails} failed")
sys.exit(1 if fails else 0)
