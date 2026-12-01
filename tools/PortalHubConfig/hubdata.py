"""What the editor knows about the portal room: slots, portal looks, destinations.

Ported from PortalHubConfig.ps1. Destination names and order follow the wiki's list of portal worlds; pad IDs and looks
were matched to the game's data (DT_Levels and the teleporter dump).
"""
import re

# The 12 portal-room slots, in room order. A = top level, B = middle, C = bottom. Three hold the game's own portals.
ROWS = "ABC"
SLOT_IDS = [f"{r}-{n}" for r in ROWS for n in (1, 2, 3, 4)]
LOCKED_SLOTS = {
    "A-1": ("Stone Garden", "H_Garden_Entrance"),
    "A-2": ("Torii", "H_Japan_Entrance"),
    "B-3": ("Cabin", "H_Cabin_Entrance"),
}
NO_ENTRY_SLOTS = ("A-1", "A-2", "B-3")      # marked with the no-entry sign. Remove a slot here to lift its mark.

DESIGN_NAMES = [
    "Niagara_Portal", "Niagara_Portal_Blueverse", "Niagara_Portal_Botanical_Green", "Niagara_Portal_Botanical_Red",
    "Niagara_Portal_Dark", "Niagara_Portal_Door", "Niagara_Portal_Fog", "Niagara_Portal_Friendly",
    "Niagara_Portal_Friendly_Black", "Niagara_Portal_Friendly_Blue", "Niagara_Portal_Friendly_Brown",
    "Niagara_Portal_Friendly_Cyan", "Niagara_Portal_Friendly_Glitched", "Niagara_Portal_Friendly_Green",
    "Niagara_Portal_Friendly_Lime", "Niagara_Portal_Friendly_Orange", "Niagara_Portal_Friendly_Pink",
    "Niagara_Portal_Friendly_Purple", "Niagara_Portal_Friendly_Red", "Niagara_Portal_Friendly_White",
    "Niagara_Portal_Friendly_Yellow", "Niagara_Portal_Garden", "Niagara_Portal_Greenverse",
    "Niagara_Portal_NightRDoor_2", "Niagara_Portal_Redverse", "Niagara_Portal_Rift",
    "Niagara_Portal_Salem", "Niagara_Portal_Shadowgate2", "Niagara_Portal_SnowFlurry", "Niagara_Portal_SunDisk",
    "Niagara_Portal_Tiny", "Niagara_Portal_Torii",
]

_LIGHTNING = ["lightning1", "lightning2", "portalmap", "smoke", "smoke2"]
_FRIENDLY = ["portal", "sparks"]
_SNOW = ["Blackhole", "smoke", "snowflakes", "SnowParticle01", "SnowParticle02", "Swirl"]
# The named parts (Niagara emitters) of each look, read from the game's effect files.
DESIGN_PARTS = {
    "Niagara_Portal": _LIGHTNING,
    "Niagara_Portal_Blueverse": _LIGHTNING,
    "Niagara_Portal_Botanical_Green": ["Ivy", "portal"],
    "Niagara_Portal_Botanical_Red": ["Ivy", "portal"],
    "Niagara_Portal_Dark": ["lightning1", "lightning2", "portalmap", "smoke"],
    "Niagara_Portal_Door": ["portal", "smoke", "sparks"],
    "Niagara_Portal_Fog": _LIGHTNING,
    "Niagara_Portal_Friendly": _FRIENDLY,
    "Niagara_Portal_Friendly_Black": _FRIENDLY,
    "Niagara_Portal_Friendly_Blue": _FRIENDLY,
    "Niagara_Portal_Friendly_Brown": _FRIENDLY,
    "Niagara_Portal_Friendly_Cyan": _FRIENDLY,
    "Niagara_Portal_Friendly_Glitched": _FRIENDLY,
    "Niagara_Portal_Friendly_Green": _FRIENDLY,
    "Niagara_Portal_Friendly_Lime": _FRIENDLY,
    "Niagara_Portal_Friendly_Orange": _FRIENDLY,
    "Niagara_Portal_Friendly_Pink": _FRIENDLY,
    "Niagara_Portal_Friendly_Purple": _FRIENDLY,
    "Niagara_Portal_Friendly_Red": _FRIENDLY,
    "Niagara_Portal_Friendly_White": _FRIENDLY,
    "Niagara_Portal_Friendly_Yellow": _FRIENDLY,
    "Niagara_Portal_Garden": ["portal", "sparks", "Vine1", "Vine2", "Vine3", "Vine4", "Vine5", "Vine6", "Vine7", "Vine8"],
    "Niagara_Portal_Greenverse": _LIGHTNING,
    "Niagara_Portal_NightRDoor_2": ["leaves001", "portal", "sparks"],
    "Niagara_Portal_Redverse": _LIGHTNING,
    "Niagara_Portal_Rift": ["distortion", "rift", "smoke", "sparks"],
    "Niagara_Portal_Salem": _FRIENDLY,
    "Niagara_Portal_Shadowgate2": _FRIENDLY,
    "Niagara_Portal_SnowFlurry": _SNOW,
    "Niagara_Portal_SunDisk": _SNOW,
    "Niagara_Portal_Tiny": ["lightning2", "smoke", "smoke2"],
    "Niagara_Portal_Torii": ["HangingParticulates", "portal"],
}
PROTECTED_PARTS = ("portal", "portalmap")        # can never be switched off
PART_NOTES = {"Niagara_Portal_SnowFlurry": {"Swirl": "accretion disk"}}
OVERSIZED_LOOKS = ("Niagara_Portal_Door", "Niagara_Portal_NightRDoor_2")

# A tint for each look: used for the ring on a slot card, so a board of portals reads at a glance.
LOOK_TINTS = {
    "Niagara_Portal": "#b9a6ff", "Niagara_Portal_Blueverse": "#6fa8ff", "Niagara_Portal_Botanical_Green": "#6fd67f",
    "Niagara_Portal_Botanical_Red": "#ff7a6b", "Niagara_Portal_Dark": "#8c7aa8", "Niagara_Portal_Door": "#ffc27a",
    "Niagara_Portal_Fog": "#c3cbd6", "Niagara_Portal_Friendly": "#9fd8ff", "Niagara_Portal_Friendly_Black": "#8d8d9b",
    "Niagara_Portal_Friendly_Blue": "#6fa8ff", "Niagara_Portal_Friendly_Brown": "#c49a6c",
    "Niagara_Portal_Friendly_Cyan": "#6fe8e8", "Niagara_Portal_Friendly_Glitched": "#ff6fd8",
    "Niagara_Portal_Friendly_Green": "#6fd67f", "Niagara_Portal_Friendly_Lime": "#c4f06a",
    "Niagara_Portal_Friendly_Orange": "#ffa24d", "Niagara_Portal_Friendly_Pink": "#ff9ad5",
    "Niagara_Portal_Friendly_Purple": "#c58cff", "Niagara_Portal_Friendly_Red": "#ff6b6b",
    "Niagara_Portal_Friendly_White": "#f2f2f2", "Niagara_Portal_Friendly_Yellow": "#ffe86a",
    "Niagara_Portal_Garden": "#7fdc9a", "Niagara_Portal_Greenverse": "#6fd67f", "Niagara_Portal_NightRDoor_2": "#7c8cff",
    "Niagara_Portal_Redverse": "#ff6b6b", "Niagara_Portal_Rift": "#d76fff", "Niagara_Portal_Salem": "#ffb36b",
    "Niagara_Portal_Shadowgate2": "#9a8cc4", "Niagara_Portal_SnowFlurry": "#b8e4ff", "Niagara_Portal_SunDisk": "#ffd36b",
    "Niagara_Portal_Tiny": "#b9a6ff", "Niagara_Portal_Torii": "#ff8f8f",
}


def design_path(name):
    return f"/Game/Particles/{name}.{name}"


def design_name(path):
    return path.rsplit(".", 1)[-1]


def design_label(name):
    if name == "Niagara_Portal":
        return "Default Portal"
    label = name.replace("Niagara_Portal_", "").replace("_", " ")
    return label + "  (Oversized)" if name in OVERSIZED_LOOKS else label


DEFAULT_DESIGN = design_path(DESIGN_NAMES[0])
DESIGNS = [(design_label(n), design_path(n)) for n in DESIGN_NAMES]

# One entrance per portal world: the pad that puts you inside it. Left out on purpose: Temple of Stone, Torii and Winter
# Cabin (the hub's own portals; Garden and Torii are DLC-gated) and exit, return and Facility-side pads.
# look = the portal look the game uses for that world's entrance in the Facility, picked when the world is chosen.
DESTINATIONS = [
    # group, pad id, world, icon, look
    ("Story", "anteverse_a_start", "Far Garden", "far-garden", "Niagara_Portal"),
    ("Story", "fog_start", "Flathill", "flathill", "Niagara_Portal_Fog"),
    ("Story", "train_start", "The Train", "the-train", "Niagara_Portal"),
    ("Story", "warehouse_start", "Furniture Store", "furniture-store", "Niagara_Portal_Door"),
    ("Story", "anteverse_b_start", "The Mycofields", "the-mycofields", "Niagara_Portal"),
    ("Story", "nightrealm_start_A", "The Night Realm", "the-night-realm", "Niagara_Portal_NightRDoor_2"),
    ("Story", "salem_begin", "Canaan", "canaan", "Niagara_Portal_Salem"),
    ("Story", "alps_start", "Voussoir", "voussoir", "Niagara_Portal_SnowFlurry"),
    ("Story", "anteverse_c_start", "Village Den da'ko Yeer", "village-den-da-ko-yeer", "Niagara_Portal_Blueverse"),
    ("Story", "shadowgate_start", "Shadowgate", "shadowgate", "Niagara_Portal_Shadowgate2"),
    ("Story", "INQ_Entrance", "Praetorium", "praetorium", "Niagara_Portal_Friendly"),
    # The Botanical Wing (in Fragments) is on the story path: the end of its future half gives the Motion Module recipe needed to
    # finish Fragments, which unlocks Albatross. Its two halves are linked by the game's own red and green portals. No wiki icon
    # for either. Looks: green for the present half, red for the future half (the author's choice).
    # The future half is the game's Divarication (V_BOTANICAL), a required story area: it sits just above Albatross (author, 9 November).
    ("Story", "botanical_present_01", "Botanical Wing (Present)", "botanical-wing-present", "Niagara_Portal_Botanical_Green"),
    ("Story", "wall_start", "GATE Arch Defense Facility", "gate-arch-defense-facility", "Niagara_Portal"),
    ("Story", "botanical_future_01", "Botanical Wing (Future)", "botanical-wing-future", "Niagara_Portal_Botanical_Red"),
    ("Story", "island_start", "Albatross", "albatross", "Niagara_Portal"),
    ("Optional (Major)", "rise_start", "Rise", "rise", "Niagara_Portal"),
    ("Optional (Major)", "V_Snowglobe_Start", "North Pole", "north-pole", "Niagara_Portal"),
    ("Optional (Major)", "signal_start", "Dunkeltaler Forest", "dunkeltaler-forest", "Niagara_Portal_Friendly_Red"),
    ("Optional (Major)", "VWinter_Start", "Royal Range (IS-0083)", "royal-range", "Niagara_Portal"),
    ("Optional (Minor)", "mirrorworld_start", "The World in the Mirror", "the-world-in-the-mirror", "Niagara_Portal"),
    ("Optional (Minor)", "tile_entrance", "The Pool Room", "the-pool-room", "Niagara_Portal"),
    ("Optional (Minor)", "DistantShore", "Some Distant Shore", "some-distant-shore", "Niagara_Portal"),
]
KNOWN_BY_ID = {d[1]: d for d in DESTINATIONS}

# Stone Garden (H_Garden_*) and Torii (H_Japan_*) are DLC-gated in the game (entitlement rows HomeworldGarden and SupportersEdition). The hub
# leads there only where the session owns that DLC, by the game's own check (LuciDin, 14 November; CRD-033). The editor can't know that, so
# a destination starting with their names is allowed with a warning (App.dlc_note). Matched case-insensitively, as the game's pad IDs are.
DLC_PREFIXES = ("h_garden", "h_japan")
DLC_PADS = {"h_garden_start", "h_garden_entrance", "h_japan_start", "h_japan_entrance"}     # the four the game has


def is_dlc(pad):
    return pad.strip().lower().startswith(DLC_PREFIXES)


def names_dlc_map(path):
    """True if a package path has a part (between / or .) starting with a DLC area's name, like /Game/Maps/H_Garden."""
    return any(part.lower().startswith(DLC_PREFIXES) for part in re.split(r"[/.]", path.strip()))


# The hub's own pads (hub portals, manual portals, MHEs, the Failsafe Exit; portalroom_ from the old proof of concept) are never a destination:
# an MHE stands inside its world, so leading to one would be a way into any world, a DLC one too (CRD-033). Case-insensitive.
RESERVED_PREFIXES = ("hub_", "portalroom_")


def is_reserved(pad):
    return pad.strip().lower().startswith(RESERVED_PREFIXES)


# Hub Exits (CRD-012): what a base-game world's own exits do for a hub portal leading to it (exits on the portal; numbers 1-4 work too).
# The editor picks the mode per portal only (CRD-034): picking a world sets M.H.E., and a portal with no exits shows GAME. The hub still
# reads a global exitMode (modes 1-3); the editor no longer writes it, and maps an old one into the portals that have no mode of their own.
EXIT_MODES = ["game", "hub", "dynamic", "manual"]
GLOBAL_EXIT_MODES = EXIT_MODES[:3]          # what an old global exitMode may hold (read once, to map it into the portals)
DEFAULT_EXIT_MODE = "game"                  # a portal with no exits key (and no old exitMode)
PICK_EXIT_MODE = "manual"                   # what picking a base-game world for a portal sets
# Forced completion (CRD-040): the two worlds whose portal sickness the game never lifts. forceComplete = true on a portal to one of them
# makes the hub lift it for good in that save (off by default; switching it off undoes it on the next load). Other worlds have no switch.
FORCE_COMPLETE_DESTS = ("wall_start", "DistantShore")
FORCE_COMPLETE_WARNING = "If you'd like to undo the Portal Sickness Cure, switch to off and reload the world save."
EXIT_PICKER = [("M.H.E.", "manual"), ("GAME", "game"), ("HUB", "hub"), ("DYNAMIC", "dynamic")]
EXIT_LABEL = {m: label for label, m in EXIT_PICKER}
EXIT_MODE_HELP = {
    "game": "Use Cascade's own exits, rendering the Portal Hub only as easy entry.",
    "hub": "All of an Anteverse's exits will lead back to the Portal Hub, even when using Cascade's own entries",
    "dynamic": "Exits return personnel based on how they entered (Hub entry returns to the Hub, Facility entry returns personnel to the default destination)",
    "manual": "Our patented M.H.E. Technology System! We have sent our own Exploration Team to scout specific Anteverse coordinates that connects "
              "exclusively to the Portal Hub, leaving the Cascade Facility's own entries/exits intact and untouched!",
}


def exit_mode(v):
    """A mode name from a config value ("hub", "HUB", 2 or 2.0), or None if it is not one."""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    if isinstance(v, int) and not isinstance(v, bool):
        return EXIT_MODES[v - 1] if 1 <= v <= 4 else None
    if isinstance(v, str) and v.lower() in EXIT_MODES:
        return v.lower()
    return None


def home_title(pad):
    """The game's homes key their MHE by their start pad (H_Cabin_Start): a readable name, or None."""
    if pad.startswith("H_") and pad.endswith("_Start") and len(pad) > 8:
        return pad[2:-6] + " (home)"
    return None


LIGHT_PRESETS = [("Red", "#FF2020"), ("Orange", "#FF8A1A"), ("Yellow", "#FFE81A"), ("Green", "#2EE65C"),
                 ("Blue", "#2A6BFF"), ("Indigo", "#4B2AB5"), ("Violet", "#A030FF")]


# ------------------------------------------------------------------ portal designs (CRD-044, findings/portal-designer-2026-11.md)
# Saved designs live in designs.lua beside config.lua; a portal's design is then the design's name (a value starting with / is a game look).
DESIGN_NAME_MAX = 40
# LuciDin's height per look in cm above the pad (docs/portal-heights.csv, set in game 14 Nov, CRD-041). The hub has the same table; a
# test keeps both equal to the sheet. The game's own height is 158 cm. Rift ignores any height.
GAME_LOOK_HEIGHT = 158
LOOK_HEIGHTS = {n: 128 for n in DESIGN_NAMES}
LOOK_HEIGHTS.update({n: 108 for n in DESIGN_NAMES if n.startswith("Niagara_Portal_Friendly")})
LOOK_HEIGHTS.update({"Niagara_Portal_Door": 188, "Niagara_Portal_NightRDoor_2": 188, "Niagara_Portal_Garden": 138, "Niagara_Portal_Rift": 158})
# Our 24 Geo rings (CRD-043, the PortalHubLooks_P pak): shape (name, label, starting width and height in metres) x type.
GEO_SHAPES = [("Arch", "Arched door", 1.0, 2.0), ("Gothic", "Gothic arch", 1.0, 2.0), ("Square", "Square", 1.0, 1.0),
              ("Door", "Door", 1.75, 3.0), ("Round", "Round", 1.8, 1.8), ("Oval", "Oval", 1.4, 2.0)]
GEO_TYPES = [("Con", "Conchoidal", "Swirl, No Window"), ("Col", "Colloform", "Swirl, barely visible window"),
             ("Ren", "Reniform", "barely visible swirl, window visible"), ("Pri", "Prismatic", "no swirl, clearly visible window")]
GEO_SCENE_TYPES = ("Col", "Ren", "Pri")         # Con shows no scene
# The game's ring materials on the mesh ring (CRD-042): name, label, shape as seen, and how much of the flat plane it fills. The fill was
# measured on the 15 Nov stills against the Geo rings (about 45 px per metre; the plane was 1.8 m). A design's size is the ring as seen,
# so the hub sizes the plane by size / fill (its Designs.GAME_RING_FILL; a test keeps both the same). The Night Realm arch (M_Portal_Arch)
# draws nothing on the plane and is not offered (LuciDin, 16 Nov). All take a colour; the three without a picture take no scene.
GAME_RINGS = [("M_Portal_Friendly_White", "Friendly White", "round", 0.56), ("M_Portal_Friendly", "Friendly", "round", 0.56),
              ("M_Portal_Garden", "Garden", "round", 0.56), ("M_Portal_Torii", "Torii", "round", 0.56),
              ("M_Portal_Salem", "Salem", "round", 0.89), ("M_Portal_Shadowgate2", "Shadowgate", "round", 0.89),
              ("M_Portal_Shadowgate_Blue", "Shadowgate Blue", "round", 0.89), ("M_Portal_Botanical_Green", "Botanical Green", "round", 0.56),
              ("M_Portal_Botanical_Red", "Botanical Red", "round", 0.56), ("M_WorldPortal_Warehouse", "Door (the Mall)", "square", 0.79)]
GAME_RINGS_NO_SCENE = ("M_Portal_Salem", "M_Portal_Shadowgate2", "M_Portal_Shadowgate_Blue")
# Each game ring's starting size (width, height) as seen: its game look's own (CRD-048; LuciDin, 16 Nov: "carry the game's own
# dimensions"; measured in the lab's sizes mode, make_previews.py). The Mall door matched on its white frame (3.07 x 3.68 m), then halved
# (LuciDin: "cut in half from the base game size"). The hub has the same table.
GAME_RING_SIZE = {"M_Portal_Friendly_White": (1.44, 1.60), "M_Portal_Friendly": (1.38, 1.59), "M_Portal_Garden": (1.36, 1.82),
                  "M_Portal_Torii": (1.32, 1.34), "M_Portal_Salem": (2.42, 2.68), "M_Portal_Shadowgate2": (2.48, 2.67),
                  "M_Portal_Shadowgate_Blue": (2.49, 2.77), "M_Portal_Botanical_Green": (1.48, 1.47), "M_Portal_Botanical_Red": (1.48, 1.53),
                  "M_WorldPortal_Warehouse": (1.54, 1.84)}
# The four portal types (CRD-048; LuciDin's picks from the lab's variants survey, 16 Nov): name (a design's ring), label, outline as seen,
# starting width and height in metres, takes a colour. The hub's Designs.TYPES has the same (a test keeps both the same).
#   Black Hole: SnowFlurry's black-hole sphere, black until you pick a colour. Lightning Sphere: the game's lightning sphere, its own
#   colours until you pick one. Tiny: a glow on a plane. Rift: the game Rift's distortion, smoke and sparks with a crack on our plane
#   (size changes the crack, the effects keep the game's size and colours); the crack is our own from the content pak and takes a
#   colour, white until you pick one (CRD-050; LuciDin, 16 Nov: "Grey / white"); without the pak, the game's crack, uncoloured. None
#   shows a scene.
PORTAL_TYPES = [("BlackHole", "Black Hole", "round", 2.0, 2.0, True), ("LightningSphere", "Lightning Sphere", "round", 2.0, 2.0, True),
                ("Tiny", "Tiny", "round", 0.6, 0.6, True), ("Rift", "Rift", "rect", 2.0, 2.0, True)]
TYPE_LABELS = {n: label for n, label, _, _, _, _ in PORTAL_TYPES}
TYPE_SHAPE = {n: shape for n, _, shape, _, _, _ in PORTAL_TYPES}
TYPE_SIZE = {n: (w, h) for n, _, _, w, h, _ in PORTAL_TYPES}
TYPE_COLOUR = {n: c for n, _, _, _, _, c in PORTAL_TYPES}
TYPE_SPHERES = ("BlackHole", "LightningSphere")     # round on every axis: the width is the size
# The Designer's note under each of these types (LuciDin's flavour text, 30 Nov). Rift has its own note in the editor.
TYPE_NOTES = {
    "BlackHole": "Black Hole Perforations are completely safe and will NOT spaghettify any personnel (as far as we know). Shape cannot be "
                 "oblong and will only allow itself to be a perfectly round shape",
    "LightningSphere": "Personnel with Pacemakers or other internal electrical devices needed for continued survival should avoid these "
                       "portal designs, but who are we to stop you? Due to the nature of electricity, only round shapes are allowed",
    "Tiny": "These portals are a bit of a tight squeeze, but they are perfect for when perforations need to be discreet. Perfect for "
            "sending in small instruments or a singular hand to feed extradimensional fauna.",
}
UNTINTED = {"BlackHole": "Black (the default)", "LightningSphere": "Its own colours (the default)", "Tiny": "White (the default)",
            "Rift": "White (the default)"}
TYPE_HEIGHT_OF = {"Tiny": "Niagara_Portal_Tiny", "Rift": "Niagara_Portal_Rift"}
# The Designer's RING list (LuciDin, 16 Nov): the game's portals first (its 10 ring materials, then Tiny and Rift, our versions of game
# portals), then the Geo series (one entry per shape; INTERIOR picks Conchoidal ... Prismatic), then "Special" (Black Hole, Lightning Sphere).
GAME_PORTAL_TYPES = ("Tiny", "Rift")
SPECIAL_TYPES = ("BlackHole", "LightningSphere")
GEO_DEFAULT_TYPE = "Col"            # a Geo shape picked fresh starts as Colloform (NEW's Arch Colloform)   # with no height of its own: that game look's sheet height
STILL_PLANE_M = 1.8                             # the plane the game-ring stills were shot on
RING_LIFT_CM = 28                               # a ring with no look and no height stands with its bottom this far above the pad
# Scenes (cube maps) a ring can show, from the game's own files (CRD-039)
SCENES = [("TC_Portal_Warehouse", "Furniture Store (the Mall)"), ("TC_Portal_Fog", "Flathill"), ("TC_Portal_Offices", "Facility offices"),
          ("TC_Portal_Anteverse_A", "Far Garden"), ("TC_H_Cabin", "The Cabin"), ("TC_Portal_Alps", "Voussoir"),
          ("TC_Portal_Torii", "Torii"), ("TC_OrangeGlow", "Orange glow"), ("TC_ZagTest", "Zigzag")]
SCENE_LABELS = dict(SCENES)
# The scene a design starts with (CRD-055; LuciDin, 30 Nov: "The ring's own scene" is no longer offered, "the default option should be the
# Facility Office Scene"). The editor writes it on a new design and when a ring that takes a scene is picked for a design with none; an older
# design saved with no scene keeps its ring's own picture in game, and the editor leaves it so until a scene is picked (his ruling, 1 Dec).
DEFAULT_SCENE = "TC_Portal_Offices"
OLD_NO_SCENE_LABEL = "Ring's own scene (older design)"
GAME_RING_LABELS = {n: label for n, label, _, _ in GAME_RINGS}
GAME_RING_SHAPE = {n: shape for n, _, shape, _ in GAME_RINGS}
GAME_RING_FILL = {n: fill for n, _, _, fill in GAME_RINGS}
GEO_SIZE = {s: (w, h) for s, _, w, h in GEO_SHAPES}
GEO_SHAPE_LABELS = {s: label for s, label, _, _ in GEO_SHAPES}
GEO_TYPE_LABELS = {t: label for t, label, _ in GEO_TYPES}

# The scale preview's player: the character capsule's height, 2 x its half height. Read from the game's own files (16 Nov): the player
# Blueprint Abiotic_PlayerCharacter, its capsule CollisionCylinder, CapsuleHalfHeight = 96 (the cooked file of 21 August, read with
# UAssetGUI and the game's mappings; crouched 60). The hub logs the same number in game ("player capsule: half height ...") to confirm it.
PLAYER_HEIGHT_CM = 192
PLAYER_HEIGHT_SOURCE = ("the player character's capsule, 2 x 96 cm (CapsuleHalfHeight of Abiotic_PlayerCharacter's CollisionCylinder, "
                        "from the game's files)")


def parse_ring(ring):
    """("geo", shape, type) for a Geo ring like "Arch_Col", ("game", name) for a game ring material, ("type", name) for a portal type
    (CRD-048), or None."""
    if ring in TYPE_SIZE:
        return ("type", ring)
    m = re.fullmatch(r"([A-Za-z]+)_([A-Za-z]+)", ring or "")
    if m and m.group(1) in GEO_SIZE and m.group(2) in GEO_TYPE_LABELS:
        return ("geo", m.group(1), m.group(2))
    if ring in GAME_RING_FILL:
        return ("game", ring)
    return None


def ring_label(ring):
    r = parse_ring(ring)
    if r is None:
        return "No ring" if not ring else "Undocumented: " + ring
    if r[0] == "geo":
        return f"Geo Base: {GEO_SHAPE_LABELS[r[1]]}, {GEO_TYPE_LABELS[r[2]]}"
    if r[0] == "type":
        return "Special Type: " + TYPE_LABELS[ring]
    return "Cascade Base: " + GAME_RING_LABELS.get(ring, ring)


def ring_size(ring):
    """The ring's starting size (width, height) in metres."""
    r = parse_ring(ring)
    if r and r[0] == "geo":
        return GEO_SIZE[r[1]]
    if r and r[0] == "type":
        return TYPE_SIZE[ring]
    if ring in GAME_RING_SIZE:
        return GAME_RING_SIZE[ring]                                # its game look's own width and height (CRD-048)
    f = round(STILL_PLANE_M * GAME_RING_FILL.get(ring, 1.0), 2)
    return (f, f)


def ring_shape(ring):
    """The ring's outline as seen: "arch", "gothic", "rect", "round" or "oval"."""
    r = parse_ring(ring)
    if r and r[0] == "type":
        return TYPE_SHAPE[ring]
    if r and r[0] == "geo":
        return {"Arch": "arch", "Gothic": "gothic", "Square": "rect", "Door": "rect", "Round": "round", "Oval": "oval"}[r[1]]
    shape = {"square": "rect"}.get(GAME_RING_SHAPE.get(ring, "round"), "round")
    w, h = GAME_RING_SIZE.get(ring, (1.0, 1.0))
    if shape == "round" and abs(w - h) > 0.05 * max(w, h):
        return "oval"                                              # a round ring at its game look's taller-than-wide size
    return shape


# The Designer's still (CRD-048; LuciDin, 16 Nov: "only do previews of the in-game colors (ROYGBIV) and give a disclaimer that custom
# colors can't be shown in the preview"): the lab's colours run shoots every ring in game, grey and in each of LIGHT_PRESETS, cropped on
# its black background (tools/dev/make_previews.py). Files: <ring still>.png (grey) and <ring still>--<Colour>.png.
PREVIEW_COLOUR_SEP = "--"
CUSTOM_COLOUR_NOTE = "Advanced Portal Color Theory deployed, on-site testing required for color confirmation"


def preset_name(hexv):
    """The preset colour's name for a colour (#RRGGBB, any case), or None for grey ("") or a custom colour."""
    for name, h in LIGHT_PRESETS:
        if hexv and h.upper() == hexv.upper():
            return name
    return None


def ring_preview(ring, tint_hex=""):
    """The still that pictures a ring in a colour: (file names to try, in order, what it shows) where what is "grey", "preset" or
    "custom"; ([], None) with no ring. A preset falls back to the grey picture when its own is missing (an older previews folder)."""
    r = parse_ring(ring)
    if r is None:
        return [], None
    base = f"Geo_{r[1]}_{r[2]}" if r[0] == "geo" else ring
    if not tint_hex or not ring_takes_colour(ring):
        return [base + ".png"], "grey"
    name = preset_name(tint_hex)
    if name:
        return [base + PREVIEW_COLOUR_SEP + name + ".png", base + ".png"], "preset"
    return [base + ".png"], "custom"


def ring_takes_colour(ring):
    """Whether a colour does anything on this ring (every one since CRD-050 gave Rift a colourable crack; kept for a ring that takes none)."""
    r = parse_ring(ring)
    if r is None:
        return False
    return TYPE_COLOUR.get(ring, True)


def ring_takes_scene(ring):
    r = parse_ring(ring)
    if r is None or r[0] == "type":
        return False
    if r[0] == "geo":
        return r[2] in GEO_SCENE_TYPES
    return ring not in GAME_RINGS_NO_SCENE


def design_name_problem(name, taken=()):
    """Why a design name can't be used, or "". taken: the other designs' names (compared ignoring case)."""
    n = name.strip()
    if not n:
        return "Enter a name."
    if len(n) > DESIGN_NAME_MAX:
        return f"Use at most {DESIGN_NAME_MAX} characters."
    if n.startswith("/"):
        return "A name can't start with / (that is how a game look is written)."
    if any(c in n for c in "\r\n\t"):
        return "A name can't hold line breaks or tabs."
    if n.lower() in (t.lower() for t in taken):
        return "Another design already has this name."
    return ""
