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


def design_keys():
    """Every design in the lab's run order: the game's 32 looks (the editor's DESIGN_NAMES), the 24 Geo rings, the 10 game rings."""
    return list(hubdata.DESIGN_NAMES) + ["Geo_%s_%s" % (s, t) for s in GEO_SHAPES for t in GEO_TYPES] + list(RINGS)


def kind_of(key):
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
    """index.json: every design that has a picture in out_dir, in the lab's order."""
    from PIL import Image
    designs = []
    for key in design_keys():
        name = key + ".png"
        path = os.path.join(out_dir, name)
        if os.path.isfile(path):
            d = {"key": key, "file": name, "kind": kind_of(key), "licence": licence_of(key)}
            try:
                with Image.open(path) as im:
                    if "A" in im.getbands():
                        d["alpha"] = True     # green screen keyed out: a grey ring for the editor to tint (CRD-047)
            except OSError:
                pass
            designs.append(d)
    index = {"version": 1, "size": list(out_size(size)), "designs": designs,
             "note": "Screenshots from the game (its looks, rings, scenery and cube maps; Geo = our own ring on that scenery), "
                     "committed and shipped with LuciDin's OK (15 Nov 2026). Made by tools/dev/make_previews.py from the lab's stills run (CRD-046). "
                     "alpha = a ring shot grey on a green screen with the green keyed out, for the editor to tint (CRD-047)."}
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
    keyed = a.key == "green" or (a.key == "auto" and mode == "rings")
    grey = a.grey == "on" or (a.grey == "auto" and mode == "rings")
    shots = list_shots(a.shots, started)
    got, problems = pair(entries, shots)
    unknown = sorted(set(got) - set(design_keys()))
    print("%s run with %d notes, %d screenshots since it started, %d paired%s" % (mode, len(entries), len(shots), len(got),
                                                                                  ("; green screen keyed out" if keyed else "") + ("; made grey" if grey else "")))
    for key in design_keys():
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
