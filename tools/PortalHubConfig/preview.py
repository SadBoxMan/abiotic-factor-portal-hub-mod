"""The scale preview's maths (CRD-044): how big a design's ring is next to the player, and where both go in a preview box.

No Tkinter here, so the tests can check it directly. Sizes in metres; the pad's base is taken as the floor the player stands on.
A design is a ring (LuciDin, 16 Nov), and its size is the ring as seen (for a game ring the hub sizes the plane to match), so the outline
is exact. The player is hubdata.PLAYER_HEIGHT_CM tall (the game's own capsule).
"""
from dataclasses import dataclass

import hubdata as hd


@dataclass
class Extent:
    width: float        # metres
    height: float       # metres
    centre: float       # metres above the pad: where the ring sits
    shape: str          # "arch", "gothic", "rect", "round" or "oval" (hubdata.ring_shape)
    what: str           # one line for the preview's caption

    @property
    def bottom(self):
        return self.centre - self.height / 2

    @property
    def top(self):
        return self.centre + self.height / 2


def ring_dims(d):
    w, h = tuple(d.size) if d.size else hd.ring_size(d.ring)
    if d.ring in hd.TYPE_SPHERES:
        return (w, w)               # a sphere is round: its width (the hub does the same)
    return (w, h)


def design_height(d):
    """The height (cm) the hub puts this design at: its own; Tiny and Rift at their game look's height (CRD-048; LuciDin's sheet); else
    the ring's bottom RING_LIFT_CM above the pad."""
    if d.height is not None:
        return d.height
    if d.ring in hd.TYPE_HEIGHT_OF:
        return hd.LOOK_HEIGHTS[hd.TYPE_HEIGHT_OF[d.ring]]
    return ring_dims(d)[1] * 50 + hd.RING_LIFT_CM


def extent(d):
    """The ring's outline for a design (luaconfig.Design)."""
    w, h = ring_dims(d)
    return Extent(w, h, design_height(d) / 100.0, hd.ring_shape(d.ring), f"ring {w:.2f} x {h:.2f} m")


@dataclass
class Layout:
    scale: float        # pixels per metre
    floor: float        # y of the floor (pixels)
    person: tuple       # (x of the feet's centre, y of the head's top, height in pixels)
    portal: tuple       # (x0, y0, x1, y1) of the ring's outline
    pad: tuple          # (x0, x1) of the pad's base on the floor


PERSON_W = 0.6          # metres the silhouette takes sideways
GAP = 0.45              # metres between the player and the pad's edge
PAD_EXTRA = 0.25        # the pad's base reaches this far past the ring on each side (drawing only)


def layout(ext, player_cm, box_w, box_h, margin=14, top_room=26):
    """Fit the player and the ring side by side, to one scale, in a box of box_w x box_h pixels (top_room left free for labels)."""
    player = player_cm / 100.0
    need_h = max(player, ext.top, 0.5) + 0.25
    need_w = PERSON_W + GAP + PAD_EXTRA * 2 + max(ext.width, 0.3)
    s = min((box_h - margin - top_room) / need_h, (box_w - 2 * margin) / need_w)
    floor = box_h - margin
    feet_x = margin + s * PERSON_W / 2
    px0 = margin + s * (PERSON_W + GAP + PAD_EXTRA)
    px1 = px0 + s * ext.width
    portal = (px0, floor - s * ext.top, px1, floor - s * ext.bottom)
    person = (feet_x, floor - s * player, s * player)
    pad = (px0 - s * PAD_EXTRA, px1 + s * PAD_EXTRA)
    return Layout(s, floor, person, portal, pad)


def ratio_text(ext, player_cm):
    """The ring's height against the player's, in words."""
    return f"{ext.height / (player_cm / 100.0):.2f} x the player's height"
