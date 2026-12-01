"""PORTAL DESIGNER (CRD-044): designs.lua edited in place, the Designer tab driven as a player would, saved designs in each slot's
PORTAL LOOK list, rename and delete reaching config.lua, the still previews (CRD-048: the game's own picture in grey or a preset colour,
grey with a note for a custom colour, big and never blown up; a placeholder when missing)
and the scale preview's maths. A design is a ring, grey by default (LuciDin, 16 Nov).
Run:  python tools\\PortalHubConfig\\tests\\test_designer.py
"""
import csv
import os
import shutil
import struct
import sys
import tempfile
import tkinter as tk
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import PortalHubConfig as gui  # noqa: E402
import hubdata as hd  # noqa: E402
import preview as pv  # noqa: E402
from luaconfig import Design, DesignsFile, Parser, plain  # noqa: E402

ROOT = os.path.join(HERE, "..", "..", "..")
SCRIPTS = os.path.join(ROOT, "mod", "PortalHub", "Scripts")
checks = fails = 0


def check(cond, what, detail=None):
    global checks, fails
    checks += 1
    if not cond:
        fails += 1
        print("FAIL:", what, "" if detail is None else "  -> " + repr(detail))


def text(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def designs_of(path):
    """designs.lua as plain Python data, through the parser (a file the hub can read must parse)."""
    return plain(Parser(text(path)).find_return_table())


def png(path, w, h, rgb=(0x80, 0x80, 0x80)):
    rows = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


def png_rgba(path, w, h, pixel, filters=(0,)):
    """An RGBA PNG; pixel(x, y) -> (r, g, b, a). Rows use the given filter types in turn (the decoder must undo all five)."""
    def paeth(a, b, c):
        pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
        return a if pa <= pb and pa <= pc else b if pb <= pc else c
    raw, prev = bytearray(), bytearray(w * 4)
    for y in range(h):
        line = bytearray(v for x in range(w) for v in pixel(x, y))
        ft = filters[y % len(filters)]
        enc = bytearray(len(line))
        for i in range(len(line)):
            a = line[i - 4] if i >= 4 else 0
            b, c = prev[i], (prev[i - 4] if i >= 4 else 0)
            pred = [0, a, b, (a + b) >> 1, paeth(a, b, c)][ft]
            enc[i] = (line[i] - pred) & 255
        raw += bytes([ft]) + enc
        prev = line

    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b""))


def alpha_tests():
    """The ring stills become RGBA (grey ring, green keyed to alpha, CRD-047): only RGB takes the colour; the alpha is drawn over the box."""
    root = tk.Tk()
    root.withdraw()
    d = tempfile.mkdtemp()
    p = os.path.join(d, "Geo_Round_Con.png")

    def pixel(x, y):                                 # 40 x 30: a green keyed-out edge, a half-transparent band, an opaque grey middle
        if x < 8 or x >= 32:
            return (0, 255, 0, 0)
        if x < 12:
            return (128, 128, 128, 128)
        return (128, 128, 128, 255)
    png_rgba(p, 40, 30, pixel, filters=(0, 1, 2, 3, 4))
    w, h, rows = gui.read_png(p)
    check((w, h) == (40, 30) and all(rows[y][x] == pixel(x, y) for y in range(h) for x in range(w)),
          "the PNG reader undoes all five row filters (None, Sub, Up, Average, Paeth)")
    bg = gui.T["crt"]
    bgc = tuple(int(bg[i:i + 2], 16) for i in (1, 3, 5))
    img = gui.still_image(root, p, 40, 30, "#2EE65C", bg)
    tint = (0x2E, 0xE6, 0x5C)
    got = lambda x, y: tuple(int(v) for v in img.get(x, y))
    check(got(2, 5) == bgc, "a keyed-out pixel shows the box background, untinted (no green, no colour)", got(2, 5))
    check(all(abs(a - round(128 * t / 255)) <= 1 for a, t in zip(got(20, 5), tint)), "the opaque grey ring shows grey x the colour", got(20, 5))
    half = tuple(round(0.502 * 128 * t / 255 + 0.498 * b) for t, b in zip(tint, bgc))
    check(all(abs(a - b) <= 1 for a, b in zip(got(10, 5), half)), "a half-transparent pixel blends the tinted ring with the box", (got(10, 5), half))
    grey = gui.still_image(root, p, 40, 30, "", bg)
    check(tuple(int(v) for v in grey.get(20, 5)) == (128, 128, 128) and tuple(int(v) for v in grey.get(2, 5)) == bgc, "no colour: the grey ring as it is, over the box")
    small = gui.still_image(root, p, 20, 15, "", bg)
    check((small.width(), small.height()) == (20, 15) and tuple(int(v) for v in small.get(2, 5)) == bgc,
          "shrunk, a keyed-out area stays the background (alpha-weighted box filter)")
    edge = tuple(int(v) for v in small.get(4, 5))                 # covers x 8-9 (alpha 128) and 10-11... mix of half band only
    check(all(bgc[k] <= edge[k] <= 128 for k in range(3)), "shrunk, the soft edge lies between the background and the ring", edge)
    rgb = os.path.join(d, "plain.png")
    png(rgb, 320, 240)
    im = gui.still_image(root, rgb, 270, 128, "", bg)
    check(im.height() == 128 and abs(im.width() / im.height() - 4 / 3) < 0.02, "an RGB 4:3 still still fits the box's height, 4:3")
    check(gui.read_png(os.path.join(d, "missing.png")) is None and gui.still_image(root, os.path.join(d, "missing.png"), 10, 10) is None,
          "a missing file: nothing (the placeholder is drawn)")
    root.destroy()


def model_tests():
    shipped = os.path.join(SCRIPTS, "designs.lua")
    f = DesignsFile(shipped)
    check(f.render() == f.text, "the shipped designs.lua: no edits gives back the same text")
    check(f.names() == ["Cordona Arch", "Mall Door", "Garden Ring"], "the shipped examples are read in file order", f.names())
    check(not any(d.raw or d.extras for d in f.designs), "every shipped example is a plain ring design")
    check(all(hd.parse_ring(d.ring) for d in f.designs), "every shipped example names a ring the hub draws")
    raw = open(shipped, "rb").read()
    check(not raw.startswith(b"\xef\xbb\xbf") and b"\r\n" not in raw, "the shipped designs.lua has no BOM and LF line ends")

    d = tempfile.mkdtemp()
    p = os.path.join(d, "designs.lua")
    with open(p, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('-- my notes\nreturn {\n    -- the arch\n    ["Old Arch"] = { ring = "Arch_Con", height = 120, params = { SwirlSpeed = 1 } },\n'
                 '    Plain = { ring = "M_Portal_Garden" },\n    Weird = { ring = "Arch_Col", height = "tall" },\n'
                 '    First = { look = "Niagara_Portal_Dark", ring = "Round_Pri", scale = { 1, 1, 1 } },\n    count = 3,\n}\n')
    f = DesignsFile(p)
    check(f.names() == ["Old Arch", "Plain", "Weird", "First"], "string-keyed tables are designs; other entries are left alone")
    check(f.get("Old Arch").extras == ["params"], "an unknown field is kept as an extra")
    check(f.get("First").extras == ["look", "scale"] and not f.get("First").raw, "the first designer's look / scale fields are kept as extras")
    check(f.get("Weird").raw, "a field the editor can't read makes the design read-only")
    a = f.get("Old Arch")
    a.tint_hex = "#FF8000"
    a.size = [1.2, 2.4]
    a.height = None
    a.name = "New Arch"
    f.get("Weird").name = "Odd"
    f.remove("Plain")
    f.add(Design(name='Quote "Q"', ring="M_Portal_Salem", size=[1.6, 1.6], mhe_height=150))
    f.save()
    out = text(p)
    data = designs_of(p)
    check("-- my notes" in out and "-- the arch" in out, "comments stay")
    check(set(data) == {"New Arch", "Odd", 'Quote "Q"', "First", "count"}, "renamed, removed and added designs land in the file", sorted(data))
    check(data["New Arch"]["tint"] == [1.0, 0.502, 0.0] and data["New Arch"]["size"] == [1.2, 2.4], "edited values written (tint as 0-1 RGB)")
    check("height" not in data["New Arch"], "a height set back to the usual place is removed")
    check(data["New Arch"]["params"] == {"SwirlSpeed": 1.0}, "an unknown field survives an edit")
    check('Odd = { ring = "Arch_Col", height = "tall" }' in out, "a read-only design is kept exactly as written, only renamed")
    check(data['Quote "Q"'] == {"ring": "M_Portal_Salem", "size": [1.6, 1.6], "mheHeight": 150.0}, "a new design is written whole")
    check(os.path.exists(p + ".bak") and not open(p, "rb").read().startswith(b"\xef\xbb\xbf"), "saving keeps a .bak and writes no BOM")
    check(DesignsFile(p).render() == out, "the saved file reads back with nothing left to write")

    with open(p, "wb") as fh:
        fh.write(b"\xef\xbb\xbf" + "return {\r\n    A = { ring = \"Round_Pri\" },\r\n}\r\n".encode())
    f = DesignsFile(p)
    f.get("A").scene = "TC_H_Cabin"
    f.save()
    out = open(p, "rb").read()
    check(not out.startswith(b"\xef\xbb\xbf") and b"\r\n" in out and b"\n" not in out.replace(b"\r\n", b""), "a CRLF file keeps CRLF; the BOM goes")
    f = DesignsFile(os.path.join(d, "missing.lua"))
    check(f.names() == [] and not f.exists and not f.is_dirty(), "no designs.lua: an empty list, nothing to save")
    f.add(Design(name="First", ring="Gothic_Ren", size=[1.0, 2.0]))
    f.save()
    check(designs_of(f.path)["First"] == {"ring": "Gothic_Ren", "size": [1.0, 2.0]}, "the first save creates designs.lua")
    vals = DesignsFile.field_values(Design(name="X", ring="", tint_hex="#FF0000", scene="TC_H_Cabin", size=[2, 2]))
    check(vals["tint"] is None and vals["scene"] is None and vals["size"] is None, "ring settings are not written without a ring")


def data_tests():
    rows = {r["look"]: float(r["LuciDin's height cm"]) for r in csv.DictReader(open(os.path.join(ROOT, "docs", "portal-heights.csv"), encoding="utf-8"))}
    check({k: float(v) for k, v in hd.LOOK_HEIGHTS.items()} == rows, "the editor's heights are LuciDin's sheet")
    check(hd.parse_ring("Arch_Col") == ("geo", "Arch", "Col") and hd.parse_ring("M_Portal_Garden") == ("game", "M_Portal_Garden")
          and hd.parse_ring("Spiral_Big") is None and hd.parse_ring("") is None, "rings are read as Geo, game or nothing")
    check(hd.parse_ring("M_Portal_Arch") is None and "M_Portal_Arch" not in hd.GAME_RING_FILL, "the Night Realm arch is not offered (LuciDin, 16 Nov)")
    check(len(hd.GAME_RINGS) == 10 and len([1 for s in hd.GEO_SHAPES for t in hd.GEO_TYPES]) == 24, "10 game rings and 24 Geo rings")
    check(hd.ring_size("M_Portal_Garden") == (1.36, 1.82) and hd.ring_size("M_Portal_Salem") == (2.42, 2.68)
          and hd.ring_size("M_WorldPortal_Warehouse") == (1.54, 1.84) and set(hd.GAME_RING_SIZE) == set(hd.GAME_RING_FILL),
          "a game ring starts at its game portal's own width and height (CRD-048, measured in the lab), every one of the 10")
    check(hd.ring_shape("M_Portal_Friendly") == "oval" and hd.ring_shape("M_Portal_Torii") == "round" and hd.ring_shape("M_WorldPortal_Warehouse") == "rect",
          "outline: a round ring taller than wide is an oval; Torii stays round; the Mall door a rectangle")
    check(hd.ring_shape("M_WorldPortal_Warehouse") == "rect" and hd.ring_shape("M_Portal_Salem") == "oval" and hd.ring_shape("Gothic_Con") == "gothic"
          and hd.ring_shape("Door_Pri") == "rect" and hd.ring_shape("Oval_Col") == "oval", "each ring's outline shape matches its still")
    check(hd.ring_preview("Arch_Col", "") == (["Geo_Arch_Col.png"], "grey") and hd.ring_preview("M_Portal_Torii", "#2a6bff") ==
          (["M_Portal_Torii--Blue.png", "M_Portal_Torii.png"], "preset") and hd.ring_preview("Door_Pri", "#123456") == (["Geo_Door_Pri.png"], "custom")
          and hd.ring_preview("", "#FF2020") == ([], None), "the preview's file: grey, a preset's own (grey as fallback), custom = grey (CRD-048)")
    check(hd.parse_ring("BlackHole") == ("type", "BlackHole") and hd.ring_label("Rift") == "Special Type: Rift" and hd.ring_size("Tiny") == (0.6, 0.6)
          and hd.ring_shape("LightningSphere") == "round" and hd.ring_shape("Rift") == "rect" and not hd.ring_takes_scene("BlackHole")
          and hd.ring_takes_colour("BlackHole") and hd.ring_takes_colour("Rift") and hd.ring_takes_colour("Arch_Col"),
          "the 4 portal types (CRD-048): labels, sizes, outlines; no scene; Rift takes a colour (CRD-050)")
    check(hd.ring_preview("BlackHole", "#FF2020") == (["BlackHole--Red.png", "BlackHole.png"], "preset") and hd.ring_preview("Rift", "#FF2020") == (["Rift--Red.png", "Rift.png"], "preset"),
          "a type's preview: its own name (a colour picture per preset); Rift too since CRD-050")
    check(pv.design_height(Design(name="t", ring="Tiny")) == hd.LOOK_HEIGHTS["Niagara_Portal_Tiny"] == 128,
          "Tiny sits at the game Tiny portal's height (LuciDin: carry the game's own Tiny height)")
    check(pv.ring_dims(Design(name="s", ring="BlackHole", size=[2.0, 1.0])) == (2.0, 2.0) and pv.design_height(Design(name="r", ring="Rift")) == 158
          and pv.design_height(Design(name="b", ring="BlackHole")) == 2.0 * 50 + hd.RING_LIFT_CM,
          "scale preview: a sphere is round (its width); Rift sits where the game's Rift effects are (158 cm); the rest as rings")
    check([hd.preset_name(h) for _, h in hd.LIGHT_PRESETS] == ["Red", "Orange", "Yellow", "Green", "Blue", "Indigo", "Violet"] and
          hd.preset_name("") is None and hd.preset_name("#FF2021") is None, "the 7 preset colours by name (ROYGBIV), nothing else")
    check(hd.ring_takes_scene("Arch_Ren") and not hd.ring_takes_scene("Arch_Con") and not hd.ring_takes_scene("M_Portal_Salem")
          and hd.ring_takes_scene("M_Portal_Garden"), "which rings take a scene")
    check(hd.PLAYER_HEIGHT_CM == 192 and "96" in hd.PLAYER_HEIGHT_SOURCE, "the player is the game's capsule: 2 x 96 cm")
    check(hd.design_name_problem("") and hd.design_name_problem("/Game/x") and hd.design_name_problem("x" * 41)
          and hd.design_name_problem("ARCH", ["Arch"]) and not hd.design_name_problem("My Arch", ["Arch"]), "name rules")


def preview_tests():
    arch = Design(name="a", ring="Arch_Col", size=[1.0, 2.0], height=128)
    e = pv.extent(arch)
    check((e.width, e.height, e.centre, e.shape) == (1.0, 2.0, 1.28, "arch"), "a ring's outline: its size, its height, its shape")
    check(abs(e.bottom - 0.28) < 1e-9 and abs(e.top - 2.28) < 1e-9, "bottom and top from the centre")
    lay = pv.layout(e, 192, 274, 248, margin=14, top_room=26)
    feet, top, ph = lay.person
    check(abs(ph - lay.scale * 1.92) < 1e-6 and abs(top - (lay.floor - ph)) < 1e-6, "the scientist stands 1.92 m tall at the preview's scale")
    x0, y0, x1, y1 = lay.portal
    check(abs((x1 - x0) - lay.scale * 1.0) < 1e-6 and abs((y1 - y0) - lay.scale * 2.0) < 1e-6, "the outline is 1 x 2 m at the same scale")
    check(abs(y1 - (lay.floor - lay.scale * 0.28)) < 1e-6, "the outline starts 0.28 m above the floor")
    check(x0 > feet and y0 >= 26 and lay.floor <= 248, "player left of the ring, both inside the box")
    big = Design(name="b", ring="Door_Pri", size=[3.5, 6.0], height=350)
    lay2 = pv.layout(pv.extent(big), 192, 274, 248, margin=14, top_room=26)
    check(lay2.scale < lay.scale and lay2.portal[1] >= 26 - 1e-6, "a bigger ring: the scale shrinks so it still fits")
    check(abs(lay2.person[2] / (lay2.portal[3] - lay2.portal[1]) - 1.92 / 6.0) < 1e-6, "player and ring keep their real ratio at any scale")
    check(pv.design_height(Design(name="c", ring="Door_Pri", size=[1.75, 3.0])) == 178, "no height: the ring's bottom 28 cm above the pad (as the hub)")
    g = pv.extent(Design(name="d", ring="M_WorldPortal_Warehouse"))
    check((g.width, g.height, g.shape) == (1.54, 1.84, "rect"), "a game ring with no size: its starting size (the Mall door: half the game's), in its shape")
    check("1.04 x" in pv.ratio_text(pv.extent(Design(name="e", ring="Square_Pri", size=[1, 2.0])), 192), "ratio to the player in words")


def window_tests():
    """The window is locked at 1320 x 790 (LuciDin: CRD-048, height CRD-054) and shrinks evenly when the screen's work area can't hold it."""
    W, H, FW, FH = gui.WINDOW_W, gui.WINDOW_H, gui.FRAME_W, gui.FRAME_H
    check((W, H) == (1320, 790), "the editor's locked size is LuciDin's pick, 1320 x 790")
    check(gui.fit_scale(1.0, 1920, 1040) == 1.0 and gui.fit_scale(1.25, 1920, 1040) == 1.25, "a 1080p screen at 100% and 125%: no shrink")
    for scale, sw, sh in ((1.5, 1920, 1032), (1.0, 1366, 728), (1.0, 1280, 680), (1.75, 2560, 1400), (2.0, 1920, 1040)):
        f = gui.fit_scale(scale, sw, sh)
        check(f <= scale and (W + FW) * f <= sw + 0.5 and (H + FH) * f <= sh + 0.5,
              "%d x %d at %d%%: the window and its frame fit (scale %.2f)" % (sw, sh, scale * 100, f), (f, (W + FW) * f, (H + FH) * f))
    check(gui.fit_scale(1.0, 400, 300) == 0.5, "never below half size")
    src = open(gui.__file__, encoding="utf-8").read()
    main = src[src.index("def main():"):]
    check("root.resizable(False, False)" in main and "root.minsize(" not in main, "the editor window can't be resized or maximized")
    check('root.tk.call("tk", "scaling"' in main and "fit_scale(S, *work_area(root))" in main, "a shrink scales the fonts with the layout (Tk scaling)")


def gui_tests():
    d = tempfile.mkdtemp()
    cfg = os.path.join(d, "config.lua")
    with open(cfg, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('return {\n    portals = {\n        { slot = "A-3", name = "Far Garden", destination = "anteverse_a_start", design = "Cordona Arch" },\n'
                 '        { slot = "A-4", name = "The Train", destination = "train_start", exits = "game" },\n    },\n}\n')
    shutil.copy(os.path.join(SCRIPTS, "designs.lua"), os.path.join(d, "designs.lua"))
    shutil.copy(os.path.join(SCRIPTS, "manual_exits.lua"), os.path.join(d, "manual_exits.lua"))
    prev = os.path.join(d, "previews")
    os.makedirs(prev)
    png(os.path.join(prev, "Geo_Arch_Col.png"), 240, 180)              # grey, 4:3
    png(os.path.join(prev, "Geo_Arch_Col--Green.png"), 150, 220, (0x20, 0xC0, 0x40))   # CRD-048: shot in game in the Green preset, on black
    png(os.path.join(prev, "M_Portal_Garden.png"), 800, 600)          # bigger than any box: shrunk to fit, shape kept
    gui.PREVIEW_DIRS = [prev]
    root = tk.Tk()
    root.withdraw()
    answers, texts = [], []
    gui.ask = lambda *a, **k: answers.pop(0)
    gui.ask_text = lambda parent, title, msg, initial, chk: (lambda t: t if t is not None and not chk(t) else None)(texts.pop(0))   # a refused name = cancelled
    gui.remember_config = lambda p: None
    app = gui.App(root, cfg)
    root.update()
    designs_file = os.path.join(d, "designs.lua")
    before = text(designs_file)

    check(not app.is_dirty(), "starts clean")
    app.show_tab("designer")
    root.update()
    check(app.design_sel == "Cordona Arch" and app.d_title.cget("text") == "Cordona Arch", "the designer opens on the first design")
    check("A-3" in app.d_used.cget("text"), "it says which slots use the design")
    check(app.tab_btns["designer"].cget("text") == "PORTAL DESIGNER  3", "the tab shows how many designs there are")
    check(not hasattr(app, "d_look") and not hasattr(app, "d_scale"), "no base look or look scale in the designer: designs are rings")
    vals = [v for _, _, v in app.d_ring_items() if v is not None]
    heads = [t for t, _, v in app.d_ring_items() if v is None]
    check(heads == ["Cascade", "Geo", "Special"], "RING list groups in LuciDin's order: the game's portals, Geo, Special", heads)
    check(vals == [n for n, *_ in hd.GAME_RINGS] + ["Tiny", "Rift"] + ["Geo:" + sh for sh, *_ in hd.GEO_SHAPES] + ["BlackHole", "LightningSphere"]
          and "M_Portal_Arch" not in vals and "" not in vals,
          "the game's 10 rings, Tiny and Rift; one entry per Geo shape (6); Black Hole and Lightning Sphere; no 'no ring', no Night Realm arch", vals)
    check([v for _, _, v in app.d_interior_items() if v] == ["Con", "Col", "Ren", "Pri"], "INTERIOR offers the four Geo types")
    # CRD-055 (LuciDin, 30 Nov / 1 Dec): no "ring's own scene" in the list; an older design saved with no scene keeps it, labelled
    scenes = app.d_scene_items()
    check([v for _, _, v in scenes if v is not None] == [n for n, _ in hd.SCENES] and not any("own scene" in t.lower() for t, _, _ in scenes)
          and hd.DEFAULT_SCENE == "TC_Portal_Offices" and hd.SCENE_LABELS[hd.DEFAULT_SCENE] == "Facility offices",
          "SCENE lists only the game's scenes: no 'ring's own scene' entry (CRD-055)", scenes)
    check(app.design().scene == "" and app.d_scene.label.cget("text").startswith(hd.OLD_NO_SCENE_LABEL),
          "an older design with no scene keeps it, shown as the ring's own scene (older design)", app.d_scene.label.cget("text"))

    # the slot's look list offers the saved designs
    app.show_tab("room")
    app.select("A-4")
    vals = [v for _, _, v in app.look_items() if v is not None]
    check(all(n in vals for n in ("Cordona Arch", "Mall Door", "Garden Ring")), "each saved design is in the PORTAL LOOK list")
    check(hd.DEFAULT_DESIGN in vals and vals.index(hd.DEFAULT_DESIGN) < vals.index("Cordona Arch"), "the game's looks stay, listed first")
    app.pick_look("Mall Door")
    check(app.cfg.portals["A-4"].design == "Mall Door" and app.look.label.cget("text").startswith("Mall Door"), "a slot takes a design by name")
    app.select("A-3")
    check(app.look.label.cget("text").startswith("Cordona Arch") and app.fx.cget("text") == "GOTO DESIGNER", "a slot that uses a design shows its name")

    # build a new design
    app.show_tab("designer")
    app.d_new()
    dsg = app.design()
    check(app.design_sel == "New design" and dsg.ring == "Arch_Col" and dsg.size == [1.0, 2.0], "NEW makes 'New design', starting from the Arch Colloform ring")
    root.update()
    check(dsg.scene == "TC_Portal_Offices" and app.d_scene.label.cget("text").startswith("Facility offices"),
          "... on Facility offices, the default scene (CRD-055)", app.d_scene.label.cget("text"))
    app.d_new()
    dsg = app.design()
    check(app.design_sel == "New design 2", "a second NEW gets a free name")
    app.d_pick_ring("Gothic_Ren")
    check(dsg.ring == "Gothic_Ren" and dsg.size == [1.0, 2.0], "picking another Geo ring sets its shape's size")
    app.d_size_set(1, 2.6)
    app.d_pick_tint("#2EE65C")
    app.d_pick_scene("TC_Portal_Alps")
    app.d_height_set(160)
    app.d_mhe_toggle()
    app.d_mhe_set(140)
    check(dsg.size == [1.0, 2.6] and dsg.tint_hex == "#2EE65C" and dsg.scene == "TC_Portal_Alps" and dsg.height == 160 and dsg.mhe_height == 140,
          "size, colour, scene, height and MHE height are set")
    app.d_pick_ring("Gothic_Con")
    check(dsg.scene == "" and app.d_scene.enabled is False, "a ring with no scene clears the scene; its scene list is off")
    check(dsg.size == [1.0, 2.6], "another type of the same Geo shape keeps the size")
    app.d_pick_ring("M_Portal_Salem")
    check(dsg.size == [2.42, 2.68] and dsg.tint_hex == "#2EE65C", "a game ring starts at its game portal's own size; the colour stays")
    app.d_pick_ring("Gothic_Con")
    app.d_size_set(1, 2.6)
    app.d_pick_tint("")
    check(dsg.tint_hex == "", "the first colour box puts the ring back to grey")
    # the Geo series as one entry per shape, the interior picked apart (LuciDin, 16 Nov)
    app.d_pick_ring("M_Portal_Torii")
    root.update()
    check(app.d_interior.enabled is False, "INTERIOR is off for a game ring")
    check(dsg.scene == hd.DEFAULT_SCENE, "a ring with a window picked after one without starts on Facility offices (CRD-055)")
    app.d_pick_scene("TC_H_Cabin")
    app.d_pick_ring("M_Portal_Garden")
    check(dsg.scene == "TC_H_Cabin", "... a scene already picked stays when the ring changes")
    app.d_pick_ring("Geo:Square")
    root.update()
    check(dsg.ring == "Square_Col" and dsg.size == [1.0, 1.0] and app.d_interior.enabled and app.d_interior.value == "Col"
          and app.d_ring.value == "Geo:Square", "a Geo shape picked fresh starts as Colloform at its shape's size; RING shows the shape, INTERIOR the type")
    app.d_size_set(0, 1.3)
    app.d_pick_interior("Pri")
    check(dsg.ring == "Square_Pri" and dsg.size == [1.3, 1.0], "INTERIOR changes only the type: the size stays")
    app.d_pick_ring("Geo:Round")
    check(dsg.ring == "Round_Pri" and dsg.size == [1.8, 1.8], "another Geo shape keeps the interior and starts at its own size")
    # the portal types (CRD-048)
    app.d_pick_ring("BlackHole")
    root.update()
    check(dsg.ring == "BlackHole" and dsg.size == [2.0, 2.0] and dsg.scene == "" and app.d_scene.enabled is False,
          "Black Hole: its own starting size, no scene")
    check(str(app.d_swatches[""].cget("background")).lower() == "#000000" and "spaghettify" in app.d_info_tip.text,
          "... the first colour box shows black, its default, and the note says so", app.d_info_tip.text)
    app.d_size_set(0, 1.5)
    check(dsg.size == [1.5, 1.5], "... a sphere is round: setting its width sets its height")
    app.d_pick_tint("#FF2020")
    check(dsg.tint_hex == "#FF2020", "... it takes a colour")
    app.d_pick_ring("Rift")
    root.update()
    msg = app.d_info_tip.text
    check(dsg.tint_hex == "#FF2020" and dsg.size == [2.0, 2.0] and "NOW WITH COLOR" in msg
          and "only the actual crack" in msg, "Rift (CRD-050): the colour is kept, its own size; the note says only the crack takes the colour", msg)
    check(str(app.d_swatches[""].cget("background")).lower() == "#ffffff", "... the first colour box shows white, Rift's default")
    app.d_pick_tint("")
    app.d_pick_tint("#2020FF")
    check(dsg.tint_hex == "#2020FF", "... a colour box sets Rift's colour")
    app.d_pick_tint("")                     # back to no colour, as the steps below expect
    check(dsg.height == 160 and app.d_height.get() == 160, "... a height set for the design stays (Rift's usual one, 158 cm, is checked above)")
    app.d_pick_ring("Gothic_Con")
    app.d_size_set(1, 2.6)

    # duplicate, rename (portals follow), delete (with a confirm; users fall back to the default look)
    app.d_pick("Cordona Arch")
    app.d_duplicate()
    check(app.design_sel == "Cordona Arch copy" and app.design().ring == "Arch_Col", "DUPLICATE copies the design under a new name")
    app.d_pick("Cordona Arch")
    texts.append("Mall Door")
    app.d_rename()
    check(app.design_sel == "Cordona Arch", "renaming to a taken name is refused")
    texts.append("Purple Arch")
    app.d_rename()
    check(app.designs.get("Purple Arch") is not None and app.designs.get("Cordona Arch") is None, "RENAME renames the design")
    check(app.cfg.portals["A-3"].design == "Purple Arch", "the portal that used the old name follows the new one")
    answers.append(0)
    app.d_pick("Mall Door")
    app.d_delete()
    check(app.designs.get("Mall Door") is not None, "DELETE asks first; cancel keeps it")
    answers.append(1)
    app.d_delete()
    check(app.designs.get("Mall Door") is None, "DELETE removes the design after the confirm")
    check(app.cfg.portals["A-4"].design == hd.DEFAULT_DESIGN, "a portal that used it falls back to the default look")

    # preview panel (CRD-048): the game's own picture, grey or in a preset colour; a custom colour shows grey with a note; never tinted here
    def shown():
        ids = [i for i in app.d_still.find_all() if app.d_still.type(i) == "image"]
        if len(ids) != 1:
            return None
        return app.d_still.itemcget(ids[0], "image")

    def img_now():
        name = shown()
        return next((im for im in app.d_images.values() if im is not None and str(im) == name), None)

    app.d_pick("Purple Arch")
    app.d_pick_tint("")
    root.update()
    W, H = app.still_box()
    check(W >= gui.px(gui.STILL_MIN_W) - 2 and H >= gui.px(gui.STILL_MIN_H) - 2, "the preview box is big: 300 x 300 px or more (it takes the room the window leaves)", (W, H))
    check(str(app.d_still.cget("background")).lower() == "#000000", "the preview box is black, like the pictures' background")
    check(app.preview_file(app.design()).endswith("Geo_Arch_Col.png"), "grey: the ring's grey picture from the previews folder")
    img = img_now()
    fills = lambda im, iw, ih: im is not None and abs(im.width() / im.height() - iw / ih) < 0.02 and (
        abs(im.width() - (W - gui.px(4))) <= 1 or abs(im.height() - (H - gui.px(4))) <= 1) and im.width() <= W - gui.px(4) + 1 and im.height() <= H - gui.px(4) + 1
    check(fills(img, 240, 180) and img.width() > 240, "a picture smaller than the box is blown up to fill it, its shape kept (LuciDin's proof of concept)",
          img and (img.width(), img.height(), W, H))
    check(tuple(int(x) for x in img.get(img.width() // 2, img.height() // 2)) == (0x80, 0x80, 0x80) and "Monochrome" in app.d_still_note.cget("text"),
          "grey: as it is (smooth blow-up: a flat picture stays flat, not tinted)")
    app.d_pick_tint("#2EE65C")
    root.update()
    img = img_now()
    check(app.preview_file(app.design()).endswith("Geo_Arch_Col--Green.png") and fills(img, 150, 220),
          "a preset colour: that colour's own in-game picture, filling the box", (app.preview_file(app.design()), img and (img.width(), img.height())))
    mid = tuple(int(x) for x in img.get(img.width() // 2, img.height() // 2))
    check(mid == (0x20, 0xC0, 0x40) and ", Green" in app.d_still_note.cget("text"),
          "... shown as shot, not tinted again", (mid, app.d_still_note.cget("text")))
    app.d_pick_tint("#FF2020")
    root.update()
    check(app.preview_file(app.design()).endswith("Geo_Arch_Col.png") and "No Documented colors" in app.d_still_note.cget("text"),
          "a preset with no picture yet: the grey one, said", app.d_still_note.cget("text"))
    app.d_pick_tint("#123456")
    root.update()
    img = img_now()
    check(app.preview_file(app.design()).endswith("Geo_Arch_Col.png") and tuple(int(x) for x in img.get(img.width() // 2, img.height() // 2)) == (0x80, 0x80, 0x80),
          "a custom colour: the grey picture, untinted")
    check(hd.CUSTOM_COLOUR_NOTE in app.d_still_note.cget("text") and "on-site testing required" in hd.CUSTOM_COLOUR_NOTE,
          "... with the note that a custom colour needs on-site testing (LuciDin)", app.d_still_note.cget("text"))
    app.d_pick("Garden Ring")
    root.update()
    img = img_now()
    check(app.preview_file(app.design()).endswith("M_Portal_Garden.png"), "Garden Ring (a custom colour): the Garden ring's grey picture", app.preview_file(app.design()))
    W, H = app.still_box()
    check(img is not None and img.width() <= W - gui.px(4) and img.height() <= H - gui.px(4) and abs(img.width() / img.height() - 4 / 3) < 0.02,
          "a picture bigger than the box is shrunk to fit, its shape kept", img and (img.width(), img.height(), W, H))
    app.d_pick("New design 2")
    root.update()
    check(shown() is None and "Geo_Gothic_Con.png" in app.d_still_note.cget("text"), "a missing still: a placeholder naming the file it looked for")
    app.d_pick("Purple Arch")
    app.d_pick_tint("")
    root.update()
    app.d_size_set(1, 3.0)
    root.update()
    texts_on = [app.d_scale_cv.itemcget(i, "text") for i in app.d_scale_cv.find_all() if app.d_scale_cv.type(i) == "text"]
    check("Portal 1.00 x 3.00 m" in texts_on and "Portal Specs" in app.d_scale_txt.cget("text") and "Employee 1.92 m" in texts_on, "the scale preview redraws with the new size, next to a 1.92 m player")
    app.d_pick("Garden Ring")
    root.update()
    check([app.d_scale_cv.type(i) for i in app.d_scale_cv.find_withtag("ring")] == ["oval"], "a round game ring is drawn round in the scale preview")
    app.d_pick("Purple Arch")
    root.update()
    check([app.d_scale_cv.type(i) for i in app.d_scale_cv.find_withtag("ring")] == ["line"], "an arched Geo ring is drawn as an arch")
    # the player: LuciDin's picture of the game's scientist (CRD-048), 1.92 m tall, feet on the floor line, background see-through
    pl = app.d_scale_cv.find_withtag("player")
    check(len(pl) == 1 and app.d_scale_cv.type(pl[0]) == "image", "the scale preview's player is LuciDin's scientist picture")
    ext = pv.extent(app.design())
    lay = pv.layout(ext, hd.PLAYER_HEIGHT_CM, gui.px(gui.SCALE_W), gui.px(gui.SCALE_H), margin=gui.px(14), top_room=gui.px(40))
    sci = app.d_scale_cv.itemcget(pl[0], "image")
    simg = next(im for im in app.d_images.values() if im is not None and str(im) == sci)
    check(abs(simg.height() - int(lay.person[2])) <= 1 and abs(simg.width() / simg.height() - 203 / 660) < 0.03,
          "... scaled to the player's 1.92 m at the preview's scale, its shape kept", (simg.width(), simg.height(), lay.person[2]))
    x_, y_ = app.d_scale_cv.coords(pl[0])
    check(abs(y_ - lay.floor) < 1 and app.d_scale_cv.itemcget(pl[0], "anchor") == "s", "... standing on the floor line")
    check(simg.transparency_get(0, 0) and not simg.transparency_get(simg.width() // 2, simg.height() // 2), "... its background see-through, the figure not")
    keep = gui.SCIENTIST_FILES
    gui.SCIENTIST_FILES = [os.path.join(d, "no-scientist.png")]
    app.d_images = {}
    app.d_draw()
    root.update()
    check(not app.d_scale_cv.find_withtag("player") and len(app.d_scale_cv.find_all()) > 12, "picture missing: our own drawn scientist instead")
    gui.SCIENTIST_FILES = keep
    app.d_images = {}
    app.d_draw()

    # save writes both files; the hub's format
    check(app.is_dirty(), "edits make the editor dirty")
    app.save()
    data = designs_of(designs_file)
    check(set(data) == {"Purple Arch", "Garden Ring", "New design", "New design 2", "Cordona Arch copy"}, "designs.lua saved", sorted(data))
    check(data["New design 2"] == {"ring": "Gothic_Con", "size": [1.0, 2.6], "height": 160.0, "mheHeight": 140.0},
          "a new design is written in the hub's format (grey: no tint)", data["New design 2"])
    check(data["Purple Arch"]["size"] == [1.0, 3.0] and "tint" not in data["Purple Arch"], "an edited design is written")
    check(data["New design"].get("scene") == "TC_Portal_Offices", "a new design is saved with scene = Facility offices (CRD-055)", data["New design"])
    check("scene" not in data["Purple Arch"], "an older design with no scene is saved still without one, edited or not (LuciDin, 1 Dec)", data["Purple Arch"])
    conf = text(cfg)
    check('design = "Purple Arch"' in conf and "Mall Door" not in conf, "config.lua follows the rename and the delete")
    check("-- Portal Hub: saved portal designs." in text(designs_file), "the file's comments stay")
    check(not app.is_dirty(), "after saving, nothing is left to save")
    check(before != text(designs_file) and os.path.exists(designs_file + ".bak"), "the old designs.lua is kept as .bak")

    # a designs.lua that can't be read is never written
    with open(designs_file, "w", encoding="utf-8") as fh:
        fh.write("return { broken = ")
    app.do_reload()
    check(app.designs_problem and not app.d_new_btn.enabled, "an unreadable designs.lua: a warning, and the designer is read-only")
    app.save()
    check(text(designs_file) == "return { broken = ", "... and saving leaves it exactly as it was")
    root.destroy()


def main():
    model_tests()
    data_tests()
    alpha_tests()
    preview_tests()
    window_tests()
    gui_tests()
    print(f"{checks} checks, {fails} failed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
