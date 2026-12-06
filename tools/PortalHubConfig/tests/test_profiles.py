"""The PROFILES tab (CRD-053, LuciDin 28 Nov): the Quick Presets, the player's profiles and the backups; loading writes config.lua
(never config.example.lua) after one LOAD / CANCEL question (CRD-060; the backup offer until 1.11); the BACKUP button; the hover X that
sends a custom profile or a backup to the Recycle Bin (never a Quick Preset); SAVE AS PROFILE; Preset 4 needs the World A-D paks (a
real check); each Quick Preset's author line. The logic in profiles.py first, then the real editor driven with its window hidden.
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
PRESET_AUTHORS = ["J.C. Cordona, Chairman & CEO of Cordona Corporations",          # P1; P2-P4 LuciDin's names, 6 Dec (CRD-060)
                  "Cpt. Jules Barnes, Cordona Corp. Security Force",
                  "Dr. Lucille Dinsley, Human Testing Program Supervisor",
                  "Lyle Traverson, Portal Exploration Team Specialist"]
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
check([x.author for x in q] == PRESET_AUTHORS, "each Quick Preset has its maker (P2-P4 their own, CRD-060)")

# ------------------------------------------------------------------ backups, delete, names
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
    # Vortex deploys a pak mod into a load-order subfolder of ~mods (LuciDin's install, 5 Dec): those count too
    with tempfile.TemporaryDirectory() as d2:
        cl2 = game(d2)
        sub = os.path.join(pf.paks_dir(cl2), "AAA-P.H.A.T. Custom World Demo V1")
        os.makedirs(sub)
        for f in pf.WORLD_PAKS:
            open(os.path.join(sub, f), "wb").close()
        check(pf.missing_paks(q[3], cl2) == [], "the twelve in a Vortex load-order subfolder of ~mods: nothing missing")
        os.remove(os.path.join(sub, "WorldB_P.ucas"))
        check(pf.missing_paks(q[3], cl2) == ["WorldB_P.ucas"], "one short in the subfolder: that one is named")
        open(os.path.join(pf.paks_dir(cl2), "worldb_p.ucas"), "wb").close()
        check(pf.missing_paks(q[3], cl2) == [], "the files may be split between ~mods and a subfolder, in any case")

    open(cl, "wb").write(ONE.encode())
    b0 = pf.backup_path(cl, now=NOW)
    check(os.path.basename(b0) == "config-backup-2026-11-28-1436.lua" and os.path.dirname(b0) == os.path.join(os.path.dirname(cl), "Backups"),
          "the BACKUP button's name and folder: Scripts\\Backups\\config-backup-<date>-<time>.lua (CRD-060)")

    b1 = pf.backup_path(cl, "Preset 1 - Demo", NOW)
    check(os.path.basename(b1) == "config-before-preset-1-demo-2026-11-28-1436.lua" and os.path.dirname(b1) == os.path.join(os.path.dirname(cl), "Backups"),
          "the backup's name and folder: Scripts\\Backups\\config-before-<profile>-<date>-<time>.lua (LuciDin)")
    made = pf.make_backup(cl, "Preset 1 - Demo", NOW)
    check(made == b1 and rb(made) == rb(cl), "the backup is config.lua byte for byte")
    made2 = pf.make_backup(cl, "Preset 1 - Demo", NOW)
    check(made2.endswith("-1436-2.lua") and rb(made) == rb(made2), "a second backup in the same minute gets -2: never overwritten")
    check([x.kind for x in pf.backups(cl)] == ["backup", "backup"], "the backups are listed")

    # what may be deleted (CRD-060): a custom profile or a backup in its own folder, never a Quick Preset or another file
    bk = pf.backups(cl)[0]
    check(pf.deletable(bk, cl) == "", "a backup may be deleted")
    check("Quick Presets" in pf.deletable(q[0], cl) and pf.deletable(None, cl) != "", "a Quick Preset may never be deleted")
    check(pf.deletable(pf.Profile("profile", "config", cl), cl) != "", "config.lua itself, posing as a profile: refused (not in Profiles)")
    check(pf.deletable(pf.Profile("backup", "x", os.path.join(os.path.dirname(cl), "Backups", "gone.lua")), cl) != "", "a file that is gone: refused")
    # nothing outside Scripts\Profiles and Scripts\Backups, whatever path a row claims (DISP-10's check)
    sd = os.path.dirname(cl)
    os.makedirs(os.path.join(sd, "Profiles", "deeper"), exist_ok=True)
    for f in ("designs.lua", os.path.join("Profiles", "notes.txt"), os.path.join("Profiles", "deeper", "x.lua")):
        open(os.path.join(sd, f), "wb").write(b"-- x\n")
    outside = [("profile", cl), ("backup", cl),                                          # config.lua
               ("profile", os.path.join(sd, "designs.lua")),                             # Scripts itself
               ("profile", os.path.join(sd, "Profiles", "..", "config.lua")),            # climbing out of Profiles
               ("backup", os.path.join(sd, "Backups", "..", "designs.lua")),             # climbing out of Backups
               ("profile", os.path.join(sd, "Profiles", "notes.txt")),                   # not a .lua
               ("profile", os.path.join(sd, "Profiles", "deeper", "x.lua")),             # a folder inside Profiles
               ("profile", bk.path),                                                     # a backup posing as a profile
               ("backup", q[1].path), ("quick", q[1].path)]                              # a Quick Preset's file
    for kind, path in outside:
        p = pf.Profile(kind, "x", path)
        check(pf.deletable(p, cl) != "", "refused: %s %s" % (kind, os.path.relpath(path, d)))
        hit = []
        try:
            pf.delete_profile(p, cl, trash=hit.append)
        except OSError:
            pass
        check(hit == [] and os.path.exists(path), "the trash is never called for it, the file stays: %s" % os.path.relpath(path, d))
    try:
        pf.delete_profile(q[0], cl, trash=lambda p: None)
        check(False, "delete_profile refuses a Quick Preset")
    except OSError:
        check(os.path.isfile(q[0].path), "delete_profile refuses a Quick Preset")
    got = []
    pf.delete_profile(bk, cl, trash=got.append)
    check(got == [bk.path], "delete_profile hands a backup to the trash function")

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

# ------------------------------------------------------------------ who saved a profile (CRD-056)
check(pf.ROLES == ("Lab Assistant", "Epimedical Bionomicist", "Trans-Kinematic Researcher", "Archotechnic Consultant",
                   "Phytogenetic Botanist", "Somatic Gastrologist", "Paratheoretical Physicist", "Defense Analyst", "Summer Intern"),
      "the nine jobs, no Iron Mode")
check(pf.RANKS == ("Ofc.", "Sgt.", "Lt.", "Cpt.", "Chief"), "the five ranks, lowest first")
for args, want in ((("Smith",), "Dr. Smith"), (("Smith", "Somatic Gastrologist"), "Dr. Smith, Somatic Gastrologist"),
                   (("Smith", "Summer Intern"), "Smith, Summer Intern"), (("Smith", "Lab Assistant"), "Smith, Lab Assistant"),
                   (("Smith", "Defense Analyst", "Cpt."), "Cpt. Smith, Defense Analyst"),
                   (("Smith", "Defense Analyst"), "Smith, Defense Analyst"), (("", "Summer Intern"), "Summer Intern"),
                   (("", "Defense Analyst", "Lt."), "Defense Analyst"), (("",), "")):
    check(pf.byline(*args) == want, "byline %r reads %r" % (args, want))
for typed, kept in (("Dr. Smith", "Smith"), ("dr smith", "smith"), ("Dr.Dr. Smith", "Smith"), ("Dr", ""), ("Drew", "Drew"),
                    ("  A\n\tB\x00 ", "A B"), ("a\u2028return {}", "a return {}")):
    check(pf.clean_author(typed) == kept, "a typed name %r is kept as %r" % (typed, kept))
check(pf.author_problem("") == "" and pf.author_problem("x" * 40) == "" and pf.author_problem("x" * 41) != "", "empty is fine, 40 at most")

with tempfile.TemporaryDirectory() as d:
    cl = game(d)
    odd = "Zo\u00eb \"O'Neil\" ]] --[[ \\ // \u4e2d"
    for eol in ("\n", "\r\n"):
        text = ("-- a header of my own\n\n" + ONE).replace("\n", eol)
        p = pf.save_profile(cl, "Who", text, odd, "Defense Analyst", "Sgt.")
        data = rb(p)
        head = ("-- Personnel Name: %s\n-- Personnel Role: Defense Analyst\n-- Personnel Rank: Sgt.\n" % odd).replace("\n", eol)
        check(data == (head + text).encode("utf-8"), "the byline goes on top, the rest unchanged, the file's own line endings (%r)" % eol)
        got = pf.saved_profiles(cl)[0]
        check((got.author, got.role, got.rank) == (odd, "Defense Analyst", "Sgt."), "an odd name reads back as typed")
        hub = HubConfig(path=None, text=data.decode("utf-8"))
        check(hub.portals["A-3"].destination == "fog_start", "the portals are read as before")
        pf.load_profile(got, cl)
        check(rb(cl) == data and pf.read_byline(HubConfig(cl).render())[0] == odd, "loaded into config.lua, and a tool save keeps the lines")
        again = pf.save_profile(cl, "Who", HubConfig(cl).render(), "Jones", "Summer Intern", "Sgt.")
        check(rb(again).count(b"Personnel Name") == 1 and pf.read_byline(rb(again).decode("utf-8")) == ("Jones", "Summer Intern", ""),
              "saving again replaces the lines; no rank outside Defense Analyst")
        none = pf.save_profile(cl, "Who", HubConfig(cl).render())
        check(rb(none) == text.encode("utf-8"), "saved without an author: no lines left over from the loaded profile")
    old = pf.save_profile(cl, "Old", ONE)
    check(rb(old) == ONE.encode() and pf.read_byline(ONE) == ("", "", ""), "an old file without the lines: no author")
    check(pf.read_byline("return {\n-- Personnel Name: inside\n}\n") == ("", "", ""), "only the header lines count")
    check(pf.read_byline("-- Personnel Role: Wizard\n-- Personnel Rank: Lt.\nreturn {}\n") == ("", "", ""),
          "an unknown role, and a rank without its role, are ignored")

# the hub loads a profile with the lines, copied to config.lua, exactly as one without them (the real main.lua on the hub mock)
sys.path.insert(0, os.path.join(os.environ.get("TEMP", ""), "pylib"))     # lupa fallback
sys.path.insert(0, os.path.join(REPO, "..", "Cordona pylib"))              # lupa: <repo parent>\Cordona pylib first
import lupa  # noqa: E402


def hub_log(config_bytes):
    """The log of a game start with these bytes as config.lua."""
    tmp = tempfile.mkdtemp(prefix="crd056-hub-")
    try:
        mod = os.path.join(REPO, "mod", "PortalHub", "Scripts")
        shutil.copy(os.path.join(mod, "slots.lua"), tmp)
        with open(os.path.join(tmp, "config.lua"), "wb") as f:
            f.write(config_bytes)
        none = os.path.join(tmp, "none.lua")
        L = lupa.LuaRuntime(unpack_returned_tuples=True)
        L.execute("package.path = [[%s\\?.lua;]]" % tmp)
        L.execute(open(os.path.join(REPO, "tools", "dev", "tests", "hub_mock.lua"), encoding="utf-8").read())
        L.execute('package.preload["config"] = nil; package.preload["designs"] = nil')
        L.execute("PORTALHUB_CONFIG_PATH = [[%s]]; PORTALHUB_MHE_PATH = [[%s]]; PORTALHUB_DESIGNS_PATH = [[%s]]; "
                  "PORTALHUB_DEMO_DESIGNS_PATH = [[%s]]" % (os.path.join(tmp, "config.lua"), none, none, none))
        L.execute('package.preload["manual_exits"] = function() return {} end')
        L.execute("function RegisterKeyBind() end")
        L.execute(open(os.path.join(mod, "main.lua"), encoding="utf-8").read())
        return [line.replace(tmp, "<scripts>") for line in L.globals().LOGS.values()]
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


with tempfile.TemporaryDirectory() as d:
    cl = game(d)
    plain = rb(pf.quick_presets()[0].path).decode("utf-8")
    signed = rb(pf.save_profile(cl, "Signed", plain, "Zoë ]] --[[ 中", "Defense Analyst", "Cpt."))
    check(signed != plain.encode("utf-8") and signed.endswith(plain.encode("utf-8")), "the signed profile is the preset plus its lines")
    before, after = hub_log(plain.encode("utf-8")), hub_log(signed)
    check(any("Flathill" in x or "fog_start" in x for x in before), "the hub log names the preset's portals: " + repr(before[:6]))
    check(before == after, "the hub loads a profile with the lines exactly as one without them")

# the SAVE PROFILE box itself: its answer, with the window driven
root = tk.Tk()
root.withdraw()


def drive(role_pick=None, rank_pick=None, name="Mine", author="Dr. Smith"):
    seen = {}

    def walk(w):
        yield w
        for c in w.winfo_children():
            yield from walk(c)

    def act():
        dlg = next(w for w in root.winfo_children() if isinstance(w, gui.Dialog))
        fields = [w for w in walk(dlg) if isinstance(w, gui.Field)]
        drops = [w for w in walk(dlg) if isinstance(w, gui.Drop)]
        fields[0].var.set(name)
        fields[1].var.set(author)
        seen["first"] = (drops[0].value, drops[1].value, drops[1].master.winfo_manager())
        if role_pick is not None:
            drops[0].on_pick(role_pick)
        seen["ranks"] = drops[1].master.winfo_manager()
        if rank_pick:
            drops[1].on_pick(rank_pick)
        next(w for w in walk(dlg) if isinstance(w, gui.Btn) and w.cget("text") == "OK").command()
    root.after(50, act)
    return gui.ask_profile(root, "Save as profile", "text", pf.name_problem), seen


got, seen = drive()
check(got == ("Mine", "Smith", "", "") and seen["first"] == ("", "Ofc.", "") and seen["ranks"] == "",
      "role starts blank and the rank is hidden")
got, seen = drive("Defense Analyst")
check(got == ("Mine", "Smith", "Defense Analyst", "Ofc.") and seen["ranks"] == "pack", "a Defense Analyst starts at the lowest rank")
got, seen = drive("Defense Analyst", "Chief", author="")
check(got == ("Mine", "", "Defense Analyst", "Chief"), "the picked rank is returned; the name may be empty")
got, seen = drive("Summer Intern")
check(got == ("Mine", "Smith", "Summer Intern", "") and seen["ranks"] == "", "another role: no rank")
root.destroy()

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

    def fake_ask_profile(parent, title, msg, chk):
        t = texts.pop(0)
        t = (t, "", "", "") if isinstance(t, str) else t
        return t if not chk(t[0]) else None
    gui.ask_profile = fake_ask_profile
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

    # load Preset 2 over a setup of his own: one question, LOAD / CANCEL, no backup made (CRD-060, LuciDin 6 Dec)
    app.pick_profile(q[1].path)
    answers[:] = [1]
    app.load_selected_profile()
    check(asked and asked[-1][0] == "Load profile" and asked[-1][1] == "Overwrite your current profile with P2 - Plot-Centric?"
          and asked[-1][2] == ["LOAD", "CANCEL"], "LOAD asks 'Overwrite your current profile with <name>?', LOAD / CANCEL")
    check(not any(a[0] == "Back up first?" for a in asked), "the old back-up-first question is gone")
    check(rb(cl) == rb(q[1].path), "config.lua now holds Preset 2")
    check(pf.backups(cl) == [], "loading makes no backup by itself")
    check(app.cfg.text == rb(q[1].path).decode("utf-8") and not app.is_dirty(), "the editor shows the loaded preset, nothing unsaved")
    check("Loaded P2 - Plot-Centric into config.lua" in app.status.cget("text") and "backup" not in app.status.cget("text"), "the status line says so")
    check(not os.path.exists(os.path.join(os.path.dirname(cl), "designs.lua")), "loading wrote no designs.lua")

    # CANCEL leaves everything alone
    app.pick_profile(q[0].path)
    answers[:] = [0]
    app.load_selected_profile()
    check(rb(cl) == rb(q[1].path) and pf.backups(cl) == [], "CANCEL: config.lua unchanged, no backup")

    # BACKUP (right of SAVE PROFILE): config.lua byte for byte to Backups\config-backup-<date>-<time>.lua, listed and selected
    check(app.pr_backup.cget("text") == "BACKUP" and app.pr_backup.grid_info()["column"] == 1, "a BACKUP button right of SAVE PROFILE")
    app.backup_config()
    bks = pf.backups(cl)
    check(len(bks) == 1 and rb(bks[0].path) == rb(q[1].path) and os.path.basename(bks[0].path).startswith("config-backup-"),
          "BACKUP copies config.lua to Backups\\config-backup-<date>-<time>.lua")
    check(app.selected_profile().path == bks[0].path and len(app.all_profiles()[2][1]) == 1, "the backup is listed under BACKUPS and selected")
    check("Backed up config.lua to Backups\\config-backup-" in app.status.cget("text"), "the status line names it")
    check(app.pr_kind.cget("text").startswith("BACKUP // 20"), "its preview line has the date")
    app.backup_config()
    check(len(pf.backups(cl)) == 2, "a second BACKUP in the same minute never overwrites the first")
    os.remove(pf.backups(cl)[0].path)
    # the old config.lua comes back by loading a backup of it
    open(cl, "wb").write(ONE.encode())
    app.do_reload()
    app.backup_config()
    app.pick_profile(next(b.path for b in pf.backups(cl) if rb(b.path) == ONE.encode()))
    open(cl, "wb").write(rb(q[1].path))
    app.do_reload()
    answers[:] = [1]
    app.load_selected_profile()
    check(rb(cl) == ONE.encode(), "loading the backup puts it back in config.lua")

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

    # who saved it (CRD-056): the preview's second line; the dialog's answer reaches the file
    check(app.pr_kind.cget("text") == "My room", "a profile without an author shows its name alone")
    texts[:] = [("My room", "Smith", "Defense Analyst", "Lt.")]
    answers[:] = [1]
    app.save_as_profile()
    check(app.pr_kind.cget("text") == "My room // Lt. Smith, Defense Analyst", "the preview shows who saved it")
    check(rb(mine).startswith(b"-- Personnel Name: Smith"), "the author is in the saved file")
    app.pick_profile(q[0].path)
    check(app.pr_kind.cget("text") == "QUICK PRESET // J.C. Cordona, Chairman & CEO of Cordona Corporations", "P1's author line")
    for n in (1, 2, 3):                                 # P2-P4 have their own (CRD-060, LuciDin 6 Dec)
        app.pick_profile(q[n].path)
        check(app.pr_kind.cget("text") == "QUICK PRESET // " + PRESET_AUTHORS[n], "P%d's author line is its own" % (n + 1))

    # delete (CRD-060): the X a custom profile's or backup's row shows on hover; the file goes to the Recycle Bin after a question
    trashed = []
    gui.PROFILE_TRASH = lambda path: (trashed.append(path), os.remove(path))     # never the real Recycle Bin in a test
    app.refresh_profiles()
    rows = [w for w in app.profile_list.inner.winfo_children() if isinstance(w, tk.Frame)]
    with_x = [w for w in rows if hasattr(w, "x_label")]
    check(len(rows) == 4 + 1 + len(pf.backups(cl)) and len(with_x) == 1 + len(pf.backups(cl)),
          "every custom profile and backup row has an X, no Quick Preset row has one")
    check(with_x[0].x_label.cget("text") == "x" and int(with_x[0].x_label.cget("highlightthickness")) == 1 and not with_x[0].x_label.winfo_ismapped(), "the X is hidden until hovered")
    before = rb(cl)
    answers[:] = [0]
    app.delete_profile(pf.saved_profiles(cl)[0])
    check(asked[-1][0] == "Delete profile" and asked[-1][2] == ["DELETE", "CANCEL"] and "Recycle Bin" in asked[-1][1]
          and os.path.isfile(mine) and not trashed, "the X asks first (DELETE / CANCEL); CANCEL keeps the file")
    app.pick_profile(mine)
    answers[:] = [1]
    app.delete_profile(pf.saved_profiles(cl)[0])
    check(trashed == [mine] and not os.path.exists(mine) and pf.saved_profiles(cl) == [], "DELETE sends the profile's file to the Recycle Bin")
    check(rb(cl) == before, "deleting a profile never touches config.lua")
    check(app.selected_profile().title == "P1 - Grab-Bag", "the deleted profile was selected: the selection goes back to the first")
    check("Moved the profile My room to the Recycle Bin." in app.status.cget("text"), "the status line says where it went")
    bk = pf.backups(cl)[0]
    answers[:] = [1]
    app.delete_profile(bk)
    check(trashed[-1] == bk.path and asked[-1][0] == "Delete backup", "a backup can be deleted too")
    n = len(asked)
    app.delete_profile(q[2])
    check(len(asked) == n and os.path.isfile(q[2].path) and "can't be deleted" in app.status.cget("text"), "a Quick Preset can never be deleted")
    gui.PROFILE_TRASH = None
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
    check(asked and asked[-1][0] == "Load profile" and asked[-1][2] == ["LOAD", "CANCEL"], "no config.lua yet: the same LOAD / CANCEL question")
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
