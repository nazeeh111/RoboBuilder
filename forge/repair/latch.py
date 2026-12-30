"""A dry, one-event video brake. All state is public and updated one frame at a time."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class BrakeLatch:
    """No device access. Feed only the visible horizontal position in 5 mm units."""

    count: int = 0
    last: int | None = None
    choice: dict | None = None

    def push(self, x):
        if self.choice is not None:
            return self.choice
        t = self.count * 125
        self.count += 1
        if (
            type(x) is not int
            or (self.last is not None and abs(x - self.last) > 20)
            or (self.last is None and abs(5 * x + 104) > 25)
        ):
            self.choice = {"reason": "invalid marker", "frame": self.count - 1, "brake_ms": None}
        elif x >= 94:
            # One frame of processing time. Round up to an allowed 50 ms slot.
            when = max(2850, min(4050, ((t + 125 + 49) // 50) * 50))
            self.choice = {"reason": "crossing", "frame": self.count - 1, "brake_ms": when}
        elif t >= 3875:
            self.choice = {"reason": "timeout", "frame": self.count - 1, "brake_ms": 4050}
        self.last = x
        return self.choice


def observe(stream):
    device = BrakeLatch()
    for sample in stream:
        if device.push(sample):
            return device.choice
    return {"reason": "incomplete", "frame": device.count - 1, "brake_ms": None}
