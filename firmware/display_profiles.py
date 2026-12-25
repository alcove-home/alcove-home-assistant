"""Shared physical display bounds, independent of transport and integration schema.

Profile selection is explicit. Existing portrait generators remain unchanged until
call sites adopt these anchors; this module does not scale portrait coordinates.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    width: int
    height: int

    @property
    def bottom(self):
        return self.y + self.height

    def contains(self, other):
        return (self.x <= other.x and self.y <= other.y
                and other.x + other.width <= self.x + self.width
                and other.bottom <= self.bottom)

    def overlaps(self, other):
        return (self.x < other.x + other.width and other.x < self.x + self.width
                and self.y < other.bottom and other.y < self.bottom)


@dataclass(frozen=True)
class DisplayProfile:
    key: str
    width: int
    height: int
    inset: int = 20
    touch_minimum: int = 64
    edge_inset: int = 20
    footer_gap: int = 16

    @property
    def screen(self):
        return Rect(0, 0, self.width, self.height)

    @property
    def footer(self):
        return Rect(self.inset, self.height - self.inset - self.touch_minimum,
                    self.width - 2 * self.inset, self.touch_minimum)

    @property
    def bottom_edge(self):
        return Rect(0, self.height - self.edge_inset, self.width, self.edge_inset)

    def viewport(self, top):
        bottom = self.footer.y - self.footer_gap
        if top < self.edge_inset or top >= bottom:
            raise ValueError("Content top leaves no usable region above footer")
        return Rect(self.inset, top, self.width - 2 * self.inset, bottom - top)

    def require_touch_target(self, target):
        if min(target.width, target.height) < self.touch_minimum:
            raise ValueError("Touch target is below the approved minimum")
        if not self.screen.contains(target):
            raise ValueError("Touch target extends outside physical screen")
        if target.overlaps(self.bottom_edge) or target.y < self.edge_inset:
            raise ValueError("Touch target overlaps reserved gesture edge")


PROFILES = {
    "portrait": DisplayProfile("portrait", 480, 800),
    "square": DisplayProfile("square", 480, 480),
}


def profile(name):
    try:
        return PROFILES[name]
    except KeyError:
        raise ValueError(f"Unknown display profile: {name}") from None
