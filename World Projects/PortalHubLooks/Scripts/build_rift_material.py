# Unreal Editor (headless) script: build Portal Hub's own colourable Rift crack material (CRD-050). CC0, our own graph.
#
# Run (the editor must not have this project open):
#   UnrealEditor-Cmd.exe "<this folder>\..\AbioticFactor.uproject" -run=PythonScript -Script="<this file>"
#       -unattended -nosplash -nullrhi -nosound -NoSourceControl -stdout
# Env: PH_OUT = report file (default: build_rift_material.txt next to this script).
#
# Why: the game's Rift crack (M_Portal_Rift) takes its colour from the particle that draws it (the particle colour and a Niagara
# dynamic parameter named ColorMultiplier; DissolveAmount and DistortionAmount are dynamic parameters too), so on our static plane
# nothing can colour it (CRD-048: ColorMultiplier reads 0 and does nothing; the look's User.Color does nothing either). This
# material draws the same crack with a colour parameter instead.
#
# What it makes (running it again rebuilds the material, keeps the stand-ins; the Geo materials are not touched):
#   /Game/Mods/PortalHubLooks/Materials/M_PortalHubLooks_Rift   Translucent, Unlit, Two Sided; static mesh (always) + Niagara sprites
#   /Game/Particles/Textures/T_Portal_Rift                       STAND-INS at the game's paths, made here from our own pictures (a
#   /Game/Particles/Textures/T_Noise_Aura_01                     few lines, value noise). Like the Geo master's dummy cube map they
#   /Game/Particles/Textures/T_Noise_Aura_02                     cook into chunk 0, which is never installed, so in game the material
#                                                                finds the game's own crack (white, the crack in alpha, 512 DXT5) and
#                                                                its two grey noise textures (1024 DXT1). No game file is copied.
# The chunk label (PAL_PortalHubLooks, chunk 120, own folder) already covers the Materials folder; build_ring_material.py keeps it.
#
# Read from the game's cooked M_Portal_Rift (21 Aug copy, UAssetGUI + mappings, read-only): Translucent, Two Sided, Niagara sprites;
# texture parameters MainTex = T_Portal_Rift, Distortion = T_Noise_Aura_01, Dissolve = T_Noise_Aura_02; scalars Dissolve U Speed
# (0) and Dissolve V Speed (0.3). The graph itself is not in a cooked file, so the maths below is our own.
import os
import struct
import zlib
import math
import tempfile
import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("PH_OUT") or os.path.join(HERE, "build_rift_material.txt")
open(OUT, "w").close()


def log(*a):
    with open(OUT, "a", encoding="utf-8") as f:
        f.write(" ".join(str(x) for x in a) + "\n")


BASE = "/Game/Mods/PortalHubLooks"
MAT_DIR = BASE + "/Materials"
MAT_NAME = "M_PortalHubLooks_Rift"
TEX_DIR = "/Game/Particles/Textures"
CRACK = "T_Portal_Rift"
DISTORT = "T_Noise_Aura_01"
DISSOLVE = "T_Noise_Aura_02"

eal = unreal.EditorAssetLibrary
at = unreal.AssetToolsHelpers.get_asset_tools()
mel = unreal.MaterialEditingLibrary

# ---- parameters (Custom node input, parameter name, default) ----------------------------------------------------------------
SCALARS = [
    ("Glow",        "Glow",             6.0),    # the crack's colour x this (HDR, so it blooms like the game's crack)
    ("CoreWhite",   "CoreWhite",        0.3),    # 0 = the crack all in Color, 1 = a white core (the halo keeps the colour)
    ("CrackSharp",  "CrackSharp",       1.0),    # > 1 sharpens the crack's edge
    ("HaloGlow",    "HaloGlow",         2.0),    # the coloured glow around the crack x this
    ("HaloOpacity", "HaloOpacity",      0.55),   # how much the glow covers what is behind it
    ("HaloSpread",  "HaloSpread",       0.012),  # how far the glow reaches (UV)
    ("HaloMip",     "HaloMip",          3.0),    # how soft the glow is (mip of the crack texture)
    ("DistortAmt",  "DistortionAmount", 0.012),  # how much the distortion noise bends the crack (UV)
    ("DistortTile", "DistortTiling",    0.6),
    ("DistortU",    "Distortion U Speed", 0.03),
    ("DistortV",    "Distortion V Speed", 0.07),
    ("DissolveAmt", "DissolveAmount",   0.0),    # 0 = the whole crack, 1 = gone (the dissolve noise eats it from the dark parts)
    ("DissolveSoft","DissolveSoftness", 0.1),
    ("DissolveTile","DissolveTiling",   0.8),
    ("DissolveU",   "Dissolve U Speed", 0.0),    # the game's value
    ("DissolveV",   "Dissolve V Speed", 0.3),    # the game's value
    ("Flicker",     "Flicker",          0.35),   # 0 = steady, 1 = the dissolve noise pulses the brightness fully
    ("Opacity",     "Opacity",          1.0),
    ("Brightness",  "Brightness",       1.0),    # everything x this
]
VECTORS = [
    # the game's crack glows pink-violet (its preview still); the hub passes a preset colour here (0..1)
    ("Color",       "Color",            (0.75, 0.22, 1.0, 1.0)),
]

HLSL = r"""
float t = Time;
float2 uv = UV;
/* distortion: the distortion noise, slowly panned, bends the crack a little (the game's crack wavers the same way) */
float2 nUV = uv * DistortTile + float2(DistortU, DistortV) * t;
float2 off = float2(DistortTex.Sample(DistortTexSampler, nUV).r,
                    DistortTex.Sample(DistortTexSampler, nUV * 1.31 + float2(0.37, 0.71)).r) - 0.5;
float2 cuv = uv + off * 2.0 * DistortAmt;
/* the crack: the crack texture's alpha (its colour channels are white) */
float crack = CrackTex.Sample(CrackTexSampler, cuv).a;
crack = saturate((crack - 0.5) * max(CrackSharp, 0.01) + 0.5);
/* a soft glow around it: the crack read at a coarse mip, eight taps round the pixel */
float halo = 0.0;
for (int k = 0; k < 8; k++) {
    float an = k * 0.7853982;
    halo += CrackTex.SampleLevel(CrackTexSampler, cuv + float2(cos(an), sin(an)) * HaloSpread, HaloMip).a;
}
halo = saturate(halo / 8.0 * 2.0);
/* dissolve and flicker: the dissolve noise, panned at the game's speeds */
float2 dUV = uv * DissolveTile + float2(DissolveU, DissolveV) * t;
float dn = DissolveTex.Sample(DissolveTexSampler, dUV).r;
float vis = smoothstep(DissolveAmt - DissolveSoft, DissolveAmt + DissolveSoft, dn);
float pulse = lerp(1.0, saturate(dn * 1.6), saturate(Flicker));
/* colour: grey crack x Color (the hub's tint), white core optional, glow in Color */
float3 c = saturate(Color.rgb);
float3 core = lerp(c, float3(1.0, 1.0, 1.0), saturate(CoreWhite));
float3 col = core * Glow * crack + c * HaloGlow * halo * (1.0 - crack);
float a = saturate(crack + halo * HaloOpacity * (1.0 - crack)) * vis * saturate(Opacity);
return float4(col * pulse * vis * Brightness, a);
"""


def lc(v):
    return unreal.LinearColor(v[0], v[1], v[2], v[3])


def write_png(path, w, h, rows, alpha):
    # rows: list of bytes per row, RGBA (alpha) or RGB; plain zlib PNG writer, no PIL in the editor's Python
    raw = b"".join(b"\0" + r for r in rows)

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    head = struct.pack(">IIBBBBB", w, h, 8, 6 if alpha else 2, 0, 0, 0)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", head) + chunk(b"IDAT", zlib.compress(raw, 6)) + chunk(b"IEND", b""))


def crack_png(path, n=256):
    # our own stand-in crack: white, a few straight spokes in alpha. Only used while cooking (chunk 0, never installed).
    a = bytearray(n * n)
    c = n / 2.0
    for k in range(6):
        an = k * math.pi / 3.0 + 0.3
        for s in range(int(n * 0.45)):
            x = int(c + math.cos(an) * s)
            y = int(c + math.sin(an) * s)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    if 0 <= x + dx < n and 0 <= y + dy < n:
                        a[(y + dy) * n + x + dx] = 255
    rows = [b"".join(bytes((255, 255, 255, a[y * n + x])) for x in range(n)) for y in range(n)]
    write_png(path, n, n, rows, True)


def noise_png(path, seed, n=256, cell=16):
    # our own stand-in noise: smooth value noise, grey, no alpha (so it imports as DXT1 like the game's).
    import random
    rnd = random.Random(seed)
    g = cell + 1
    grid = [[rnd.random() for _ in range(g)] for _ in range(g)]
    rows = []
    for y in range(n):
        fy = y * cell / float(n)
        iy = int(fy)
        ty = fy - iy
        ty = ty * ty * (3 - 2 * ty)
        row = bytearray()
        for x in range(n):
            fx = x * cell / float(n)
            ix = int(fx)
            tx = fx - ix
            tx = tx * tx * (3 - 2 * tx)
            v00 = grid[iy % cell][ix % cell]
            v10 = grid[iy % cell][(ix + 1) % cell]
            v01 = grid[(iy + 1) % cell][ix % cell]
            v11 = grid[(iy + 1) % cell][(ix + 1) % cell]
            v = (v00 * (1 - tx) + v10 * tx) * (1 - ty) + (v01 * (1 - tx) + v11 * tx) * ty
            b = int(80 + 170 * v)
            row += bytes((b, b, b))
        rows.append(bytes(row))
    write_png(path, n, n, rows, False)


def stand_in(name, maker):
    path = TEX_DIR + "/" + name
    tex = eal.load_asset(path) if eal.does_asset_exist(path) else None
    if tex is None:
        png = os.path.join(tempfile.gettempdir(), "phl_" + name + ".png")
        maker(png)
        task = unreal.AssetImportTask()
        task.set_editor_property("filename", png)
        task.set_editor_property("destination_path", TEX_DIR)
        task.set_editor_property("destination_name", name)
        task.set_editor_property("automated", True)
        task.set_editor_property("replace_existing", True)
        task.set_editor_property("save", True)
        at.import_asset_tasks([task])
        tex = eal.load_asset(path)
        try:
            os.remove(png)
        except OSError:
            pass
    ok = isinstance(tex, unreal.Texture2D)
    if ok:
        log("stand-in:", path, "Texture2D", "srgb", tex.get_editor_property("srgb"),
            "compression", tex.get_editor_property("compression_settings"))
    else:
        log("STOP: stand-in", path, "is", type(tex).__name__ if tex is not None else "MISSING")
    return tex if ok else None


crack_tex = stand_in(CRACK, crack_png)
distort_tex = stand_in(DISTORT, lambda p: noise_png(p, 1))
dissolve_tex = stand_in(DISSOLVE, lambda p: noise_png(p, 2, cell=8))
if crack_tex is None or distort_tex is None or dissolve_tex is None:
    raise SystemExit(1)

# ---- the material (rebuilt from scratch) ----------------------------------------------------------------------------------------
mat_path = MAT_DIR + "/" + MAT_NAME
if eal.does_asset_exist(mat_path):
    log("old material deleted:", eal.delete_asset(mat_path))
mat = at.create_asset(MAT_NAME, MAT_DIR, unreal.Material, unreal.MaterialFactoryNew())
log("material created:", mat is not None)
mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
mat.set_editor_property("two_sided", True)
mat.set_editor_property("used_with_niagara_sprites", True)


def node(cls, x, y):
    e = mel.create_material_expression(mat, cls, x, y)
    if e is None:
        raise RuntimeError("could not create " + cls.__name__)
    return e


custom = node(unreal.MaterialExpressionCustom, 0, 0)
custom.set_editor_property("code", HLSL)
custom.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT4)
custom.set_editor_property("description", "PortalHubLooks Rift crack (colourable)")
names = ["UV", "Time", "CrackTex", "DistortTex", "DissolveTex"] + [s[0] for s in SCALARS] + [v[0] for v in VECTORS]
inputs = []
for nm in names:
    ci = unreal.CustomInput()
    ci.set_editor_property("input_name", nm)
    inputs.append(ci)
custom.set_editor_property("inputs", inputs)


def wire(src, inp):
    ok = mel.connect_material_expressions(src, "", custom, inp)
    if not ok:
        log("  connect FAILED:", inp)
    return ok


y = -1600
wire(node(unreal.MaterialExpressionTextureCoordinate, -900, y), "UV"); y += 120
wire(node(unreal.MaterialExpressionTime, -900, y), "Time"); y += 120
for inp, pname, tex in (("CrackTex", "CrackTexture", crack_tex), ("DistortTex", "DistortionTexture", distort_tex),
                        ("DissolveTex", "DissolveTexture", dissolve_tex)):
    p = node(unreal.MaterialExpressionTextureObjectParameter, -900, y)
    p.set_editor_property("parameter_name", pname)
    p.set_editor_property("texture", tex)
    p.set_editor_property("sampler_type", unreal.MaterialSamplerType.SAMPLERTYPE_COLOR)
    # smooth (wrapped, the world's texture filter) rather than the crack asset's own nearest filter, so the glow is soft
    p.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
    wire(p, inp); y += 200
for inp, pname, val in SCALARS:
    p = node(unreal.MaterialExpressionScalarParameter, -900, y)
    p.set_editor_property("parameter_name", pname)
    p.set_editor_property("default_value", val)
    wire(p, inp); y += 90
for inp, pname, val in VECTORS:
    p = node(unreal.MaterialExpressionVectorParameter, -900, y)
    p.set_editor_property("parameter_name", pname)
    p.set_editor_property("default_value", lc(val))
    wire(p, inp); y += 160

rgb = node(unreal.MaterialExpressionComponentMask, 400, -60)
for ch, on in (("r", True), ("g", True), ("b", True), ("a", False)):
    rgb.set_editor_property(ch, on)
alpha = node(unreal.MaterialExpressionComponentMask, 400, 80)
for ch, on in (("r", False), ("g", False), ("b", False), ("a", True)):
    alpha.set_editor_property(ch, on)
log("custom -> rgb:", mel.connect_material_expressions(custom, "", rgb, ""))
log("custom -> alpha:", mel.connect_material_expressions(custom, "", alpha, ""))
log("emissive:", mel.connect_material_property(rgb, "", unreal.MaterialProperty.MP_EMISSIVE_COLOR))
log("opacity:", mel.connect_material_property(alpha, "", unreal.MaterialProperty.MP_OPACITY))
mel.recompile_material(mat)
log("saved material:", eal.save_asset(mat_path, only_if_is_dirty=False))

# ---- report ------------------------------------------------------------------------------------------------------------------------
m = eal.load_asset(mat_path)
log("material:", mat_path)
for prop in ("blend_mode", "shading_model", "two_sided", "used_with_niagara_sprites"):
    log("  ", prop, "=", m.get_editor_property(prop))
log("  scalar parameters:", [str(n) for n in mel.get_scalar_parameter_names(m)])
log("  vector parameters:", [str(n) for n in mel.get_vector_parameter_names(m)])
log("  texture parameters:", [str(n) for n in mel.get_texture_parameter_names(m)])
log("  expressions:", mel.get_num_material_expressions(m))
try:
    st = mel.get_statistics(m)
    log("  shader stats: pixel instructions", st.num_pixel_shader_instructions, "samplers", st.num_samplers)
except Exception as ex:
    log("  shader stats not readable:", ex)
log("assets under /Game/Particles:", eal.list_assets("/Game/Particles", recursive=True, include_folder=False))
log("DONE")
