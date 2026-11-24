"""Turns the lab's stills run (CRD-046) into the config editor's preview pictures.

The lab's stills mode ([ -> stills, SCROLL LOCK x4) shoots every portal design with the game's own screenshot command and notes each
shot (design, time) in stills.txt next to the lab. This script pairs the game's screenshots with those notes by time, crops every
shot with the same 4:3 box, sizes it alike and writes one PNG per design into tools/PortalHubConfig/previews/, plus index.json.

    python tools/dev/make_previews.py                       # the last run, found in the installed lab; game screenshots folder
    python tools/dev/make_previews.py --check               # only list the pairing, write nothing
    python tools/dev/make_previews.py --box 0.25,0.05,0.5,0.9 --size 400    # own box (fractions), 400 x 300
    python tools/dev/make_previews.py --key none            # a rings run without the green key

Rings run (the lab's rings mode, CRD-047): the 34 ring stills shot grey in front of a green screen. The run line in stills.txt says
"rings", and then the green is keyed out to transparency (PNG alpha) by default (--key auto); the editor (CRD-044) multiplies the grey
pixels by the chosen colour, so no green may be left in them.

Colours run (the lab's colours mode, CRD-048): each of the 34 rings shot grey and in the config editor's 7 preset colours
(Red ... Violet) on a black background. LuciDin, 16 Nov: "only do previews of the in-game colors (ROYGBIV)", "trim the previews to
include the solid black background", "full sized". So a colours run is cropped tight around the portal on its black background (one
box per ring, the same for its 8 shots, so a colour change doesn't jump), kept at the screenshot's own pixels (LuciDin: "Full size":
about 200 px per metre at the lab's 439 cm framing) as 256-colour PNGs, never keyed and never greyed. Names: <ring>.png (grey),
<ring>--<Colour>.png; the four portal types the same way (Rift too since CRD-050, its crack coloured).

    python tools/dev/make_previews.py                       # a colours run: crop on black, full size, 256 colours

Game assets (LuciDin, 15 Nov): the pictures show the game's own looks, rings, scenery and cube maps; he OK'd committing and shipping
all of them ("Commit all the shots ... 4:3"). Anything new that ships game assets needs his OK first.
"""
import argparse
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "PortalHubConfig"))
import hubdata  # noqa: E402

OUT_DIR = os.path.join(ROOT, "tools", "PortalHubConfig", "previews")
LAB_STILLS = os.path.join("AbioticFactor", "Binaries", "Win64", "ue4ss", "Mods", "PortalMaterialLab", "stills.txt")   # under the game folder, as install_check.REL_WIN64
SHOTS_DIR = os.path.join(os.environ.get("LOCALAPPDATA", ""), "AbioticFactor", "Saved", "Screenshots")
GAME_FILE = os.path.join(os.environ.get("APPDATA", ""), "PortalHubConfig", "game-path.txt")
GEO_SHAPES = ("Arch", "Gothic", "Square", "Door", "Round", "Oval")     # the lab's LK.GEO_SHAPES / LK.GEO_TYPES order
GEO_TYPES = ("Con", "Col", "Ren", "Pri")
# the game's ring materials on the mesh ring (the lab's LK.TINT_RINGS without the plain window; CRD-044's optional ring stills)
# M_Portal_Arch (Night Realm's arch) is out: it draws nothing on the flat ring, and LuciDin dropped it from the designer (16 Nov, CRD-044)
RINGS = ("M_Portal_Friendly_White", "M_Portal_Friendly", "M_Portal_Garden", "M_Portal_Torii", "M_Portal_Salem", "M_Portal_Shadowgate2",
         "M_Portal_Shadowgate_Blue", "M_Portal_Botanical_Green", "M_Portal_Botanical_Red", "M_WorldPortal_Warehouse")
SIZE = 320      # picture width in pixels; the height follows the 4:3 shape (LuciDin, 15 Nov: "a 4:3 perspective")
ASPECT = (4, 3)
# green key (CRD-047): a pixel is green screen as far as its green rises above its red and blue; the screen's own colour is read from
# the picture's border. Below KEY_MIN of the screen's green excess a pixel stays whole, above KEY_MAX it is gone.
KEY_MIN, KEY_MAX = 0.06, 0.94
KEY_BORDER = 3          # pixels of the border the screen colour is read from
KEY_GREEN = 40          # a border pixel counts as green screen when its green is this much above its red and blue (0-255)
SKEW = 1.0      # seconds: the lab's os.time() is whole seconds; a file may carry a time a little before the note's


def ring_keys():
    """The 34 rings in the lab's rings / colours order: the 24 Geo rings, then the 10 game rings."""
    return ["Geo_%s_%s" % (s, t) for s in GEO_SHAPES for t in GEO_TYPES] + list(RINGS)


def design_keys():
    """Every design in the lab's run order: the game's 32 looks (the editor's DESIGN_NAMES), the 24 Geo rings, the 10 game rings."""
    return list(hubdata.DESIGN_NAMES) + ring_keys()


COLOURS = [n for n, _ in hubdata.LIGHT_PRESETS]    # the editor's preset colours, as the lab's colours mode shoots them (CRD-048)
COLOUR_SEP = "--"


TYPE_KEYS = [n for n, *_ in hubdata.PORTAL_TYPES]               # the four portal types (CRD-048), shot after the rings
TYPE_COLOUR = {n: c for n, _, _, _, _, c in hubdata.PORTAL_TYPES}


def colour_keys():
    """The colours run's shots in the lab's order: each ring grey (its own key), then <ring>--<Colour> for the 7 presets; then the four
    portal types the same way (a type that takes no colour once; none since CRD-050)."""
    return ([k for r in ring_keys() for k in [r] + [r + COLOUR_SEP + c for c in COLOURS]]
            + [k for t in TYPE_KEYS for k in [t] + ([t + COLOUR_SEP + c for c in COLOURS] if TYPE_COLOUR[t] else [])])


def base_of(key):
    """The design a shot belongs to (a colour shot's ring), and its colour or None."""
    if COLOUR_SEP in key:
        b, c = key.split(COLOUR_SEP, 1)
        return b, c
    return key, None


def kind_of(key):
    key = base_of(key)[0]
    if key in TYPE_KEYS:
        return "type"
    if key.startswith("Geo_"):
        return "geo"
    return "ring" if key.startswith("M_") else "game"


def licence_of(key):
    return "own ring on game scenery" if kind_of(key) == "geo" else "game screenshot"


def find_stills():
    """stills.txt in the installed lab: the GUI's remembered game folder, else the Steam libraries."""
    hints = []
    try:
        with open(GAME_FILE, encoding="utf-8") as f:
            hints.append(f.read().strip())
    except OSError:
        pass
    try:
        import install_check
        game = install_check.find_game(hints=hints)
    except Exception:
        game = hints[0] if hints else None
    return os.path.join(game, LAB_STILLS) if game else None


def read_run(path, run=-1):
    """The shot and skip notes of one run in stills.txt (the last by default): a list of dicts (i, key, kind, t, skip), plus the run's
    start time and its mode ("stills", or "rings" for the grey rings pass; runs before CRD-047 have none: "stills"). The test shot
    (kind 'test') is left out."""
    runs = []
    with open(path, encoding="utf-8") as f:
        for raw in f:
            parts = raw.rstrip("\r\n").split("\t")
            if parts[0] == "run" and len(parts) >= 2:
                runs.append({"t": int(parts[1]), "entries": [], "mode": parts[5] if len(parts) >= 6 and parts[5] else "stills"})
            elif parts[0] in ("shot", "skip") and len(parts) >= 5 and runs:
                if parts[3] == "test":
                    continue
                runs[-1]["entries"].append({"i": int(parts[1]), "key": parts[2], "kind": parts[3], "t": int(parts[4]),
                                            "skip": parts[0] == "skip"})
    if not runs:
        raise SystemExit("no run in %s (the lab writes one on the 4th SCROLL LOCK in stills mode)" % path)
    return runs[run]["entries"], runs[run]["t"], runs[run]["mode"]


def list_shots(folder, since):
    """The game's PNG screenshots (ScreenShotNNNNN.png) under folder made at or after since (seconds), oldest first: [(mtime, path)]."""
    found = []
    for p in glob.glob(os.path.join(folder, "**", "ScreenShot*.png"), recursive=True):   # the game's own names only, not cut-outs beside them
        m = os.path.getmtime(p)
        if m >= since - SKEW:
            found.append((m, p))
    return sorted(found)


def pair(entries, shots):
    """Gives each shot to the last note made at or before its time (notes are >= 3 s apart). Returns ({key: path}, problems)."""
    taken = [e for e in entries if not e["skip"]]
    got, problems = {}, []
    for m, p in shots:
        owner = None
        for e in taken:
            if e["t"] <= m + SKEW:
                owner = e
        if owner is None:
            continue
        if owner["key"] in got:
            problems.append("%s: more than one screenshot (kept %s, not %s)" % (owner["key"], os.path.basename(got[owner["key"]]), os.path.basename(p)))
            continue
        got[owner["key"]] = p
    for e in taken:
        if e["key"] not in got:
            problems.append("%s: no screenshot found" % e["key"])
    for e in entries:
        if e["skip"]:
            problems.append("%s: skipped in the game (could not be put on)" % e["key"])
    return got, problems


def crop_box(width, height, box=None):
    """Pixel box (left, top, right, bottom): the given fractions of the frame, or by default the centred 4:3 box of the full height
    (a 16:9 shot loses a little at each side; nothing is cut off the top or bottom, so tall portals stay whole)."""
    if box:
        x, y, w, h = box
        return (round(x * width), round(y * height), round((x + w) * width), round((y + h) * height))
    aw, ah = ASPECT
    w, h = min(width, height * aw // ah), min(height, width * ah // aw)
    left, top = (width - w) // 2, (height - h) // 2
    return (left, top, left + w, top + h)


def out_size(size=SIZE):
    return (size, size * ASPECT[1] // ASPECT[0])


def screen_colour(im):
    """The green screen's colour: the median of the border pixels that are clearly green, or None when the border has none."""
    w, h = im.size
    px = im.load()
    found = []
    for y in range(h):
        for x in range(w):
            if KEY_BORDER <= x < w - KEY_BORDER and KEY_BORDER <= y < h - KEY_BORDER:
                continue
            r, g, b = px[x, y][:3]
            if g - max(r, b) >= KEY_GREEN:
                found.append((r, g, b))
    if not found:
        return None, 0.0
    n = (w * h) - max(0, w - 2 * KEY_BORDER) * max(0, h - 2 * KEY_BORDER)
    mid = len(found) // 2
    return tuple(sorted(c[i] for c in found)[mid] for i in range(3)), len(found) / n


def key_green(im, screen):
    """RGBA picture with the green screen keyed out. A pixel is taken as a mix of the (grey) ring and the screen: its green excess over
    red and blue, against the screen's, gives how much screen is in it; that share of the screen is taken out of its colour, and any
    green left over in a part-keyed pixel is cut back to its red / blue (despill). Returns (picture, share of pixels fully keyed)."""
    from PIL import Image
    kr, kg, kb = screen
    kex = float(kg - max(kr, kb))
    src = list(im.convert("RGB").getdata())
    out = []
    gone = 0
    for r, g, b in src:
        a = 1.0 - (g - max(r, b)) / kex
        if a <= KEY_MIN:
            out.append((0, 0, 0, 0))
            gone += 1
            continue
        if a >= KEY_MAX:
            out.append((r, g, b, 255))
            continue
        fr, fg, fb = ((v - (1.0 - a) * k) / a for v, k in ((r, kr), (g, kg), (b, kb)))
        fg = min(fg, max(fr, fb))
        out.append(tuple(max(0, min(255, int(round(v)))) for v in (fr, fg, fb)) + (int(round(a * 255)),))
    res = Image.new("RGBA", im.size)
    res.putdata(out)
    return res, gone / len(src)


def locate(cut, full):
    """Where a trimmed cut-out (RGBA) sits in its full screenshot (RGB): (x, y, mean difference over its opaque pixels; 0 = exact).
    Starts at the centre of the frame's bright pixels and searches around it, coarse then fine."""
    from PIL import ImageChops, ImageStat
    alpha = cut.split()[3]
    rgb = cut.convert("RGB")
    opaque = max(1, sum(alpha.point(lambda v: 1 if v else 0).histogram()[1:]))
    bright = full.convert("L").point(lambda v: 255 if v > 40 else 0).getbbox() or (0, 0, full.width, full.height)
    cx = (bright[0] + bright[2]) // 2 - cut.width // 2
    cy = (bright[1] + bright[3]) // 2 - cut.height // 2

    def score(x, y):
        if x < 0 or y < 0 or x + cut.width > full.width or y + cut.height > full.height:
            return None
        diff = ImageChops.difference(full.crop((x, y, x + cut.width, y + cut.height)), rgb).convert("L")
        return ImageStat.Stat(ImageChops.multiply(diff, alpha)).sum[0]

    best = None
    for step, reach, around in ((4, 80, (cx, cy)), (1, 4, None)):
        ox, oy = around or best[1:]
        for dy in range(-reach, reach + 1, step):
            for dx in range(-reach, reach + 1, step):
                s = score(ox + dx, oy + dy)
                if s is not None and (best is None or s < best[0]):
                    best = (s, ox + dx, oy + dy)
    if best is None:
        return 0, 0, 255.0
    return best[1], best[2], best[0] / opaque


def find_cutout(folder, shot):
    """A trimmed transparent export of this screenshot in folder: a PNG whose name ends in _<screenshot name> (as an image editor's
    layer export names them, e.g. ScreenTrans__0033_ScreenShot00001.png), or None."""
    if not folder:
        return None
    end = "_" + os.path.basename(shot)
    for name in sorted(os.listdir(folder)):
        if name.endswith(end):
            return os.path.join(folder, name)
    return None


BLACK_MIN = 12          # a pixel brighter than this (0-255 luminance) above the background's own level is part of the portal
BLACK_LIFT = 6          # ... where the background's level is its border's 99th percentile plus this
BLACK_MARGIN = 12       # pixels of black kept around the portal (in the screenshot's own pixels)
BLACK_SCALE = 1.0       # a colours run's pictures at the screenshot's own pixels (LuciDin, 16 Nov: "Full size": ~200 px per metre, sharp when
                        # the editor's preview fills its box; a 3 m Door ~860 px tall)
BLACK_COLOURS = 256     # ... saved as 256-colour PNGs (dithered) to keep the 297 pictures to ~27 MB; 0 = full colour
# LuciDin's crop for the colours run (16 Nov, his example on the Black Hole shot of his grid backdrop: "Crop all previews to these
# dimensions"): one fixed box, left, top, width, height in the 1920 x 1080 screenshot, centred on the portal, kept at full size with
# the grid ("I made the grid as the backdrop on purpose so that the edges are cleanly noticed").
FIXED_BOX = (561, 90, 794, 900)
FIXED_SCALE = 0.5       # ... then halved to 397 x 450 (LuciDin: "we won't need the full size images if they're cropped"): the editor's
                        # locked window never shows the preview taller than ~420 px


def make_fixed(src, dst, box=FIXED_BOX, colours=BLACK_COLOURS, scale=FIXED_SCALE):
    """One shot cropped to box (left, top, width, height in pixels; scaled with the screenshot when it isn't 1920 wide), then sized by
    scale, no key, no grey; a palette PNG of colours colours (0 = RGB). Returns a note."""
    from PIL import Image
    with Image.open(src) as im:
        im = im.convert("RGB")
        k = im.width / 1920.0
        x, y, w, h = (round(v * k) for v in box)
        out = im.crop((x, y, x + w, y + h))
    if scale != 1.0:
        out = out.resize((max(1, round(out.width * scale)), max(1, round(out.height * scale))), Image.LANCZOS)
    if colours:
        out = out.quantize(colors=colours, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
    out.save(dst, "PNG", optimize=True)
    return "fixed box %d,%d %dx%d -> %dx%d" % (x, y, w, h, out.width, out.height) + (", %d colours" % colours if colours else "")


def black_level(im):
    """The level (0-255) above which a pixel of this shot is portal, not the black background: its border's 99th percentile + a lift."""
    lum = im.convert("L")
    w, h = lum.size
    px = lum.load()
    border = [px[x, y] for x in range(0, w, 2) for y in (0, 1, 2, h - 3, h - 2, h - 1)]
    border += [px[x, y] for y in range(0, h, 2) for x in (0, 1, 2, w - 3, w - 2, w - 1)]
    border.sort()
    return max(BLACK_MIN, border[int(len(border) * 0.99)] + BLACK_LIFT)


def content_box(im):
    """The box (left, top, right, bottom) around everything brighter than the background, or None for an all-black shot."""
    t = black_level(im)
    return im.convert("L").point(lambda v: 255 if v > t else 0).getbbox()


def union_box(boxes, size, margin=BLACK_MARGIN):
    """One box holding every box given, with margin, inside the frame (width, height)."""
    boxes = [b for b in boxes if b]
    if not boxes:
        return None
    w, h = size
    return (max(0, min(b[0] for b in boxes) - margin), max(0, min(b[1] for b in boxes) - margin),
            min(w, max(b[2] for b in boxes) + margin), min(h, max(b[3] for b in boxes) + margin))


def make_black_set(paths, out_dir, scale=BLACK_SCALE, colours=BLACK_COLOURS):
    """A colours run's shots of one ring ({key: screenshot}): one tight box around the portal over all of them (on its black
    background), each cropped with it and kept at scale of its own pixels, no key, no grey; colours > 0 saves a palette PNG of that many
    colours (dithered), else RGB. Returns {key: note}."""
    from PIL import Image
    ims = {}
    for key, p in paths.items():
        with Image.open(p) as im:
            ims[key] = im.convert("RGB")
    size = next(iter(ims.values())).size
    box = union_box([content_box(im) for im in ims.values()], size)
    notes = {}
    for key, im in ims.items():
        if box is None:
            out, note = im, "WARNING: nothing brighter than the background (all black?): not cropped"
        else:
            out = im.crop(box)
            note = "crop on black %d,%d %dx%d" % (box[0], box[1], box[2] - box[0], box[3] - box[1])
        if scale != 1.0:
            out = out.resize((max(1, round(out.width * scale)), max(1, round(out.height * scale))), Image.LANCZOS)
        size = out.size
        if colours:
            out = out.quantize(colors=colours, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.FLOYDSTEINBERG)
        out.save(os.path.join(out_dir, key + ".png"), "PNG", optimize=True)
        notes[key] = note + ", %dx%d" % size + (", %d colours" % colours if colours else "")
    return notes


# sizes run (the lab's sizes mode, CRD-048): each game look with only its ring part on, then its ring material on our plane at 1.8 m, at
# the same place. The hub draws a game ring so that it is seen at the design's size (the plane = size / fill), so a game ring drawn at
#   width  = look box width  / plane ring box width  x (fill x 1.8 m)      (and the same for height)
# is seen exactly as big as the game's own portal: those are its starting width and height.
SIZE_LOOK, SIZE_RING = "size_look:", "size_ring:"


def measure_sizes(entries, got, fills, plane=1.8):
    """{ring material: (width m, height m, note)} from a sizes run's paired shots ({key: screenshot}); fills = {ring: fill}."""
    from PIL import Image
    boxes = {}
    for key, p in got.items():
        with Image.open(p) as im:
            boxes[key] = content_box(im.convert("RGB"))
    out, look = {}, None
    for e in entries:
        k = e["key"]
        if k.startswith(SIZE_LOOK):
            look = k[len(SIZE_LOOK):]
            continue
        if not k.startswith(SIZE_RING) or look is None:
            continue
        ring = k[len(SIZE_RING):]
        lb, rb = boxes.get(SIZE_LOOK + look), boxes.get(k)
        if not (lb and rb and ring in fills):
            out[ring] = (None, None, "not measured (%s)" % ("no shot" if not (lb and rb) else "unknown ring"))
            continue
        seen = fills[ring] * plane
        w = (lb[2] - lb[0]) / float(rb[2] - rb[0]) * seen
        h = (lb[3] - lb[1]) / float(rb[3] - rb[1]) * seen
        out[ring] = (round(w, 2), round(h, 2), "%s %dx%d px, its ring on our plane %dx%d px (seen %.2f m)" % (
            look, lb[2] - lb[0], lb[3] - lb[1], rb[2] - rb[0], rb[3] - rb[1], seen))
    return out


CUT_MAX_ERR = 2.0   # mean difference (0-255) over a cut-out's opaque pixels above which it is not where it was cut from


def make_picture(src, dst, size=SIZE, box=None, key=False, grey=False, cutout=None):
    """Crops and sizes one shot; with key, keys the green screen out (after sizing: a sized pixel is still a mix of ring and screen);
    with grey, turns it fully grey. With cutout (LuciDin's trimmed transparent export of this shot, 16 Nov), the cut-out is put back
    where it sits in the shot on a transparent frame first, so every picture keeps the same framing and scale (CRD-044's scale preview
    counts on ~45 px per metre) and shows nothing but the portal. Returns a note for the listing ("" with none of these)."""
    from PIL import Image
    note = ""
    with Image.open(src) as im:
        im = im.convert("RGB")
        if cutout:
            with Image.open(cutout) as c:
                cut = c.convert("RGBA")
            x, y, err = locate(cut, im)
            frame = Image.new("RGBA", im.size, (0, 0, 0, 0))
            frame.paste(cut, (x, y))
            note = "cut-out %s at %d,%d (%dx%d, difference %.2f)" % (os.path.basename(cutout), x, y, cut.width, cut.height, err)
            if err > CUT_MAX_ERR:
                note += "; WARNING: the cut-out doesn't match this shot"
            im, key = frame.convert("RGBa"), False
        out = im.crop(crop_box(im.width, im.height, box)).resize(out_size(size), Image.LANCZOS)
        if out.mode == "RGBa":
            out = out.convert("RGBA")
    if key:
        screen, share = screen_colour(out)
        if screen is None:
            note = "NO green on the border: not keyed"
        else:
            out, gone = key_green(out, screen)
            note = "keyed: screen %d,%d,%d (%.0f%% of the border), %.0f%% transparent" % (screen + (share * 100, gone * 100))
            if share < 0.9:
                note += "; WARNING: border not all green (something else in the frame?)"
    if grey:
        out = to_grey(out)
        note = (note + "; " if note else "") + "grey"
    out.save(dst, "PNG", optimize=True)
    return note


def to_grey(im):
    """Every pixel to its own grey (Rec. 709 luminance), alpha kept: LuciDin, 16 Nov, the ring stills fully grey ("it makes the shots
    easier"), so a colour baked into a ring's texture or the window rings' scene doesn't get tinted twice in the editor."""
    from PIL import Image
    bands = im.split()
    grey = Image.merge("RGB", bands[:3]).convert("L", (0.2126, 0.7152, 0.0722, 0))
    if len(bands) == 4:
        return Image.merge("RGBA", (grey, grey, grey, bands[3]))
    return Image.merge("RGB", (grey, grey, grey))


def write_index(out_dir, size=SIZE):
    """index.json: every design that has a picture in out_dir, in the lab's order; a ring's preset-colour pictures (CRD-048) right
    after its grey one."""
    from PIL import Image
    designs = []
    order = list(hubdata.DESIGN_NAMES) + colour_keys()
    for key in order:
        name = key + ".png"
        path = os.path.join(out_dir, name)
        if os.path.isfile(path):
            d = {"key": key, "file": name, "kind": kind_of(key), "licence": licence_of(key)}
            ring, colour = base_of(key)
            if colour:
                d["ring"], d["colour"] = ring, colour
            try:
                with Image.open(path) as im:
                    if "A" in im.getbands():
                        d["alpha"] = True     # green screen keyed out: a grey ring for the editor to tint (CRD-047)
                    d["size"] = list(im.size)
            except OSError:
                pass
            designs.append(d)
    index = {"version": 1, "size": list(out_size(size)), "designs": designs,
             "note": "Screenshots from the game (its looks, rings, scenery and cube maps; Geo = our own ring on that scenery), "
                     "committed and shipped with LuciDin's OK (15 Nov 2026). Made by tools/dev/make_previews.py from the lab's stills run (CRD-046). "
                     "alpha = a ring shot grey on a green screen with the green keyed out, for the editor to tint (CRD-047). "
                     "colour = a ring shot in game in one of the editor's preset colours, cropped on its black background (CRD-048).",
             "colours": COLOURS}
    with open(os.path.join(out_dir, "index.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(index, f, indent=1)
        f.write("\n")
    return designs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--stills", help="stills.txt (default: the installed lab's)")
    ap.add_argument("--shots", default=SHOTS_DIR, help="the game's screenshot folder (default: %(default)s)")
    ap.add_argument("--out", default=OUT_DIR, help="where the previews go (default: tools/PortalHubConfig/previews)")
    ap.add_argument("--size", type=int, default=SIZE, help="picture width in pixels, 4:3 (default: %(default)s)")
    ap.add_argument("--box", help="crop box as fractions of the frame: left,top,width,height (default: the centred 4:3 box)")
    ap.add_argument("--run", type=int, default=-1, help="which run in stills.txt (default: -1, the last)")
    ap.add_argument("--check", action="store_true", help="list the pairing only, write nothing")
    ap.add_argument("--key", choices=("auto", "green", "none"), default="auto",
                    help="green screen key: auto = for a rings run (CRD-047), green = always, none = never (default: %(default)s)")
    ap.add_argument("--cutouts", help="folder of trimmed transparent exports of the run's screenshots (names ending _ScreenShotNNNNN.png): "
                    "each is put back in place on a transparent frame instead of the shot's background")
    ap.add_argument("--grey", choices=("auto", "on", "off"), default="auto",
                    help="turn the pictures fully grey: auto = for a rings run (LuciDin, 16 Nov), on = always, off = never (default: %(default)s)")
    ap.add_argument("--crop", choices=("auto", "fixed", "black", "frame"), default="auto",
                    help="fixed = LuciDin's one box for every picture at full size (--crop-px; CRD-048); black = tight around the portal on a "
                         "black background, one box per ring; frame = the 4:3 box sized to --size; auto = fixed for a colours run, else frame "
                         "(default: %(default)s)")
    ap.add_argument("--crop-px", default=",".join(str(v) for v in FIXED_BOX),
                    help="with --crop fixed: left,top,width,height in pixels of a 1920 x 1080 shot (default: %(default)s)")
    ap.add_argument("--scale", type=float, default=None,
                    help="the pictures at this share of the screenshot's own pixels: --crop black (default %s) and --crop fixed (default %s)"
                         % (BLACK_SCALE, FIXED_SCALE))
    ap.add_argument("--colours", type=int, default=BLACK_COLOURS,
                    help="with --crop black: a palette PNG of this many colours (2-256), 0 = full colour (default: %(default)s)")
    a = ap.parse_args(argv)
    stills = a.stills or find_stills()
    if not stills or not os.path.isfile(stills):
        print("stills.txt not found (%s); give it with --stills" % stills)
        return 2
    box = tuple(float(v) for v in a.box.split(",")) if a.box else None
    if box and (len(box) != 4 or min(box) < 0 or box[0] + box[2] > 1 or box[1] + box[3] > 1):
        print("--box needs four fractions left,top,width,height inside the frame")
        return 2
    entries, started, mode = read_run(stills, a.run)
    if mode == "sizes":         # CRD-048: measure the game portals' own width and height; writes no picture
        got, problems = pair(entries, list_shots(a.shots, started))
        sizes = measure_sizes(entries, got, dict(hubdata.GAME_RING_FILL))
        print("sizes run: %d notes, %d paired; each game ring's starting size so it is seen as big as its game look:" % (len(entries), len(got)))
        for ring, (w, h, note) in sizes.items():
            print("  %-26s %s   %s" % (ring, "%.2f x %.2f m" % (w, h) if w else "-", note))
        for p in problems:
            print("  ! " + p)
        return 0 if not problems and all(v[0] for v in sizes.values()) else 1
    keyed = a.key == "green" or (a.key == "auto" and mode == "rings")
    grey = a.grey == "on" or (a.grey == "auto" and mode == "rings")
    fixed = a.crop == "fixed" or (a.crop == "auto" and mode == "colours")
    black = a.crop == "black"
    if a.scale is None:
        a.scale = FIXED_SCALE if fixed else BLACK_SCALE
    try:
        fbox = tuple(int(v) for v in a.crop_px.split(","))
    except ValueError:
        fbox = ()
    if fixed and (len(fbox) != 4 or min(fbox) < 0 or fbox[2] < 16 or fbox[3] < 16 or fbox[0] + fbox[2] > 1920 or fbox[1] + fbox[3] > 1080):
        print("--crop-px needs left,top,width,height inside a 1920 x 1080 shot")
        return 2
    if (black or fixed) and not 0.05 <= a.scale <= 1.0:
        print("--scale needs a share between 0.05 and 1")
        return 2
    if (black or fixed) and a.colours and not 2 <= a.colours <= 256:
        print("--colours needs 2-256, or 0 for full colour")
        return 2
    shots = list_shots(a.shots, started)
    got, problems = pair(entries, shots)
    order = list(hubdata.DESIGN_NAMES) + colour_keys()
    unknown = sorted(set(got) - set(order))
    print("%s run with %d notes, %d screenshots since it started, %d paired%s" % (mode, len(entries), len(shots), len(got),
                                                                                  ("; green screen keyed out" if keyed else "") + ("; made grey" if grey else "")
                                                                                  + ("; cropped on black at %.2f of full size%s" % (a.scale, ", %d colours" % a.colours if a.colours else "") if black else "")
                                                                                  + ("; LuciDin's fixed box %s at %.2f of full size%s" % (a.crop_px, a.scale, ", %d colours" % a.colours if a.colours else "") if fixed else "")))
    for key in order:
        if key in got:
            print("  %-34s <- %s" % (key, os.path.basename(got[key])))
    for p in problems:
        print("  ! " + p)
    for k in unknown:
        print("  ! %s: not a known design (left out)" % k)
    if a.check:
        return 0 if not problems else 1
    os.makedirs(a.out, exist_ok=True)
    written = 0
    if fixed:       # LuciDin's one box for every picture (CRD-048)
        for design in [k for k in order if k in got and k not in unknown]:
            note = make_fixed(got[design], os.path.join(a.out, design + ".png"), fbox, a.colours, a.scale)
            print("  %-34s %s" % (design, note))
            written += 1
        got = {}
    if black:       # one box per ring over all its shots (grey and colours), so the pictures of one ring line up
        groups = {}
        for design, path in got.items():
            if design not in unknown:
                groups.setdefault(base_of(design)[0], {})[design] = path
        for ring in [k for k in order if k in groups]:
            for design, note in make_black_set(groups[ring], a.out, a.scale, a.colours).items():
                print("  %-34s %s" % (design, note))
                if "WARNING" in note:
                    problems.append("%s: %s" % (design, note))
                written += 1
        got = {}
    for design, path in got.items():
        if design in unknown:
            continue
        note = make_picture(path, os.path.join(a.out, design + ".png"), a.size, box, keyed, grey, find_cutout(a.cutouts, path))
        if note:
            print("  %-34s %s" % (design, note))
            if "NO green" in note or "WARNING" in note:
                problems.append("%s: %s" % (design, note))
        written += 1
    designs = write_index(a.out, a.size)
    print("wrote %d picture(s) and index.json (%d designs listed) in %s" % (written, len(designs), a.out))
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
