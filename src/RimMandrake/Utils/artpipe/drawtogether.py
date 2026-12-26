#!/usr/bin/env python3
"""drawtogether.py: the art daemon's pictures, asked of Codex several to a request.

A worker thread gives in its order and waits. As soon as a drawing slot is free on one of the machines, the oldest waiting
order and those most like it go there as one request, and each thread gets its own picture back as soon as that picture is
there. A picture finds its order by the key of its own image call (Dispatch's door_images.py), never by the order in time.
Page: design/specs/2026-12-25-art-drawn-together/boundary.md.

    ./pipe set art.program_finishes false --why "..."       the Codex agent copies and resizes each picture again, one at a time
    ./pipe set art.pictures_per_request 1 --why "..."       one picture for each request; a program still finishes it
"""
from __future__ import annotations

import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path

import imagecall

_RIMFLOW = str(Path(__file__).resolve().parents[2] / "rimflow")
if _RIMFLOW not in sys.path:
    sys.path.insert(0, _RIMFLOW)

SETTINGS = ("art.program_finishes", "art.pictures_per_request")
MAX_TOGETHER = 8        # danger: a request that dies early sends all its later pictures back; four is what was measured
VIEWS_TOGETHER = 2      # an agent that writes the prompts of turned views was measured with two at once (2026-12-25)
REREAD_S = 30.0         # danger: a store read before each picture; a switch works within this time


def _stored(name: str):
    import control_settings
    return control_settings.setting(name)


class Way:
    """How pictures are drawn now. 0: the Codex agent finishes each picture itself. n: a program does, n to a request."""

    def __init__(self, fixed: int | None = None, say=print, clock=time.monotonic, read=None):
        self.fixed, self.say, self.clock, self.read = fixed, say, clock, read or _stored
        self.lock, self.at, self.value = threading.Lock(), None, 0

    def now(self) -> int:
        if self.fixed is not None:
            return self.fixed
        with self.lock:
            if self.at is None or self.clock() - self.at >= REREAD_S:
                self.at = self.clock()
                try:
                    on, n = (self.read(s) for s in SETTINGS)
                    value, why = (max(1, min(int(n), MAX_TOGETHER)) if on else 0), ""
                except Exception as exc:  # noqa: BLE001 - an unreadable store changes nothing in a running daemon
                    value, why = self.value, " (the control store could not be read: %s)" % str(exc)[:200]
                if value != self.value or (why and not self.value):
                    self.say("pictures: " + ("%d to a request, finished by a program" % value if value else
                                             "one to a request, finished by the Codex agent") + why)
                self.value = value
            return self.value


@dataclass(eq=False)
class Order:
    shot: imagecall.Shot
    kin: tuple = ()                                     # orders that share more of this are drawn together first
    done: threading.Event = field(default_factory=threading.Event)
    call: imagecall.Call | None = None
    place: str | None = None                            # the machine that drew it, None for this one
    of: int = 0                                         # how many pictures its request asked for


class Together:
    """`draw(place, shots, on_result)` makes one request on a machine; `slots` says where one can be made now."""

    def __init__(self, slots, way: Way, draw):
        self.slots, self.way, self._draw = slots, way, draw
        self.cv, self.waiting = threading.Condition(), []
        threading.Thread(target=self._serve, daemon=True, name="artpiped-together").start()

    def draw(self, order: Order) -> Order:
        with self.cv:
            self.waiting.append(order)
            self.cv.notify_all()
        order.done.wait()
        return order

    def give_back(self, why: str) -> None:
        """No waiting order is drawn now: each goes back at no cost. What is being drawn goes on."""
        with self.cv:
            orders, self.waiting = self.waiting, []
        for o in orders:
            o.call = imagecall.Call(2, "", why, 0.0, False, imagecall.NOT_ASKED, "could_not_start")
            o.done.set()

    def _serve(self):
        while True:
            with self.cv:
                self.cv.wait_for(lambda: self.waiting)
            place = self.slots.get()
            orders = self._pick(max(1, self.way.now()))
            if orders:
                threading.Thread(target=self._request, args=(place, orders), daemon=True).start()
            else:                                       # they were given back while this waited for a slot
                self.slots.put(place)

    def _pick(self, n: int) -> list[Order]:
        """The oldest order, and with it the ones most like it. A request is all verbatim prompts or all turned views."""
        with self.cv:
            if not self.waiting:
                return []
            first = self.waiting[0]
            if first.shot.agent_writes:
                n = min(n, VIEWS_TOGETHER)
            same = [o for o in self.waiting if o.shot.agent_writes == first.shot.agent_writes and o.shot.key != first.shot.key]
            same.sort(key=lambda o: -next((i for i, (a, b) in enumerate(zip(o.kin, first.kin)) if a != b), len(first.kin)))
            picked = [first] + same[:n - 1]
            self.waiting = [o for o in self.waiting if o not in picked]
            return picked

    def _request(self, place, orders):
        left = {o.shot.key: o for o in orders}

        def settle(key, call):
            o = left.pop(key, None)
            if o is not None:
                o.call, o.place, o.of = call, place, len(orders)
                o.done.set()
        why = "the request ended without a word about this picture"
        try:
            self._draw(place, [o.shot for o in orders], settle)
        except Exception:  # noqa: BLE001 - a waiting thread must always get an answer
            why = traceback.format_exc()[-1500:]
        finally:
            self.slots.put(place)
            for key in list(left):
                settle(key, imagecall.Call(1, "", why, 0.0, False, None, "failed"))
