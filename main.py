import math
import os
import random
import sys
import textwrap
from copy import deepcopy
import base64
import json
import zlib

import utils
from utils import compose, lerp, lerp_angle, polar_lerp

import pygame
from functools import lru_cache

import pyperclip


def resource_path(relative_path):
    if hasattr(sys, '_MEIPASS'):
        return os.path.join(sys._MEIPASS, relative_path)
    return os.path.join(os.path.abspath('.'), relative_path)


pygame.init()
pygame.mixer.init()
monitor_info = pygame.display.Info()
SCREEN_WIDTH = 800
SCREEN_HEIGHT = 600
screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.RESIZABLE)
running = True
pygame.font.init()
font = pygame.font.Font(resource_path("Jersey10-Regular.ttf"), 32)
small_font = pygame.font.Font(resource_path("Jersey10-Regular.ttf"), 20)
very_big_font = pygame.font.Font(resource_path("Jersey10-Regular.ttf"), 90)
fancy_graphics = True
menu = "Main Menu"

import ui

gui = ui.UI(font, small_font)

adj_overlay = pygame.Surface((SCREEN_WIDTH, SCREEN_HEIGHT), pygame.SRCALPHA)
adj_overlay.fill((80,) * 4)

from loader import images, audio, play_sound
import cells

player_input = cells.player_input
grid = cells.Grid(20, 20)
saved = None
saved_ticks = 0
on_saved_state = False
Cell = cells.Cell
pygame.display.set_caption("Cell Machine SMod")
pygame.display.set_icon(pygame.image.load(resource_path("icon.ico")).convert_alpha())
title_logo = pygame.image.load(resource_path("SMod_Logo.png")).convert_alpha()
title_logo = pygame.transform.scale(title_logo, (400, 400 * title_logo.get_height() / title_logo.get_width()))
clock = pygame.time.Clock()

cell_size = 32

selected_cell = {
    "name": "mover",
    "direction": 0,
}
place_type = "place"

adj_menu_name = None
selected_adj_index = 0
adj_text_input = None

coolbgthings = []
last_spawn_time_of_coolbgthing = 0

puzzle = False
win_screen = None

images["hydrate"] = images["hydrater"]
images["armor"] = images["armorer"]
images["temperature"] = images["icebinder"]
images["operating status"] = images["shutdowner"]
celltypes = {
    "mover": {"desc": "Moves one space per tick in the direction it is pointing, pushing the cells in its way."},
    "push": {"desc": "Does absolutely nothing, but cells can still interact with it."},
    "one directional": {"desc": "Can ony be pushed on the indicated side."},
    "two directional": {"desc": "Can ony be pushed on the indicated sides."},
    "slide": {"desc": "Can only be pushed on the indicated sides."},
    "three directional": {"desc": "Can ony be pushed on the indicated sides."},
    "zero directional": {"desc": "Can ony be pushed on the indicated sides, except there are no indicated sides."},
    "random push": {"desc": "A Push cell that has an adjustable chance to not be movable."},
    "cw 90 rotator": {"desc": "Rotates neighboring cells 90 degrees clockwise."},
    "ccw 90 rotator": {"desc": "Rotates neighboring cells 90 degrees counterclockwise."},
    "180 rotator": {"desc": "Rotates neighboring cells 180 degrees."},
    "generator": {
        "desc": "Attempts to copy the cell behind it and put the copy in front of it. If something is blocking it then it will attempt to push the cell blocking it before it generates again"},
    "cw generator": {"desc": "Generator whose output is bent clockwise."},
    "ccw generator": {"desc": "Generator whose output is bent counterclockwise."},
    "wall": {"desc": "Immobile, this cell cannot be moved by other cells."},
    "trash": {"desc": "Deletes cells that move into it."},
    "enemy": {"desc": "A Trash cell that also deletes itself, if in a puzzle you win when all enemies are destroyed."},
    "curve diverger": {"desc": "Bends the path of cells that go/look through it by 90 degrees."},
    "freezer": {"desc": "Stops adjacent cells from updating for the rest of the tick."},
    "thawer": {"desc": "Prevents adjacent cells from being frozen."},
    "redirector": {"desc": "Turns adjacent cells to face the direction this cell is facing."},
    "cw gear": {"desc": "Rotates surrounding cells 90 degrees clockwise around it."},
    "ccw gear": {"desc": "Rotates surrounding cells 90 degrees counterclockwise around it."},
    "weight": {"desc": "When moved by a physical force, subtracts 1 from the force."},
    "anti weight": {"desc": "When moved by a physical force, adds 1 to the force."},
    "bias": {
        "desc": "Acts like a Weight cell on the front and an Anti Weight on the back; It doesnt do anything on the other sides."},
    "gold": {"desc": "Can only be pushed by orthogonal forces."},
    "lead": {"desc": "Can only be pushed by diagonal forces."},
    "ghost": {"desc": "A Wall that cannot be generated, like the Spirit cell."},
    "jam": {"desc": "When a Gear tries to move this cell, it will jam the gear instead (stop it)."},
    "straight diverger": {"desc": "Like a Curve Diverger thats bent to be straight."},
    "diode diverger": {"desc": "A Straight Diverger that can only diverge on its back side."},
    "bicurve diverger": {"desc": "Two Curve Divergers 180 degrees from each other."},
    "bistraight diverger": {"desc": "Two Straight Divergers perpendicular to each other."},
    "leaper": {"desc": "A Mover that skips the cell in front of it and goes to the one after that. (Rise: 0, Run: 2)"},
    "random 90 rotator": {"desc": "Rotates neighboring cells 90 degrees either clockwise or counterclockwise."},
    "cw 45 rotator": {"desc": "Rotates neighboring cells 45 degrees clockwise."},
    "ccw 45 rotator": {"desc": "Rotates neighboring cells 45 degrees counterclockwise."},
    "random 45 rotator": {"desc": "Rotates neighboring cells 45 degrees either clockwise or counterclockwise."},
    "cw 135 rotator": {"desc": "Rotates neighboring cells 135 degrees clockwise."},
    "ccw 135 rotator": {"desc": "Rotates neighboring cells 135 degrees counterclockwise."},
    "random 135 rotator": {"desc": "Rotates neighboring cells 135 degrees either clockwise or counterclockwise."},
    "squish trash": {"desc": "A Trash that needs to be pushed against a wall to delete cells."},
    "squish enemy": {"desc": "An Enemy that needs to be pushed against a wall to delete cells."},
    "hydra": {"desc": "A Mover that splits perpendicularly when it hits a wall, if it can."},
    "lichen": {"desc": "Splits like a Hydra when a cell attempts to push it. (VERY BUGGY)"},
    "skidhi 90": {"desc": "ITS ME!!! Rotates the cell in front of it and the cell behind it."},
    "mirror": {"desc": "Swaps the two cells it is pointing to."},
    "ungeneratable": {"desc": "When this cell is being generated it instead makes the generator create air."},
    "obtuse curve diverger": {"desc": "Bends the path of cells that go/look through it by 135 degrees."},
    "acute curve diverger": {"desc": "Bends the path of cells that go/look through it by 45 degrees."},
    "monogeneratable": {
        "desc": "When this cell is being generated it instead makes the generator create an Ungeneratable."},
    "gyro": {"desc": "Acts like a Gear depending on how much its rotated by."},
    "arrow": {"desc": "A Push that cannot be rotated."},
    "helix": {"desc": "An Arrow that moves forward when its rotated."},
    "storage": {
        "desc": "Stores the cell that moves into it, if it already has a cell it will push it out on the opposite side."},
    "repulsor": {"desc": "Pushes neighboring cells away from it."},
    "slow mover": {"desc": "A Mover that moves every other tick."},
    #"adj test": {"desc": "test"},
    "jump trash": {"desc": "A Trash that moves away from cells it eats."},
    "self": {"desc": "When a storage like cell hold this cell, it makes it hold a copy of itself instead."},
    "texter": {"desc": "Change the cells Text parameter to display text."},
    "coin": {
        "desc": "When cells collect it, they get 1 coin added to their coin count. Yes, a form of currency in Cell Machine."},
    "void": {"desc": "When a storage like cell hold this cell, it makes it hold air instead."},
    "winter": {"desc": "Freezes the entire grid."},
    "summer": {"desc": "Thaws the entire grid."},
    "puller": {
        "desc": "A Mover that moves the row behind it forwards instead of the row in front of it; Stops if there is a cell in the way."},
    "player": {"desc": "Moves depending on which arrow key you press, Players are neutral tagged meaning that if all of them die before all enemies die you lose the level."},
    "disabler": {"desc": "Makes adjacent cells act like push cells."},
    "enabler": {"desc": "Prevents adjacent cells from being disabled."},
    "ana rotator": {"desc": "When cells are rotated by this cell twice they get rotated 180 degrees clockwise."},
    "kata rotator": {
        "desc": "When cells are rotated by this cell twice they get rotated 180 degrees counterclockwise."},
    "half ana rotator": {
        "desc": "Ana Rotator that rotates half the amount, it needs to rotate a cell 4 times to rotate it 180 degrees by itself."},
    "half kata rotator": {
        "desc": "Kata Rotator that rotates half the amount, it needs to rotate a cell 4 times to rotate it 180 degrees by itself."},
    "impulsor": {"desc": "Pulls neighboring cells towards it."},
    "player mover": {"desc": "A Mover whose direction can be changed using arrow keys."},
    "intaker": {"desc": "Pulls cells in front of it towards it in which it eats them."},
    "anti player": {"desc": "A Player that moves in the opposite direction."},
    "pull player": {"desc": "A Player that uses pull force."},
    "single cell generator": {"desc": "A Generator that can only generate once."},
    "super generator": {"desc": "A Generator that generates the entire row behind it."},
    "cw super generator": {"desc": "Super Generator whose output is bent clockwise."},
    "ccw super generator": {"desc": "Super Generator whose output is bent counterclockwise."},
    "cw 22.5 rotator": {"desc": "When cells are rotated by this cell twice they get rotated 45 degrees clockwise."},
    "ccw 22.5 rotator": {
        "desc": "When cells are rotated by this cell twice they get rotated 45 degrees counterclockwise."},
    "bulk trash": {"desc": "A Trash that stalls the row of cells that move into it."},
    "bulk enemy": {"desc": "An Enemy combined with a Bulk Trash."},
    "light": {"desc": "Lights up a dark area, removes overlapping darkness if the strength value is greater than it."},
    "dark": {"desc": "Darkens a certain area."},
    "night": {"desc": "Like Dark, but it covers the entire grid."},
    "omega trash": {"desc": "Trash but deletes the runtime of the game."},
    "attack trash": {"desc": "A Trash that moves towards cells it eats."},
    "advancer": {"desc": "Puller + Mover."},
    "crusher": {"desc": "A Mover that destroys the cell in front of it if it cannot move; Also acts like a wall on the front side."},
    "purple mover": {"desc": "A Mover that dies when it cannot move."},
    "electrocutor": {"desc": "Allows adjacent cells to update multiple times in one tick."},
    "copper": {"desc": "Prevents adjacent cells from being electrocuted."},
    "bird": {"desc": "Moves up, forward, down, forward. If its not facing horizontally it acts like a Mover. If it cannot move forward at any point it rotates clockwise."},
    "bee": {"desc": "Moves up and forward, then down and forward. If its not facing horizontally it acts like a Mover."},
    "bread": {"desc": "An Enemy that takes an adjustable amount of force to be destroyed."},
    "inertia": {"desc": "When moved, stores momentum until it hits a wall."},
    "adjustable weight": {"desc": "A Weight with an adjustable mass."},
    "random 22.5 rotator": {"desc": "Rotates neighboring cells 22.5 degrees either clockwise or counterclockwise."},
    "adjustable rotator": {"desc": "A Rotator that rotates by an adjustable amount (1 is 90 degrees clockwise)."},
    "nudger": {"desc": "A Mover that cannot move cells in front of it."},
    "slow puller": {"desc": "A Puller that moves every other tick."},
    "leaper puller": {"desc": "A Puller combined with a Leaper."},
    "meta": {"desc": "When a storage like cell hold this cell, it makes it hold a Meta with a decremented index instead. If the index reaches 0 it will have the cell inside of the Meta."},
    "slow cw gear": {"desc": "Rotates surrounding cells 45 degrees clockwise around it."},
    "slow ccw gear": {"desc": "Rotates surrounding cells 45 degrees counterclockwise around it."},
    "180 gear": {"desc": "Rotates surrounding cells 180 degrees around it."},
    "fast cw gear": {"desc": "Rotates surrounding cells 135 degrees clockwise around it."},
    "fast ccw gear": {"desc": "Rotates surrounding cells 135 degrees counterclockwise around it."},
    "jelly": {"desc": "When a Gear tries to move this cell, the Gear will skip it instead."},
    "anti coin": {
        "desc": "When cells collect it, they lose 1 coin from their coin count. Cells can have negative coins (ig debt)."},
    "nano weight": {"desc": "Acts like a wall if its the first cell in the row to be pushed."},
    "anti nano weight": {"desc": "Acts like a wall if its not the first cell in the row to be pushed."},
    "coin diverger": {"desc": "A Bistraight Diverger that takes away an adjustable amount of coins from cells, doesnt let cells pass through that dont have sufficient currency."},
    "chocolate coin": {
        "desc": "When cells collect it, they.... uhhhmm.... you know what lemme try one. *chomp*. SOGOODANDYUMMYANDDELICIOUSAN- *dies*. Sorry I had to take over for skidhi, it doesnt give you anything."},
    "rotatable inertia": {"desc": "Inertia whose force rotates when rotated."},
    "fast mover": {"desc": "A Mover that moves forward twice, (NOT THE SAME AS THE LEAPER)."},
    "converter": {"desc": "Attempts to convert the cell in front of it into the cell behind it."},
    "physical trash": {"desc": "A Trash that pushes the cell in front of the direction the cell came in."},
    "super mover": {"desc": "A Mover that moves forward until it cannot anymore."},
    "x generatable": {
        "desc": "When this cell is being generated it instead makes the generator create another X Generatable with X lowered by 1, if X is 0 it acts like Ungeneratable."},
    "spirit": {
        "desc": "An Ungeneratable that does not exert force when generated."},
    "dextrophysical trash": {"desc": "A Trash that pushes the cell to the right of the direction the cell came in."},
    "levophysical trash": {"desc": "A Trash that pushes the cell to the left of the direction the cell came in."},
    "a weight": {"desc": "Just your average weight that subtracts the letter \"a\" from forces."},
    "metageneratable": {"desc": "Like an X Generatable, but index 0 is the cell inside of it instead."},
    "forker": {"desc": "When cells enter the back, it duplicates it into two perpendicular directions."},
    "la source": {"desc": "Emits a logic signal to all neighboring cells."},
    "la arrow": {"desc": "Emits a logic signal to the cell it points at when this cell is powered."},
    "spooner": {"desc": "When cells enter on its two indicated sides, it outputs the first one that came in (handled at the subtick level)."},
    "resistance": {"desc": "Blocks all forces that dont have exactly 1 unit of force."},
    "conductance": {"desc": "Blocks all forces that have exactly 1 unit of force."},
    "ifier": {"desc": "Makes adjacent cells act like the cell the Ifier is storing (works like Disabler if its storing nothing)."},
    "fast puller": {"desc": "A Puller that moves forward twice, (NOT THE SAME AS THE LEAPER PULLER)."},
    "super puller": {"desc": "A Puller that moves forward until it cannot anymore."},
    "coin extractor": {"desc": "Takes an adjustable amount of coins from the cell behind it and gives it to the cell in the front."},
    "super coin extractor": {"desc": "A Coin Extractor that takes coins all at once."},
    "adjustable coin": {"desc": "A Coin that you can change the cost / value of."},
    "walrus coin": {"desc": "An Adjustable Coin that sets the amount of coins instead of adding."},
    "weak enemy": {"desc": "An Enemy that does not kill the cell it dies to."},
    "la blocker": {"desc": "Removes logic signal from the cell it points to if this cell is powered."},
    "eraser": {"desc": "Eraser tool."},
    "strong enemy": {"desc": "Turns into a normal enemy when it dies."},
    "balanced enemy": {"desc": "Turns into a weak enemy when it dies."},
    "picker": {"desc": "Picker tool."},
    "crash": {"desc": "Lags out the game when moved."},
    "crash mover": {"desc": "A Mover that lags out the game when it cannot move."},
    "crash puller": {"desc": "A Puller that lags out the game when it cannot move."},
    "auto crash": {"desc": "Attempts to lag out the game every tick."},
    "omega": {"desc": "Deletes the runtime of the game when pushed."},
    "driller": {"desc": "A Nudger that swaps with the cell in front of it when it is blocked."},
    "slow driller": {"desc": "A Driller that moves every other tick."},
    "fast driller": {"desc": "A Driller that moves forward twice, (NOT THE SAME AS THE DRILLER LEAPER)."},
    "super driller": {"desc": "A Driller that moves forward until it cannot anymore."},
    "adjustable resistance": {"desc": "A Resistance with adjustable mass."},
    "adjustable conductance": {"desc": "A Conductance with adjustable mass."},
    "component": {"desc": "A Resistance but lets cells through if the force being applied to it satisfies a certain equation (e.x. \"x=4\" acts like a Resistance with a mass of 4)."},
    "damager": {"desc": "Damages neighboring cells."},
    "protector": {"desc": "Prevents neighboring cells and itself from taking damage."},
    "miniprotector": {"desc": "Prevents itself from taking damage."},
    "missile": {"desc": "A moving Enemy, whenever it hits a cell it collides like an Enemy."},
    "patron": {"desc": "Whenever a cell it is protecting takes damage, it redirects the hit to itself instead."},
    "minidamager": {"desc": "Damages itself."},
    "loop diverger": {"desc": "Guess."},
    "betrayer": {"desc": "Whenever this cell takes damage, it redirects the hit to one of its neighbors instead."},
    "googler": {"desc": "A Trash that googles text when it eats a cell; The text is adjustable."},
    "thunder": {"desc": "Electrocutes the entire grid."},
    "rod": {"desc": "Coppers the entire grid."},
    "transmitter": {"desc": "When it gets an effect it gives adjacent cells the effect too."},
    "global transmitter": {"desc": "When it gets an effect it gives the entire grid the effect too."},
    "washer": {"desc": "Removes effects from neighboring cells."},
    "dryer": {"desc": "Prevents adjacent cells from being washed."},
    "miniwasher": {"desc": "Removes effects from itself."},
    "monowasher": {"desc": "Removes effects from the cell its pointing at, ignores divergers."},
    "minidryer": {"desc": "Prevents itself from being washed."},
    "monodryer": {"desc": "Prevents itself and the cell its pointing at from being washed, ignores divergers."},
    "armorer": {"desc": "Protects neighboring cells indefinitely until the effect is removed."},
    "hydrater": {"desc": "Prevents neighboring cells from getting effects indefinitely until the effect is removed."},
    "monoprotector": {"desc": "Prevents itself and the cell its pointing at from being damaged, ignores divergers."},
    "regdun": {"desc": "A Mover that can only move if there is a cell in front of it."},
    "monodamager": {"desc": "Damages the cell its pointing at, ignores divergers."},
    "colder": {"desc": "Freezes neighboring cells indefinitely until they are thawed."},
    "icebinder": {"desc": "Freezes neighboring cells indefinitely and cannot be thawed."},
    "warmer": {"desc": "Thaws neighboring cells indefinitely."},
    "overheater": {"desc": "Neighboring cells can only tick if they are frozen."},
    "tepider": {"desc": "Removes temperature effects from neighboring cells."},
    "standbyer": {"desc": "Disables neighboring cells indefinitely until they are enabled."},
    "shutdowner": {"desc": "Disables neighboring cells indefinitely and cannot be enabled."},
    "nonsleeper": {"desc": "Enables neighboring cells indefinitely."},
    "overloader": {"desc": "Neighboring cells can only tick if they are disabled."},
    "restarter": {"desc": "Removes operating-status effects from neighboring cells."},
    "balloon": {"desc": "When this cell is pushed against a wall, it dies."},
    "present": {"desc": "A Balloon that drops whatever it is storing on death."},
    "cw minigear": {"desc": "Rotates neighboring cells 90 degrees clockwise around it."},
    "ccw minigear": {"desc": "Rotates neighboring cells 90 degrees counterclockwise around it."},
    "180 minigear": {"desc": "Rotates neighboring cells 180 degrees around it."},
    "joint": {"desc": "When rotated, makes the cell it points towards act like a Gyro."},
    "undivergent": {"desc": "Becomes air when it goes through a diverger."},
    "sprite": {"desc": "Gets ignored when it goes through a diverger."},
    "neutral": {"desc": "A Trash cell that also deletes itself, if in a puzzle you lose when all neutrals are destroyed."},
    "friend": {"desc": "A Trash cell that also deletes itself, if in a puzzle you lose when amount of friends are less than the initial amount."},
    "fiend": {"desc": "A Trash cell that also deletes itself, if in a puzzle you win when amount of fiends are less than the initial amount."},
    "defendant": {"desc": "A Trash cell that also deletes itself, if in a puzzle you win when amount of defendants are greater than the initial amount."},
    "victim": {"desc": "A Trash cell that also deletes itself, if in a puzzle you win when amount of victims is not the same as the initial amount."},
    "burden": {"desc": "A Trash cell that also deletes itself, if in a puzzle you win when amount of burdens is greater than the initial amount."},
    "opponent": {"desc": "A Trash cell that also deletes itself, if in a puzzle you win when amount of opponents is not the same as the initial amount."},
    "unformant": {"desc": "A Trash cell that also deletes itself, if in a puzzle when you destroy all unformants, you dont win or lose, but something else..."},
    "physical generator": {"desc": "IT'SSSS MEEEEEEEEEE!!!!A Generator that moves backwards when it is blocked to make space for its output."},
    "backgenerator": {"desc": "A Physical Generator that is always blocked."},
    "physical backgenerator": {"desc": "A Backgenerator that acts like a normal Generator when it cannot go backwards."},
    "cw physical generator": {"desc": "Physical Generator whose output is bent clockwise."},
    "ccw physical generator": {"desc": "Physical Generator whose output is bent counterclockwise."},
    "cw backgenerator": {"desc": "Backgenerator whose output is bent clockwise."},
    "ccw backgenerator": {"desc": "Backgenerator whose output is bent counterclockwise."},
    "cw physical backgenerator": {"desc": "Physical Backgenerator whose output is bent clockwise."},
    "ccw physical backgenerator": {"desc": "Physical Backgenerator whose output is bent counterclockwise."},
    "convert diverger": {"desc": "A Straight Diverger that transforms whatever goes through it into the cell it is storing."},
    "unconversion": {"desc": "When a cell is converted into it, nothing happens."},

    "hydrate": {"desc": "Enable or disable Hydrated effect."},
    "armor": {"desc": "Enable or disable Armored effect"},
    "temperature": {"desc": "Enable, disable or change Temperature effect."},
    "operating status": {"desc": "Enable, disable or change Operating Status effect"},
}

print(f"Cell Count: {len(celltypes)}")

subcategories = {
    "movers": ["mover", "slow mover", "fast mover", "super mover", "helix", "skidhi 90", "leaper", "hydra", "player mover", "purple mover", "bird", "bee", "crash mover", "advancer"],
    "players": ["player", "player mover", "anti player", "pull player"],
    "nudgers": ["nudger", "regdun"],
    "other movers": ["inertia", "rotatable inertia"],
    "crushers": ["crusher"],
    "pullers": ["puller", "slow puller", "fast puller", "super puller", "leaper puller", "crash puller", "advancer"],
    "drillers": ["driller", "slow driller", "fast driller", "super driller"],
    "pushables": ["push", "zero directional", "one directional", "two directional", "slide",
                  "three directional", "random push", "arrow"],
    "other pushables": ["helix", "lichen", "crash", "balloon", "present"],
    "coins": ["coin", "coin extractor", "super coin extractor", "coin diverger", "anti coin", "adjustable coin", "walrus coin", "chocolate coin"],
    "weights": [["weight", "anti weight", "adjustable weight", "bias"], ["gold", "lead", "nano weight", "anti nano weight"],
                ["resistance", "adjustable resistance", "conductance", "adjustable conductance"], "component", "bread", "a weight"],
    "rotators": [["cw 90 rotator", "cw 45 rotator", "cw 135 rotator"], ["ccw 90 rotator",
                 "ccw 45 rotator","ccw 135 rotator"], ["random 90 rotator",
                 "random 45 rotator", "random 135 rotator"],"180 rotator"],
    "slow rotators": ["cw 22.5 rotator", "ccw 22.5 rotator", "random 22.5 rotator", "ana rotator",
                      "half ana rotator", "kata rotator", "half kata rotator",
                      "adjustable rotator"],
    "generators": [["generator", "cw generator", "ccw generator"],
                   "single cell generator"],
    "super generators": ["super generator", "cw super generator", "ccw super generator"],
    "physical generators": [["physical generator", "cw physical generator", "ccw physical generator"], ["physical backgenerator", "cw physical backgenerator", "ccw physical backgenerator"], ["backgenerator", "cw backgenerator", "ccw backgenerator"]],
    "generatables": ["ungeneratable", "monogeneratable", "x generatable", "metageneratable", "spirit"],
    "walls": ["wall", "ghost"],
    "trashes": ["trash", "jump trash", "attack trash", "physical trash", "dextrophysical trash", "levophysical trash", "squish trash", "bulk trash", "omega trash"],
    "enemies": ["enemy", "weak enemy", "strong enemy", "balanced enemy", "squish enemy", "bulk enemy", "neutral", "friend", "fiend", "defendant", "victim", "burden", "opponent", "unformant", "bread"],
    "missiles": ["missile"],
    "divergers": [["curve diverger", "acute curve diverger", "obtuse curve diverger", "bicurve diverger",
                  "straight diverger", "bistraight diverger", "diode diverger", "loop diverger"], "convert diverger"],
    "forkers": ["forker"],
    "spooners": ["spooner"],
    "coin divergers": ["coin diverger"],
    "redirectors": ["redirector"],
    "freezers": [["freezer", "winter"], ["thawer", "summer"], ["icebinder", "colder", "tepider", "warmer", "overheater"]],
    "disablers": [["disabler", "ifier", "enabler"], ["shutdowner", "standbyer", "restarter", "nonsleeper", "overloader"]],
    "electrocutors": [["electrocutor", "thunder"], ["copper", "rod"]],
    "gears": [["cw gear", "slow cw gear", "fast cw gear", "cw minigear"], ["ccw gear",
              "slow ccw gear", "fast ccw gear", "ccw minigear"], ["180 gear", "180 minigear"], ["gyro", "joint"], "jam", "jelly"],
    "mirrors": ["mirror"],
    "storing": ["storage", "self", "meta", "void", "metageneratable", "ifier"],
    "repulsors": ["repulsor"],
    "impulsors": ["impulsor"],
    "crashers": ["crash", "crash mover", "crash puller", "auto crash"],
    "other": ["texter"],
    "brightness": ["light", "dark", "night"],
    "converters": ["converter"],
    "logic arrows": ["la source", "la arrow", "la blocker"],
    "omegas": ["omega", "omega trash"],
    "damagers": ["damager", "monodamager", "minidamager"],
    "protectors": [["protector", "monoprotector", "miniprotector", "armorer"], ["patron", "betrayer"]],
    "transmitters": ["transmitter", "global transmitter"],
    "washers": [["washer", "monowasher", "miniwasher", "hydrater"], ["dryer", "monodryer", "minidryer"]],
    "divergents": ["undivergent", "sprite"],
    "conversions": ["unconversion"],

    "other cheats": ["googler"],

    "basic tools": ["eraser", "picker"],
    "effect tools": ["hydrate", "armor", "temperature", "operating status"],
}

categories = {
    "Tools": [subcategories["basic tools"], subcategories["effect tools"], images["eraser"]],
    "Base": [subcategories["pushables"], subcategories["weights"], subcategories["walls"], subcategories["other pushables"], images["push"]],
    "Movers": [subcategories["movers"], subcategories["pullers"], subcategories["drillers"], subcategories["crushers"], subcategories["nudgers"], subcategories["players"], subcategories["missiles"], subcategories["other movers"], images["mover"]],
    "Recreation": [subcategories["generators"], subcategories["super generators"], subcategories["physical generators"], subcategories["converters"], subcategories["generatables"], subcategories["conversions"],
                   images["generator"]],
    "Rotators": [subcategories["rotators"], subcategories["slow rotators"], subcategories["redirectors"],
                 subcategories["gears"],
                 images["cw 90 rotator"]],
    "Forcers": [subcategories["repulsors"], subcategories["impulsors"], subcategories["gears"],
                subcategories["mirrors"], images["repulsor"]],
    "Destroyers": [subcategories["trashes"], subcategories["enemies"], subcategories["missiles"], subcategories["damagers"],  images["trash"]],
    "Divergers": [subcategories["divergers"], subcategories["forkers"], subcategories["spooners"], subcategories["coin divergers"], subcategories["divergents"], images["curve diverger"]],
    "Effect Givers": [subcategories["freezers"], subcategories["disablers"], subcategories["electrocutors"], subcategories["protectors"], subcategories["transmitters"], subcategories["washers"], images["freezer"]],
    "Other": [subcategories["storing"], subcategories["brightness"], subcategories["coins"],
              subcategories["logic arrows"], subcategories["crashers"], subcategories["omegas"],
              subcategories["other"], images["void"]],
    "Cheats": [subcategories["other cheats"], images["googler"]]
}

def holding_tool():
    for subcategory in categories["Tools"]:
        if not isinstance(subcategory, list): continue
        if selected_cell["name"] in subcategory:
            return True
    return False

def make_adj_element(type, current_val, name=None, options=None):
    elem = {"name": name or type, "type": type, "current_val": current_val}
    if options is not None:
        elem["options"] = options
    return elem


adjustables = {
    "adj test": [
        make_adj_element("Float", 0),
        make_adj_element("Integer", 0),
        make_adj_element("Direction", 0),
        make_adj_element("Rotation", "CW"),
        make_adj_element("String", ""),
        make_adj_element("Boolean", True),
        make_adj_element("Color", (255, 255, 255)),
        make_adj_element("Option", "mover", options={"mover": "mover", "nudger": "nudger", "generator": "generator"}),
    ],
    "texter": [
        make_adj_element("String", "", "Text"),
        make_adj_element("Color", (255, 255, 255), "Color"),
    ],
    "light": [
        make_adj_element("Integer", 3, "Width"),
        make_adj_element("Integer", 3, "Height"),
        make_adj_element("Float", 10, "Strength"),
    ],
    "dark": [
        make_adj_element("Integer", 3, "Width"),
        make_adj_element("Integer", 3, "Height"),
        make_adj_element("Float", 10, "Strength"),
    ],
    "night": [
        make_adj_element("Float", 10, "Strength"),
    ],
    "electrocutor": [
        make_adj_element("Integer", 2, "Numerator"),
        make_adj_element("Natural", 1, "Denominator"),
    ],
    "random push": [
        make_adj_element("Natural", 1, "Numerator"),
        make_adj_element("Natural", 2, "Denominator"),
    ],
    "bread": [
        make_adj_element("Integer", 3, "Numerator"),
        make_adj_element("Natural", 1, "Denominator"),
    ],
    "adjustable weight": [
        make_adj_element("Integer", 3, "Numerator"),
        make_adj_element("Natural", 1, "Denominator"),
    ],
    "adjustable resistance": [
        make_adj_element("Integer", 3, "Numerator"),
        make_adj_element("Natural", 1, "Denominator"),
    ],
    "adjustable conductance": [
        make_adj_element("Integer", 3, "Numerator"),
        make_adj_element("Natural", 1, "Denominator"),
    ],
    "adjustable rotator": [
        make_adj_element("Integer", 3, "Numerator"),
        make_adj_element("Natural", 2, "Denominator"),
    ],
    "meta": [
        make_adj_element("Natural", 3, "Index"),
    ],
    "x generatable": [
        make_adj_element("Natural", 2, "X"),
    ],
    "metageneratable": [
        make_adj_element("Natural", 2, "Meta"),
    ],
    "coin diverger": [
        make_adj_element("Integer", 1, "Cost"),
    ],
    "coin extractor": [
        make_adj_element("Natural", 1, "Cost"),
    ],
    "adjustable coin": [
        make_adj_element("Integer", 5, "Value"),
    ],
    "walrus coin": [
        make_adj_element("Integer", 5, "Value"),
    ],
    "component": [
        make_adj_element("String", "x=2", "Equation"),
    ],
    "googler": [
        make_adj_element("String", "Hello World!", "Text"),
    ],
    "thunder": [
        make_adj_element("Integer", 2, "Numerator"),
        make_adj_element("Natural", 1, "Denominator"),
    ],
    "hydrate": [
        make_adj_element("Option", "Enable", "Options", options={"Enable":"hydrater", "Disable":"washer"}),
    ],
    "armor": [
        make_adj_element("Option", "Enable", "Options", options={"Enable": "armorer", "Disable": "washer"}),
    ],
    "temperature": [
        make_adj_element("Option", "Disable", "Options", options={"Icebind": "icebinder", "Cold": "colder", "Warm": "warmer", "Overheat": "overheater", "Disable": "tepider"}),
    ],
}

default_adjustables = dict(adjustables)


def draw_rect_alpha(surface, color, rect):
    shape_surf = pygame.Surface(pygame.Rect(rect).size, pygame.SRCALPHA)
    pygame.draw.rect(shape_surf, color, shape_surf.get_rect())
    surface.blit(shape_surf, rect)


lerp_time = 0
update_delay = 0.2
sim_running, stepping = (False,) * 2

camera_x, camera_y = 0, 0

current_category = None
current_subcategory = None


def select_cell(b, c):
    global selected_cell
    selected_cell["name"] = c


def select_category(b, c):
    global current_category, current_subcategory
    current_category = c if current_category != c else None
    current_subcategory = None
    update_subcategory_buttons()


def select_subcategory(b, s):
    global current_subcategory
    current_subcategory = s if current_subcategory != s else None
    update_cell_buttons()


cat_positions = {}
subcat_positions = {}


def update_category_buttons():
    global cat_positions
    gui.clear("Game", "Category Button", "Subcategory Button", "Cell Button")
    if puzzle: return
    cat_positions = {}
    for i, (cat_name, cat_data) in enumerate(categories.items()):
        cat_icon = cat_data[-1]
        bx, by = i * 70 + 20, 20
        cat_positions[cat_name] = [bx, by]
        gui.add(ui.ImageButton(bx, by, 60, 60, cat_icon, lambda b, c=cat_name: select_category(b, c),
                               anchor="bottom-left", name=cat_name, group="Category Button"), "Game")


def update_subcategory_buttons():
    global subcat_positions
    gui.clear("Game", "Subcategory Button", "Cell Button")
    if puzzle: return
    subcat_positions = {}
    if current_category in categories:
        cat_data = categories[current_category]
        subcat_list = cat_data[:-1]
        for j, subcat in enumerate(subcat_list):
            subcat_icon = images[subcat[0]] if not isinstance(subcat[0], (list, tuple)) else images[subcat[0][0]]
            subcat_name = None
            for s_name, s_val in subcategories.items():
                if s_val == subcat:
                    subcat_name = s_name
                    break
            if subcat_name:
                sbx, sby = j * 70 + 20, 90
                subcat_positions[subcat_name] = [sbx, sby]
                gui.add(ui.ImageButton(sbx, sby, 60, 60, subcat_icon, lambda b, s=subcat_name: select_subcategory(b, s),
                                       anchor="bottom-left", anim_start_pos=(0, 70),
                                       name=format_text(subcat_name), group="Subcategory Button"), "Game")


def update_cell_buttons():
    gui.clear("Game", "Cell Button")
    if puzzle: return
    if current_subcategory and current_subcategory in subcategories:
        cell_list = subcategories[current_subcategory]
        y = 160
        x = 20
        for k, c in enumerate(cell_list):
            if isinstance(c, (list, tuple)):
                for l, cn in enumerate(c):
                    gui.add(ui.ImageButton(l * 70 + 20, y, 60, 60, images[cn],
                                           lambda b, cn=cn: select_cell(b, cn), anchor="bottom-left",
                                           anim_start_pos=(0, 70), name=format_text(cn),
                                           desc=celltypes.get(cn, {}).get("desc", ""), group="Cell Button"), "Game")
                y += 70
                x = 20
            else:
                gui.add(ui.ImageButton(x, y, 60, 60, images[c],
                                       lambda b, c=c: select_cell(b, c), anchor="bottom-left",
                                       anim_start_pos=(0, 70), name=format_text(c),
                                       desc=celltypes.get(c, {}).get("desc", ""), group="Cell Button"), "Game")
                x += 70


def format_text(text: str):
    r_text = ""
    for word in text.split():
        if word in ["cw", "ccw", "la"]:
            word = word.upper()
            r_text += word + " "
            continue
        r_text += word.capitalize() + " "
    return r_text.strip()


def wrap_text(text, threshold):
    wrapped_lines = []
    for line in text.splitlines():
        line_segments = textwrap.wrap(line, width=threshold)
        if not line_segments:
            wrapped_lines.append("")
        else:
            wrapped_lines.extend(line_segments)
    return wrapped_lines

def get_random_cell_name():
    return random.choice(list(celltypes.keys()))

def close_adj_menu(b):
    global adj_menu_name, selected_adj_index, adj_text_input
    if adj_text_input and adj_text_input.active:
        adj_text_input.deactivate(confirm=False)
    adj_menu_name = None
    selected_adj_index = 0
    adj_text_input = None
    rebuild_adj_menu()


adj_close = ui.ImageButton(100, 100, 50, 50, images["close"], close_adj_menu, anchor="right", name="Close")
gui.add(adj_close, "Adj")


def on_adj_value_confirm(text):
    global selected_adj_index
    if adj_menu_name is None:
        return
    elems = adjustables.get(adj_menu_name)
    if not elems or selected_adj_index >= len(elems):
        return
    elem = elems[selected_adj_index]
    t = elem["type"]
    try:
        if t == "Integer":
            elem["current_val"] = int(float(text)) if text.strip() not in ("", ".") else 0
        if t == "Natural":
            elem["current_val"] = int(float(text)) if text.strip() not in ("", ".") else 0
            elem["current_val"] = max(elem["current_val"], 1)
        elif t == "Float":
            elem["current_val"] = float(text) if text.strip() not in ("", "-", ".") else 0.0
        elif t == "String":
            elem["current_val"] = text
    except ValueError:
        pass
    if adj_text_input is not None:
        if t in ("Integer", "Natural"):
            adj_text_input.text = str(int(elem["current_val"]))
        elif t == "Float":
            adj_text_input.text = str(float(elem["current_val"]))


def select_adj_option(b, idx):
    global selected_adj_index, adj_text_input
    if adj_text_input and adj_text_input.active:
        adj_text_input.deactivate(confirm=True)
    selected_adj_index = idx
    rebuild_adj_menu()

def rebuild_adj_menu():
    global selected_adj_index, adj_text_input
    gui.clear("Adj")
    gui.add(adj_close, "Adj")
    adj_text_input = None
    if adj_menu_name is None:
        return

    elems = adjustables.get(adj_menu_name, [])
    if not elems:
        return

    if selected_adj_index < 0 or selected_adj_index >= len(elems):
        selected_adj_index = 0

    panel_x = 80
    panel_y = 80
    divider_x = 360
    row_h = 55
    start_y = panel_y + 70
    left_w = divider_x - panel_x - 40

    for i, elem in enumerate(elems):
        row_y = start_y + i * row_h
        is_selected = (i == selected_adj_index)
        bg = (110, 110, 110) if is_selected else (60, 60, 60)
        hover_bg = (120, 120, 120) if is_selected else (80, 80, 80)
        border = (70, 70, 70) if is_selected else (50, 50, 50)
        opt_btn = ui.TextButton(
            panel_x + 15, row_y - 5, left_w, row_h - 8,
            elem["name"],
            font if is_selected else small_font,
            lambda b, idx=i: select_adj_option(b, idx),
            anchor="top-left",
            bg_color=bg,
            hover_bg_color=hover_bg,
            text_color=(255, 255, 255),
            border_color=border,
            group="Adj Option",
        )
        gui.add(opt_btn, "Adj")

    sel = elems[selected_adj_index]
    t = sel["type"]
    ctrl_y = start_y + 20
    input_w, input_h = 220, 50
    input_x = divider_x + 20
    if t in ("Integer", "Float", "String", "Natural"):
        initial = str(int(sel["current_val"])) if t == "Integer" else (
            str(sel["current_val"]) if t == "String" else (
                str(float(sel["current_val"])) if t == "Float" else str(max(int(sel["current_val"]), 1)))
        )
        adj_text_input = ui.TextInput(
            input_x, ctrl_y, input_w, input_h, font,
            initial=initial,
            on_confirm=on_adj_value_confirm,
            numeric=(t != "String"),
            allow_float=(t == "Float"),
            bg_color=(40, 40, 40),
            active_bg=(50, 50, 70),
            border_color=(100, 100, 100),
            active_border=(120, 160, 220),
            group="Adj Control",
        )
        gui.add(adj_text_input, "Adj")

    if t == "Direction":
        def direction_button_click(b):
            sel["current_val"] = (sel["current_val"] + 0.5) % 4
            b.angle = sel["current_val"] * -90

        dir_button = ui.ImageButton(
            input_x, ctrl_y, 50, 50,
            images["redirector"],
            direction_button_click,
            name="Direction", group="Adj Control",
        )

        dir_button.angle = sel["current_val"] * -90

        gui.add(dir_button, "Adj")

    if t == "Rotation":
        def get_rotation_image(value):
            if value == "CW":
                return images["cw 90 rotator"]
            if value == "CCW":
                return images["ccw 90 rotator"]
            if value == "180":
                return images["180 rotator"]
            return images["random 90 rotator"]

        def rotation_button_click(b):
            options = ["CW", "CCW", "180", "Random"]
            sel["current_val"] = options[
                (options.index(sel["current_val"]) + 1) % len(options)
                ]
            b.image = pygame.transform.scale(
                get_rotation_image(sel["current_val"]),
                (50, 50)
            )

        rot_button = ui.ImageButton(
            input_x, ctrl_y, 50, 50,
            get_rotation_image(sel["current_val"]),
            rotation_button_click,
            name="Rotation", group="Adj Control",
        )

        gui.add(rot_button, "Adj")

    if t == "Boolean":
        def get_boolean_image(value):
            if value:
                return images["not close"]
            return images["close"]

        def boolean_button_click(b):
            sel["current_val"] = not sel["current_val"]
            b.image = pygame.transform.scale(
                get_boolean_image(sel["current_val"]),
                (50, 50)
            )

        bool_button = ui.ImageButton(
            input_x, ctrl_y, 50, 50,
            get_boolean_image(sel["current_val"]),
            boolean_button_click,
            name="Toggle", group="Adj Control",
        )

        gui.add(bool_button, "Adj")

    if t == "Option":
        def option_icon(icon):
            return images[icon] if isinstance(icon, str) else icon

        def option_setter(v):
            sel["current_val"] = v

        dropdown = ui.Dropdown(
            input_x, ctrl_y, input_w, input_h,
            {name: option_icon(icon) for name, icon in sel.get("options", {}).items()},
            font, value=sel["current_val"], on_change=option_setter, group="Adj Control",
        )
        sel["current_val"] = dropdown.value
        gui.add(dropdown, "Adj")

    if t == "Color":
        slider_w, slider_h, gap = 150, 36, 12
        channels = (("R", (200, 60, 60)), ("G", (60, 180, 60)), ("B", (70, 110, 220)))

        def make_channel_setter(index):
            def setter(v):
                c = list(sel["current_val"])
                c[index] = int(v)
                sel["current_val"] = tuple(c)
            return setter

        for i, (label, fill) in enumerate(channels):
            gui.add(ui.Slider(
                input_x, ctrl_y + i * (slider_h + gap), slider_w, slider_h,
                min_val=0, max_val=255, value=int(sel["current_val"][i]),
                on_change=make_channel_setter(i),
                font=font, label=label, label_width=30, value_width=60,
                fill_color=fill, group="Adj Control",
            ), "Adj")

        swatch_size = slider_h * 3 + gap * 2
        gui.add(ui.ColorSwatch(
            input_x + slider_w + 20, ctrl_y, swatch_size, swatch_size,
            lambda: sel["current_val"], group="Adj Control",
        ), "Adj")


def draw_adjustable_menu():
    global adj_menu_name, selected_adj_index
    if adj_menu_name is None:
        gui.set_enabled("Adj", False)
        return
    gui.set_enabled("Adj", True)
    x = 80
    y = 80
    w = SCREEN_WIDTH - x * 2
    h = SCREEN_HEIGHT - y * 2
    screen.blit(adj_overlay, (0, 0))
    pygame.draw.rect(screen, (80,) * 3, pygame.Rect(x, y, w, h))
    pygame.draw.rect(screen, (70,) * 3, pygame.Rect(x, y, w, h), width=10)
    pygame.draw.rect(screen, (150,) * 3, pygame.Rect(360, 100, 5, h - 40))

    title = font.render(format_text(adj_menu_name), True, (255, 255, 255))
    screen.blit(title, (x + 20, y + 15))

    elems = adjustables.get(adj_menu_name, [])
    if not elems:
        return

    if 0 <= selected_adj_index < len(elems):
        sel = elems[selected_adj_index]
        t = sel["type"]

        type_surf = small_font.render(f"Type: {t}", True, (180, 180, 180))
        screen.blit(type_surf, (380, 120))

def draw_win_screen():
    if win_screen is None:
        gui.set_enabled("Win Screen", False)
        return
    gui.set_enabled("Win Screen", True)
    x = 80
    y = 80
    w = SCREEN_WIDTH - x * 2
    h = SCREEN_HEIGHT - y * 2
    pygame.draw.rect(screen, (80,) * 3, pygame.Rect(x, y, w, h))
    pygame.draw.rect(screen, (70,) * 3, pygame.Rect(x, y, w, h), width=10)

    if win_screen == "win":
        title = very_big_font.render("You Win!", True, (0, 255, 0))
        screen.blit(title, (screen.get_width()/2 - title.get_width()/2, 100))
    if win_screen == "lose":
        title = very_big_font.render("You Lose...", True, (255, 0, 0))
        screen.blit(title, (screen.get_width()/2 - title.get_width()/2, 100))
    if win_screen == "something else":
        title = very_big_font.render("Something else..?", True, (0, 255, 255))
        screen.blit(title, (screen.get_width()/2 - title.get_width()/2, 100))


rebuild_adj_menu()


def update_ui_elements():
    update_category_buttons()
    update_subcategory_buttons()
    update_cell_buttons()


def toggle_sim(b):
    global sim_running
    start_surf = images["mover"]
    pause_surf = pygame.transform.rotate(images["slide"].copy(), 90)
    sim_running = not sim_running
    if sim_running:
        b.image = pygame.transform.scale(pause_surf.copy(), (70, 70))
    else:
        b.image = pygame.transform.scale(start_surf.copy(), (70, 70))


def step_sim(b):
    global stepping, sim_running, sim_button, lerp_time
    stepping = True

def save_state(b):
    global saved, saved_ticks, load_state_button
    saved = deepcopy(grid.grid)
    saved_ticks = grid.ticks
    b.enabled = False
    load_state_button.enabled = False


def load_state(b):
    global saved, grid, save_state_button, sim_running, sim_button, lerp_time
    if sim_running:
        toggle_sim(sim_button)
    lerp_time = 1
    grid.grid = deepcopy(saved)
    grid.ticks = saved_ticks
    grid.eaten = []
    b.enabled = False
    save_state_button.enabled = False


def to_adj_menu(b):
    global adj_menu_name
    adj_menu_name = selected_cell["name"].lower()
    rebuild_adj_menu()


def quit_game(b):
    global menu
    global amb
    if random.randint(1,50) == 1:
        menu = "Man"
        amb.stop()
        amb = audio["man"]
        amb.play(loops=-1)
    else:
        menu = "Main Menu"
    

def open_game_menu(b):
    gui.add(ui.Popup({
        "Back to Main Menu": (images["mover"], lambda: (play_sound("click"), quit_game(b))),
        "Copy Level Code": (images["ccw generator"], lambda: (save_code())),
        "Copy Level Code as Puzzle": (images["ccw generator"], lambda: (save_code(is_puzzle=True))),
    }, font=gui.small_font), menu=menu)

def win_continue(b):
    global menu, puzzle, win_screen
    menu = "Main Menu"
    puzzle = False
    win_screen = None

def win_retry(b):
    global menu, puzzle, win_screen
    win_screen = None
    load_state(load_state_button)

sim_button = gui.add(ui.ImageButton(20, 20, 70, 70, images["mover"], toggle_sim, name="Play / Pause",
                                    group="Simulation Button"), "Game")
step_button = gui.add(ui.ImageButton(95, 20, 70, 70, images["nudger"], step_sim, name="Step",
                                     group="Simulation Button"), "Game")
quit_button = gui.add(ui.ImageButton(20, 20, 70, 70, images["menu"],
                                     compose(lambda x: play_sound("click"), open_game_menu), anchor="right",
                                     name="Menu", group="Simulation Button"), "Game")
save_state_button = gui.add(ui.ImageButton(20, 95, 70, 70, images["generator"], save_state, enabled=False,
                                           name="Save State", group="Simulation Button"), "Game")
load_state_button = gui.add(ui.ImageButton(95, 95, 70, 70, images["180 rotator"],
                                           compose(lambda x: play_sound("click"), load_state), enabled=False,
                                           name="Load State", group="Simulation Button"), "Game")
adj_button = gui.add(ui.ImageButton(170, 20, 70, 70, images["edit"],
                                    compose(lambda x: play_sound("click"), to_adj_menu), enabled=False,
                                    name="Edit Properties", group="Simulation Button"), "Game")

puzzle_continue_button = gui.add(ui.ImageButton(0, 120, 70, 70, images["mover"], win_continue, name="Continue",
                                    group="Win Screen Button", anchor="center-bottom", enabled=False), "Win Screen")

puzzle_retry_button = gui.add(ui.ImageButton(0, 120, 70, 70, images["180 rotator"], win_retry, name="Retry",
                                    group="Win Screen Button", anchor="center-bottom", enabled=False), "Win Screen")

def go_to_game(b):
    def _play():
        global menu
        menu = "Game"
        update_ui_elements()
    def _play_level():
        global puzzle
        success, puzzle = load_code()
        if success:
            _play()
    gui.add(ui.Popup({
        "Play Current": (images["mover"], lambda: (play_sound("click"), _play())),
        "Import Level Code": (images["cw generator"], lambda: (play_sound("click"), _play_level())),
    }, font=gui.small_font), menu=menu)


def quit_app(b):
    global running
    running = False


def go_to_credits(b):
    global menu
    menu = "Credits"

def go_to_settings(b):
    global menu
    menu = "Settings"


play_button = gui.add(ui.ImageButton(-160, 190, 120, 120, images["mover"],
                                     compose(lambda x: play_sound("click"), go_to_game),
                                     anchor="center-bottom", name="Play"), "Main Menu")
quit_button = gui.add(ui.ImageButton(160, 40, 120, 120, images["trash"], quit_app,
                                     anchor="center-bottom", name="Quit"), "Main Menu")
credits_button = gui.add(ui.ImageButton(-160, 40, 120, 120, images["push"],
                                        compose(lambda x: play_sound("click"), go_to_credits),
                                        anchor="center-bottom", name="Credits"), "Main Menu")
settings_button = gui.add(ui.ImageButton(160, 190, 120, 120, images["transmitter"],
                                         compose(lambda x: play_sound("click"), go_to_settings),
                                         anchor="center-bottom", name="Settings"), "Main Menu")

#####################################

gui.add(ui.Slider(
    50, 50, 500, 50,
    min_val=0, max_val=100, value=int(100),
    on_change=lambda v: amb.set_volume(v/100),
    font=font, label="Music Volume", label_width=160, value_width=60,
    fill_color=(40,)*3,
), "Settings")

set_back_button = gui.add(ui.ImageButton(30, 30, 70, 70, pygame.transform.rotate(images["mover"], 180),
                                         compose(lambda x: play_sound("click"), quit_game),
                                         anchor="right", name="Back"), "Settings")

cred_back_button = gui.add(ui.ImageButton(30, 30, 70, 70, pygame.transform.rotate(images["mover"], 180),
                                          compose(lambda x: play_sound("click"), quit_game),
                                          anchor="right", name="Back"), "Credits")

def draw_text(x, y, direction, name, flags, text, outline=False, color=(255, 255, 255)):
    if flags.get("shadow"):
        return
    text = str(text)
    f = dict(flags)
    f["raw"] = True
    f["nearest"] = True
    scale = cell_size / 32 * f.get("size", 1)
    if outline:
        if isinstance(outline, pygame.Color): outline = (outline.r, outline.g, outline.b)
        f["source"] = get_text_surf(text, outline, scale)
        px = max(1, round(cell_size / 32))
        step = px / cell_size
        for dx, dy in ((0, 1), (0, -1), (-1, 0), (1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            draw_cell(x + dx * step, y + dy * step, direction, name, f)
    f["source"] = get_text_surf(text, color, scale)
    draw_cell(x, y, direction, name, f)

def draw_storage(offset_y=0, offset_x=0, offset_size=0.5):
    def wrapper(x, y, direction, name, flags):
        f = dict(flags)
        f["raw"] = True
        draw_cell(x, y, direction, name, f)
        f_s = dict(flags)
        if flags.get("size"):
            f_s["size"] *= offset_size
        else:
            f_s["size"] = offset_size
        if (stored := f_s["cell"].storing_raw) is not None:
            f_s["cell"] = stored
            draw_cell(x+offset_x, y+offset_y, stored.direction, stored.name, f_s)
    return wrapper

def draw_texter(x, y, direction, name, flags):
    txt = str(flags["cell"].properties["Text"])
    f = dict(flags)
    f["raw"] = True
    if txt == "":
        draw_cell(x, y, direction, name, flags=f)
        return
    draw_text(x, y, direction, name, f, txt, color=flags["cell"].properties["Color"])

def draw_single_cell_generator(x, y, direction, name, flags):
    f = dict(flags)
    f["raw"] = True
    draw_cell(x, y, direction, name + " full" if flags["cell"].vars.get("full", False) else name, f)

def draw_la(x, y, direction, name, flags):
    f = dict(flags)
    f["raw"] = True
    draw_cell(x, y, direction, name + " off" if not flags["cell"].vars.get("la_powered", False) else name, f)

def draw_fraction(numerator_name, denominator_name):
    def wrapper(x, y, direction, name, flags):
        txt = str(flags["cell"].properties[numerator_name])+"/"+str(flags["cell"].properties[denominator_name])
        if flags["cell"].properties[denominator_name] == 1:
            txt = str(flags["cell"].properties[numerator_name])
        draw_text(x, y, direction, name, flags, txt, outline=utils.get_darkest_color(images[name]))
    return wrapper

def draw_value(value_name, offset_y=0, offset_x=0, offset_size=1):
    def wrapper(x, y, direction, name, flags):
        txt = str(flags["cell"].properties[value_name])
        size = flags.get("size", 1)*offset_size
        draw_text(x+(offset_x*size), y+(offset_y*size), direction, name, flags, txt, outline=utils.get_darkest_color(images[name]))
    return wrapper

draw_funcs = {
    "storage": draw_storage(),
    "texter": draw_texter,
    "single cell generator": draw_single_cell_generator,
    "meta": draw_storage(),
    "metageneratable": draw_storage(),
    "la arrow": draw_la,
    "ifier": draw_storage(),
    "la blocker": draw_la,
    "present": draw_storage(offset_size=1/4, offset_y=1/8),
    "convert diverger": draw_storage(offset_size=1/4),
}

after_draw_funcs = {
    "electrocutor": draw_fraction("Numerator", "Denominator"),
    "bread": draw_fraction("Numerator", "Denominator"),
    "adjustable weight": draw_fraction("Numerator", "Denominator"),
    "adjustable resistance": draw_fraction("Numerator", "Denominator"),
    "adjustable conductance": draw_fraction("Numerator", "Denominator"),
    "adjustable rotator": draw_fraction("Numerator", "Denominator"),
    "random push": draw_fraction("Numerator", "Denominator"),
    "meta": draw_value("Index", offset_x=0.25, offset_y=0.25),
    "coin diverger": draw_value("Cost"),
    "x generatable": draw_value("X"),
    "metageneratable": draw_value("Meta", offset_x=0.25, offset_y=0.25),
    "adjustable coin": draw_value("Value"),
    "coin extractor": draw_value("Cost"),
    "walrus coin": draw_value("Value"),
    "component": draw_value("Equation"),
    "googler": draw_value("Text"),
    "thunder": draw_fraction("Numerator", "Denominator"),
}


@lru_cache(maxsize=4096)
def get_transformed_surf(surf, size, angle, has_shadow=False):
    if not surf:
        return None

    transformed = pygame.transform.scale(surf, (size, size))
    if angle != 0:
        transformed = pygame.transform.rotate(transformed, angle)
    if has_shadow:
        transformed = shadow(transformed)

    return transformed

@lru_cache(maxsize=4096)
def get_text_surf(text, color, scale):
    surf = small_font.render(text, False, color)
    if scale != 1:
        surf = pygame.transform.scale_by(surf, (scale, scale))
    return surf

def draw_cell(x, y, direction, name, flags=None):
    flags = flags or {}
    if (f := draw_funcs.get(name)) and not flags.get("raw"):
        f(x, y, direction, name, flags)
        if (f := after_draw_funcs.get(name)) and not flags.get("raw"):
            f(x, y, direction, name, flags)
        return
    screen_x = int((x * cell_size) - camera_x)
    screen_y = int((y * cell_size) - camera_y)

    if (screen_x < -cell_size or screen_x > SCREEN_WIDTH or
            screen_y < -cell_size or screen_y > SCREEN_HEIGHT):
        return
    flags["size"] = flags.get("size", 1)
    ccell_size = cell_size
    if flags.get("eaten", False):
        flags["size"] *= (1 - lerp_time)
    if flags.get("size") is not None:
        ccell_size = round(cell_size * flags.get("size"))
    if ccell_size <= 0: return
    if flags.get("source"):
        surf = flags["source"]
        center_x = screen_x + (cell_size // 2)
        center_y = screen_y + (cell_size // 2)
        rect = surf.get_rect(center=(center_x, center_y))
        if flags.get("shadow"):
            surf = get_transformed_surf(images[name], ccell_size, direction*-90, has_shadow=True)
        screen.blit(surf, rect)
        return
    surf = get_transformed_surf(images[name], ccell_size, direction*-90, has_shadow=flags.get("shadow", False))

    center_x = screen_x + (cell_size // 2)
    center_y = screen_y + (cell_size // 2)
    rect = surf.get_rect(center=(center_x, center_y))
    screen.blit(surf, rect)
    if (f := after_draw_funcs.get(name)) and not flags.get("raw"):
        f(x, y, direction, name, flags)


def draw_ghost_cell(x, y, direction, name):
    if (not 0 <= x < grid.width) or (not 0 <= y < grid.height): return
    if cell_size <= 0: return

    center_x = int((x * cell_size) + (cell_size // 2) - camera_x)
    center_y = int((y * cell_size) + (cell_size // 2) - camera_y)

    surf = get_transformed_surf(images[name], cell_size, direction * -90).copy()
    surf.set_alpha(128)
    rect = surf.get_rect(center=(center_x, center_y))
    screen.blit(surf, rect)

    box_size = int(cell_size * 1.8) + int(math.sin(pygame.time.get_ticks() / 300) * (cell_size * 0.2))
    if box_size <= 0: return

    box_rect = pygame.Rect(0, 0, box_size, box_size)
    box_rect.center = (center_x, center_y)
    pygame.draw.rect(screen, (255, 255, 255, 220), box_rect, width=max(1, int(cell_size * 0.15)))


def shadow(surf, opacity=30):
    copy = surf.copy()
    copy.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MIN)
    copy.fill((opacity, opacity, opacity, opacity), special_flags=pygame.BLEND_RGBA_MULT)
    return copy


def draw_grid():
    margin = 2
    start_x = max(0, int(camera_x // cell_size) - margin)
    start_y = max(0, int(camera_y // cell_size) - margin)
    end_x = min(grid.width, int((camera_x + SCREEN_WIDTH) // cell_size) + margin + 1)
    end_y = min(grid.height, int((camera_y + SCREEN_HEIGHT) // cell_size) + margin + 1)

    for x in range(start_x, end_x):
        for y in range(start_y, end_y):
            draw_cell(x, y, 0, "bg")

    for cell, trashpos in grid.eaten:
        if cell is None: continue
        draw_cell(lerp(cell.oldx, trashpos[0], lerp_time), lerp(cell.oldy, trashpos[1], lerp_time),
                  lerp_angle(cell.olddirection, cell._direction, lerp_time), cell.name,
                  flags={"eaten": True, "x": None, "y": None, "cell": cell})

    for x in range(start_x, end_x):
        for y in range(start_y, end_y):
            cell = grid[x, y]
            if not cell: continue

            draw_x, draw_y = lerp(cell.oldx, x, lerp_time), lerp(cell.oldy, y, lerp_time)
            if cell.anim_center is not None:
                draw_x, draw_y = polar_lerp((cell.oldx, cell.oldy), (x, y), cell.anim_center, lerp_time)

            draw_cell(draw_x + 0.25, draw_y + 0.25,
                      lerp_angle(cell.olddirection, cell._direction, lerp_time),
                      cell.name, flags={"x": x, "y": y, "cell": cell, "shadow": True})
            for eaten in cell.eaten:
                draw_cell(lerp(eaten.oldx, x, lerp_time), lerp(eaten.oldy, y, lerp_time),
                          lerp_angle(eaten.olddirection, eaten._direction, lerp_time), eaten.name,
                          flags={"eaten": True, "x": None, "y": None, "cell": eaten})

            if (inner:=cell.vars.get("disable_storing")) is None or not cell.effects.ifyed:
                draw_cell(draw_x, draw_y,
                          lerp_angle(cell.olddirection, cell._direction, lerp_time),
                          cell.name, flags={"x": x, "y": y, "cell": cell})
            else:
                draw_cell(draw_x, draw_y,
                          lerp_angle(inner.olddirection, inner._direction, lerp_time),
                          inner.name, flags={"x": x, "y": y, "cell": inner})
                draw_cell(draw_x, draw_y,
                          lerp_angle(cell.olddirection, cell._direction, lerp_time),
                          "effects/ified", flags={"x": x, "y": y})
                draw_cell(draw_x, draw_y,
                          lerp_angle(cell.olddirection, cell._direction, lerp_time),
                          cell.name, flags={"x": x, "y": y, "cell": cell, "size": 0.3})

            if cell.oldcell is not None:
                draw_cell(draw_x, draw_y, cell.oldcell.direction, cell.oldcell.name,
                          flags={"eaten": True, "x": None, "y": None, "cell": cell.oldcell})
            if cell.vars["wrot"] != 0:
                draw_cell(draw_x, draw_y, 0,
                          "ana rotated" if cell.vars["wrot"] > 0 else "kata rotated", flags={"x": x, "y": y})
            if cell.vars["srot"] != 0:
                draw_cell(draw_x, draw_y, 0,
                          "cw 22.5 rotated" if cell.vars["srot"] > 0 else "ccw 22.5 rotated", flags={"x": x, "y": y})
                srot = round(cell.vars["srot"], 3)
                if srot > 0:
                    srot = "+" + str(srot)
                elif srot < 0:
                    srot = "-" + str(-srot)
                else:
                    srot = ""
                draw_text(draw_x, draw_y-0.1, 0,
                          "cw 22.5 rotated" if cell.vars["srot"] > 0 else "ccw 22.5 rotated",
                          {"x": x, "y": y, "size": 0.6}, srot,
                          outline=(225, 78, 46) if cell.vars["srot"] > 0 else (46, 168, 219))
            if cell.vars["coins"] != 0:
                draw_cell(draw_x, draw_y, 0, "coins", flags={"x": x, "y": y})
                draw_text(draw_x, draw_y-0.325, 0, "coins", {"x": x, "y": y}, str(cell.vars["coins"]))


            special_effects = [
                "temperature",
                "frozen",
                "thawed",
                "status",
                "enabled",
                "disabled",
            ]
            for effect in vars(cell.effects):
                if effect in special_effects: continue
                if not getattr(cell.effects, effect): continue
                if isinstance(effect, list): effect = effect[0]
                draw_cell(draw_x, draw_y, 0, f"effects/{effect}", flags={"x": x, "y": y})
            if cell.effects.temperature: draw_cell(draw_x, draw_y, 0, f"effects/{cell.effects.temperature}", flags={"x": x, "y": y})
            if cell.effects.frozen and not cell.effects.temperature: draw_cell(draw_x, draw_y, 0, "effects/frozen", flags={"x": x, "y": y})
            if cell.effects.thawed and not cell.effects.temperature: draw_cell(draw_x, draw_y, 0, "effects/thawed", flags={"x": x, "y": y})
            if cell.effects.status: draw_cell(draw_x, draw_y, 0, f"effects/{cell.effects.status}", flags={"x": x, "y": y})
            if cell.effects.enabled and not cell.effects.status: draw_cell(draw_x, draw_y, 0, "effects/enabled", flags={"x": x, "y": y})
            if cell.effects.disabled and not cell.effects.status: draw_cell(draw_x, draw_y, 0, "effects/disabled", flags={"x": x, "y": y})


def is_json_serializable(value):
    try:
        json.dumps(value, allow_nan=False)
        return True
    except (TypeError, OverflowError):
        return False

def cell_to_data(cell, names):
    return {
        "n": names[cell.name],
        "d": cell._direction,
        "p": cell.properties,
        "v": {k: deepcopy(val) for k, val in cell.vars.items() if is_json_serializable(val)},
        "e": vars(cell.effects),
        "s": cell_to_data(cell.storing_raw, names) if cell.storing_raw is not None and cell.storing_raw.name in names else None,
    }

def cell_from_data(d, names):
    c = Cell(d["d"], names[d["n"]], properties=dict(d.get("p", {})))
    v = dict(d.get("v", {}))
    c.vars.update(v)
    c.effects = cells.EffectList(d.get("e", {}))
    if d.get("s") is not None:
        c.vars["storing"] = cell_from_data(d["s"], names)
    return c


def save_code(is_puzzle=False):
    names = {name: i for i, name in enumerate(celltypes)}
    data = []
    for x, y, cell in grid:
        if x == 0 or y == 0 or x == grid.width - 1 or y == grid.height - 1: continue
        if cell is cells.EMPTY: continue
        data.append([x + y * grid.width, cell_to_data(cell, names)])
    raw = json.dumps(data, separators=(",", ":")).encode("utf-8")
    final = "S2;EMPTY" if not data else ("S2;" + base64.b64encode(zlib.compress(raw, 9)).decode("utf-8"))
    final += str(int(is_puzzle))
    pyperclip.copy(final)


def load_code():
    global puzzle, adj_menu_name, win_screen, sim_running
    save_string = pyperclip.paste()
    if not save_string or save_string[-1] not in "01": return False, False
    save_string, puzzle = save_string[:-1], save_string[-1] == "1"
    if save_string == "S2;EMPTY":
        grid.clear()
        return True, puzzle
    names = list(celltypes)
    try:
        tag, payload = save_string.strip().split(";", 1)
        if tag != "S2":
            return False, False
        compressed = base64.b64decode(payload, validate=True)
        raw = zlib.decompress(compressed)
        data = json.loads(raw)
        if not isinstance(data, list):
            return False, False
        new = []
        for entry in data:
            if not isinstance(entry, list) or len(entry) != 2:
                return False, False
            pos, d = entry
            if not isinstance(pos, int) or not isinstance(d, dict):
                return False, False
            if not 0 <= pos < grid.width * grid.height:
                continue
            if not isinstance(d.get("n"), int) or not 0 <= d["n"] < len(names):
                return False, False
            new.append((pos % grid.width, pos // grid.width, cell_from_data(d, names)))
    except Exception:
        return False, False
    save_state(save_state_button)
    grid.clear()
    for x, y, c in new:
        grid[x, y] = c
    grid.init_enemy_counts = grid.count_enemies()
    win_screen = None
    if sim_running: toggle_sim(sim_button)
    if puzzle:
        save_state_button.enabled = False
        load_state_button.enabled = False
        selected_cell["name"] = "eraser"
        adj_menu_name = None
    return True, puzzle


def place_cell(x, y, direction, name, properties=None):
    if 0 <= x < grid.width and 0 <= y < grid.height:
        grid[x, y] = Cell(direction, name, properties=properties)


def delete_cell(x, y):
    if 0 <= x < grid.width and 0 <= y < grid.height:
        grid[x, y] = None


def reset_cells():
    grid.eaten = []
    perm_effects = [
        "armored",
        "hydrated",
        "temperature",
        "status",
    ]
    for x, y, cell in grid:
        if cell:
            cell.oldx, cell.oldy = x, y
            cell.olddirection = cell._direction % 4
            cell._direction = cell._direction % 4
            cell.updated = False
            cell.eaten = []
            cell.anim_center = None
            cell.oldcell = None
            for effect in vars(cell.effects):
                if effect not in perm_effects:
                    setattr(cell.effects, effect, False)

            if cell.name[0:3] == "la ":
                if not cell.vars.get("was_powered"): cell.vars["la_powered"] = False
                cell.vars["was_powered"] = False


def do_camera():
    global camera_x, camera_y

    def calc_player_cam():
        player_pos = []
        for x, y, cell in grid:
            if cell:
                if cell.name in ["player", "player mover", "anti player", "pull player"]:
                    player_pos.append((lerp(cell.oldx, x, lerp_time) * cell_size + cell_size / 2,
                                       lerp(cell.oldy, y, lerp_time) * cell_size + cell_size / 2))
        if len(player_pos) == 0:
            return None
        return (sum([i[0] for i in player_pos]) / len(player_pos) - SCREEN_WIDTH / 2,
                sum([i[1] for i in player_pos]) / len(player_pos) - SCREEN_HEIGHT / 2)

    plrcalc = calc_player_cam()
    if plrcalc is not None and sim_running:
        k = 1 - math.exp(-10 * dt)
        camera_x += (plrcalc[0] - camera_x) * k
        camera_y += (plrcalc[1] - camera_y) * k


def tick():
    global saved, win_screen
    if saved is None:
        saved = deepcopy(grid.grid)
    grid.update_cells()
    if puzzle and win_screen is None:
        win_screen = grid.check_enemies()
    if not puzzle:
        save_state_button.enabled = True
        load_state_button.enabled = True
    grid.ticks += 1


_light_mask = None

def draw_bright_areas():
    global _light_mask
    screen_rect = screen.get_rect()

    sources = []
    has_dark = False
    for x, col in enumerate(grid.grid):
        for y, cell in enumerate(col):
            if not cell: continue
            name = cell.name
            if name == "night":
                rect = screen_rect.copy()
                is_light = False
            elif name == "light" or name == "dark":
                p = cell.properties
                rect = pygame.Rect(0, 0, p.get("Width", 3) * cell_size, p.get("Height", 3) * cell_size)
                rect.center = ((x + 0.5) * cell_size - camera_x, (y + 0.5) * cell_size - camera_y)
                if not rect.colliderect(screen_rect): continue
                is_light = name == "light"
            else:
                continue
            has_dark |= not is_light
            sources.append((cell.properties.get("Strength", 10), is_light, rect))

    if not has_dark:
        return

    size = screen.get_size()
    if _light_mask is None or _light_mask.get_size() != size:
        _light_mask = pygame.Surface(size, pygame.SRCALPHA)
    else:
        _light_mask.fill((0, 0, 0, 0))

    sources.sort(key=lambda s: (s[0], s[1]))
    for strength, is_light, rect in sources:
        if is_light:
            _light_mask.fill((0, 0, 0, 0), rect)
        else:
            pygame.draw.rect(_light_mask, (0, 0, 0, 80), rect)

    screen.blit(_light_mask, (0, 0))


ui_dir_from = 0
ui_dir_to = 0
ui_dir_t = 1
ui_dir_shown = 0

def update_ui_rotation(dt):
    global ui_dir_from, ui_dir_to, ui_dir_t, ui_dir_shown
    target = selected_cell["direction"]
    if target != ui_dir_to:
        ui_dir_from = ui_dir_shown % 4
        ui_dir_to = target
        ui_dir_t = 0
    ui_dir_t = min(1, ui_dir_t + dt / 0.1)
    ui_dir_shown = lerp_angle(ui_dir_from, ui_dir_to, ui_dir_t)
    angle = ui_dir_shown * -90
    for element in gui.elements("Game"):
        if element.group in ("Category Button", "Subcategory Button", "Cell Button"):
            element.angle = angle


def cool_bg_thing():
    global coolbgthings, last_spawn_time_of_coolbgthing

    i = 0
    while i < len(coolbgthings):
        name, x, y = coolbgthings[i]
        x += dt*120
        coolbgthings[i][1] = x

        if x >= screen.get_width():
            coolbgthings.pop(i)
        else:
            i += 1

    current_time = pygame.time.get_ticks()
    if current_time - last_spawn_time_of_coolbgthing >= 500:
        coolbgthings.append([pygame.transform.scale_by(images[get_random_cell_name()], 2), -32, random.random()])
        last_spawn_time_of_coolbgthing = current_time

    for j in coolbgthings:
        screen.blit(j[0], (j[1], int(j[2]*screen.get_height()) + math.sin(j[1] * 0.01) * 20))

def pick_cell(x, y):
    global selected_cell
    if not (0 <= x < grid.width and 0 <= y < grid.height):
        return False
    cell = grid[x, y]
    if not cell:
        return False
    if cell.name == "disablestorage" and cell.storing_raw is not None:
        cell = cell.storing_raw
    if cell.name not in celltypes:
        return False
    selected_cell = {"name": cell.name, "direction": cell.direction}
    for elem in adjustables.get(cell.name, []):
        if elem["name"] in cell.properties:
            elem["current_val"] = deepcopy(cell.properties[elem["name"]])
    return True

dt = 0
amb = audio[random.choice(["Combine Like Terms","Cells And More Cells","Scrambled Cells"])]
amb.play(loops=-1)
fps = 0

with open(resource_path("credits.txt"), "r", encoding="utf-8") as file:
    credits_text = file.read()

while running:
    key_buttons = pygame.key.get_pressed()
    if key_buttons[pygame.K_LEFT]:
        player_input.append("left")
    if key_buttons[pygame.K_DOWN]:
        player_input.append("down")
    if key_buttons[pygame.K_UP]:
        player_input.append("up")
    if key_buttons[pygame.K_RIGHT]:
        player_input.append("right")
    mouse_pos = pygame.mouse.get_pos()
    mx, my = int((mouse_pos[0] + camera_x) // cell_size), int((mouse_pos[1] + camera_y) // cell_size)
    if win_screen:
        stepping = False
        if sim_running: toggle_sim(sim_button)
    lerp_time = min(lerp_time + dt/update_delay, 1)
    if lerp_time >= 1 and menu == "Game" and (stepping or sim_running):
        lerp_time = 0
        stepping = False
        reset_cells()
        tick()
        player_input.clear()
    if menu == "Main Menu":
        lerp_time = 1
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
            break
        if event.type == pygame.VIDEORESIZE:
            SCREEN_WIDTH, SCREEN_HEIGHT = event.size
        if event.type == pygame.KEYDOWN:
            if adj_menu_name is not None and adj_text_input is not None:
                if adj_text_input.handle_key(event):
                    continue
            if menu == "Game":
                if event.key == pygame.K_e:
                    selected_cell["direction"] += 1
                    selected_cell["direction"] %= 4
                if event.key == pygame.K_q:
                    selected_cell["direction"] += -1
                    selected_cell["direction"] %= 4
                if event.key == pygame.K_r:
                    selected_cell["direction"] -= 0.5
                    selected_cell["direction"] %= 4
                if event.key == pygame.K_t:
                    selected_cell["direction"] += 0.5
                    selected_cell["direction"] %= 4
                if event.key == pygame.K_SPACE:
                    toggle_sim(sim_button)
                if event.key == pygame.K_f:
                    step_sim(step_button)
                if event.key == pygame.K_c:
                    row = 2
                    for cat, subs in categories.items():
                        if cat == "Tools": continue
                        for sub in subs:
                            if not isinstance(sub, list): continue
                            col = 2
                            for name in sub:
                                if col >= grid.width - 2:
                                    col = 2
                                    row += 1
                                place_cell(col, row, 0, name, properties=deepcopy(adjustables.get(name, {})))
                                col += 1
                            if sub:
                                row += 1
        if event.type == pygame.MOUSEBUTTONDOWN:
            if event.button in (4, 5):
                if menu == "Game":
                    old_cell_size = cell_size
                    if event.button == 4:
                        cell_size = min(128, cell_size + 4)
                    elif event.button == 5:
                        cell_size = max(8, cell_size - 4)

                    world_m_x = mouse_pos[0] + camera_x
                    world_m_y = mouse_pos[1] + camera_y
                    camera_x = (world_m_x * cell_size // old_cell_size) - mouse_pos[0]
                    camera_y = (world_m_y * cell_size // old_cell_size) - mouse_pos[1]
            else:
                if menu == "Game" and 0 <= mx < grid.width and 0 <= my < grid.height and not puzzle:
                    if grid[mx, my] and cells.get_tag(grid[mx, my].name, "can_store"):
                        place_type = "store"
        if event.type == pygame.MOUSEBUTTONUP:
            if event.button not in (4, 5):
                if menu == "Game":
                    gui.click("Game", "Adj", "Win Screen")
                else:
                    gui.click(menu)
    mouse_buttons = pygame.mouse.get_pressed()
    if menu == "Game" and adj_menu_name is None:
        if not puzzle:
            if mouse_buttons == (False,) * 3:
                place_type = "place"
            if mouse_buttons[0] and not gui.hover("Game"):
                if holding_tool():
                    if selected_cell["name"] == "eraser":
                        grid[mx, my] = None
                    elif selected_cell["name"] == "picker":
                        if pick_cell(mx, my):
                            place_type = "picked"
                    elif selected_cell["name"] == "hydrate":
                        if 0 <= mx < grid.width and 0 <= my < grid.height:
                            if adjustables[selected_cell["name"]][0]["current_val"] == "Enable":
                                grid.hydrate_cell(grid[mx, my], super=True)
                            else:
                                grid[mx, my].effects.hydrated = False
                    elif selected_cell["name"] == "armor":
                        if 0 <= mx < grid.width and 0 <= my < grid.height:
                            if adjustables[selected_cell["name"]][0]["current_val"] == "Enable":
                                grid.armor_cell(grid[mx, my], super=True)
                            else:
                                grid[mx, my].effects.armored = False
                    elif selected_cell["name"] == "temperature":
                        if 0 <= mx < grid.width and 0 <= my < grid.height:
                            if adjustables[selected_cell["name"]][0]["current_val"] == "Disable":
                                grid[mx, my].effects.temperature = False
                            else:
                                grid.temper_cell(grid[mx, my], adjustables[selected_cell["name"]][0]["current_val"].lower()+"ed", super=True)
                else:
                    if 0 <= mx < grid.width and 0 <= my < grid.height:
                        if grid[mx, my] and cells.get_tag(grid[mx, my].name, "can_store") and place_type == "store":
                            grid[mx, my].storing = Cell(selected_cell["direction"], selected_cell["name"], properties=adjustables.get(selected_cell["name"], {}))
                        elif place_type == "place":
                            place_cell(mx, my, selected_cell["direction"], selected_cell["name"],
                                       properties=adjustables.get(selected_cell["name"], {}))
            if mouse_buttons[2] and not gui.hover("Game"):
                if holding_tool():
                    if selected_cell["name"] == "hydrate":
                        if 0 <= mx < grid.width and 0 <= my < grid.height:
                            grid[mx, my].effects.hydrated = False
                    elif selected_cell["name"] == "armor":
                        if 0 <= mx < grid.width and 0 <= my < grid.height:
                            grid[mx, my].effects.armored = False
                    elif selected_cell["name"] == "temperature":
                        if 0 <= mx < grid.width and 0 <= my < grid.height:
                            grid[mx, my].effects.temperature = False
                else:
                    if 0 <= mx < grid.width and 0 <= my < grid.height:
                        if grid[mx, my] and cells.get_tag(grid[mx, my].name,
                                                                      "can_store") and place_type == "store" and \
                                grid[mx, my].storing is not None:
                            grid[mx, my].storing = None
                        elif place_type == "place":
                            delete_cell(mx, my)
        cam_speed = 60 * dt * 5
        if key_buttons[pygame.K_w]:
            camera_y -= cam_speed
        if key_buttons[pygame.K_s]:
            camera_y += cam_speed
        if key_buttons[pygame.K_d]:
            camera_x += cam_speed
        if key_buttons[pygame.K_a]:
            camera_x -= cam_speed

    screen.fill((0,) * 3)
    if menu == "New Grid":
        screen.fill((20,) * 3)
        cool_bg_thing()

    if menu == "Game":
        screen.fill((20,) * 3)
        do_camera()
        draw_grid()
        draw_bright_areas()
        if not puzzle:
            draw_ghost_cell(mx, my, selected_cell["direction"], selected_cell["name"])
        if adjustables.get(selected_cell["name"]) is not None:
            adj_button.enabled = True
        else:
            adj_button.enabled = False
        update_ui_rotation(dt)
        fps_txt = small_font.render("FPS: " + str(fps), True, (255,) * 3)
        screen.blit(fps_txt, (20, 0))
        if adj_text_input:
            adj_text_input.update_animation(dt)
        gui.update_animation(dt, "Game")
    if menu == "Main Menu":
        screen.fill((20,) * 3)
        cool_bg_thing()
        screen.blit(title_logo, ((SCREEN_WIDTH - title_logo.get_width()) // 2 + 20,
                                 40 + math.sin(pygame.time.get_ticks() / 500) * 10))
    if menu == "Settings":
        screen.fill((30,) * 3)
    if menu == "Credits":
        screen.fill((30,) * 3)
        for i, line in enumerate(credits_text.splitlines()):
            line_txt = font.render(line, True, (255,) * 3)
            screen.blit(line_txt, (10, 10+i*font.get_height()))
    gui.draw(menu)
    gui.draw_tooltip(menu)
    if menu == "Game":
        if adj_menu_name is not None:
            draw_adjustable_menu()
            gui.draw("Adj")
        if puzzle and win_screen:
            draw_win_screen()
            gui.draw("Win Screen")
            gui.draw_tooltip("Win Screen")
            puzzle_continue_button.enabled = win_screen == "win" or win_screen == "something else"
            puzzle_retry_button.enabled = win_screen == "lose"
            gui.set_enabled("Win Screen", True)
        else:
            gui.set_enabled("Win Screen", False)
    pygame.display.flip()
    dt = clock.tick(120) / 1000
    fps = 1 / dt
pygame.quit()
