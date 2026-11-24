# Checks tools/dev/make_previews.py (CRD-046) on a made-up stills run: notes in stills.txt paired with screenshots by time (the last
# run only, the test shot and older screenshots left out, a skipped design and a missing shot reported), every picture cropped with
# the same 4:3 box and sized alike (320 x 240), file names = design keys, index.json with the licence per design, --check writes
# nothing, M_Portal_Arch (dropped, CRD-047) is no design any more. CRD-047: a rings run (run line ends in "rings") is keyed:
# the green screen goes transparent, grey ring pixels stay grey, half-mixed edge pixels come out grey and part see-through. CRD-048: a
# colours run (run line ends in "colours") is cropped tight on its black background, one box per ring, at half size, named <ring>--<Colour>.
import io
import json
import os
import sys
import tempfile
import contextlib

S = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(S, ".."))
import make_previews as mp  # noqa: E402
from PIL import Image  # noqa: E402

results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond)))
    print(("PASS  " if cond else "FAIL  ") + name + (("   -> " + str(detail)) if detail and not cond else ""))


def shot(folder, name, when, colour=(200, 30, 30), size=(1920, 1080)):
    """A frame: blue all over, the design's colour in the centred square's middle third."""
    im = Image.new("RGB", size, (20, 20, 200))
    w, h = size
    im.paste(colour, (w // 2 - h // 6, h // 3, w // 2 + h // 6, 2 * h // 3))
    p = os.path.join(folder, name)
    im.save(p)
    os.utime(p, (when, when))
    return p


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = mp.main(argv)
    return code, buf.getvalue()


print("=== names")
keys = mp.design_keys()
check("66 designs, no repeats", len(keys) == 66 and len(set(keys)) == 66, len(keys))
check("game looks first, by their DESIGN_NAMES key", keys[0] == "Niagara_Portal" and keys[31] == "Niagara_Portal_Torii", keys[:2])
check("then Geo_<Shape>_<Type>, shape by shape", keys[32:36] == ["Geo_Arch_Con", "Geo_Arch_Col", "Geo_Arch_Ren", "Geo_Arch_Pri"] and keys[55] == "Geo_Oval_Pri", keys[32:36])
check("then the game rings M_<name> (CRD-044's optional stills)", keys[56] == "M_Portal_Friendly_White" and keys[-1] == "M_WorldPortal_Warehouse", keys[56:])
check("licence notes: game looks and rings are game screenshots, Geo our ring on game scenery", mp.licence_of("Geo_Door_Pri") == "own ring on game scenery"
      and mp.licence_of("Niagara_Portal_Rift") == "game screenshot" and mp.licence_of("M_Portal_Torii") == "game screenshot" and mp.kind_of("M_Portal_Torii") == "ring")
check("default crop: the centred 4:3 box of the full height (LuciDin: 4:3)", mp.crop_box(1920, 1080) == (240, 0, 1680, 1080), mp.crop_box(1920, 1080))
check("... also from a 4:3 or a narrow frame", mp.crop_box(1600, 1200) == (0, 0, 1600, 1200) and mp.crop_box(1000, 1000) == (0, 125, 1000, 875), mp.crop_box(1000, 1000))
check("pictures 320 x 240 by default", mp.out_size() == (320, 240))
check("M_Portal_Arch is out (draws nothing on the flat ring; dropped from the designer, CRD-047)", "M_Portal_Arch" not in keys)
check("crop box as fractions", mp.crop_box(1000, 500, (0.25, 0.1, 0.5, 0.8)) == (250, 50, 750, 450), mp.crop_box(1000, 500, (0.25, 0.1, 0.5, 0.8)))

tmp = tempfile.mkdtemp(prefix="crd046-")
shots = os.path.join(tmp, "Screenshots", "Windows")
os.makedirs(shots)
out = os.path.join(tmp, "previews")
T = 1763250000
stills = os.path.join(tmp, "stills.txt")
with open(stills, "w", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-15 20:00:00\thub_B1\t56\n" % (T - 1000))           # an older run: left out
    f.write("shot\t1\tNiagara_Portal\tgame\t%d\n" % (T - 997))
    f.write("shot\t0\ttest\ttest\t%d\n" % (T - 20))                               # the test shot: left out
    f.write("run\t%d\t2026-11-15 20:16:40\thub_B1\t56\n" % T)
    f.write("shot\t1\tNiagara_Portal\tgame\t%d\n" % (T + 3))
    f.write("shot\t2\tNiagara_Portal_Blueverse\tgame\t%d\n" % (T + 6))
    f.write("skip\t3\tNiagara_Portal_Botanical_Green\tgame\t%d\n" % (T + 7))
    f.write("shot\t4\tGeo_Arch_Con\tgeo\t%d\n" % (T + 10))
    f.write("shot\t5\tGeo_Door_Pri\tgeo\t%d\n" % (T + 13))                       # its screenshot never came
shot(shots, "ScreenShot00000.png", T - 996)                                      # the older run's: before this run, left out
shot(shots, "ScreenShot00001.png", T - 19)                                       # the test shot's: left out
shot(shots, "ScreenShot00002.png", T + 3.4, (200, 30, 30))
shot(shots, "ScreenShot00003.png", T + 6.2, (30, 200, 30), size=(2560, 1440))   # another window size: sized alike anyway
shot(shots, "ScreenShot00004.png", T + 10.1, (230, 230, 30))

import install_check  # noqa: E402
check("the installed lab's stills.txt is under the game folder's AbioticFactor/Binaries/Win64 (as the GUI's install check)",
      mp.LAB_STILLS.startswith(os.path.join(install_check.REL_WIN64, "ue4ss", "Mods", "PortalMaterialLab")), mp.LAB_STILLS)

print("=== --check")
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--check"])
check("--check writes nothing", not os.path.exists(out))
check("--check lists the pairing", "Niagara_Portal                     <- ScreenShot00002.png" in text and "Geo_Arch_Con" in text, text)
check("reports the missing shot and the skipped design (exit 1)", code == 1 and "Geo_Door_Pri: no screenshot found" in text
      and "Niagara_Portal_Botanical_Green: skipped in the game" in text, text)

print("=== making the previews")
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out])
made = sorted(n for n in os.listdir(out) if n.endswith(".png"))
check("one PNG per paired design, named by its key", made == ["Geo_Arch_Con.png", "Niagara_Portal.png", "Niagara_Portal_Blueverse.png"], made)
sizes = {n: Image.open(os.path.join(out, n)).size for n in made}
check("all 320 x 240, whatever the window size", set(sizes.values()) == {(320, 240)}, sizes)
mid = Image.open(os.path.join(out, "Niagara_Portal_Blueverse.png")).convert("RGB").getpixel((160, 120))
corner = Image.open(os.path.join(out, "Niagara_Portal_Blueverse.png")).convert("RGB").getpixel((5, 5))
check("the same centred crop: the design in the middle, background at the corner", mid[1] > 150 and corner[2] > 150, (mid, corner))
check("each design got its own frame (yellow for Geo_Arch_Con)", Image.open(os.path.join(out, "Geo_Arch_Con.png")).convert("RGB").getpixel((160, 120))[0] > 200)
idx = json.load(open(os.path.join(out, "index.json"), encoding="utf-8"))
check("index lists the pictures in the lab's order", [d["key"] for d in idx["designs"]] == ["Niagara_Portal", "Niagara_Portal_Blueverse", "Geo_Arch_Con"], idx["designs"])
check("index: kind, licence note and size per design", idx["designs"][0] == {"key": "Niagara_Portal", "file": "Niagara_Portal.png", "kind": "game",
      "licence": "game screenshot", "size": [320, 240]} and idx["designs"][2]["licence"] == "own ring on game scenery", idx["designs"])
check("index size and version", idx["size"] == [320, 240] and idx["version"] == 1)
raw = open(os.path.join(out, "index.json"), "rb").read()
check("index.json: no BOM, LF only", not raw.startswith(b"\xef\xbb\xbf") and b"\r" not in raw)
check("exit 1 while something is missing", code == 1)

print("=== a later partial reshoot keeps the earlier pictures")
with open(stills, "a", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-15 20:30:00\thub_B1\t56\n" % (T + 100))
    f.write("shot\t56\tGeo_Door_Pri\tgeo\t%d\n" % (T + 103))
shot(shots, "ScreenShot00005.png", T + 103.5, (250, 250, 250))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--size", "128"])
idx = json.load(open(os.path.join(out, "index.json"), encoding="utf-8"))
check("the reshoot adds Geo_Door_Pri and the index keeps the earlier ones", [d["key"] for d in idx["designs"]] ==
      ["Niagara_Portal", "Niagara_Portal_Blueverse", "Geo_Arch_Con", "Geo_Door_Pri"] and code == 0, (code, text))
check("--size 128 = 128 x 96", Image.open(os.path.join(out, "Geo_Door_Pri.png")).size == (128, 96))
with open(stills, "a", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-15 20:40:00\thub_B1\t56\n" % (T + 200))
    f.write("shot\t67\tM_Portal_Arch\tring\t%d\n" % (T + 203))
shot(shots, "ScreenShot00006.png", T + 203.5)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out])
check("an old run's M_Portal_Arch shot: left out as no known design, no picture, not in the index", not os.path.exists(os.path.join(out, "M_Portal_Arch.png"))
      and "M_Portal_Arch: not a known design" in text and "M_Portal_Arch" not in open(os.path.join(out, "index.json"), encoding="utf-8").read(), text)
print("=== rings run (CRD-047): grey rings on a green screen, keyed out")
GREEN = (40, 180, 45)


def green_shot(name, when, grey=180, size=(1920, 1080)):
    """Green all over; a grey ring in the middle third, with a band at its left edge that is half ring, half screen."""
    im = Image.new("RGB", size, GREEN)
    w, h = size
    im.paste((grey,) * 3, (w // 2 - h // 6, h // 3, w // 2 + h // 6, 2 * h // 3))
    mix = tuple((grey + g) // 2 for g in GREEN)
    im.paste(mix, (w // 2 - h // 6 - 60, h // 3, w // 2 - h // 6, 2 * h // 3))
    p = os.path.join(shots, name)
    im.save(p)
    os.utime(p, (when, when))
    return p


with open(stills, "a", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-16 02:00:00\tcordona_stills\t34\trings\n" % (T + 300))
    f.write("shot\t1\tGeo_Arch_Con\tgeo\t%d\n" % (T + 303))
    f.write("shot\t2\tM_Portal_Torii\tring\t%d\n" % (T + 306))
green_shot("ScreenShot00007.png", T + 303.4)
green_shot("ScreenShot00008.png", T + 306.4, grey=90)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out])
check("a rings run is keyed by default (said in the listing)", "rings run with 2 notes" in text and "green screen keyed out" in text and code == 0, text)
im = Image.open(os.path.join(out, "Geo_Arch_Con.png"))
check("keyed picture: RGBA, 320 x 240", im.mode == "RGBA" and im.size == (320, 240), (im.mode, im.size))
check("the screen is transparent (corners alpha 0)", all(im.getpixel(p)[3] == 0 for p in ((2, 2), (317, 2), (2, 237), (317, 237), (60, 120))), im.getpixel((2, 2)))
r, g, b, a = im.getpixel((160, 120))
check("the ring stays whole and grey", a == 255 and abs(r - 180) <= 2 and abs(g - 180) <= 2 and abs(b - 180) <= 2, (r, g, b, a))
r, g, b, a = im.getpixel((113, 120))   # in the half-and-half band, left of the ring
check("a half ring / half screen pixel: about half see-through, its colour the ring's grey, no green left", 100 <= a <= 155
      and abs(r - 180) <= 12 and g <= max(r, b), (r, g, b, a))
dark = Image.open(os.path.join(out, "M_Portal_Torii.png")).getpixel((160, 120))
check("a darker grey ring keyed alike (game ring, grey 90)", dark[3] == 255 and abs(dark[0] - 90) <= 2, dark)
check("listing says the screen colour and how much went", "keyed: screen 40,180,45" in text and "% transparent" in text, text)
idx = json.load(open(os.path.join(out, "index.json"), encoding="utf-8"))
by = {d["key"]: d for d in idx["designs"]}
check("index marks the keyed ones alpha (and not the game looks)", by["Geo_Arch_Con"].get("alpha") is True and by["M_Portal_Torii"].get("alpha") is True
      and "alpha" not in by["Niagara_Portal"], by["Geo_Arch_Con"])
check("a rings run is made grey by default (LuciDin, 16 Nov), said in the listing", "made grey" in text, text)
with open(stills, "a", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-16 03:30:00\tcordona_stills\t34\trings\n" % (T + 400))
    f.write("shot\t1\tM_Portal_Salem\tring\t%d\n" % (T + 403))
cs = Image.new("RGB", (1920, 1080), GREEN)
cs.paste((200, 100, 50), (960 - 180, 360, 960 + 180, 720))
cs.save(os.path.join(shots, "ScreenShot00009.png"))
os.utime(os.path.join(shots, "ScreenShot00009.png"), (T + 403.4, T + 403.4))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out])
px = Image.open(os.path.join(out, "M_Portal_Salem.png")).getpixel((160, 120))
check("a ring colour left in the shot (texture, scene) comes out grey: its own luminance, whole", px[0] == px[1] == px[2] and abs(px[0] - 118) <= 2 and px[3] == 255, px)
check("... and the screen still transparent", Image.open(os.path.join(out, "M_Portal_Salem.png")).getpixel((3, 3))[3] == 0)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--grey", "off"])
px = Image.open(os.path.join(out, "M_Portal_Salem.png")).getpixel((160, 120))
check("--grey off keeps the colour", px[0] > px[1] > px[2], px)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--run", "-2", "--key", "none"])
check("--key none: plain RGB, index without alpha", Image.open(os.path.join(out, "Geo_Arch_Con.png")).mode == "RGB"
      and "alpha" not in json.load(open(os.path.join(out, "index.json"), encoding="utf-8"))["designs"][2], text)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--run", "-4"])
check("a run line from before CRD-047 (no mode) counts as stills: not keyed", text.startswith("stills run") and "keyed" not in text
      and Image.open(os.path.join(out, "Geo_Door_Pri.png")).mode == "RGB", text)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--run", "-4", "--key", "green"])
check("--key green on a shot with no green: not keyed, reported (exit 1)", code == 1 and "NO green on the border: not keyed" in text, text)

print("=== --cutouts: LuciDin's trimmed transparent exports put back in place (16 Nov)")
with open(stills, "a", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-16 04:00:00\tcordona_stills\t34\trings\n" % (T + 500))
    f.write("shot\t1\tGeo_Round_Con\tgeo\t%d\n" % (T + 503))
    f.write("shot\t2\tGeo_Square_Con\tgeo\t%d\n" % (T + 506))
full = Image.new("RGB", (1920, 1080), (3, 2, 2))
for yy in range(380, 701):                      # a ring with a pattern (so its place is unique), 320 px across
    for xx in range(800, 1121):
        if (xx - 960) ** 2 + (yy - 540) ** 2 <= 160 ** 2:
            full.putpixel((xx, yy), (100 + (xx * 7 + yy * 3) % 120, 90, 80))
full.save(os.path.join(shots, "ScreenShot00010.png"))
os.utime(os.path.join(shots, "ScreenShot00010.png"), (T + 503.4, T + 503.4))
cut = full.crop((790, 370, 1131, 711)).convert("RGBA")
cut.putalpha(cut.convert("L").point(lambda v: 255 if v > 20 else 0))
cuts = os.path.join(tmp, "cuts")
os.makedirs(cuts)
cut.save(os.path.join(cuts, "ScreenTrans__0001_ScreenShot00010.png"))
cut.save(os.path.join(shots, "ScreenTrans__0001_ScreenShot00010.png"))   # also beside the game's shots, as LuciDin saved them
os.utime(os.path.join(shots, "ScreenTrans__0001_ScreenShot00010.png"), (T + 600, T + 600))
sq = Image.new("RGB", (1920, 1080), (3, 2, 2))
sq.paste((150, 150, 150), (900, 480, 1020, 600))
sq.save(os.path.join(shots, "ScreenShot00011.png"))
os.utime(os.path.join(shots, "ScreenShot00011.png"), (T + 506.4, T + 506.4))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--key", "none", "--cutouts", cuts])
check("the cut-out saved beside the game's shots is not taken for a screenshot", "more than one screenshot" not in text and "2 screenshots since" in text, text)
check("the cut-out found at its exact place", "cut-out ScreenTrans__0001_ScreenShot00010.png at 790,370 (341x341, difference 0.00)" in text, text)
im = Image.open(os.path.join(out, "Geo_Round_Con.png"))
check("on a transparent 4:3 frame, 320 x 240: corners and background see-through", im.mode == "RGBA" and im.size == (320, 240)
      and im.getpixel((2, 2))[3] == 0 and im.getpixel((60, 120))[3] == 0, (im.mode, im.size, im.getpixel((2, 2))))
r, g, b, a = im.getpixel((160, 120))
check("the ring in the middle, opaque and grey", a == 255 and r == g == b, (r, g, b, a))
bb = im.split()[3].point(lambda v: 255 if v > 128 else 0).getbbox()   # the solid part (resampling softens the edge)
check("same framing and scale as the shot: 320 px across in 1440 -> about 71 px", bb and 68 <= bb[2] - bb[0] <= 74, bb)
check("index marks it alpha", json.load(open(os.path.join(out, "index.json"), encoding="utf-8"))["designs"][-1:] and
      [d for d in json.load(open(os.path.join(out, "index.json"), encoding="utf-8"))["designs"] if d["key"] == "Geo_Round_Con"][0].get("alpha") is True)
check("a shot with no cut-out is made as before (RGB, grey)", Image.open(os.path.join(out, "Geo_Square_Con.png")).mode == "RGB")
wrong = cut.transpose(Image.FLIP_LEFT_RIGHT)
wrong.save(os.path.join(cuts, "ScreenTrans__0001_ScreenShot00010.png"))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--key", "none", "--cutouts", cuts])
check("a cut-out that doesn't match its shot: warned (exit 1)", code == 1 and "the cut-out doesn't match this shot" in text, text)
print("=== colours run (CRD-048): each ring grey + the 7 presets, cropped on black, full size, 256 colours")
check("colour names: <ring>, then <ring>--Red ... --Violet (the editor's presets), 34 x 8; then the 4 types the same (Rift too, CRD-050): 304",
      len(mp.colour_keys()) == 304 and mp.colour_keys()[-8:] == ["Rift"] + ["Rift--" + c for c in mp.COLOURS] and mp.kind_of("BlackHole--Red") == "type" and
      mp.colour_keys()[:3] == ["Geo_Arch_Con", "Geo_Arch_Con--Red", "Geo_Arch_Con--Orange"] and mp.colour_keys()[8] == "Geo_Arch_Col"
      and mp.COLOURS == [n for n, _ in mp.hubdata.LIGHT_PRESETS], mp.colour_keys()[:9])
check("a colour shot belongs to its ring", mp.base_of("M_Portal_Torii--Indigo") == ("M_Portal_Torii", "Indigo") and mp.base_of("Geo_Door_Pri") == ("Geo_Door_Pri", None)
      and mp.kind_of("Geo_Door_Pri--Red") == "geo")


def black_shot(name, when, colour, box, size=(1920, 1080), noise=6):
    """Near-black all over (a little noise), the portal's colour in box (left, top, right, bottom), a faint glow 20 px around it."""
    im = Image.new("RGB", size, (noise, noise, noise))
    glow = tuple(max(noise, c // 6) for c in colour)
    im.paste(glow, (box[0] - 20, box[1] - 20, box[2] + 20, box[3] + 20))
    im.paste(colour, box)
    p = os.path.join(shots, name)
    im.save(p)
    os.utime(p, (when, when))
    return p


with open(stills, "a", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-16 15:00:00\thub_B1\t272\tcolours\n" % (T + 900))
    f.write("shot\t1\tGeo_Door_Pri\tgeo\t%d\n" % (T + 903))
    f.write("shot\t2\tGeo_Door_Pri--Red\tgeo\t%d\n" % (T + 906))
    f.write("shot\t3\tM_Portal_Salem\tring\t%d\n" % (T + 909))
    f.write("shot\t4\tM_Portal_Salem--Violet\tring\t%d\n" % (T + 912))
black_shot("ScreenShot00020.png", T + 903.4, (150, 150, 150), (800, 200, 1100, 800))
black_shot("ScreenShot00021.png", T + 906.4, (220, 40, 40), (810, 210, 1120, 790))     # the red shot reaches a little further right
black_shot("ScreenShot00022.png", T + 909.4, (120, 120, 120), (860, 340, 1060, 540))
black_shot("ScreenShot00023.png", T + 912.4, (150, 40, 220), (860, 340, 1060, 540))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out])
fx = Image.open(os.path.join(out, "Geo_Door_Pri--Red.png"))
check("a colours run by default: LuciDin's one fixed box (561, 90, 794 x 900) for every picture, halved to 397 x 450, 256 colours (said)",
      code == 0 and "LuciDin's fixed box 561,90,794,900 at 0.50 of full size, 256 colours" in text and fx.size == (397, 450) and fx.mode == "P"
      and Image.open(os.path.join(out, "M_Portal_Salem.png")).size == (397, 450), (text.splitlines()[0], fx.size, fx.mode))
check("... the box taken from the shot as it is: the red portal at the box's place", fx.convert("RGB").getpixel(((810 - 561 + 100) // 2, (400 - 90) // 2))[0] > 200)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--scale", "1"])
check("--scale 1 with the fixed box: full size 794 x 900", Image.open(os.path.join(out, "Geo_Door_Pri--Red.png")).size == (794, 900))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--crop-px", "1500,90,794,900"])
check("--crop-px outside the shot refused", code == 2 and "--crop-px" in text, text)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--crop", "black"])
check("--crop black: the tight crop on black, full size, 256 colours, never keyed or greyed (said)", code == 0 and "colours run with 4 notes" in text and
      "cropped on black at 1.00 of full size, 256 colours" in text and "keyed" not in text.split("\n")[0] and "made grey" not in text, text)
door_p = Image.open(os.path.join(out, "Geo_Door_Pri.png"))
door, red = door_p.convert("RGB"), Image.open(os.path.join(out, "Geo_Door_Pri--Red.png")).convert("RGB")
check("one box per ring over all its shots: grey and red the same size", door.size == red.size, (door.size, red.size))
check("the box: everything brighter than the black (portal + glow, 800-20 .. 1120+20 x 200-20 .. 800+20) + 12 px, at full size (LuciDin: \"Full size\")",
      door.size == (1140 - 780 + 24, 820 - 180 + 24), door.size)
check("a 256-colour PNG on its black background (no alpha), corners black, colours kept", door_p.mode == "P" and max(door.getpixel((1, 1))) < 12 and
      red.getpixel((door.width // 2, door.height // 2))[0] > 200 and red.getpixel((door.width // 2, door.height // 2))[1] < 60, (door.mode, door.getpixel((1, 1))))
salem = Image.open(os.path.join(out, "M_Portal_Salem--Violet.png"))
check("another ring gets its own box", salem.size == (1080 - 840 + 24, 560 - 320 + 24), salem.size)
idx = json.load(open(os.path.join(out, "index.json"), encoding="utf-8"))
ent = {d["key"]: d for d in idx["designs"]}
check("index: a colour picture names its ring and colour, right after the ring's grey one", ent["Geo_Door_Pri--Red"]["ring"] == "Geo_Door_Pri" and
      ent["Geo_Door_Pri--Red"]["colour"] == "Red" and [d["key"] for d in idx["designs"]].index("Geo_Door_Pri--Red") ==
      [d["key"] for d in idx["designs"]].index("Geo_Door_Pri") + 1 and idx["colours"] == mp.COLOURS, ent.get("Geo_Door_Pri--Red"))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--crop", "black", "--scale", "0.5", "--colours", "0"])
im = Image.open(os.path.join(out, "Geo_Door_Pri.png"))
check("--scale 0.5 --colours 0: half size, full colour (RGB)", im.size == (round((1140 - 780 + 24) * 0.5), round((820 - 180 + 24) * 0.5)) and im.mode == "RGB", (im.size, im.mode))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--colours", "300"])
check("--colours outside 2-256 refused", code == 2 and "--colours" in text, text)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--crop", "black", "--scale", "3"])
check("--scale outside 0.05-1 refused", code == 2 and "--scale" in text, text)
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--crop", "frame"])
check("--crop frame: the old 4:3 320 x 240 pictures for a colours run", Image.open(os.path.join(out, "Geo_Door_Pri.png")).size == (320, 240))
black_shot("ScreenShot00024.png", T + 915.4, (6, 6, 6), (860, 340, 1060, 540))
with open(stills, "a", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-16 15:10:00\thub_B1\t272\tcolours\n" % (T + 914))
    f.write("shot\t1\tGeo_Oval_Con\tgeo\t%d\n" % (T + 915))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--crop", "black"])
check("an all-black shot (--crop black): warned, not cropped (exit 1)", code == 1 and "nothing brighter than the background" in text, text)

print("=== sizes run (CRD-048): the game portals' own width and height")
with open(stills, "a", encoding="utf-8", newline="\n") as f:
    f.write("run\t%d\t2026-11-16 19:00:00\thub_B1\t19\tsizes\n" % (T + 1200))
    f.write("shot\t1\tsize_look:Niagara_Portal_Friendly\tlook_ring\t%d\n" % (T + 1203))
    f.write("shot\t2\tsize_ring:M_Portal_Friendly\tring\t%d\n" % (T + 1206))
    f.write("shot\t3\tsize_look:Niagara_Portal_Door\tlook_ring\t%d\n" % (T + 1209))
    f.write("shot\t4\tsize_ring:M_WorldPortal_Warehouse\tring\t%d\n" % (T + 1212))
black_shot("ScreenShot00030.png", T + 1203.4, (200, 200, 200), (900, 300, 1100, 700))      # Friendly in game: 200 x 400 px
black_shot("ScreenShot00031.png", T + 1206.4, (200, 200, 200), (850, 350, 1150, 650))      # its ring on our plane: 300 x 300 px
black_shot("ScreenShot00032.png", T + 1209.4, (150, 150, 150), (860, 200, 1140, 760))      # the Mall door: 280 x 560 px
black_shot("ScreenShot00033.png", T + 1212.4, (150, 150, 150), (860, 340, 1140, 620))      # its ring on our plane: 280 x 280 px
before = sorted(os.listdir(out))
code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out])
fr = mp.hubdata.GAME_RING_FILL["M_Portal_Friendly"] * 1.8
dr = mp.hubdata.GAME_RING_FILL["M_WorldPortal_Warehouse"] * 1.8
def size_line(ring, w, h): return "%-26s %.2f x %.2f m" % (ring, w, h)
check("a sizes run writes no picture, only the measured sizes", code == 0 and sorted(os.listdir(out)) == before and "sizes run: 4 notes, 4 paired" in text, text)
check("Friendly: look box / its plane box x its seen size (glow included the same on both)",
      size_line("M_Portal_Friendly", round(240 / 340 * fr, 2), round(440 / 340 * fr, 2)) in text, text)
check("the Mall door: taller than wide, as the game's door", size_line("M_WorldPortal_Warehouse", round(320 / 320 * dr, 2), round(600 / 320 * dr, 2)) in text, text)

code, text = run(["--stills", stills, "--shots", os.path.join(tmp, "Screenshots"), "--out", out, "--box", "0.5,0.5,0.6,0.1"])
check("a box outside the frame is refused", code == 2 and "--box" in text, text)
code, text = run(["--stills", os.path.join(tmp, "none.txt"), "--out", out])
check("no stills.txt: said, exit 2", code == 2 and "not found" in text, text)

failed = [n for n, ok in results if not ok]
print("\n%d checks, %d failed" % (len(results), len(failed)))
sys.exit(1 if failed else 0)
