import inspect
import math
import random
import sys
import weakref
from types import MappingProxyType
from copy import deepcopy

import utils
from utils import raise_random_error
from loader import play_sound
import pygame
import urllib.parse
import webbrowser

player_input = []


present_names = set()

grid_width = 50
grid_height = 50

queue = {}


def add_channel(c):
    if c not in queue:
        queue[c] = []


def queue_task(c, task):
    queue[c].append(task)


def queue_last(c, task):
    queue[c].insert(0, task)


def run_queue(c):
    if (q := queue.get(c)) is None: return
    while q:
        task = q.pop(0)
        task()


add_channel("postrotate")
add_channel("postpush")
add_channel("postpull")
add_channel("effect")

"""
cells without a chunk automatically get a chunk specifically for itself so that's why you might not see
mover cell on the list
"""

chunks = {
    "rotator": ["cw 90 rotator", "ccw 90 rotator", "180 rotator",
                "random 90 rotator", "cw 45 rotator", "ccw 45 rotator",
                "random 45 rotator", "cw 135 rotator", "ccw 135 rotator",
                "random 135 rotator", "skidhi 90", "random 22.5 rotator",
                "ana rotator", "kata rotator", "half ana rotator",
                "half kata rotator", "cw 22.5 rotator", "ccw 22.5 rotator",
                "adjustable rotator"],
    "gear": ["cw gear", "ccw gear", "slow cw gear", "slow ccw gear",
             "fast cw gear", "fast ccw gear", "180 gear"],
    "minigear": ["cw minigear", "ccw minigear", "180 minigear"],
    "generator": ["cw generator", "ccw generator", "single cell generator", "physical generator", "backgenerator", "physical backgenerator", "cw backgenerator", "cw physical backgenerator", "ccw backgenerator", "ccw physical backgenerator", "cw physical generator", "ccw physical generator"],
    "super generator": ["cw super generator", "ccw super generator"],
    "mover": ["leaper", "hydra", "skidhi 90", "slow mover", "player mover",
              "crusher", "purple mover", "bird", "bee", "fast mover", "crash mover"],
    "freezer": ["winter"],
    "thawer": ["summer"],
    "steer": ["player mover"],
    "player": ["anti player", "pull player"],
    "puller": ["advancer", "leaper puller", "slow puller", "fast puller", "crash puller"],
    "driller": ["slow driller", "fast driller", "super driller"],
    "inertia": ["rotatable inertia"],
    "logic arrows": ["la source", "la arrow", "la blocker"],
    "disabler": ["ifier"],
    "nudger": ["missile", "regdun"],
    "damager": ["minidamager", "monodamager"],
    "patron": ["betrayer"],
    "electrocutor": ["thunder"],
    "copper": ["rod"],
    "washer": ["monowasher"],
    "dryer": ["monodryer"],
    "protector": ["monoprotector"],
    "temperature": ["icebinder", "colder", "warmer", "overheater"],
    "opstatus": ["standbyer", "shutdowner", "nonsleeper", "overloader"],
}


def crash():
    while True: pass


tags = {}


def add_tag(tag, pairs):
    if tag not in tags:
        tags[tag] = {}
    for name, value in pairs.items():
        tags[tag][name] = value


def get_tag(name, tag, *args, default=None):
    f = tags.get(tag, {}).get(name, default)
    if callable(f):
        return f(*args)
    return f


def is_unbreakable(cell, force_type, side):
    return get_tag(cell.name, "unbreakable", force_type, side, cell, default=False)


def gen_as(cell, side):
    return get_tag(cell.name, "gen_as", side, cell, default=cell.copy())


def is_destroyer(cell, other_cell, side):
    destroyer = get_tag(cell.name, "isdestroyer", side, cell, default=False)
    if destroyer and not is_unbreakable(other_cell, "destroy", (side + 2) % 4):
        return True


def is_collectable(cell, side):
    return get_tag(cell.name, "collectable", side, cell, default=False)


def is_nonexistent(cell, side):
    collectable = get_tag(cell.name, "collectable", side, cell, default=False)
    return collectable


def nudge_into(cell, side):
    destroyer = get_tag(cell.name, "isdestroyer", side, cell, default=False)
    collectable = get_tag(cell.name, "collectable", side, cell, default=False)
    return destroyer or collectable


def unbreakable_to(*force_types):
    return lambda f_t, s, c: f_t in force_types


def unbreakable_sides(sides, func=False):
    if not func: return lambda f_t, s, c: (s in sides)
    return lambda f_t, s, c: (s in sides) or func(f_t, s, c)


add_tag("unbreakable", {
    "wall": True,
    "ghost": True,
    "redirector": unbreakable_to("redirect"),
    "freezer": unbreakable_to("freeze"),
    "winter": unbreakable_to("freeze"),
    "repulsor": unbreakable_to("repulse"),
    "impulsor": unbreakable_to("impulse"),
    "mirror": lambda f_t, s, c: f_t == "swap" and s % 2 == 0,
    "arrow": unbreakable_to("rotate"),
    "crusher": unbreakable_sides([0]),
    "copper": unbreakable_to("electrocute"),
    "electrocutor": unbreakable_to("electrocute"),
    "dryer": unbreakable_to("wash"),
    "minidryer": unbreakable_to("wash"),
    "monodryer": unbreakable_to("wash"),
    "protector": unbreakable_to("damage"),
    "monoprotector": unbreakable_to("damage"),
    "miniprotector": unbreakable_to("damage"),
    "armorer": unbreakable_to("damage"),
})

add_tag("can_store", {
    "storage": True,
    "meta": True,
    "metageneratable": True,
    "ifier": True,
    "present": True,
    "convert diverger": True,
})

add_tag("cannot_disable", {
    "disabler": True,
    "enabler": True,
    "ifier": True,
})


def basic_destroy(side, cell):
    return True


def forker_destroy(side, cell):
    return side == 2


def spooner_destroy(side, cell):
    return side % 2 == 1


add_tag("isdestroyer", {
    "trash": basic_destroy,
    "jump trash": basic_destroy,
    "attack trash": basic_destroy,
    "bulk trash": basic_destroy,
    "omega trash": basic_destroy,
    "physical trash": basic_destroy,
    "enemy": basic_destroy,
    "friend": basic_destroy,
    "weak enemy": basic_destroy,
    "strong enemy": basic_destroy,
    "balanced enemy": basic_destroy,
    "bulk enemy": basic_destroy,
    "bread": basic_destroy,
    "dextrophysical trash": basic_destroy,
    "levophysical trash": basic_destroy,
    "forker": forker_destroy,
    "spooner": spooner_destroy,
    "missile": basic_destroy,
    "googler": basic_destroy,
    "neutral": basic_destroy,
    "fiend": basic_destroy,
    "defendant": basic_destroy,
    "victim": basic_destroy,
    "burden": basic_destroy,
    "opponent": basic_destroy,
    "unformant": basic_destroy,
})

add_tag("collectable", {
    "coin": True,
    "anti coin": True,
    "chocolate coin": True,
    "adjustable coin": True,
    "walrus coin": True,
})


def to_vec(direction):
    return {
        0: Vector(1, 0),
        1: Vector(0, 1),
        2: Vector(-1, 0),
        3: Vector(0, -1),
        0.5: Vector(1, 1),
        1.5: Vector(-1, 1),
        2.5: Vector(-1, -1),
        3.5: Vector(1, -1),
    }[direction % 4]


def to_dir(vector):
    mag = vector.magnitude
    if mag == 0:
        return 0
    return (math.atan2(vector.y, vector.x) / math.pi * 2) % 4


def to_side(cell_dir, f_dir):
    f_dir = round(f_dir * 2) / 2
    return (f_dir % 4 - cell_dir % 4 + 2) % 4


class Vector:
    def __init__(self, x, y):
        self.x = x
        self.y = y

    def __add__(self, other):
        return Vector(self.x + other.x, self.y + other.y)

    def __sub__(self, other):
        return Vector(self.x - other.x, self.y - other.y)

    def __mul__(self, other):
        return Vector(self.x * other, self.y * other)

    def __truediv__(self, other):
        return Vector(self.x / other, self.y / other)

    def __neg__(self):
        return Vector(-self.x, -self.y)

    @property
    def magnitude(self):
        return math.sqrt(self.x ** 2 + self.y ** 2)

    def rotate(self, degrees):
        vec = self.rotated(degrees)
        self.x = vec.x
        self.y = vec.y

    def rotated(self, degrees):
        degrees *= 90
        radians = math.radians(degrees)
        cos_theta = math.cos(radians)
        sin_theta = math.sin(radians)
        new_x = self.x * cos_theta - self.y * sin_theta
        new_y = self.x * sin_theta + self.y * cos_theta
        return Vector(round(new_x), round(new_y))

    def copy(self):
        return Vector(self.x, self.y)

def copy_vars(d):
    out = {}
    for k, v in d.items():
        out[k] = v if type(v) in (int, float, str, bool, type(None)) else deepcopy(v)
    return out

class EffectList:
    def __init__(self, d=None):
        d = d or {}
        for k, v in d.items():
            setattr(self, k, list(v) if isinstance(v, tuple) else v)

    def __getattr__(self, item):
        if item.startswith("__") and item.endswith("__"):
            raise AttributeError(
                f"'{type(self).__name__}' object has no attribute '{item}'"
            )
        return False

    def __setattr__(self, key, value):
        if self.hydrated and value: return # prevent hydrated cells from gaining effects
        super().__setattr__(key, value)

    def add(self, other):
        for var, v in vars(other).items():
            if v: setattr(self, var, list(v) if isinstance(v, (list, tuple)) else v)

    def remove_same(self, other):
        for var, v in vars(other).items():
            if v: setattr(self, var, False)

    def remove_different(self, other):
        other_vars = vars(other)
        for var in vars(self):
            if not other_vars.get(var, False): setattr(self, var, False)

    def set(self, other):
        self.clear()
        self.add(other)

    def clear(self):
        self.remove_same(self)

    def copy(self):
        return EffectList({k: [i.copy() if isinstance(i, set) else i for i in v] if isinstance(v, list) else v
                           for k, v in vars(self).items()})


class Cell:
    def __init__(self, direction, name, oldx=None, oldy=None, olddirection=None, eatencells=None, updated=False,
                 effects=None, noupdate=False, eaten=None, v=None, anim_center=None, properties=None, oldcell=None,
                 x=None, y=None):
        self._direction = direction
        self.name = name
        present_names.add(name)
        self.x = x
        self.y = y
        self.oldx = oldx
        self.oldy = oldy
        self.oldcell = oldcell
        self.olddirection = olddirection
        self.eatencells = [] if eatencells is None else eatencells
        self.updated = updated
        self.noupdate = noupdate
        self.effects = effects if effects is not None else EffectList()
        self.eaten = eaten if eaten is not None else []
        self.vars = v if v is not None else {}
        self.vars.setdefault("coins", 0)
        self.vars.setdefault("wrot", 0)
        self.vars.setdefault("srot", 0)
        self.anim_center = anim_center
        if isinstance(properties, dict):
            self.properties = properties
        else:
            self.properties = dict(
                [(i["name"], i["current_val"]) for i in properties]) if properties is not None else {}

    @property
    def direction(self):
        return self._direction % 4

    @direction.setter
    def direction(self, value):
        old = self._direction
        self._direction = value
        if self.storing_raw is not None:
            self.storing_raw.direction += value - old

    @property
    def storing(self):
        if self.storing_raw is None or self.storing_raw.name == "void":
            return None
        if self.storing_raw.name == "self":
            c = self.copy()
            c.direction += self.storing_raw.direction
            return c
        if self.storing_raw.name == "meta":
            c = self.storing_raw.copy()
            if c.properties["Index"] > 1:
                c.properties["Index"] -= 1
                return c
            return self.storing_raw.storing
        return self.storing_raw

    @property
    def storing_raw(self):
        return self.vars.get("storing")

    @storing.setter
    def storing(self, value):
        self.vars["storing"] = value

    def copy(self):
        return type(self)(
            direction=self._direction,
            name=self.name,
            oldx=self.oldx,
            oldy=self.oldy,
            olddirection=self.olddirection,
            eatencells=list(self.eatencells),
            updated=self.updated,
            effects=self.effects.copy(),
            noupdate=self.noupdate,
            eaten=list(self.eaten),
            v=copy_vars(self.vars),
            properties=dict(self.properties)
        )

    def apply_changes(self, base, modified):
        simple = (int, float, str, bool, list, tuple, type(None))
        if modified._direction != base._direction:
            self.direction = self._direction + modified._direction - base._direction
        if modified.name != base.name:
            self.name = modified.name
            present_names.add(self.name)
        for target, old, new in (
                (self.vars, base.vars, modified.vars),
                (self.properties, base.properties, modified.properties),
                (vars(self.effects), vars(base.effects), vars(modified.effects)),
        ):
            for key, value in new.items():
                before = old.get(key)
                if not isinstance(value, simple) or value == before:
                    continue
                if isinstance(value, (int, float)) and not isinstance(value, bool) and isinstance(before, (int, float)):
                    target[key] = target.get(key, 0) + value - before
                else:
                    target[key] = value

    def set(self, other):
        self.__class__ = other.__class__
        self.__dict__.clear()
        self.__dict__.update(dict(other.__dict__))
        present_names.add(self.name)

    @property
    def empty(self):
        return False


class Empty(Cell):
    _instance = None

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self, *args, **kwargs):
        if self.__dict__.get("_ready"):
            return
        super().__init__(0, "empty")
        object.__setattr__(self, "vars", MappingProxyType({}))
        object.__setattr__(self, "properties", MappingProxyType({}))
        object.__setattr__(self, "_ready", True)

    def __setattr__(self, key, value):
        if self.__dict__.get("_ready"):
            return
        object.__setattr__(self, key, value)

    def copy(self):
        return self

    def set(self, other):
        pass

    def __copy__(self):
        return self

    def __deepcopy__(self, memo):
        return self

    @property
    def empty(self):
        return True

    def __bool__(self):
        return False


EMPTY = Empty()


def x_generatable(side, cell):
    if cell.properties["X"] > 0:
        copy = cell.copy()
        copy.properties["X"] -= 1
        return copy
    return None


def meta_generatable(side, cell):
    if cell.properties["Meta"] > 0:
        copy = cell.copy()
        copy.properties["Meta"] -= 1
        if copy.properties["Meta"] == 0:
            copy = cell.storing.copy() if cell.storing_raw is not None else False
        return copy
    return None


def generate_as(name):
    def wrapper(side, cell):
        copy = cell.copy()
        copy.name = name
        return copy
    return wrapper


add_tag("gen_as", {
    "ungeneratable": None,
    "monogeneratable": generate_as("ungeneratable"),
    "x generatable": x_generatable,
    "metageneratable": meta_generatable,
    "spirit": False,
    "ghost": False,
})

def on_damage(side, cell, dmg):
    return get_tag(cell.name, "on_damage", side, cell, dmg, default=basic_damage)

def basic_damage(side, cell, dmg):
    if dmg >= 1:
        utils.replace(cell, EMPTY)

def strong_damage(weak_name):
    def wrapper(side, cell, dmg):
        if dmg >= 1:
            cell.name = weak_name
            on_damage(side, cell, dmg - 1)
    return wrapper

add_tag("on_damage", {
    "strong enemy": strong_damage("enemy"),
    "balanced enemy": strong_damage("weak enemy"),
})

add_tag("is_enemy", {
    "enemy": True,
    "weak enemy": True,
    "strong enemy": True,
    "balanced enemy": True,
    "squish enemy": True,
    "bulk enemy": True,
})

add_tag("is_neutral", {
    "player": True,
    "player mover": True,
    "anti player": True,
    "puller player": True,
    "neutral": True,
})

add_tag("is_friend", {
    "friend": True,
})

add_tag("is_fiend", {
    "fiend": True,
})

add_tag("is_defendant", {
    "defendant": True,
})

add_tag("is_victim", {
    "victim": True,
})

add_tag("is_burden", {
    "burden": True,
})

add_tag("is_opponent", {
    "opponent": True,
})

add_tag("is_unformant", {
    "unformant": True,
})

def get_enemy_tag(cell):
    if get_tag(cell.name, "is_enemy"):
        return "enemy"
    if get_tag(cell.name, "is_neutral"):
        return "neutral"
    if get_tag(cell.name, "is_friend"):
        return "friend"
    if get_tag(cell.name, "is_fiend"):
        return "fiend"
    if get_tag(cell.name, "is_defendant"):
        return "defendant"
    if get_tag(cell.name, "is_victim"):
        return "victim"
    if get_tag(cell.name, "is_burden"):
        return "burden"
    if get_tag(cell.name, "is_opponent"):
        return "opponent"
    if get_tag(cell.name, "is_unformant"):
        return "unformant"
    return None

def make_subtick(chunk, condition=None, directional=False, postqueue=None, simul=False, reversed=False, groups=None):
    if not condition:
        condition = lambda x, y, cell, direction: True
    out = {"chunk": chunk, "directional": directional, "condition": condition, "simul": simul, "reversed": reversed,
           "groups": groups}
    if postqueue is not None:
        out["postqueue"] = postqueue
    return out


class Grid:
    def __init__(self, width, height, wrap=False):
        self.width = width
        self.height = height
        self.grid = [[EMPTY] * height for _ in range(width)]
        for x in range(self.width):
            for y in range(self.height):
                if x == 0 or y == 0 or x == width - 1 or y == height - 1:
                    self.grid[x][y] = Cell(0, "ghost")
        self.eaten = []
        self.ticks = 0
        self.wrap = wrap
        self.positions = weakref.WeakKeyDictionary()
        self.init_enemy_counts = {}

    def __getitem__(self, key):
        x, y = key
        if x is None or y is None: return EMPTY
        if self.wrap:
            x %= self.width
            y %= self.height
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.grid[x][y]
        return EMPTY

    def __setitem__(self, key, value):
        x, y = key
        if x is None or y is None: return None
        if self.wrap:
            x %= self.width
            y %= self.height
        if not (0 <= x < self.width and 0 <= y < self.height): return

        if value is None:
            value = EMPTY
        if x == 0 or y == 0 or x == self.width - 1 or y == self.height - 1:
            value = Cell(0, "ghost")
        self.grid[x][y] = value
        if value:
            self.positions[value] = (x, y)
            value.x = x
            value.y = y

    def __iter__(self):
        for x in range(self.width):
            for y in range(self.height):
                yield x, y, self[x, y]

    def count_enemies(self):
        counts = {"enemy": 0, "neutral": 0, "friend": 0, "fiend": 0, "defendant": 0, "victim": 0, "burden": 0, "opponent": 0, "unformant": 0}
        for etag, _ in counts.items():
            counts[etag] = sum([(1 if get_enemy_tag(cell) == etag else 0) for x, y, cell in self])
        return counts

    def check_enemies(self):
        if not self.init_enemy_counts:
            return None
        counts = self.count_enemies()
        if counts["unformant"] != self.init_enemy_counts["unformant"]: return "something else"

        if counts["friend"] < self.init_enemy_counts["friend"]: return "lose"
        if counts["opponent"] != self.init_enemy_counts["opponent"]: return "lose"
        if counts["burden"] > self.init_enemy_counts["burden"]: return "lose"

        if counts["victim"] != self.init_enemy_counts["victim"]: return "win"
        if counts["defendant"] > self.init_enemy_counts["defendant"]: return "win"
        if counts["fiend"] < self.init_enemy_counts["fiend"]: return "win"
        if self.init_enemy_counts["enemy"] and counts["enemy"] == 0: return "win"

        if self.init_enemy_counts["neutral"] and counts["neutral"] == 0: return "lose"
        return None

    def clear(self):
        for x in range(self.width):
            for y in range(self.height):
                self[x, y] = None
                if x == 0 or y == 0 or x == grid.width - 1 or y == grid.height - 1:
                    grid[x, y] = Cell(0, "ghost")

    def update_cells(self):
        subticks = [
            make_subtick("patron"),
            make_subtick("thawer"),
            make_subtick("freezer"),
            make_subtick("enabler"),
            make_subtick("disabler"),
            make_subtick("opstatus"),
            make_subtick("restarter"),
            lambda: [self.UpdateOpstatus(cell) for _, _, cell in self if cell],
            make_subtick("temperature"),
            make_subtick("tepider"),
            lambda: [self.UpdateTemperature(cell) for _, _, cell in self if cell],
            make_subtick("armorer"),
            make_subtick("protector"),
            make_subtick("electrocutor"),
            make_subtick("copper"),
            make_subtick("dryer"),
            make_subtick("hydrater"),
            make_subtick("washer"),
            make_subtick("auto crash"),
            make_subtick("logic arrows", simul=True, groups=[["la source", "la arrow"], ["la blocker"]]),
            make_subtick("converter", directional=True),
            make_subtick("mirror", directional=True),
            make_subtick("intaker", directional=True),
            make_subtick("super generator", directional=True),
            make_subtick("generator", directional=True),
            make_subtick("minigear", postqueue="postrotate"),
            make_subtick("gear", postqueue="postrotate"),
            make_subtick("rotator", postqueue="postrotate"),
            make_subtick("redirector"),
            make_subtick("inertia"),
            make_subtick("impulsor"),
            make_subtick("repulsor"),
            make_subtick("damager"),
            make_subtick("driller", directional=True),
            make_subtick("super puller", directional=True),
            make_subtick("puller", directional=True),
            make_subtick("steer"),
            make_subtick("super mover", directional=True, reversed=True),
            make_subtick("mover", directional=True, reversed=True),
            make_subtick("nudger", directional=True),
            make_subtick("super coin extractor", directional=True),
            make_subtick("coin extractor", directional=True),
            make_subtick("player", directional=True),
            make_subtick("spooner", directional=True),
            lambda: [self.undisable_cell(cell) for _, _, cell in self if cell],
        ]
        active_cells = []
        present_names.clear()
        for x in range(self.width):
            for y in range(self.height):
                cell = self.grid[x][y]
                if cell:
                    active_cells.append((x, y))
                    present_names.add(cell.name)

        for subtick in subticks:
            if callable(subtick):
                subtick()
                continue
            if subtick["directional"]:
                self.directional_subtick(subtick["chunk"], subtick["condition"], active_cells,
                                         reversed=subtick["reversed"])
            elif subtick["simul"]:
                for names in subtick["groups"] or [None]:
                    self.simul_subtick(subtick["chunk"], subtick["condition"], active_cells, names)
            else:
                self.subtick(subtick["chunk"], subtick["condition"], active_cells, reversed=subtick["reversed"])
            if "postqueue" in subtick:
                run_queue(subtick["postqueue"])

    def directional_subtick(self, chunkid, condition, active_cells, reversed=False):
        if {chunkid}.union(chunks.get(chunkid, [])).isdisjoint(present_names): return
        l = [0, 0.5, 2, 2.5, 1, 1.5, 3, 3.5]
        for i in l:
            self.subtick(chunkid, condition, active_cells, i, reversed=reversed)

    def simul_subtick(self, chunkid, condition, active_cells, names=None):
        name = "Do" + chunkid.title().replace(" ", "")
        valid_names = set(names) if names else {chunkid}.union(chunks.get(chunkid, []))
        if valid_names.isdisjoint(present_names): return

        runners = []
        for x in range(self.width):
            col = self.grid[x]
            for y in range(self.height):
                cell = col[y]
                if cell.name not in valid_names or cell.updated or cell.effects.frozen:
                    continue
                if not condition(x, y, cell, None): continue
                runners.append((x, y, cell))

        changes = {}
        done = []
        for x, y, cell in runners:
            view = _Scratch(self)
            me = view[x, y]
            view.run_cell(getattr(view, name), x, y, me)
            for ch in list(queue):
                run_queue(ch)
            for pos, new in view.layer.items():
                old = self.grid[pos[0]][pos[1]]
                if bool(new) != bool(old) or (new and _sig(new) != _sig(old)):
                    changes[pos] = new
            self.eaten.extend(view.eaten)
            done.append((cell, me))

        for (x, y), new in changes.items():
            self[x, y] = new
        for cell, me in done:
            holder = me if self[me.x, me.y] is me else cell
            holder.updated, holder.noupdate = me.updated, me.noupdate

    def subtick(self, chunkid, condition, active_cells, direction=None, reversed=None):
        func = getattr(self, "Do" + chunkid.title().replace(" ", ""))
        valid_names = {chunkid}.union(chunks.get(chunkid, []))
        if valid_names.isdisjoint(present_names): return

        if direction is None:
            xs = range(self.width)
            ys = range(self.height)
            if reversed:
                xs, ys = xs[::-1], ys[::-1]
            for x in xs:
                col = self.grid[x]
                for y in ys:
                    cell = col[y]
                    if cell.name not in valid_names or cell.updated or cell.effects.frozen:
                        continue
                    if not condition(x, y, cell, None): continue
                    self.run_cell(func, x, y, cell)
            return

        if direction in [0, 0.5, 3.5]:
            xs = range(self.width - 1, -1, -1)
        else:
            xs = range(self.width)

        if direction in [1, 0.5, 1.5]:
            ys = range(self.height - 1, -1, -1)
        else:
            ys = range(self.height)

        if reversed:
            xs, ys = xs[::-1], ys[::-1]

        for x in xs:
            for y in ys:
                cell = self.grid[x][y]
                if cell.name not in valid_names or cell.direction != direction or cell.updated or cell.effects.frozen:
                    continue
                if not condition(x, y, cell, direction): continue
                self.run_cell(func, x, y, cell)

    def get_tick_count(self, cell):
        if not (e := cell.effects.electrocuted):
            e = 1
        else:
            e = e[1]
        return math.floor((self.ticks + 1) * e - math.floor(self.ticks * e))

    def run_cell(self, func, x, y, cell):
        for i in range(self.get_tick_count(cell)):
            if i > 0:
                pos = (cell.x, cell.y)
                if pos is None:
                    break
                x, y = pos
            func(x, y, cell)
        if not cell.noupdate:
            cell.updated = True
        else:
            cell.noupdate = False

    def get_coin_price(self, cell, target=None):
        if cell.name == "coin":
            return 1
        elif cell.name == "anti coin":
            return -1
        elif cell.name == "chocolate coin":
            return 0
        elif cell.name == "adjustable coin":
            return cell.properties["Value"]
        elif cell.name == "walrus coin":
            if target is None:
                return 0
            return cell.properties["Value"] - target.vars["coins"]
        return None

    def get_neighbors(self, x, y, dist=1, flags=None):
        flags = flags or {}
        skip_empty = flags.get("skip_empty", True)
        l = {}
        for i in range(4):
            v = to_vec(i) * dist
            if skip_empty and not self[x + v.x, y + v.y]: continue
            l[i] = (x + v.x, y + v.y, self[x + v.x, y + v.y])
        return l

    def get_diagonals(self, x, y, dist=1, flags=None):
        flags = flags or {}
        skip_empty = flags.get("skip_empty", True)
        l = {}
        for i in range(4):
            i += 0.5
            v = to_vec(i) * dist
            if skip_empty and not self[x + v.x, y + v.y]: continue
            l[i] = (x + v.x, y + v.y, self[x + v.x, y + v.y])
        return l

    def get_surrounding(self, x, y, dist=1, flags=None):
        l = {}
        flags = flags or {}
        skip_empty = flags.get("skip_empty", True)
        for i in range(8):
            i /= 2
            v = to_vec(i) * dist
            if skip_empty and not self[x + v.x, y + v.y]: continue
            l[i] = (x + v.x, y + v.y, self[x + v.x, y + v.y])
        return l

    def can_damage(self, cell, side=None):
        if not cell: return
        unbreakable = (side is not None and is_unbreakable(cell, "damage", side))
        protected = cell.effects.protected or cell.effects.armored
        return (not unbreakable) and (not protected)

    def damage_cell(self, cell, dmg=1, attacker=EMPTY, side=None, vars=None):
        vars = vars or {}
        vars["patrons_passed"] = vars.get("patrons_passed", set())
        if not cell: return True
        if not self.can_damage(cell, side): return False
        eff = cell.effects.patroned
        if eff:
            patrons = {p for p in eff[1] if self[p.x, p.y] is p}
            patrons -= vars["patrons_passed"]
            patrons.discard(attacker)
            if patrons:
                patron = random.choice(tuple(patrons))
                att = attacker.effects.patroned
                if not (att and patron in att[1]):
                    nvars = dict(vars)
                    nvars["patrons_passed"] = set(vars["patrons_passed"]) | {patron}
                    return self.damage_cell(patron, dmg, attacker, side, vars=nvars)
        can_anim = False
        cell_copy = cell.copy()
        if self[cell.x, cell.y] is cell:
            can_anim = True
        on_damage(side, cell, dmg)
        if can_anim and (cell is EMPTY):
            self.eat_cell(cell_copy.x, cell_copy.y, cell_copy.x, cell_copy.y, cell=cell_copy)
        play_sound("destroy")
        return True

    def protect_cell(self, cell, side=None):
        if cell:
            if side is not None and is_unbreakable(cell, "protect", side): return
            cell.effects.protected = True
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def armor_cell(self, cell, side=None, super=False):
        if cell:
            if not super:
                if side is not None and is_unbreakable(cell, "protect", side): return
            cell.effects.armored = True
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def patron_protect_cell(self, cell, patron, side=None):
        if cell and patron:
            if side is not None and is_unbreakable(cell, "protect", side): return
            current = cell.effects.patroned
            patrons = set(current[1]) if current else set()
            if patron in patrons: return
            patrons.add(patron)
            cell.effects.patroned = [True, patrons]
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), patron, side)
            run_queue("effect")

    def betray_protect_cell(self, target, betrayer, side=None):
        if target and betrayer:
            self.patron_protect_cell(betrayer, target, (side+2)%4 if side is not None else None)
            self.do_effect_spreader(target.x, target.y, target, getattr(self, inspect.currentframe().f_code.co_name), betrayer, side)
            run_queue("effect")

    def la_power_cell(self, cell, side=None):
        if cell:
            if side is not None and is_unbreakable(cell, "la power", side): return
            if cell.name[0:3] != "la ": return
            cell.vars["la_powered"] = True
            cell.vars["was_powered"] = True
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def la_unpower_cell(self, cell, side=None):
        if cell:
            if side is not None and is_unbreakable(cell, "la power", side): return
            if cell.name[0:3] != "la ": return
            cell.vars["la_powered"] = False
            cell.vars["was_powered"] = False
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def electrocute_cell(self, cell, amount, side=None):
        if cell:
            if side is not None and is_unbreakable(cell, "electrocute", side): return
            if cell.effects.coppered: return
            cell.effects.electrocuted = [True, amount]
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), amount, side)
            run_queue("effect")

    def copper_cell(self, cell, side=None):
        if cell:
            if side is not None and is_unbreakable(cell, "copper", side): return
            cell.effects.coppered = True
            cell.effects.electrocuted = False
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def freeze_cell(self, cell, side=None):
        if cell:
            if side is not None and is_unbreakable(cell, "freeze", side): return
            if cell.effects.thawed: return
            cell.effects.frozen = True
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def thaw_cell(self, cell, side=None):
        if cell:
            if side is not None and is_unbreakable(cell, "thaw", side): return
            if cell.effects.temperature != "icebinded":
                cell.effects.thawed = True
                cell.effects.frozen = False
            if cell.effects.temperature == "colded": cell.effects.temperature = None
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def rotate_cell(self, cell, amt, side=None):
        if amt == 0: return
        if cell:
            if side is not None and is_unbreakable(cell, "rotate", side): return
            if cell.name in ["gyro", "joint"]:
                applied = self.take_srot(cell, amt)
                if applied != 0:
                    queue_task("postrotate", lambda: self.DoGyro(cell, applied))
                return
            if cell.name == "helix":
                queue_task("postrotate", lambda: self.DoHelix(cell, amt))
                return
            if cell.name == "rotatable inertia":
                if cell.vars.get("momentum"):
                    cell.vars["momentum"]["direction"].rotate(self.take_srot(cell, amt))
            self.rotate_cell_raw(cell, amt, side)

    def w_rotate_cell(self, cell, amt, side=None):
        if not cell: return
        if side is not None and is_unbreakable(cell, "rotate", side): return

        total = cell.vars.get("wrot", 0) + amt
        applied = int(total / 2) * 2
        cell.vars["wrot"] = total - applied

        if applied != 0:
            self.rotate_cell(cell, applied, side)

    def take_srot(self, cell, amt):
        total = cell.vars.get("srot", 0) + amt
        applied = int(total / 0.5) * 0.5
        cell.vars["srot"] = total - applied
        return applied

    def rotate_cell_raw(self, cell, amt, side):
        if not cell: return
        if side is not None and is_unbreakable(cell, "rotate", side): return

        applied = self.take_srot(cell, amt)
        if applied != 0:
            cell.direction += applied

    def redirect_cell(self, cell, direction, side):
        if cell:
            if side is not None and is_unbreakable(cell, "redirect", side): return
            cell.direction = direction

    def convert_cell(self, cell, new, side=None):
        if side is not None and is_unbreakable(cell, "convert", side): return
        if not new: return
        copy = new.copy()

        if copy.name == "unconversion":
            return

        copy.oldcell = cell
        copy.oldx = cell.oldx
        copy.oldy = cell.oldy
        cell.set(copy)

    def disable_cell(self, cell, new=None):
        if not cell: return
        if cell.name == "disablestorage": return
        if cell.effects.enabled: return
        if get_tag(cell.name, "cannot_disable"): return
        oldx = cell.oldx if cell.oldx is not None else cell.x
        oldy = cell.oldy if cell.oldy is not None else cell.y
        inner = cell.copy()
        effects = cell.effects.copy()
        effects.disabled = True
        effects.ifyed = bool(new)
        if new is None:
            new_cell = Cell(cell.direction, "disablestorage")
        else:
            new_cell = new.copy()
        new_cell.x, new_cell.y = cell.x, cell.y
        new_cell.oldx, new_cell.oldy = oldx, oldy
        new_cell.olddirection = cell.olddirection
        new_cell.eaten = list(cell.eaten)
        new_cell.effects = effects
        new_cell.vars["disable_storing"] = inner
        cell.set(new_cell)
        self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name))
        run_queue("effect")

    def undisable_cell(self, cell):
        if not (inner := cell.vars.get("disable_storing")): return
        inner.x, inner.y = cell.x, cell.y
        inner.oldx, inner.oldy, inner.olddirection, inner.eaten = cell.oldx, cell.oldy, cell.olddirection, cell.eaten
        inner.effects.disabled = False
        inner.effects.ifyed = False
        cell.set(inner)

    def enable_cell(self, cell):
        if not cell: return
        if cell.effects.status not in ["shutdowned", "overloaded"]:
            self.undisable_cell(cell)
            cell.effects.enabled = True
        if cell.effects.status == "standbyed": cell.effects.status = None
        self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name))
        run_queue("effect")

    def wash_cell(self, cell, side=None):
        if cell:
            if is_unbreakable(cell, "wash", side): return
            if cell.effects.dryed: return
            cell.effects.clear()
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def hydrate_cell(self, cell, side=None, super=False):
        if cell:
            if not super:
                if is_unbreakable(cell, "wash", side): return
                if cell.effects.dryed: return
            cell.effects.clear()
            cell.effects.hydrated = True
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def dry_cell(self, cell, side=None):
        if cell:
            if is_unbreakable(cell, "dryed", side): return
            cell.effects.dryed = True
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def temper_cell(self, cell, temperature, side=None, super=False):
        if cell:
            if not super and is_unbreakable(cell, ("freeze" if temperature in ["cold", "icebind"] else ("thaw" if temperature in ["warm", "overheat"] else "")), side): return
            cell.effects.temperature = temperature
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), temperature, side)
            run_queue("effect")

    def opstatus_cell(self, cell, status, side=None):
        if cell:
            if status in ["shutdowned", "standbyed"] and get_tag(cell.name, "cannot_disable"): return
            cell.effects.status = status
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), status, side)
            run_queue("effect")

    def tepid_cell(self, cell, side=None):
        if cell:
            if is_unbreakable(cell, "tepid", side): return
            cell.effects.temperature = False
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def restart_cell(self, cell, side=None):
        if cell:
            cell.effects.status = False
            self.do_effect_spreader(cell.x, cell.y, cell, getattr(self, inspect.currentframe().f_code.co_name), side)
            run_queue("effect")

    def delete_cell(self, cell, tx=None, ty=None):
        if tx is not None and ty is not None and self[cell.x, cell.y] is cell:
            self.eat_cell(cell.x, cell.y, tx, ty)
        utils.replace(cell, EMPTY)

    def eat_cell(self, x, y, tx, ty, cell=None):
        cell = cell if cell is not None else self[x, y]
        if not cell: return
        if (x, y) == (tx, ty):
            self.eaten.append((cell.copy(), (tx, ty)))
            return
        if self[tx, ty]:
            self[tx, ty].eaten.append(cell.copy())
            return
        self.eaten.append((cell.copy(), (tx, ty)))

    def direct_step_forward(self, x, y, direction=None, vars=None):
        vars = vars if vars is not None else {}
        if direction is None:
            direction = to_vec(self[x, y].direction)

        f = deepcopy(direction)
        nx, ny = x + f.x, y + f.y
        vars["end"] = self[nx, ny].copy()
        vars["end_raw"] = self[nx, ny]
        return nx, ny, f, vars

    def step_forward(self, x, y, direction, vars=None):
        vars = vars if vars is not None else {}
        vars["lastcell"] = vars["lastcell"].copy() if vars.get("lastcell") is not None else None
        vars["blocked"] = False
        end_x, end_y = x, y
        start_x, start_y = x, y
        loops = 0
        cont = True
        while True:
            if vars["blocked"]:
                break
            cdir = to_dir(direction)
            end_x += direction.x
            end_y += direction.y
            cell = self[end_x, end_y]
            if (end_x, end_y) == (start_x, start_y):
                loops += 1
            if loops > 5:
                break
            if not cell:
                break
            else:
                side = to_side(cell.direction, cdir)

                if cell.name == "curve diverger":
                    if side == 0:
                        direction.rotate(-1)
                    elif side == 1:
                        direction.rotate(1)
                    else:
                        cont = False
                elif cell.name == "acute curve diverger":
                    if side == 0:
                        direction.rotate(-1.5)
                    elif side == 0.5:
                        direction.rotate(1.5)
                    else:
                        cont = False
                elif cell.name == "obtuse curve diverger":
                    if side == 0:
                        direction.rotate(-0.5)
                    elif side == 1.5:
                        direction.rotate(0.5)
                    else:
                        cont = False
                elif cell.name == "straight diverger":
                    if side % 2 == 0:
                        pass
                    else:
                        cont = False
                elif cell.name == "bicurve diverger":
                    if side % 2 == 0:
                        direction.rotate(-1)
                    elif side % 2 == 1:
                        direction.rotate(1)
                    else:
                        cont = False
                elif cell.name == "bistraight diverger":
                    if side % 1 == 0:
                        pass
                    else:
                        cont = False
                elif cell.name == "diode diverger":
                    if side == 2:
                        pass
                    else:
                        cont = False
                elif cell.name == "loop diverger":
                    if side == 2:
                        direction.rotate(2)
                    else:
                        cont = False
                elif cell.name == "coin diverger":
                    if vars["lastcell"]:
                        if vars["lastcell"].vars["coins"] >= cell.properties["Cost"]:
                            vars["lastcell"].vars["coins"] -= cell.properties["Cost"]
                        else:
                            vars["blocked"] = True
                elif cell.name == "convert diverger":
                    if vars["lastcell"]:
                        self.convert_cell(vars["lastcell"], cell.storing)
                else:
                    cont = False

                if not cont:
                    break
                else:
                    if vars["lastcell"]:
                        if vars["lastcell"].name == "undivergent":
                            vars["lastcell"] = EMPTY
                        elif vars["lastcell"].name == "sprite":
                            vars["sprite"] = True
        to_copy = cell.copy()
        to_copy.direction += to_dir(direction) - cell.direction
        vars["end"] = to_copy
        vars["end_raw"] = cell
        return end_x, end_y, direction, vars

    def step_backward(self, x, y, direction, vars=None):
        result = self.step_forward(x, y, -direction, vars=vars)
        result = [i for i in result]
        result[2] = -result[2]
        cell = self[*result[0:2]]
        to_copy = cell.copy()

        old_dir = to_dir(-result[2])
        new_dir = to_dir(direction)

        to_copy.direction = (to_copy.direction - new_dir + old_dir + 2)
        result[3]["end"] = to_copy

        return result

    @staticmethod
    def custom_force(push=False, pull=False):
        def wrapper(self, x, y, direction, flags=None):
            flags = flags or {}
            ok = True
            if push:
                ok = self.push_cell(x, y, Vector(direction.x, direction.y), dict(flags or {}))
                if not ok:
                    return False
            if pull:
                cx, cy, cdir, _ = self.step_backward(x, y, Vector(direction.x, direction.y))
                ok = self.pull_cell(cx, cy, cdir, dict(flags or {}))
            return ok

        return wrapper

    advance_cell = custom_force(push=True, pull=True)

    def crush_cell(self, x, y, direction, flags=None):
        flags = flags or {}
        ok = self.push_cell(x, y, direction, flags)
        if not ok:
            nx, ny, ndir, _ = self.step_forward(x, y, direction)
            if (c := self[nx, ny]) and not is_unbreakable(c, "crush", to_side(c.direction, to_dir(ndir))):
                self.eat_cell(nx, ny, x, y)
                self[nx, ny] = None
        return ok

    def nudge_cell(self, x, y, direction, flags=None):
        flags = flags if flags is not None else {}
        flags["nudge"] = True
        if self[x, y]:
            nx, ny, ndir, _ = self.step_forward(x, y, Vector(direction.x, direction.y), vars={"lastcell": self[x, y]})
            front = self[nx, ny]
            if front and not nudge_into(front, to_side(front.direction, to_dir(ndir))):
                return False
        return self.push_cell(x, y, Vector(direction.x, direction.y), flags)

    def egdun_cell(self, x, y, direction, flags=None):
        flags = flags if flags is not None else {}
        flags["egdun"] = True
        if self[x, y]:
            nx, ny, ndir, _ = self.step_forward(x, y, Vector(direction.x, direction.y), vars={"lastcell": self[x, y]})
            front = self[nx, ny]
            if not front or nudge_into(front, to_side(front.direction, to_dir(ndir))):
                return False
        return self.push_cell(x, y, Vector(direction.x, direction.y), flags)

    def nudge_cell_to(self, x, y, tx, ty, flags=None, direction=None):
        flags = flags if flags is not None else {}
        flags["nudge"] = True
        flags["nudge_to"] = True
        flags["force"] = flags.get("force", 1)
        flags["lastpos"] = (x, y)
        cell = self[x, y]
        if not cell: return True
        front = self[tx, ty]
        if direction is None:
            direction = Vector(tx - x, ty - y)
        if front:
            side = to_side(front.direction, to_dir(direction))
            if not nudge_into(front, side):
                return False
        _, _, _, _, success = self.handle_push(tx, ty, direction, flags)
        if self[*flags["lastpos"]] and success:
            self[tx, ty] = self[x, y]
            self[x, y] = None
        run_queue("postpush")
        return True

    def drill_cell(self, x, y, direction, flags=None):
        flags = flags or {}
        if not (cell := self[x, y]): return True
        nudge = self.nudge_cell(x, y, direction, flags)
        if nudge: return True
        front = self.step_forward(x, y, direction)
        swap = self.swap_cells(x, y, front[0], front[1], to_side(cell.direction, to_dir(-direction)),
                               to_side(front[3]["end"].direction, to_dir(direction)))
        return swap

    def push_cell(self, x, y, direction, flags=None):
        orig_x, orig_y = x, y
        cx, cy = x, y
        flags = flags if flags is not None else {}
        flags["force"] = flags.get("force", 1)
        flags["replacecell"] = flags.get("replacecell", None)
        flags["first"] = True

        to_push = []
        pending_changes = []
        success = True
        lastx, lasty = (None,) * 2
        flags["loops"] = -1

        if flags.get("ignore_first", False):
            cx += direction.x
            cy += direction.y
            to_push.append((orig_x, orig_y, cx, cy))
            lastx, lasty = orig_x, orig_y

        sim_cx, sim_cy = cx, cy
        sim_dir = Vector(direction.x, direction.y)
        sim_loops = -1
        path_coords = set()

        while True:
            if (sim_cx, sim_cy) == (orig_x, orig_y):
                sim_loops += 1
            if sim_loops >= 5:
                break
            cell = self[sim_cx, sim_cy]
            if cell:
                path_coords.add((sim_cx, sim_cy))
                nx, ny, sim_dir, _ = self.step_forward(sim_cx, sim_cy, sim_dir)
                sim_cx, sim_cy = nx, ny
            else:
                break

        grid_snapshot = {}
        if flags.get("test", False):
            for px, py in path_coords:
                c = self[px, py]
                if c:
                    grid_snapshot[(px, py)] = c.copy()

        while True:
            if (cx, cy) == (orig_x, orig_y):
                flags["loops"] += 1
            if flags["loops"] >= 5:
                break
            cell = self[cx, cy]
            if cell:
                flags["lastpos"] = (lastx, lasty)
                oldx, oldy = cx, cy
                cx, cy, direction, flags, success = self.handle_push(cx, cy, direction, flags)
                if not success or flags.get("break", False):
                    break
            else:
                break
            to_push.append((oldx, oldy, cx, cy))
            if flags.get("changes") is not None:
                pending_changes.append(flags["changes"])
            lastx, lasty = oldx, oldy
            flags["first"] = False

        def restore_snapshot():
            if flags.get("test", False):
                for px, py in path_coords:
                    self[px, py] = None
                for (px, py), cell in grid_snapshot.items():
                    self[px, py] = cell

        if not success:
            restore_snapshot()
            run_queue("postpush")
            return False

        if not flags.get("test", False):
            for c, modified in pending_changes:
                c.set(modified)
            for px, py, pcx, pcy in reversed(to_push):
                if not self[px, py]: continue
                self[pcx, pcy] = self[px, py]
                self[px, py] = None

            if not self[orig_x, orig_y]:
                self[orig_x, orig_y] = flags["replacecell"]
            run_queue("postpush")
        else:
            restore_snapshot()

        return True

    def handle_push(self, x, y, direction, flags):
        cell = self[x, y]
        if not cell:
            return x, y, direction, flags, True

        old_direction = direction.copy()
        step_vars = {"lastcell": None if flags.get("nudge_to") else cell}
        nx, ny, direction, _ = self.step_forward(x, y, direction, vars=step_vars)
        ddir = to_dir(direction)
        side = to_side(cell.direction, ddir)
        if step_vars["blocked"] and not nudge_into(cell, side):
            return x, y, direction, flags, False
        if step_vars.get("sprite"):
            flags["changes"] = None
            self[x, y] = None
            flags["break"] = True
            return x, y, direction, flags, True
        flags["changes"] = (cell, step_vars["lastcell"]) if step_vars["lastcell"] is not None else None
        front_cell = self[nx, ny]

        lastpos = flags["lastpos"]
        if lastpos == (None, None):
            lastpos = None

        success = True

        if is_unbreakable(cell, "push", side):
            flags["force"] = 0

        if cell.name == "slide":
            if side % 2 != 0:
                flags["force"] = 0
        elif cell.name == "two directional":
            if side not in [0, 1]:
                flags["force"] = 0
        elif cell.name == "three directional":
            if side == 2:
                flags["force"] = 0
        elif cell.name == "random push":
            if random.random() > cell.properties["Numerator"] / cell.properties["Denominator"]:
                flags["force"] = 0
        elif cell.name == "one directional":
            if side != 0:
                flags["force"] = 0
        elif cell.name == "zero directional":
            flags["force"] = 0
        elif cell.name == "omega trash":
            if lastpos is not None:
                self.eat_cell(*lastpos, x, y)
                self[*lastpos] = None
            else:
                flags["replacecell"] = None
            flags["break"] = True
            play_sound("destroy")
            raise_random_error()
        elif cell.name == "weight":
            flags["force"] -= 1
        elif cell.name == "a weight":
            flags["force"] -= "A"  # wait, you thought i was kidding? (or should i say, WEIGHT)
        elif cell.name == "adjustable weight":
            flags["force"] -= cell.properties["Numerator"] / cell.properties["Denominator"]
        elif cell.name == "anti weight":
            flags["force"] += 1
        elif cell.name == "nano weight":
            if flags.get("first", False): flags["force"] = 0
        elif cell.name == "anti nano weight":
            if not flags.get("first", False): flags["force"] = 0
        elif cell.name == "bias":
            if side == 2:
                flags["force"] += 1
            elif side == 0:
                flags["force"] -= 1
        elif cell.name == "gold":
            if not math.isclose(side % 1, 0, abs_tol=1e-9):
                flags["force"] = 0
        elif cell.name == "lead":
            if math.isclose(side % 1, 0, abs_tol=1e-9):
                flags["force"] = 0
        elif cell.name == "resistance":
            if flags["force"] != 1:
                flags["force"] = 0
        elif cell.name == "adjustable resistance":
            if flags["force"] != cell.properties["Numerator"] / cell.properties["Denominator"]:
                flags["force"] = 0
        elif cell.name == "conductance":
            if flags["force"] == 1:
                flags["force"] = 0
        elif cell.name == "adjustable conductance":
            if flags["force"] == cell.properties["Numerator"] / cell.properties["Denominator"]:
                flags["force"] = 0
        elif cell.name == "component":
            if not utils.check_relation(cell.properties["Equation"], flags["force"]):
                flags["force"] = 0
        elif cell.name in ["inertia", "rotatable inertia"]:
            cell.vars["momentum"] = {"direction": direction, "force": flags["force"]}

        if cell.name in ["balloon", "present"] and not flags.get("balloon"):
            flags["balloon"] = cell

        if self.get_coin_price(cell) is not None:
            if lastpos is not None and self[*lastpos]:
                amount = self.get_coin_price(cell, self[*lastpos])
                self[*lastpos].vars["coins"] += amount
                self[x, y] = None
                flags["break"] = True
            elif flags["replacecell"] is not None:
                amount = self.get_coin_price(cell, flags["replacecell"])
                flags["replacecell"].vars["coins"] += amount
                self[x, y] = None
                flags["break"] = True

        if cell.name == "storage":
            old_storing = self[x, y].storing
            if lastpos is not None:
                self[x, y].storing = self[*lastpos].copy()
                self[*lastpos] = None
            else:
                self[x, y].storing = flags["replacecell"].copy() if flags["replacecell"] is not None else None
                flags["replacecell"] = None
            if old_storing is not None:
                old_storing.oldx, old_storing.oldy = (x, y)
                self.push_cell(nx, ny, direction, {"replacecell": old_storing})
            flags["break"] = True

        if cell.name in ["trash", "jump trash", "attack trash", "bulk trash", "googler"]:
            if lastpos is not None:
                self.eat_cell(*lastpos, x, y)
                self[*lastpos] = None
            else:
                flags["replacecell"] = None
            if cell.name in ["jump trash", "attack trash"]:
                v = dict(flags)
                v.pop("nudge", None)
                jump_dir = {
                    "jump trash": direction,
                    "attack trash": -direction,
                }[cell.name]
                v["ignore_first"] = True
                queue_task("postpush", lambda: self.push_cell(x, y, jump_dir, v))
            if cell.name == "bulk trash":
                success = False
            else:
                flags["break"] = True
            if cell.name == "googler":
                webbrowser.open(f"https://google.com/search?q={urllib.parse.quote_plus(cell.properties['Text'])}")
            play_sound("destroy")
        elif cell.name == "squish trash":
            v = deepcopy(flags)
            v["test"] = True
            v["ignore_first"] = True
            if not self.push_cell(x, y, direction, v):
                if lastpos is not None:
                    self.eat_cell(*lastpos, x, y)
                    self[*lastpos] = None
                else:
                    flags["replacecell"] = None
                flags["break"] = True
                play_sound("destroy")
        elif cell.name in ["physical trash", "dextrophysical trash", "levophysical trash"]:
            rotation = {
                "dextrophysical trash": 1,
                "levophysical trash": -1,
            }.get(cell.name, 0)
            if lastpos is not None:
                self.eat_cell(*lastpos, x, y)
                self[*lastpos] = None
            else:
                flags["replacecell"] = None
            flags["break"] = True
            play_sound("destroy")

            nx, ny, ndir, _ = self.step_forward(x, y, direction.rotated(-rotation))
            queue_task("postpush", lambda: self.push_cell(nx, ny, ndir))

        if cell.name == "lichen" and not flags.get("test", False):
            self.eat_cell(x, y, x, y)
            self[x, y] = None
            flags["break"] = True

            up_dir = (cell.direction + 1)
            down_dir = (cell.direction - 1)

            upcopy = cell.copy()
            downcopy = cell.copy()
            upcopy.updated = True
            downcopy.updated = True
            upcopy.direction = up_dir
            downcopy.direction = down_dir

            self[x, y] = upcopy
            up_ok = self.push_cell(x, y, to_vec(up_dir), {"test": True, "ignore_first": True})

            self[x, y] = downcopy
            down_ok = self.push_cell(x, y, to_vec(down_dir), {"test": True, "ignore_first": True})

            self[x, y] = None

            if up_ok and down_ok:
                self[x, y] = upcopy
                self.push_cell(x, y, to_vec(up_dir), {"replacecell": None, "ignore_first": True})
                self[x, y] = downcopy
                self.push_cell(x, y, to_vec(down_dir), {"replacecell": None, "ignore_first": True})
            elif up_ok:
                self[x, y] = upcopy
                self.push_cell(x, y, to_vec(up_dir), {"replacecell": None, "ignore_first": True})
            elif down_ok:
                self[x, y] = downcopy
                self.push_cell(x, y, to_vec(down_dir), {"replacecell": None, "ignore_first": True})
        if cell.name in ["enemy", "weak enemy", "strong enemy", "balanced enemy", "bulk enemy", "bread",
                         "missile", "neutral", "friend", "fiend", "defendant", "victim", "burden", "opponent", "unformant"]:
            can_collide = True
            if cell.name == "bread":
                if cell.properties["Numerator"] / cell.properties["Denominator"] > flags["force"]:
                    flags["force"] = 0
                    can_collide = False
            other = self[*lastpos] if lastpos is not None else flags["replacecell"]
            if not self.can_damage(other) or not self.can_damage(self[x, y]):
                can_collide = False
            if can_collide:
                if cell.name != "weak enemy":
                    if lastpos is not None:
                        self.damage_cell(self[*lastpos], side=(side+2)%4, attacker=cell)
                    else:
                        flags["replacecell"] = None
                if cell.name == "bulk enemy":
                    success = False
                else:
                    flags["break"] = True
                self.damage_cell(self[x, y], side=side)
                play_sound("destroy")
        elif cell.name == "squish enemy":
            v = deepcopy(flags)
            v["test"] = True
            v["ignore_first"] = True
            other = self[*lastpos] if lastpos is not None else flags["replacecell"]
            if not self.push_cell(x, y, direction, v) and self.can_damage(other) and self.can_damage(self[x, y]):
                self.damage_cell(cell)
                if lastpos is not None:
                    self.damage_cell(self[*lastpos], attacker=cell)
                else:
                    flags["replacecell"] = None
                flags["break"] = True
                play_sound("destroy")

        elif cell.name == "forker":
            if side == 2:
                last_cell = self[*lastpos] if lastpos is not None else flags["replacecell"]
                if last_cell is not None and last_cell:
                    up = last_cell.copy()
                    up.direction -= 1
                    down = last_cell.copy()
                    down.direction += 1
                    up.updated = True
                    down.updated = True

                    if lastpos is not None:
                        self[*lastpos] = None
                    else:
                        flags["replacecell"] = None
                    flags["break"] = True

                    ux, uy, udir, _ = self.step_forward(x, y, direction.rotated(-1))
                    queue_task("postpush", lambda: self.push_cell(ux, uy, udir, {"replacecell": up}))
                    bx, by, bdir, _ = self.step_forward(x, y, direction.rotated(1))
                    queue_task("postpush", lambda: self.push_cell(bx, by, bdir, {"replacecell": down}))

        elif cell.name == "spooner":
            if side in [1, 3]:
                last_cell = (self[*lastpos] if lastpos is not None else flags["replacecell"]).copy()
                if last_cell:
                    last_cell.direction += -1 if side == 3 else (1 if side == 1 else 0)
                if cell.vars.get("output", None) is None: cell.vars["output"] = last_cell

                if lastpos is not None:
                    self[*lastpos] = None
                else:
                    flags["replacecell"] = None
                flags["break"] = True

        if cell.name == "crash":
            crash()
        if cell.name == "omega":
            raise_random_error()

        if front_cell:
            if front_cell.name in ["mover", "leaper", "hydra", "skidhi 90", "player mover", "advancer", "crusher",
                                   "purple mover", "fast mover", "crash mover"] and not front_cell.effects.frozen:
                if front_cell.direction == ddir:
                    flags["force"] += 1
                    front_cell.updated = True
                elif front_cell.direction == (ddir + 2) % 4:
                    flags["force"] -= 1
            if front_cell.name == "slow mover" and not front_cell.effects.frozen and self.ticks % 2 == 0:
                if front_cell.direction == ddir:
                    flags["force"] += 1
                    front_cell.updated = True
                elif front_cell.direction == (ddir + 2) % 4:
                    flags["force"] -= 1
            if front_cell.name == "super mover" and not front_cell.effects.frozen:
                if front_cell.direction == ddir:
                    flags["force"] += math.inf
                    front_cell.updated = True
                elif front_cell.direction == (ddir + 2) % 4:
                    flags["force"] -= math.inf

        if flags["force"] <= 0:
            success = False

        if success and not flags.get("break", False) and self[x, y]:
            old_dir = to_dir(old_direction)
            new_dir = to_dir(direction)
            self[x, y].direction = (self[x, y].direction + new_dir - old_dir)

        if not success:
            if flags.get("balloon"):
                if flags["balloon"].name == "balloon": self.delete_cell(flags["balloon"])
                if flags["balloon"].name == "present":
                    storing = flags["balloon"].storing
                    storing.x, storing.oldx, storing.y, storing.oldy = flags["balloon"].x, flags["balloon"].oldx, flags["balloon"].y, flags["balloon"].oldy
                    flags["balloon"].set(storing)
                flags["balloon"] = None
                play_sound("pop")

        return nx, ny, direction, flags, success

    def pull_cell(self, x, y, direction, flags=None):
        orig_x, orig_y = x, y
        cx, cy = x, y
        flags = flags if flags is not None else {}
        flags["replacecell"] = flags.get("replacecell", None)
        flags["force"] = flags.get("force", 1)
        flags["first"] = True
        flags["changes"] = []
        flags["vanish"] = []
        direction = Vector(direction.x, direction.y)

        to_pull = []
        success = True
        lastx, lasty = (None,) * 2
        flags["loops"] = -1

        while True:
            if (cx, cy) == (orig_x, orig_y):
                flags["loops"] += 1
            if flags["loops"] >= 5:
                break

            cell = self[cx, cy]
            if cell:
                flags["lastpos"] = (lastx, lasty)
                oldx, oldy = cx, cy
                cx, cy, direction, flags, success = self.handle_pull(cx, cy, direction, flags)
                if not success:
                    break
                if lastx is None:
                    destx, desty = flags["frontpos"]
                else:
                    destx, desty = lastx, lasty
                to_pull.append((oldx, oldy, destx, desty))
                lastx, lasty = oldx, oldy
                if flags.get("break", False):
                    break
            else:
                break
            flags["first"] = False

        if not success or not to_pull:
            return False

        if not flags.get("test", False):
            for c, modified in flags["changes"]:
                c.set(modified)
            for vx, vy in flags["vanish"]:
                self[vx, vy] = None
            for px, py, pcx, pcy in to_pull:
                if not self.nudge_cell_to(px, py, pcx, pcy):
                    if (px, py) == (x, y): return False
                    break

        run_queue("postpull")

        return True

    def handle_pull(self, x, y, direction, flags):
        cell = self[x, y]
        if not cell:
            return x, y, direction, flags, False

        pull_dir = direction.copy()
        lastpos = flags["lastpos"]
        if lastpos == (None, None):
            lastpos = None

        side = to_side(cell.direction, to_dir(pull_dir))
        front_vars = {"lastcell": cell if lastpos is None else None}
        fx, fy, fdir, _ = self.step_forward(x, y, pull_dir.copy(), vars=front_vars)
        if front_vars["blocked"] and not nudge_into(cell, side):
            return x, y, direction, flags, False
        if front_vars.get("sprite"):
            if not flags.get("test", False):
                self[x, y] = None
            front_vars["lastcell"] = None
        bx, by, bdir, _ = self.step_backward(x, y, pull_dir.copy())
        back_cell = self[bx, by]

        ddir = to_dir(fdir)

        success = True
        flags["end"] = False

        changes = flags.setdefault("changes", [])
        if front_vars["lastcell"] is not None:
            changes.append((cell, front_vars["lastcell"]))
        if back_cell:
            back_vars = {"lastcell": back_cell}
            ex, ey, _, _ = self.step_forward(bx, by, bdir.copy(), vars=back_vars)
            if (ex, ey) != (x, y):
                flags["break"] = True
            elif back_vars.get("sprite"):
                flags.setdefault("vanish", []).append((bx, by))
            else:
                changes.append((back_cell, back_vars["lastcell"]))

        flags["frontpos"] = (fx, fy)
        flags["frontdir"] = fdir

        if is_unbreakable(cell, "pull", side):
            flags["force"] = 0

        if cell.name == "slide":
            if side % 2 != 0:
                flags["force"] = 0
        elif cell.name == "two directional":
            if side not in [0, 1]:
                flags["force"] = 0
        elif cell.name == "three directional":
            if side == 2:
                flags["force"] = 0
        elif cell.name == "random push":
            if random.random() < 0.5:
                flags["force"] = 0
        elif cell.name == "one directional":
            if side != 0:
                flags["force"] = 0
        elif cell.name == "zero directional":
            flags["force"] = 0

        elif cell.name == "weight":
            flags["force"] -= 1
        elif cell.name == "a weight":
            flags["force"] -= "A"  # wait, you thought i was kidding? (or should i say, WEIGHT)
        elif cell.name == "adjustable weight":
            flags["force"] -= cell.properties["Numerator"] / cell.properties["Denominator"]
        elif cell.name == "anti weight":
            flags["force"] += 1
        elif cell.name == "nano weight":
            if flags.get("first", False): flags["force"] = 0
        elif cell.name == "anti nano weight":
            if not flags.get("first", False): flags["force"] = 0
        elif cell.name == "bias":
            if side == 2:
                flags["force"] += 1
            elif side == 0:
                flags["force"] -= 1
        elif cell.name == "gold":
            if not math.isclose(side % 1, 0, abs_tol=1e-9):
                flags["force"] = 0
        elif cell.name == "lead":
            if math.isclose(side % 1, 0, abs_tol=1e-9):
                flags["force"] = 0
        elif cell.name == "resistance":
            if flags["force"] != 1:
                flags["force"] = 0
        elif cell.name == "adjustable resistance":
            if flags["force"] != cell.properties["Numerator"] / cell.properties["Denominator"]:
                flags["force"] = 0
        elif cell.name == "conductance":
            if flags["force"] == 1:
                flags["force"] = 0
        elif cell.name == "adjustable conductance":
            if flags["force"] == cell.properties["Numerator"] / cell.properties["Denominator"]:
                flags["force"] = 0
        elif cell.name == "component":
            if not utils.check_relation(cell.properties["Equation"], flags["force"]):
                flags["force"] = 0

        if cell.name == "crash":
            crash()

        if back_cell:
            if back_cell.name in ["puller", "advancer", "fast puller", "leaper puller", "crash puller"] and not cell.effects.frozen:
                if back_cell.direction == ddir:
                    flags["force"] += 1
                if back_cell.direction == (ddir + 2) % 4:
                    flags["force"] -= 1
            if back_cell.name == "slow puller" and not back_cell.effects.frozen and self.ticks % 2 == 0:
                if back_cell.direction == ddir:
                    flags["force"] += 1
                    back_cell.updated = True
                elif back_cell.direction == (ddir + 2) % 4:
                    flags["force"] -= 1
            if back_cell.name == "super puller" and not back_cell.effects.frozen:
                if back_cell.direction == ddir:
                    flags["force"] += math.inf
                    back_cell.updated = True
                elif back_cell.direction == (ddir + 2) % 4:
                    flags["force"] -= math.inf

        if flags["force"] <= 0:
            success = False

        if success and not flags.get("break", False) and self[x, y]:
            self[x, y].direction = self[x, y].direction + to_dir(fdir) - to_dir(pull_dir)

        return bx, by, bdir, flags, success

    def swap_cells(self, x1, y1, x2, y2, side1, side2):
        a, b = self[x1, y1], self[x2, y2]
        if a and is_unbreakable(a, "swap", side1): return False
        if b and is_unbreakable(b, "swap", side2): return False
        self[x1, y1], self[x2, y2] = b, a
        return True

    def DoSpooner(self, x, y, cell):
        if (output := cell.vars.get("output", None)) is not None:
            nx, ny, ndir, _ = self.step_forward(x, y, to_vec(cell.direction))
            output.direction += to_dir(ndir) - cell.direction
            self.push_cell(nx, ny, ndir, {"replacecell": output})
            cell.vars["output"] = None

    def DoMirror(self, x, y, cell):
        if cell.name == "mirror":
            fx, fy, _, _ = self.direct_step_forward(x, y, to_vec(cell.direction))
            bx, by, _, _ = self.direct_step_forward(x, y, to_vec((cell.direction + 2)))

            side1 = to_side(cell.direction, to_dir(to_vec(cell.direction)))
            side2 = to_side(cell.direction, to_dir(to_vec((cell.direction + 2))))

            self.swap_cells(fx, fy, bx, by, side1, side2)

    def DoInertia(self, x, y, cell):
        if (momentum := cell.vars.get("momentum", None)) is not None:
            ok = self.push_cell(x, y, momentum["direction"], {"force": momentum["force"]})
            if not ok:
                cell.vars["momentum"] = None

    def DoNudger(self, x, y, cell):
        if cell.name == "nudger":
            self.nudge_cell(x, y, to_vec(cell.direction))
        if cell.name == "regdun":
            self.egdun_cell(x, y, to_vec(cell.direction))
        if cell.name == "missile":
            ok = self.nudge_cell(x, y, to_vec(cell.direction))
            _, _, _, nvars = self.step_forward(x, y, to_vec(cell.direction))
            target = nvars["end_raw"]
            if (not ok and self.can_damage(cell, to_side(cell.direction, cell.direction)) and
                    target and self.can_damage(target, to_side(target.direction, cell.direction))):
                self.damage_cell(target, side=to_side(target.direction, cell.direction), attacker=cell)
                self.damage_cell(cell, side=to_side(cell.direction, cell.direction))


    def DoMover(self, x, y, cell):
        if cell.name in ["mover", "skidhi 90", "player mover"]:
            self.push_cell(x, y, to_vec(cell.direction))
        elif cell.name == "leaper":
            self.push_cell(x, y, to_vec(cell.direction) * 2)
        elif cell.name == "slow mover":
            if self.ticks % 2 == 0:
                self.push_cell(x, y, to_vec(cell.direction))
        elif cell.name == "fast mover":
            self.push_cell(x, y, to_vec(cell.direction))
            if self[cell.x, cell.y] is cell:
                self.push_cell(cell.x, cell.y, to_vec(cell.direction))
        elif cell.name == "super mover":
            success = True
            loops = 0
            sx, sy = x, y
            while success:
                if (cell.x, cell.y) == (sx, sy):
                    loops += 1
                if loops >= 5:
                    break
                success = self.push_cell(cell.x, cell.y, to_vec(cell.direction), {"force": math.inf})
                if self[cell.x, cell.y] is not cell:
                    break
        elif cell.name == "bird":
            if cell.direction % 2 != 0:
                ok = self.push_cell(x, y, to_vec(cell.direction))
                if not ok:
                    self.rotate_cell(cell, 1)
                return
            if self.ticks % 2 == 1:
                ok = self.push_cell(x, y, to_vec(cell.direction))
                if not ok:
                    self.rotate_cell(cell, 1)
            if self.ticks % 4 == 0:
                self.push_cell(x, y, to_vec(1))
            if self.ticks % 4 == 2:
                self.push_cell(x, y, to_vec(3))
        elif cell.name == "bee":
            if cell.direction % 2 != 0:
                ok = self.push_cell(x, y, to_vec(cell.direction))
                if not ok:
                    self.rotate_cell(cell, 1)
                return
            if self.ticks % 2 == 0:
                if cell.direction == 0:
                    self.push_cell(x, y, to_vec(0.5))
                else:
                    self.push_cell(x, y, to_vec(1.5))
            if self.ticks % 2 == 1:
                if cell.direction == 0:
                    self.push_cell(x, y, to_vec(3.5))
                else:
                    self.push_cell(x, y, to_vec(2.5))
        elif cell.name == "hydra":
            if not self.push_cell(x, y, to_vec(cell.direction)):
                up_dir = (cell.direction + 1)
                down_dir = (cell.direction - 1)

                upcopy = cell.copy()
                downcopy = cell.copy()
                upcopy.updated = True
                downcopy.updated = True
                upcopy.direction = up_dir
                downcopy.direction = down_dir

                self[x, y] = upcopy
                up_ok = self.push_cell(x, y, to_vec(up_dir), {"test": True})

                self[x, y] = downcopy
                down_ok = self.push_cell(x, y, to_vec(down_dir), {"test": True})

                self[x, y] = cell

                if up_ok and down_ok:
                    self[x, y] = upcopy
                    self.push_cell(x, y, to_vec(up_dir), {"replacecell": None})
                    self[x, y] = downcopy
                    self.push_cell(x, y, to_vec(down_dir), {"replacecell": None})
                elif up_ok:
                    self[x, y] = upcopy
                    self.push_cell(x, y, to_vec(up_dir), {"replacecell": None})
                elif down_ok:
                    self[x, y] = downcopy
                    self.push_cell(x, y, to_vec(down_dir), {"replacecell": None})
        elif cell.name == "crusher":
            self.crush_cell(x, y, to_vec(cell.direction))
        elif cell.name == "purple mover":
            ok = self.push_cell(x, y, to_vec(cell.direction))
            if not ok:
                self.damage_cell(cell)
        elif cell.name == "crash mover":
            ok = self.push_cell(x, y, to_vec(cell.direction))
            if not ok: crash()

    def get_player_input(self):
        if not player_input:
            return None
        return {
            "up": Vector(0, -1),
            "down": Vector(0, 1),
            "left": Vector(-1, 0),
            "right": Vector(1, 0),
        }.get(player_input[-1])

    def DoPlayer(self, x, y, cell):
        vec = self.get_player_input()
        if vec is not None:
            if cell.name == "player":
                self.push_cell(x, y, vec)
            if cell.name == "anti player":
                self.push_cell(x, y, -vec)
            if cell.name == "pull player":
                self.pull_cell(x, y, vec)

    def DoSteer(self, x, y, cell):
        vec = self.get_player_input()
        if vec is not None:
            cell.direction = to_dir(vec)
        cell.noupdate = True

    def DoDriller(self, x, y, cell):
        if cell.name == "driller":
            self.drill_cell(x, y, to_vec(cell.direction))
        if cell.name == "slow driller":
            if self.ticks % 2 == 0:
                self.drill_cell(x, y, to_vec(cell.direction))
        elif cell.name == "fast driller":
            self.drill_cell(x, y, to_vec(cell.direction))
            if self[cell.x, cell.y] is cell:
                self.drill_cell(cell.x, cell.y, to_vec(cell.direction))
        elif cell.name == "super driller":
            success = True
            loops = 0
            sx, sy = x, y
            while success:
                if (cell.x, cell.y) == (sx, sy):
                    loops += 1
                if loops >= 5:
                    break
                success = self.drill_cell(cell.x, cell.y, to_vec(cell.direction), {"force": math.inf})
                if self[cell.x, cell.y] is not cell:
                    break

    def DoDamager(self, x, y, cell):
        if cell.name == "damager":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                if not c: continue
                self.damage_cell(c, side=to_side(c.direction, k), attacker=cell)
        if cell.name == "monodamager":
            _, _, ndir, end_vars = self.direct_step_forward(x, y, to_vec(cell.direction))
            target = end_vars["end_raw"]
            if target:
                self.damage_cell(target, side=to_side(target.direction, to_dir(ndir)))
        if cell.name == "minidamager":
            self.damage_cell(cell)

    def DoRepulsor(self, x, y, cell):
        if cell.name == "repulsor":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                if not c: continue
                if is_unbreakable(c, "repulse", to_side(c.direction, k)): continue
                self.push_cell(i, j, to_vec(k))

    def DoImpulsor(self, x, y, cell):
        if cell.name == "impulsor":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y, dist=2).items():
                if not c: continue
                if is_unbreakable(c, "impulse", to_side(c.direction, k)): continue
                self.pull_cell(i, j, -to_vec(k))

    def DoIntaker(self, x, y, cell):
        if cell.name == "intaker":
            cx, cy, cdir, _ = self.step_forward(x, y, to_vec(cell.direction))
            self.pull_cell(cx, cy, -cdir)

    def DoPuller(self, x, y, cell):
        if cell.name == "puller":
            self.pull_cell(x, y, to_vec(cell.direction))
        elif cell.name == "advancer":
            self.advance_cell(x, y, to_vec(cell.direction))
        elif cell.name == "leaper puller":
            self.pull_cell(x, y, to_vec(cell.direction) * 2)
        elif cell.name == "slow puller":
            if self.ticks % 2 == 0:
                self.pull_cell(x, y, to_vec(cell.direction))
        elif cell.name == "fast puller":
            self.pull_cell(x, y, to_vec(cell.direction))
            if self[cell.x, cell.y] is cell:
                self.pull_cell(cell.x, cell.y, to_vec(cell.direction))
        elif cell.name == "super puller":
            success = True
            loops = 0
            sx, sy = x, y
            while success:
                if (cell.x, cell.y) == (sx, sy):
                    loops += 1
                if loops >= 5:
                    break
                success = self.pull_cell(cell.x, cell.y, to_vec(cell.direction), {"force": math.inf})
                if self[cell.x, cell.y] is not cell:
                    break
        elif cell.name == "crash puller":
            ok = self.pull_cell(x, y, to_vec(cell.direction))
            if not ok: crash()

    def DoRotator(self, x, y, cell):
        if cell.name == "adjustable rotator":
            current_rot = cell.properties["Numerator"] / cell.properties["Denominator"]
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_neighbors
            for k, (i, j, c) in neighbor_func(x, y).items():
                if not c: continue
                force_dir = to_dir(Vector(i - x, j - y))
                self.rotate_cell(c, current_rot, to_side(c.direction, force_dir))
            return
        if "ana" in cell.name or "kata" in cell.name:
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_neighbors
            current_w_rot = next((val for key, val in {"ana": 1, "kata": -1}.items() if key in cell.name), 0)
            if "half" in cell.name:
                current_w_rot /= 2
            for k, (i, j, c) in neighbor_func(x, y).items():
                if not c: continue
                force_dir = to_dir(Vector(i - x, j - y))
                self.w_rotate_cell(c, current_w_rot, to_side(c.direction, force_dir))
            return
        rotation = next(
            (val for key, val in {"22.5": 22.5, "45": 45, "90": 90, "135": 135, "180": 180, "360": 360}.items() if
             key in cell.name),
            0) / 90

        if "skidhi" in cell.name:
            fx, fy, _, f_vars = self.direct_step_forward(x, y, to_vec(cell.direction))
            bx, by, _, b_vars = self.direct_step_forward(x, y, to_vec((cell.direction + 2) % 4))
            f, b = f_vars["end"], b_vars["end"]

            if "random" in cell.name:
                r_f = random.choice([rotation, -rotation])
                r_b = random.choice([rotation, -rotation])
            else:
                r_f = rotation
                r_b = -rotation

            if "ccw" in cell.name:
                r_f = -r_f
                r_b = -r_b

            if f: self.rotate_cell(self[fx, fy], r_f, to_side(f.direction, cell.direction))
            if b: self.rotate_cell(self[bx, by], r_b, to_side(b.direction, (cell.direction + 2) % 4))
            cell.noupdate = True
            return

        if "ccw" in cell.name:
            rotation = -rotation

        neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
        for k, (i, j, c) in neighbor_func(x, y).items():
            if not c: continue
            if "random" in cell.name:
                current_rot = random.choice([rotation, -rotation])
            else:
                current_rot = rotation

            force_dir = to_dir(Vector(i - x, j - y))
            self.rotate_cell(c, current_rot, to_side(c.direction, force_dir))

    def DoGyro(self, cell, amt):
        if cell.name == "gyro": self.do_basic_gear(cell.x, cell.y, amt)
        if cell.name == "joint":
            nx, ny, _, end_vars = self.direct_step_forward(cell.x, cell.y, to_vec(cell.direction))
            target = end_vars["end_raw"]
            if target:
                self.do_basic_gear(nx, ny, amt)

    def DoHelix(self, cell, amt):
        if not cell: return
        self.push_cell(cell.x, cell.y, to_vec(cell.direction))

    def DoAutoCrash(self, x, y, cell):
        crash()

    def DoSuperMover(self, x, y, cell):
        self.DoMover(x, y, cell)

    def DoSuperPuller(self, x, y, cell):
        self.DoPuller(x, y, cell)

    def DoSuperGenerator(self, x, y, cell):
        to_generate = []
        cx, cy = x, y
        front_outputs = {
            "cw super generator": 1,
            "ccw super generator": -1,
        }
        front_output = front_outputs.get(cell.name, 0)
        fx, fy, k, _ = self.step_forward(x, y, to_vec(cell.direction + front_output))
        while True:
            cx, cy, j, back_vars = self.step_backward(cx, cy, to_vec(cell.direction))
            cc = back_vars["end"]
            if not cc:
                break
            else:
                cc.direction += front_output
                cc.direction %= 4
                side = to_side(cc.direction, to_dir(j))
                if gen_as(cc, side) is None:
                    cc = None
                    to_generate.append((Cell(0, "supergenstorage", v={"storing": cc}), side))
                else:
                    cc = gen_as(cc, side)
                    if cc is False: continue
                    to_generate.append(
                        (Cell((cc.direction + front_output) % 4, "supergenstorage", v={"storing": cc}), side))

        for c, side in to_generate:
            self.push_cell(fx, fy, k, {"replacecell": c})

        cx, cy = x, y
        while True:
            cx, cy, _, end_vars = self.step_forward(cx, cy, to_vec(cell.direction + front_output))
            cc = end_vars["end"]
            if not cc:
                break
            elif cc.name == "supergenstorage":
                self[cx, cy] = self[cx, cy].storing_raw

    def DoConverter(self, x, y, cell):
        bx, by, j, back_vars = self.step_backward(x, y, to_vec(cell.direction))
        copy = back_vars["end"]
        fx, fy, k, front_vars = self.step_forward(x, y, to_vec(cell.direction))
        front = front_vars["end_raw"]
        if not copy: return
        g_a = gen_as(copy, to_side(copy.direction, to_dir(j)))
        if g_a is False: return
        copy = g_a
        self.convert_cell(front, copy, to_side(front.direction, to_dir(k)))

    def DoGenerator(self, x, y, cell):
        if cell.name == "single cell generator" and cell.vars.get("full", False): return
        front_output = -1 if "ccw " in cell.name else 1 if "cw " in cell.name else 0
        bx, by, j, back_vars = self.step_backward(x, y, to_vec(cell.direction))
        copy = back_vars["end"]
        fx, fy, k, _ = self.step_forward(x, y, to_vec((cell.direction + front_output)))
        if not copy: return
        if is_nonexistent(copy, to_side(copy.direction, to_dir(j))): return
        g_a = gen_as(copy, to_side(copy.direction, to_dir(j)))
        if g_a is False: return
        if g_a is not None:
            g_a.oldx = bx
            g_a.oldy = by
            g_a.direction += front_output
        back = False
        if "backg" in cell.name:
            push = self.push_cell(x, y, -to_vec((cell.direction + front_output)), {"replacecell": g_a})
            self.push_cell(bx, by, -to_vec((cell.direction + front_output)))
            back = True
        else:
            push = self.push_cell(fx, fy, to_vec((cell.direction + front_output)), {"replacecell": g_a})
        if push:
            if cell.name == "single cell generator":
                cell.vars["full"] = True
        elif "physical backg" in cell.name:
            if back:
                self.push_cell(fx, fy, to_vec((cell.direction + front_output)), {"replacecell": g_a})
        elif "physical " in cell.name:
            self.push_cell(bx, by, -to_vec((cell.direction + front_output)))
            self.push_cell(x, y, -to_vec((cell.direction + front_output)), {"replacecell": g_a})

    def DoCoinExtractor(self, x, y, cell):
        bx, by, j, back_vars = self.step_backward(x, y, to_vec(cell.direction))
        back = back_vars["end_raw"]
        fx, fy, k, front_vars = self.step_forward(x, y, to_vec(cell.direction))
        target = front_vars["end_raw"]
        if not back or not target: return
        if self.get_coin_price(back) is not None:
            target.vars["coins"] += self.get_coin_price(back, target)
            self[bx, by] = None
        elif back.vars["coins"] >= cell.properties["Cost"]:
            target.vars["coins"] += cell.properties["Cost"]
            back.vars["coins"] -= cell.properties["Cost"]

    def DoSuperCoinExtractor(self, x, y, cell):
        bx, by, j, back_vars = self.step_backward(x, y, to_vec(cell.direction))
        back = back_vars["end_raw"]
        fx, fy, k, front_vars = self.step_forward(x, y, to_vec(cell.direction))
        target = front_vars["end_raw"]
        if not back or not target: return
        if self.get_coin_price(back) is not None:
            target.vars["coins"] += self.get_coin_price(back, target)
            self[bx, by] = None
        elif back.vars["coins"] > 0:
            target.vars["coins"] += back.vars["coins"]
            back.vars["coins"] = 0

    def DoRedirector(self, x, y, cell):
        neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
        for k, (i, j, c) in neighbor_func(x, y).items():
            self.redirect_cell(c, cell.direction, to_side(c.direction, k))

    def DoProtector(self, x, y, cell):
        neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
        if cell.name == "protector":
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.protect_cell(c, to_side(c.direction, k))
        if cell.name == "monoprotector":
            _, _, ndir, end_vars = self.direct_step_forward(x, y, to_vec(cell.direction))
            target = end_vars["end_raw"]
            if target:
                self.protect_cell(target, to_side(target.direction, to_dir(ndir)))

    def DoArmorer(self, x, y, cell):
        neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
        if cell.name == "armorer":
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.armor_cell(c, to_side(c.direction, k))

    def DoPatron(self, x, y, cell):
        neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
        if cell.name == "patron":
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.patron_protect_cell(c, cell, to_side(c.direction, k))
        if cell.name == "betrayer":
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.betray_protect_cell(c, cell, to_side(c.direction, k))

    def DoThawer(self, x, y, cell):
        if cell.name == "thawer":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.thaw_cell(c, to_side(c.direction, k))
        elif cell.name == "summer":
            for nx, ny, ncell in self:
                self.thaw_cell(ncell)

    def DoFreezer(self, x, y, cell):
        if cell.name == "freezer":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.freeze_cell(c, to_side(c.direction, k))
        elif cell.name == "winter":
            for nx, ny, ncell in self:
                self.freeze_cell(ncell)

    def DoOpstatus(self, x, y, cell):
        if cell.name == "standbyer":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.opstatus_cell(c, "standbyed", to_side(c.direction, k))
        if cell.name == "nonsleeper":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.opstatus_cell(c, "nonslept", to_side(c.direction, k))
        if cell.name == "shutdowner":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.opstatus_cell(c, "shutdowned", to_side(c.direction, k))
        if cell.name == "overloader":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.opstatus_cell(c, "overloaded", to_side(c.direction, k))

    def DoTemperature(self, x, y, cell):
        if cell.name == "colder":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.temper_cell(c, "colded", to_side(c.direction, k))
        if cell.name == "warmer":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.temper_cell(c, "warmed", to_side(c.direction, k))
        if cell.name == "icebinder":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.temper_cell(c, "icebinded", to_side(c.direction, k))
        if cell.name == "overheater":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.temper_cell(c, "overheated", to_side(c.direction, k))

    def DoTepider(self, x, y, cell):
        neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
        for k, (i, j, c) in neighbor_func(x, y).items():
            self.tepid_cell(c, to_side(c.direction, k))

    def DoRestarter(self, x, y, cell):
        neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
        for k, (i, j, c) in neighbor_func(x, y).items():
            self.restart_cell(c, to_side(c.direction, k))

    def UpdateTemperature(self, cell):
        if cell.effects.temperature in ["colded", "icebinded"]:
            self.freeze_cell(cell)
        if cell.effects.temperature == "warmed":
            self.thaw_cell(cell)
        if cell.effects.temperature == "overheated":
            cell.effects.frozen = not cell.effects.frozen

    def UpdateOpstatus(self, cell):
        if cell.effects.status in ["shutdowned", "standbyed"]:
            self.disable_cell(cell)
        if cell.effects.status == "nonslept":
            self.enable_cell(cell)
        if cell.effects.status == "overloaded":
            if cell.vars.get("disable_storing"):
                self.undisable_cell(cell)
            else:
                self.disable_cell(cell)

    def DoElectrocutor(self, x, y, cell):
        if cell.name == "electrocutor":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.electrocute_cell(c, cell.properties["Numerator"] / cell.properties["Denominator"],
                                      to_side(c.direction, k))
        elif cell.name == "thunder":
            for nx, ny, ncell in self:
                self.electrocute_cell(ncell, cell.properties["Numerator"] / cell.properties["Denominator"])

    def DoCopper(self, x, y, cell):
        if cell.name == "copper":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.copper_cell(c, to_side(c.direction, k))
        elif cell.name == "rod":
            for nx, ny, ncell in self:
                self.copper_cell(ncell)

    def DoDisabler(self, x, y, cell):
        if cell.name == "disabler":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.disable_cell(c)
        if cell.name == "ifier":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.disable_cell(c, cell.storing)

    def DoEnabler(self, x, y, cell):
        if cell.name == "enabler":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.enable_cell(c)

    def DoWasher(self, x, y, cell):
        if cell.name == "washer":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.wash_cell(c, to_side(c.direction, k))
        if cell.name == "miniwasher":
            self.wash_cell(cell)
        if cell.name == "monowasher":
            _, _, ndir, end_vars = self.direct_step_forward(x, y, to_vec(cell.direction))
            target = end_vars["end_raw"]
            if target:
                self.wash_cell(target, to_side(target.direction, to_dir(ndir)))

    def DoHydrater(self, x, y, cell):
        if cell.name == "hydrater":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.hydrate_cell(c, to_side(c.direction, k))

    def DoDryer(self, x, y, cell):
        if cell.name == "dryer":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.dry_cell(c, to_side(c.direction, k))
        if cell.name == "monodryer":
            _, _, ndir, end_vars = self.direct_step_forward(x, y, to_vec(cell.direction))
            target = end_vars["end_raw"]
            if target:
                self.dry_cell(target, to_side(target.direction, to_dir(ndir)))

    def DoLogicArrows(self, x, y, cell):
        if cell.name == "la source":
            neighbor_func = self.get_neighbors if cell.direction % 1 == 0 else self.get_diagonals
            for k, (i, j, c) in neighbor_func(x, y).items():
                self.la_power_cell(c, to_side(c.direction, k))

        if cell.name == "la arrow":
            nx, ny, ndir, end_vars = self.step_forward(x, y, to_vec(cell.direction))
            ncell = end_vars["end_raw"]
            if ncell and cell.vars.get("la_powered", False):
                self.la_power_cell(ncell, to_side(ncell.direction, to_dir(ndir)))
        if cell.name == "la blocker":
            nx, ny, ndir, end_vars = self.step_forward(x, y, to_vec(cell.direction))
            ncell = end_vars["end_raw"]
            if ncell and cell.vars.get("la_powered", False):
                self.la_unpower_cell(ncell, to_side(ncell.direction, to_dir(ndir)))

    def do_basic_gear(self, gear_x, gear_y, rotation, mini=False):
        neighbor_func = self.get_surrounding if not mini else self.get_neighbors
        neighbors = neighbor_func(gear_x, gear_y, flags={"skip_empty": False})
        gears = ["cw gear", "ccw gear", "slow cw gear", "slow ccw gear", "fast cw gear", "fast ccw gear", "180 gear", "gyro", "jam", "cw minigear", "ccw minigear", "180 minigear"]

        for i, (nx, ny, c) in neighbors.items():
            if not c: continue
            if c.name in gears:
                return
            if is_unbreakable(c, "gear", to_side(c.direction, i)):
                return

        ring = [i for i, (_, _, c) in neighbors.items() if c.name != "jelly"]
        steps = round(rotation * 2) if not mini else rotation

        self.rotate_cell_raw(self[gear_x, gear_y], rotation, 0)

        for i in ring:
            nx, ny, _ = neighbors[i]
            self[nx, ny] = EMPTY

        for idx, i in enumerate(ring):
            cell = neighbors[i][2]
            if not cell: continue
            tx, ty, _ = neighbors[ring[(idx + steps) % len(ring)]]
            to_copy = cell.copy()
            to_copy.anim_center = (gear_x, gear_y)
            self[tx, ty] = to_copy
            self.rotate_cell_raw(self[tx, ty], rotation, to_side(to_copy.direction, i))

    def DoGear(self, x, y, cell):
        rotation = (-1 if "ccw" in cell.name else (1 if "cw" in cell.name else (2 if "180" in cell.name else 0)))
        if "slow" in cell.name:
            rotation *= 0.5
        if "fast" in cell.name:
            rotation *= 1.5
        self.do_basic_gear(x, y, rotation)

    def DoMinigear(self, x, y, cell):
        rotation = (-1 if "ccw" in cell.name else (1 if "cw" in cell.name else (2 if "180" in cell.name else 0)))
        self.do_basic_gear(x, y, rotation, mini=True)

    def DoTransmitter(self, x, y, cell, func, inputs):
        seen = cell.vars.get("_tx")
        if not seen or seen[0] != self.ticks:
            seen = (self.ticks, set())
            cell.vars["_tx"] = seen
        if func.__name__ in seen[1]:
            return
        seen[1].add(func.__name__)
        neighbors = self.get_neighbors(x, y)
        for i, (_, _, c) in neighbors.items():
            if not c: continue
            queue_task("effect", lambda c=c: func(c, *inputs))

    def DoGlobalTransmitter(self, x, y, cell, func, inputs):
        seen = cell.vars.get("_tx")
        if not seen or seen[0] != self.ticks:
            seen = (self.ticks, set())
            cell.vars["_tx"] = seen
        if func.__name__ in seen[1]:
            return
        seen[1].add(func.__name__)
        for _, _, c in grid:
            queue_task("effect", lambda c=c: func(c, *inputs))

    def do_effect_spreader(self, x, y, cell, func, *inputs):
        if cell.name == "transmitter":
            self.DoTransmitter(x, y, cell, func, inputs)
        if cell.name == "global transmitter":
            self.DoGlobalTransmitter(x, y, cell, func, inputs)

def _sig(v):
    if isinstance(v, Cell):
        return (v.name, v._direction, _sig(v.properties), _sig(vars(v.effects)), _sig(v.vars), len(v.eaten))
    if isinstance(v, dict):
        return tuple(sorted(((str(k), _sig(x)) for k, x in v.items()), key=lambda kv: kv[0]))
    if isinstance(v, (list, tuple)):
        return tuple(_sig(i) for i in v)
    if isinstance(v, Vector):
        return ("vec", v.x, v.y)
    return v


class _Scratch(Grid):
    def __init__(self, base):
        self.base = base
        self.width, self.height = base.width, base.height
        self.ticks = base.ticks
        self.eaten = []
        self.positions = weakref.WeakKeyDictionary()
        self.layer = {}

    def __getitem__(self, key):
        x, y = key
        if x is None or y is None: return EMPTY
        if not (0 <= x < self.width and 0 <= y < self.height): return EMPTY
        pos = (x, y)
        if pos in self.layer:
            return self.layer[pos]
        c = self.base.grid[x][y]
        if not c:
            return c
        n = c.copy()
        n.oldcell = c.oldcell
        n.anim_center = c.anim_center
        n.x, n.y = x, y
        self.positions[n] = pos
        c = n
        self.layer[pos] = c
        return c

    def __setitem__(self, key, value):
        x, y = key
        if x is None or y is None: return
        if not (0 <= x < self.width and 0 <= y < self.height): return
        if value is None:
            value = EMPTY
        self.layer[(x, y)] = value
        if value:
            self.positions[value] = (x, y)
            value.x = x
            value.y = y


grid = Grid(grid_width, grid_height, wrap=False)
