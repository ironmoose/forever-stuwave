"""Check generated texture bytes against independent size and geometry expectations.

Generators run as subprocesses with an isolated output directory; committed runtime assets stay untouched.
Run with `uv run python -m pytest tools/assets/test_tga_generators.py -v`.
"""

from __future__ import annotations

import importlib.util
import math
import os
import re
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest

GENERATOR_DIR = Path(__file__).resolve().parent
REPO = GENERATOR_DIR.parent.parent
MEDIA_DIR = REPO / "forever-stuwave" / "Media" / "Textures"
GENERATOR_PATHS = sorted(GENERATOR_DIR.glob("generate_*.py"))

TGA_HEADER_SIZE = 18

# Independent oracle: intended (width, height) per generator, not derived
# from the generator's own constants (see module docstring).
# test_generator_writes_valid_tga asserts every discovered generate_*.py stem
# has an entry here.
#
# A generator stem maps to either:
#   - one (width, height), when it writes a single .tga sharing its own name
#     (generate_scanline.py -> scanline.tga), or
#   - a dict {output_stem: (width, height), ...}, when it writes one or more
#     .tga files under a DIFFERENT name than the generator's own stem, or
#     more than one .tga file (e.g. generate_slice_chrome.py -> slice_fill,
#     slice_button, slice_border, slice_glow).
EXPECTED_DIMS: dict[str, tuple[int, int] | dict[str, tuple[int, int]]] = {
    "anti_corner": (64, 64),
    # generate_presence_trace.py: the friends window heartbeat line (tiled, tinted) and the offline dotted line.
    "presence_trace": {"presence_trace": (64, 32), "presence_dots": (8, 4)},
    # portrait_mosaic_grid.py: the Mosaic portrait look's 8 x 8 grid tile.
    "portrait_mosaic_grid": (8, 8),
    # generate_frame_style_bars.py: the Fighting game frame style's tapered health and power bars (track, edge, fill, each with an _r mirror).
    "frame_style_bars": {
        "fg_hp_track": (256, 32), "fg_hp_track_r": (256, 32), "fg_hp_edge": (256, 32), "fg_hp_edge_r": (256, 32),
        "fg_hp_fill": (256, 32), "fg_hp_fill_r": (256, 32),
        "fg_mp_track": (256, 16), "fg_mp_track_r": (256, 16), "fg_mp_edge": (256, 16), "fg_mp_edge_r": (256, 16),
        "fg_mp_fill": (256, 16), "fg_mp_fill_r": (256, 16),
    },
    # generate_role_glyphs.py: the shield, cross and blade of the raid and party cells (white masks, tinted in Lua).
    "role_glyphs": {"role_glyph_tank": (16, 16), "role_glyph_heal": (16, 16), "role_glyph_dps": (16, 16)},
    # generate_addon_icon.py: the addon list icon, the pixel STU logo from addon_icon_art/.
    "addon_icon": (64, 64),
    # generate_druid_gunsight.py: the Druid class module's atlas, claw gash fills, energy and rage fills and three cooldown chips.
    "druid_gunsight": {"druid_gunsight": (512, 512), "druid_slash_lit": (32, 64), "druid_slash_flare": (32, 64),
                       "druid_energy_fill": (256, 16), "druid_rage_fill": (256, 32), "druid_chip_sp": (32, 32),
                       "druid_chip_pb": (32, 32), "druid_chip_sm": (32, 32), "druid_thorns": (512, 512)},
    # generate_loc_tick.py: one glowing tick of the loss of control ring, rotated in Lua, and the same bar with no glow.
    "loc_tick": {"loc_tick": (64, 64), "loc_tick_flat": (64, 64)},
    # generate_combo_pips.py: the nameplate combo pip, rest and lit (white mask) diamonds and its soft glow.
    "combo_pips": {"combo_pip_rest": (16, 16), "combo_pip_lit": (16, 16), "combo_pip_glow": (32, 32)},
    # generate_eta_skull.py: the data bar LVL segment's skull, 7 x 7 white in the top left of an 8 texel canvas, tinted in Lua.
    "eta_skull": (8, 8),
    # generate_loot_keys.py: the group loot roll keys' die and coin, the approved 18 x 18 full colour pixel art of loot_keys_art/ in one
    # 64 x 32 atlas (a one texel clear gutter round each). It loads the art through FS_ASSETS_DIR (set by _run_generator) and imports
    # the Warrior generator's TGA writer.
    "loot_keys": (64, 32),
    # generate_warlock_execute.py: the Warlock execute alert's 8-bit atlas (the two approved heads of warlock_execute_art/, the
    # rune circles, runes and titles). It loads the art and the Warrior generator through FS_ASSETS_DIR (set by _run_generator).
    "warlock_execute": (256, 256),
    # generate_skillup_chips.py: the profession skill up chips, one to three chevrons, one white mask atlas tinted in Lua.
    "skillup_chips": (64, 32),
    # generate_queue_eye.py: our own group finder eye, lid (cyan) and pupil (pink), tinted in Lua.
    "queue_eye": {"queue_eye_lid": (64, 64), "queue_eye_pupil": (64, 64)},
    # generate_bar_look_tiles.py: the fill tiles of the LED segments and Slant cells bar looks, repeated by the engine.
    "bar_look_tiles": {"bar_led_tile": (8, 16), "bar_slant_tile": (16, 16)},
    # generate_damage_meter_cells.py: the damage meter ladder's gap tile, one leaning pip and its gap.
    "damage_meter_cells": {"dm_cell_tile": (16, 16)},
    # generate_icon_style.py: the runtime icon style's nine 8x8 colour ramps and the one 128x128 key cover.
    "icon_style": {
        **{f"iconramp_{family}": (8, 8) for family in (
            "house_cyan", "house_violet", "house_pink", "fire", "earth", "frost", "air", "lightning", "water")},
        "iconcover_key": (128, 128),
    },
    "border_corner": (64, 64),
    "border_rail": (4, 128),
    # generate_cell_glow.py's own SIZE constant says 64x64, but it writes
    # cell_slant_glow.tga, not cell_glow.tga -- a deliberate name mismatch
    # (see the generator's own docstring: it is the glow for cell_slant's
    # pip shape, not a shape of its own).
    "cell_glow": {"cell_slant_glow": (64, 64)},
    "cast_chevron": {
        "cast_chevron_fill": (64, 64),
        "cast_chevron_outline": (64, 64),
        "cast_chevron_glow": (128, 128),
        "cast_chevron_burst": (128, 128),
        "cast_chevron_strip": (32, 16),
    },
    # generate_cast_chevron_up.py: the shallow UP chevron of the vertical cast tapes
    # (Gunsight HUD). 64x32 box (2:1), glow/burst canvases 128x64 with the box
    # centred, strip a 32x16 vertical tile.
    "cast_chevron_up": {
        "cast_chevron_up_fill": (64, 32),
        "cast_chevron_up_outline": (64, 32),
        "cast_chevron_up_glow": (128, 64),
        "cast_chevron_up_burst": (128, 64),
        "cast_chevron_up_strip": (32, 16),
        "cast_chevron_up_cap": (64, 32),
    },
    # generate_hud_key_glyphs.py: the ten HUD toggle key glyphs.
    "hud_key_glyphs": {
        f"glyph_hud_{name}": (32, 32)
        for name in ("chev", "play", "diamond", "shield", "cross", "clock", "bolt", "group", "list", "chat")
    },
    # generate_totem_glyphs.py: the Shaman totem tab's six glyphs and the locked button's dotted mold.
    "totem_glyphs": {
        **{f"totem_{name}": (32, 32) for name in ("fire", "earth", "water", "air", "set", "recall")},
        "totem_mold": (64, 64),
    },
    # generate_totem_dial.py: the preset dial's ring arcs (one per arc count n, position i and look: t quiet, g done,
    # k next, c core, d locked), each a 64x64 canvas covering the whole 38 px button, and the dashed empty ring.
    "totem_dial": {
        **{f"totem_dial_n{n}_{i}_{kind}": (64, 64) for n in range(1, 5) for i in range(1, n + 1) for kind in "tgkcd"},
        "totem_dial_empty": (64, 64),
    },
    # generate_totem_piece.py: the totem tab's hover piece and its chevron (256x128 canvases, 4 texels per design
    # px), the bump's baked stroke (256 square) and halo (128x64).
    "totem_piece": {
        **{name: (256, 128) for name in (
            "totem_piece_fill", "totem_piece_scan", "totem_piece_glow", "totem_piece_edge",
            "totem_chev_body", "totem_chev_pink", "totem_chev_haze", "totem_chev_haze_pink", "totem_chev_core")},
        "totem_bump_stroke": (256, 256),
        "totem_bump_halo": (128, 64),
        "totem_flyout_halo": (64, 64),
    },
    # generate_totem_pole.py: the Gunsight Shaman module's pole blocks, dashed molds and dashed head outlines, art in the top left
    # of the next power of two canvas.
    "totem_pole": {
        "pole_block_40": (256, 32), "pole_block_26": (128, 32),
        "pole_mold_40": (256, 256), "pole_mold_26": (128, 256),
        "pole_dash_48": (256, 64), "pole_dash_30": (128, 64),
    },
    # generate_hud_key_ring.py: sixteen arc segments of the toggle key ring.
    "hud_key_ring": {f"hud_key_ring_{i:02d}": (128, 64) for i in range(16)},
    # generate_console_chrome.py: Console panel chassis (cut 14) and the 45 degree tab foot.
    "console_chrome": {
        "console_fill_c14": (64, 64),
        "console_outline_c14": (64, 64),
        "console_glow_c14": (64, 64),
        "console_tab_foot": (128, 128),
        "console_tab_foot_rail": (128, 128),
        "console_tab_foot_halo": (128, 128),
    },
    "cell_slant": (32, 32),
    "deck_chrome": {
        "deck_divider": (32, 32),
        "deck_led": (32, 8),
        # Same dims as cell_slant.tga, which the micro keys reuse for the fill.
        "deck_key_slant_outline": (32, 32),
    },
    # generate_cut_corner_outline.py writes the four-corner chamfered nine-slice
    # pair (slice_cut_outline, slice_cut_fill) and the two-corner (top-left +
    # bottom-right) set the action bars use (slice_cut2_outline/fill/button/glow
    # nine-slices, plus the 64x64 mask_cut2_square icon/swipe mask), not a file
    # named after its own stem.
    "cut_corner_outline": {
        "slice_cut_outline": (32, 32),
        "slice_cut_fill": (32, 32),
        "slice_cut2_outline": (32, 32),
        "slice_cut2_fill": (32, 32),
        "slice_cut2_button": (32, 32),
        "slice_cut2_glow": (32, 32),
        "mask_cut2_square": (64, 64),
    },
    # generate_cut_pieces.py: the cut-corner (chamfer) replacements for the rounded
    # chrome. Composed pieces are 16x16 canvases (the piece sits top-left at native
    # texels), the nine-slice sets and the corner glow are 32x32. Chamfer set
    # {2, 3, 4, 6}; every shape is two-corner (TL + BR). c=6 two-corner slices
    # already exist (cut_corner_outline), so only slice_cut2_border_c6 is new there.
    "cut_pieces": {
        **{f"fill_cut_c{c}": (16, 16) for c in (2, 3, 4, 6)},
        **{f"anti_cut_c{c}": (16, 16) for c in (2, 3, 4, 6)},
        **{f"anti_cut_br_c{c}": (16, 16) for c in (2, 3, 4, 6)},
        **{f"border_cut_c{c}_t1": (16, 16) for c in (2, 3, 4, 6)},
        "border_cut_c6_t2": (16, 16),
        "glow_corner_cut": (32, 32),
        **{f"slice_cut2_border_c{c}": (32, 32) for c in (2, 3, 4, 6)},
        **{f"slice_cut2_{kind}_c{c}": (32, 32)
           for kind in ("outline", "glow", "button", "fill") for c in (2, 3, 4)},
        **{f"slice_cut2_erase_c{c}": (32, 32) for c in (4, 6)},
    },
    "fill_corner": (64, 64),
    "glow_corner": (128, 128),
    "glow_corner_round": (128, 128),
    "glow_edge": (128, 128),
    "glow_round": (128, 128),
    # No SIZE/WIDTH/HEIGHT module constant -- see generate_grid.py's own
    # docstring on why 2048x256 (a power-of-two disk size) encodes a
    # 2560x183 on-screen shape.
    "grid": (2048, 256),
    "hatch": (16, 16),
    "hud_diamond": (32, 32),
    # generate_hud_shard.py: the line art soul shard of the Gunsight HUD. The glyph box is 10 x 18
    # addon units; the line, fill and facet canvases are 16 x 32 units (64x128 texels), the square
    # glow canvas 40 units (64x64 texels).
    "hud_shard": {
        "hud_shard_line": (64, 128),
        "hud_shard_fill": (64, 128),
        "hud_shard_facet": (64, 128),
        "hud_shard_glow": (64, 64),
    },
    # generate_hud_tile.py writes the square tile and its two-corner cut twin.
    "hud_tile": {"hud_tile": (64, 64), "hud_tile_cut2": (64, 64)},
    "icon_chrome": {"icon_chat": (32, 32), "icon_channel": (32, 32)},
    # generate_level_icons.py: the Gunsight level tag icons (crown elite, star rare, crown
    # with a baked-colour star rare elite, skull world boss).
    "level_icons": {
        "level_crown": (32, 32),
        "level_star": (32, 32),
        "level_crown_star": (32, 32),
        "level_skull": (32, 32),
    },
    "icon_jump": (32, 32),
    # generate_icon_gear.py: the Settings key's gear on the minimap bezel (the mockup's menu gear: two rings and eight spokes).
    "icon_gear": (32, 32),
    # generate_reticle_ring.py: the ring of the target of target plate's reticle, a 6 x 6 glyph unit square on a 16 texel canvas.
    "reticle_ring": (16, 16),
    # generate_warrior_helm.py: the Warrior Gunsight module's 8-bit helm frames and its two rune tile atlases (full colour).
    "warrior_helm": {
        "warrior_helm": (256, 256), "warrior_runes_big": (256, 256), "warrior_runes_small": (256, 256),
        "warrior_helm_glow": (64, 64),
    },
    # generate_warrior_powerups.py: the Warrior power-up alerts' one atlas (every baked sprite of the three v2 alerts and the
    # drain bar, 1 texel per sprite px); it also writes the sprite manifest WarriorPowerUpArt.lua, which is not a .tga.
    # It loads its pixel art from warrior_powerups_art/ (FS_WARRIOR_ART_DIR, set by _run_generator).
    "warrior_powerups": {"warrior_powerups_1": (2048, 512)},
    # generate_druid_clearcasting.py: the Druid Clearcasting alert's one atlas (the three forms' baked sprites and the drain bar,
    # 1 texel per sprite px); it also writes DruidClearcastingArt.lua. It imports the Warrior generator's bake machinery
    # (FS_ASSETS_DIR) and loads its head frames from druid_cc_art/ (FS_DRUID_CC_ART_DIR), both set by _run_generator.
    "druid_clearcasting": {"druid_clearcasting_1": (2048, 1024)},
    # generate_placeholder_alert.py: the STAY RAD sample alert's one atlas (the Overpower alert's bake with a synthwave sun and the new
    # title, 1 texel per sprite px); it also writes PlaceholderAlertArt.lua. It imports the Warrior generator's bake machinery
    # (FS_ASSETS_DIR, set by _run_generator) and draws its emblem in code, so it loads no art folder.
    "placeholder_alert": {"placeholder_alert_1": (2048, 128)},
    # generate_druid_bear.py: the Druid Bear look's one atlas (the cloud loop, bolts, halo, sound arcs, shock rings, the bear head frames
    # and the Thorns segments, 1 texel per sprite px); it also writes DruidBearArt.lua. It imports the Warrior generator's bake
    # machinery and loads its head frames from druid_bear_art/, both found through FS_ASSETS_DIR (set by _run_generator).
    "druid_bear": {"druid_bear_1": (2048, 512)},
    # generate_druid_cat.py: the Druid Cat look (the hide and its sprites in one atlas, a lit and a cooled gash per slot, the gold gashes
    # and the FINISH plaque as the engine bars' own files). The manifest DruidCatArt.lua is written beside the TGAs by the generator.
    "druid_cat": {"druid_cat_art": (1024, 512), "druid_cat_gash_1": (64, 128), "druid_cat_gash_2": (64, 128), "druid_cat_gash_3": (64, 128),
                  "druid_cat_gash_4": (64, 128), "druid_cat_gash_5": (64, 128), "druid_cat_cool_1": (32, 128), "druid_cat_cool_2": (32, 128),
                  "druid_cat_cool_3": (32, 128), "druid_cat_cool_4": (32, 128), "druid_cat_cool_5": (32, 128), "druid_cat_gold": (256, 128),
                  "druid_cat_finish": (128, 32)},
    # generate_druid_flower.py: the Druid caster form's HoT flower (the art layers, their grey and white looks, the baked turns of a
    # falling petal and the rose's 25 countdown frames with their lit masks, in one atlas) and its soft glow falloff. It loads the
    # layers from druid_flower_art/ (found through FS_ASSETS_DIR, set by _run_generator); the manifest DruidFlowerArt.lua is written
    # beside the TGAs.
    "druid_flower": {"druid_flower_art": (512, 1024), "druid_flower_glow": (64, 64)},
    # generate_paladin_seal.py: the Paladin Gunsight module's wax seals, emblems and pixel digits, the war hammer's baked
    # swing and rise frames (cold, filled, tint mask, outline), and the slam effects (column, rays, shocks, runes, cracks).
    "paladin_seal": {"paladin_seal": (512, 512), "paladin_hammer": (1024, 1024), "paladin_fx": (1024, 512)},
    # generate_warlock_grimoire.py: the Warlock Gunsight module's Grimoire atlas (the book's dark, grey, rim, white and gem looks,
    # crystals, bolts, rune ring frames, glyphs) and the lit book the demon's health fills. It loads the book from
    # warlock_grimoire_art/ (found through FS_ASSETS_DIR, set by _run_generator); it also writes WarlockArt.lua, not a .tga.
    "warlock_grimoire": {"warlock_grimoire": (512, 512), "warlock_grimoire_lit": (128, 128)},
    # generate_priest_shield.py: the Priest Gunsight module's round shield (an atlas of 128 texel cells: dark shield, rims,
    # rune, flash, aura, halo), the glint frames, the rays, the Weakened Soul swipe rim, the lit shield stretched for a
    # StatusBar, the Prayer of Mending atlas (beads, hearts, glow) and the heart's cooldown shade (full colour).
    "priest_shield": {
        "priest_shield": (512, 512), "priest_shield_glint": (512, 256), "priest_shield_rays": (256, 256),
        "priest_shield_ws": (128, 128), "priest_shield_lit": (128, 128), "priest_mending": (256, 256),
        "priest_heart_cd": (32, 32),
        # the right slot's medallions: 6 x 3 cells of 80 texels (a 40 sprite px box) in a 512 x 256 canvas
        "priest_medallion": (512, 256),
    },
    # generate_mage_frost.py: the Mage Gunsight module's Frost Nova snowflake (an atlas of 128 texel cells: flake looks, haze,
    # ice crust looks, nova rings), the glint frames, the cooling flake stretched for a StatusBar, the Frozen crust swipe and
    # the Fingers of Frost crystals.
    "mage_frost": {
        "mage_frost": (512, 512), "mage_frost_glint": (512, 256), "mage_flake_mid": (128, 128),
        "mage_crust_swipe": (128, 128), "mage_fingers": (64, 64),
    },
    # generate_mage_mark.py: the shared Ice Lance / Fire Blast marks: the ice spike (ready, dark, flash) and its cooling look
    # stretched for a StatusBar, the fireball comet (a ready loop, dark, flash) and its cooling look stretched likewise.
    "mage_mark": {
        "mage_spike": (256, 128), "mage_spike_mid": (128, 64), "mage_comet": (512, 512), "mage_comet_mid": (256, 64),
    },
    # generate_mage_arcane.py: the Arcane sigil (dark ring, the Eye in three looks, lid glows, Clearcasting spark), the four
    # stack gems with their pop rings, the lit 18 s ring as a swipe and its amber twin.
    "mage_arcane": {
        "mage_arcane": (512, 256), "mage_arcane_gems": (256, 256), "mage_arcane_ring": (128, 128),
        "mage_arcane_ring_low": (128, 128),
    },
    # generate_mage_fire.py: the Fire flame tongue (6 stack counts of 12 frames), the dark ring, the Kaun rune and rim masks,
    # the stack embers, the lit 30 s ring as a swipe and its amber twin.
    "mage_fire": {
        "mage_fire_flame": (1024, 512), "mage_fire": (512, 256), "mage_fire_ring": (128, 128),
        "mage_fire_ring_low": (128, 128),
    },
    # generate_mage_ward.py: the ward: the Ice Barrier shell looks and the Mana Shield mist (atlases of 128 texel cells), the
    # glyph masks, the pink buff ring swipe and the three StatusBar pictures (lit shell, cooling shell, dense mist).
    "mage_ward": {
        "mage_ward": (512, 512), "mage_ward_mist": (512, 512), "mage_ward_glyph": (32, 32), "mage_ward_buff": (128, 128),
        "mage_ice_lit": (64, 128), "mage_ice_cd": (128, 128), "mage_mist_dense": (128, 128),
    },
    # generate_nova_disc.py: the Shaman Gunsight Fire Nova flame disc (2026-11-08 Nova tracker, form A), the twin of the rune disc in
    # fire: the disc atlas (4 x 4 cells of 64 texels: plate, masks, rims, flame looks, flicker overlays, two halos), the engine's
    # rim ring and its mirror (a 32 px cell), and the charged flame that a vertical StatusBar crops (16 x 16 px at two texels a px).
    "nova_disc": {
        "nova_disc": (256, 256),
        "nova_disc_rim": (64, 64),
        "nova_disc_rim_mirror": (64, 64),
        "nova_flame_lit": (32, 32),
    },
    # generate_shaman_disc.py: the Shaman Gunsight shock tracker (2026-11-07 polish): the rune disc atlas (4 x 4 cells of 64 texels),
    # its stepped halos (two 128 texel cells), the engine's rim ring and its mirror (a 32 px cell), and the charged bolt that a
    # vertical StatusBar crops (16 x 32 px at two texels a px).
    "shaman_disc": {
        "shaman_disc": (256, 256),
        "shaman_disc_halo": (256, 128),
        "shaman_disc_rim": (64, 64),
        "shaman_disc_rim_mirror": (64, 64),
        "shaman_bolt_lit": (32, 64),
    },
    # generate_hunter_scope.py: the Hunter Gunsight range scope (2026-11-07): the zone bands and ring lines (4 x 4 cells of 128 texels),
    # the rim flashes and the divider (3 x 3 cells of 160 texels), and the sprites (the skull, the brackets, the quiver and the two
    # trap slot icons; 4 x 8 cells of 64 texels).
    "hunter_scope": {
        "hunter_zones": (512, 512),
        "hunter_rings": (512, 512),
        "hunter_sprites": (256, 512),
    },
    # generate_hunter_traps.py: the Hunter Gunsight trap piece: the open and shut jaws and the two slot bars (4 x 4 cells of 128 x 64
    # texels) and the lit shut jaws a vertical StatusBar crops (32 x 16 px at two texels a px).
    "hunter_traps": {
        "hunter_trap": (512, 256),
        "hunter_trap_lit": (64, 32),
    },
    # generate_rogue_fan.py: the Rogue Gunsight module (2026-11-16): the dagger fan dead, its five lit daggers, the gold overlay and the
    # spend flash (each 128 x 64 sprite px at two texels a px), the FINISH plaque (64 x 16 px), the cost gem (8 x 8 px) and the atlas of the
    # Slice and Dice blade star turns (128 x 64 px).
    "rogue_fan": {
        "rogue_dead": (256, 128), "rogue_ready": (256, 128), "rogue_flash": (256, 128), "rogue_finish": (128, 32),
        "rogue_gem": (16, 16), "rogue_atlas": (256, 128),
        "rogue_lit_1": (256, 128), "rogue_lit_2": (256, 128), "rogue_lit_3": (256, 128), "rogue_lit_4": (256, 128), "rogue_lit_5": (256, 128),
    },
    # generate_control_checks.py: the shared controls kit's checkbox and radio art (mockups/shared-controls-2026-11-12.html), white
    # alpha shapes tinted in Lua, one texel a screen pixel: the 16 px radio diamond (solid, 1 px edge, 2 px edge), the 6 px node
    # on an 8 canvas, and the checkbox tick on its 16 px box.
    "control_checks": {
        "ctl_diamond_fill": (16, 16),
        "ctl_diamond_ring1": (16, 16),
        "ctl_diamond_ring2": (16, 16),
        "ctl_diamond_node": (8, 8),
        "ctl_tick": (16, 16),
    },
    # generate_control_chevrons.py: the shared controls kit's marching chevron strips (white alpha shapes, one texel a screen pixel,
    # one 8 px period per tile): the slider's 8 high strip, the selected tab's 4 high strip and the switch slug's 3 high strip
    # (the art in the top 3 rows of a 4 row canvas).
    "control_chevrons": {"ctl_chevron_h8": (8, 8), "ctl_chevron_h4": (8, 4), "ctl_chevron_h3": (8, 4)},
    # generate_control_glyphs.py: the shared controls kit's field and dropdown glyphs, 16 x 16 white alpha shapes on the mockup's
    # glyph canvas: the edit box's prompt chevron, the search lens, the clear cross, the radar lens, its sweep arm and the
    # dropdown chevron.
    "control_glyphs": {
        "ctl_prompt": (16, 16), "ctl_lens": (16, 16), "ctl_cross": (16, 16), "ctl_radar": (16, 16), "ctl_radar_arm": (16, 16),
        "ctl_chev": (16, 16),
    },
    # generate_gossip_glyphs.py: the NPC dialog's sixteen row glyphs (bubble, bag, book, house, plane, the gold ! and ?, coin, vault,
    # sword, shield, cross, gavel, scroll, hanger, hammer) as one atlas of 4 x 4 cells of 16 x 16 texels, white alpha shapes tinted in Lua.
    "gossip_glyphs": (64, 64),
    # generate_control_inset.py: the inset's scanline tile (mockups/shared-controls-2026-11-12.html, inset()): a 4 x 4 white alpha tile,
    # one solid row in four, tinted violet at 5 percent in Lua.
    "control_inset": {"ctl_scanline": (4, 4)},
    # generate_control_slot.py: the item slot's art: the locked slot's hazard tape and the epic glint (32 x 32 canvases that
    # cover the 32 x 30 icon area) and the lock glyph (16 x 16).
    "control_slot": {"ctl_hazard": (64, 64), "ctl_glint": (64, 64), "ctl_lock": (16, 16)},
    "control_tab": {"ctl_tab_fill": (32, 32), "ctl_tab_edge": (32, 32), "ctl_tab_diag": (32, 32)},
    "icon_social": (32, 32),
    # generate_icon_stu.py: the minimap STU key's icon A (full colour), a 32 canvas with the 22 texel art box centred.
    "icon_stu": (32, 32),
    "icon_window": {"icon_minimize": (32, 32), "icon_maximize": (32, 32)},
    "mask_minimap": (64, 64),
    # generate_mask_minimap_tl.py: the map face mask with only the top-left corner cut (the body's bottom-right belongs to its last row).
    "mask_minimap_tl": (256, 256),
    # generate_minimap_keys.py: the key row's glyphs, one texel a screen pixel: the search lens and the calendar at 16,
    # the tray toggle's chevron at 8 x 4.
    "minimap_keys": {
        "icon_key_search": (16, 16),
        "icon_key_calendar": (16, 16),
        "icon_key_chevron": (8, 4),
    },
    # 64x32, not the naive 37x32 equilateral-content size -- the canvas is
    # padded out to the next power of two (WoW silently refuses to render a
    # non-power-of-two file texture, same trap generate_grid.py's own
    # docstring documents); the actual 37-texel-wide triangle content is
    # cropped out of that padding at render time via SetTexCoord on the Lua
    # side. See generate_pet_cast_triangle.py's own module docstring.
    "pet_cast_triangle": (64, 32),
    # generate_pet_dock_flare.py: the docked pet panel's flare stroke and halo, two 128 canvases
    # with the piece at the top-left (CLAUDE.md, PetDock.lua).
    "pet_dock_flare": {
        "pet_dock_flare_line": (128, 128),
        "pet_dock_flare_glow": (128, 128),
    },
    # generate_pet_slot_ring.py: sixteen arc segments of the pet slot ring.
    "pet_slot_ring": {f"pet_slot_ring_{i:02d}": (128, 128) for i in range(16)},
    "scanline": (4, 4),
    "scanline_rgb": (4, 4),
    "scroll_rail": (32, 32),
    # generate_shoulder_glow.py: the four pieces of the Paladin shoulder's halo that console_glow_c14
    # cannot draw (top left cut 6, the stair that replaces it, vertex and foot, concave corner), one 64 canvas.
    "shoulder_glow": (64, 64),
    "slice_chrome": {
        "slice_fill": (32, 32),
        "slice_button": (32, 32),
        "slice_border": (32, 32),
        "slice_glow": (32, 32),
    },
    "tab_plate": {"tab_plate": (32, 32), "tab_edge": (32, 32)},
    # generate_led_segments.py: the five second rule tab's LED art, a 64x64 atlas of 16x16 slots (fourteen segments of a
    # 10x12 cell), the same atlas blurred for the glow behind each lit segment, and the 64x32 soft box glow of the gauge
    # segments and the pulse.
    "led_segments": {"led_segments": (64, 64), "led_segment_glow": (64, 64), "led_glow": (64, 32), "led_well": (32, 32)},
    # generate_led_segments_tall.py: the ammo tab's tall LED, the same fourteen segments in an 11x22 cell, a 128x128 atlas of
    # 32x32 slots and the same atlas blurred.
    "led_segments_tall": {"led_segments_tall": (128, 128), "led_segment_glow_tall": (128, 128)},
    "tab_slant": {
        "tab_slant": (32, 32),
        "tab_slant_glow": (32, 32),
        "tab_mid_glow": (32, 32),
        "tab_mid_raster": (32, 32),
        "tab_slant_raster": (32, 32),
    },
}


def _theme_chrome_dims() -> dict[str, tuple[int, int]]:
    """generate_theme_chrome.py writes <theme>__<file> flat under the test override: 22 nine-slice files per full theme."""
    slices = [f"slice_cut2_{kind}{suffix}" for kind in ("border", "button", "fill", "glow", "outline")
              for suffix in ("", "_c2", "_c3", "_c4")]
    slices.remove("slice_cut2_border")     # the border set is c2, c3, c4 and c6
    slices.append("slice_cut2_border_c6")
    slices += ["slice_cut2_erase_c4", "slice_cut2_erase_c6"]
    cast = {"cast_chevron_fill": (64, 64), "cast_chevron_outline": (64, 64), "cast_chevron_glow": (128, 128),
            "cast_chevron_burst": (128, 128), "cast_chevron_strip": (32, 16)}
    out: dict[str, tuple[int, int]] = {}
    # runestone is Viking's second colourway: the same stair chrome under its own folder (its own red rune floor);
    # minisq is the square Minimalist, the full set (the cut Minimalist, mini, bakes only the key face and the cast bar)
    for theme in ("viking", "runestone", "ice", "fire", "minisq"):
        out.update({f"{theme}__{name}": (32, 32) for name in slices})
        out.update({f"{theme}__{name}": dims for name, dims in cast.items()})
    out.update({f"classic__{name}": (32, 32) for name in slices})     # the full set; its corners are baked in the slices
    out.update({f"classic__{name}": dims for name, dims in cast.items()})
    for theme in ("keep", "tome"):        # square and scooped corners: the full set
        out.update({f"{theme}__{name}": (32, 32) for name in slices})
        out.update({f"{theme}__{name}": dims for name, dims in cast.items()})
    out.update({f"mini__{name}": dims for name, dims in cast.items()})
    # neon25 / neon50 / neon75: the steps of Synthwave's Neon slider, a key face between Synthwave's and Shades'
    for theme in ("shades", "mini", "neon25", "neon50", "neon75"):
        out.update({f"{theme}__slice_cut2_button{suffix}": (32, 32) for suffix in ("", "_c2", "_c3", "_c4")})
    for stair in ("viking", "runestone", "ice", "tome"):
        for c in (2, 3, 4, 6):
            for kind in ("fill_cut", "anti_cut", "anti_cut_br"):
                out[f"{stair}__{kind}_c{c}"] = (16, 16)
            out[f"{stair}__border_cut_c{c}_t1"] = (16, 16)
        out[f"{stair}__border_cut_c6_t2"] = (16, 16)
        out[f"{stair}__glow_corner_cut"] = (32, 32)
    out.update({"viking__bar_fill": (8, 16), "runestone__bar_fill": (8, 16), "classic__bar_fill": (8, 16), "keep__bar_fill": (8, 16), "tome__bar_fill": (8, 16),
                "ice__bar_fill": (16, 16),
                "fire__bar_fill": (64, 16)})
    return out


EXPECTED_DIMS["theme_chrome"] = _theme_chrome_dims()


def _theme_materials_dims() -> dict[str, tuple[int, int]]:
    """generate_theme_materials.py writes <theme>__<file>: the baked pieces Core/ThemeMaterials.lua draws, one set per theme."""
    fire = {"m_heat": (8, 64), "m_char": (128, 128), "m_cracks_l": (256, 64), "m_cracks_m": (256, 64),
            "m_cracks_s": (128, 32), "m_glint": (16, 16), "m_ember": (32, 16)}
    ice = {"m_mist": (16, 16), "m_rail": (2, 1), "m_icicle_l": (128, 32), "m_icicle_m": (128, 32),
           "m_icicle_s": (128, 16), "m_hagalaz": (8, 8), "m_snow": (16, 8)}
    viking = {"m_bracket": (16, 16), "m_bracket_hi": (16, 16), "m_frame2": (32, 32), "m_corner": (32, 32),
              "m_corner_hi": (32, 32), "m_key_corner": (32, 32), "m_key_corner_hi": (32, 32), "m_runes": (512, 16),
              "m_runes_cut": (512, 16), "m_runes_glow_a": (512, 16), "m_runes_glow_b": (512, 16),
              "m_runes_glow_c": (512, 16), "m_diag": (64, 64),
              "cell_slant": (32, 32), "deck_key_slant_outline": (32, 32), "mask_minimap_tl": (256, 256)}
    classic = {"m_frame2": (32, 32), "m_corner": (32, 32), "m_corner_hi": (32, 32), "m_key_corner": (32, 32),
               "m_slant_line": (64, 64), "m_slant_hi": (64, 64), "m_slant_edge": (64, 64), "m_speckle": (128, 128),
               "m_button": (32, 64), "m_button_s": (16, 32), "cell_slant": (32, 32), "deck_key_slant_outline": (32, 32), "mask_minimap_tl": (256, 256)}
    keep = {name: dims for name, dims in classic.items() if name != "mask_minimap_tl"}     # its minimap is square
    sets = {"classic": classic, "keep": keep, "tome": classic, "fire": fire, "ice": ice, "viking": viking, "runestone": {**viking, "m_speckle": (64, 64)},
            "mini": {"m_diag": (64, 64)}, "minisq": {"m_diag": (64, 64)}, "shades": {"console_tab_foot": (128, 128)},
            "neon25": {"console_tab_foot": (128, 128)}, "neon50": {"console_tab_foot": (128, 128)},
            "neon75": {"console_tab_foot": (128, 128)}}
    return {f"{theme}__{name}": dims for theme, files in sets.items() for name, dims in files.items()}


EXPECTED_DIMS["theme_materials"] = _theme_materials_dims()



def _is_power_of_two(n: int) -> bool:
    return n > 0 and (n & (n - 1)) == 0


def _generator_needs_numpy(generator_path: Path) -> bool:
    """True if this generator's source imports numpy.

    generate_grid.py is currently the only generator with a numpy dependency
    (see its own docstring), but this check is deliberately generic rather
    than hardcoded to that filename, so a future numpy-dependent generator
    gets the same clean skip instead of a raw traceback when numpy is
    missing from the environment.
    """
    return "import numpy" in generator_path.read_text(encoding="utf-8")


def _run_generator(generator_path: Path, work_dir: Path) -> None:
    """Copy a generator script into an isolated directory and run it there.

    The output override keeps generated files away from committed runtime assets.
    """
    script_copy = work_dir / generator_path.name
    shutil.copyfile(generator_path, script_copy)
    result = subprocess.run(
        [sys.executable, script_copy.name],
        cwd=work_dir,
        env={**os.environ, "FS_ASSET_OUTPUT_DIR": str(work_dir), "FS_ASSET_INPUT_DIR": str(MEDIA_DIR),
             # the Warrior power-up generator loads its generated pixel art (the copy has no art folder beside it)
             "FS_WARRIOR_ART_DIR": str(GENERATOR_DIR / "warrior_powerups_art"),
             # the Druid Clearcasting generator imports the Warrior one and loads its head frames
             "FS_ASSETS_DIR": str(GENERATOR_DIR), "FS_DRUID_CC_ART_DIR": str(GENERATOR_DIR / "druid_cc_art")},
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, (
        f"{generator_path.name} exited {result.returncode}\n"
        f"--- stdout ---\n{result.stdout}\n--- stderr ---\n{result.stderr}"
    )


@pytest.mark.parametrize("generator_path", GENERATOR_PATHS, ids=lambda p: p.stem)
def test_generator_writes_valid_tga(generator_path: Path, tmp_path: Path) -> None:
    stem = generator_path.stem.removeprefix("generate_")
    assert stem in EXPECTED_DIMS, (
        f"no hardcoded oracle entry for new generator '{stem}'; add one to "
        "EXPECTED_DIMS instead of trusting the module's own constants"
    )
    dims_entry = EXPECTED_DIMS[stem]
    expected_outputs = dims_entry if isinstance(dims_entry, dict) else {stem: dims_entry}

    if _generator_needs_numpy(generator_path) and importlib.util.find_spec("numpy") is None:
        pytest.skip(f"numpy not installed; {generator_path.name} needs it")

    _run_generator(generator_path, tmp_path)

    actual_stems = {p.stem for p in tmp_path.glob("*.tga")}
    expected_stems = set(expected_outputs)
    assert actual_stems == expected_stems, (
        f"{generator_path.name} wrote a different .tga file set than expected "
        f"-- unexpected: {sorted(actual_stems - expected_stems)}, "
        f"missing: {sorted(expected_stems - actual_stems)}"
    )

    for output_stem, (expected_width, expected_height) in expected_outputs.items():
        out_path = tmp_path / f"{output_stem}.tga"
        assert out_path.exists(), (
            f"{generator_path.name} did not write {output_stem}.tga "
            f"(wrote: {sorted(p.name for p in tmp_path.glob('*.tga'))})"
        )
        data = out_path.read_bytes()

        assert data[2] == 2, f"{output_stem}.tga byte[2] must be 2 (uncompressed truecolor)"

        width, height = struct.unpack_from("<HH", data, 12)

        # WoW silently refuses to render a file texture whose dimensions
        # aren't powers of two -- generate_grid.py's own docstring documents
        # exactly this trap (a 2048x146 first attempt drew nothing in game).
        assert _is_power_of_two(width) and _is_power_of_two(height), (
            f"{output_stem}.tga is {width}x{height}: WoW will silently fail "
            "to render a non-power-of-two texture"
        )

        assert (width, height) == (expected_width, expected_height), (
            f"{generator_path.name}'s actual written {output_stem}.tga "
            f"({width}x{height}) has drifted from the expected "
            f"({expected_width}x{expected_height})"
        )

        assert data[16] == 32, f"{output_stem}.tga byte[16] must be 32 bits per pixel"
        assert data[17] == 0x28, (
            f"{output_stem}.tga byte[17] must be 0x28 (top-left origin, 8 alpha bits)"
        )

        pixel_payload = data[TGA_HEADER_SIZE:]
        expected_payload_len = expected_width * expected_height * 4
        assert len(pixel_payload) == expected_payload_len
        assert len(data) == TGA_HEADER_SIZE + expected_payload_len


# ---------------------------------------------------------------------------
# generate_cut_corner_outline.py: corner sets
#
# The generator draws a chamfered plate. The four-corner pair
# (slice_cut_outline / slice_cut_fill) is committed and consumed by BagBar, so
# it must not change when the two-corner set (TL + BR cut, TR + BL square) is
# added. The geometry below is hardcoded here, not read from the generator:
# 32px nine-slice textures, 64px mask, chamfer 6 texels (Theme.SLICE_CUT_MARGIN)
# and a 4 texel glow pad (Theme.SLICE_GLOW_PAD).
# ---------------------------------------------------------------------------

CUT_GENERATOR = GENERATOR_DIR / "generate_cut_corner_outline.py"
CUT_SIZE = 32
GLOW_PAD = 4


@pytest.fixture(scope="module")
def cut_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("cut_corner")
    _run_generator(CUT_GENERATOR, work)
    return work


def _alpha_at(path: Path, x: int, y: int) -> int:
    data = path.read_bytes()
    width, _ = struct.unpack_from("<HH", data, 12)
    return data[TGA_HEADER_SIZE + (y * width + x) * 4 + 3]


@pytest.mark.parametrize("name", ["slice_cut_outline", "slice_cut_fill"])
def test_four_corner_outputs_unchanged(cut_outputs: Path, name: str) -> None:
    regenerated = (cut_outputs / f"{name}.tga").read_bytes()
    assert regenerated == (MEDIA_DIR / f"{name}.tga").read_bytes()


def test_four_corner_fill_still_cuts_all_four_corners(cut_outputs: Path) -> None:
    last = CUT_SIZE - 1
    fill = cut_outputs / "slice_cut_fill.tga"
    for x, y in ((0, 0), (last, 0), (0, last), (last, last)):
        assert _alpha_at(fill, x, y) == 0, (x, y)


@pytest.mark.parametrize("name", ["slice_cut2_fill", "slice_cut2_button"])
def test_cut2_fill_cuts_top_left_and_bottom_right_only(cut_outputs: Path, name: str) -> None:
    last = CUT_SIZE - 1
    path = cut_outputs / f"{name}.tga"
    assert _alpha_at(path, 0, 0) == 0, "top-left must be cut"
    assert _alpha_at(path, last, last) == 0, "bottom-right must be cut"
    assert _alpha_at(path, last, 0) == 255, "top-right must stay square"
    assert _alpha_at(path, 0, last) == 255, "bottom-left must stay square"
    assert _alpha_at(path, CUT_SIZE // 2, CUT_SIZE // 2) == 255


def test_cut2_outline_cuts_top_left_and_bottom_right_only(cut_outputs: Path) -> None:
    last = CUT_SIZE - 1
    path = cut_outputs / "slice_cut2_outline.tga"
    assert _alpha_at(path, 0, 0) == 0
    assert _alpha_at(path, last, last) == 0
    # The square corners carry the stroke right to the corner pixel.
    assert _alpha_at(path, last, 0) == 255
    assert _alpha_at(path, 0, last) == 255
    # Hollow interior, solid stroke along the straight runs.
    assert _alpha_at(path, CUT_SIZE // 2, CUT_SIZE // 2) == 0
    assert _alpha_at(path, CUT_SIZE // 2, 0) == 255


def test_cut2_outline_stroke_is_unbroken_along_the_cut(cut_outputs: Path) -> None:
    # Walk the top-left diagonal: every anti-diagonal of the corner slice
    # (x + y == d) must hold some stroke, or the chamfer reads as a gap.
    path = cut_outputs / "slice_cut2_outline.tga"
    for d in range(6, 9):
        assert max(_alpha_at(path, x, d - x) for x in range(d + 1)) > 128, d


def test_mask_cut2_square_cuts_top_left_and_bottom_right_only(cut_outputs: Path) -> None:
    path = cut_outputs / "mask_cut2_square.tga"
    data = path.read_bytes()
    blue = set(data[TGA_HEADER_SIZE + i] for i in range(0, 64 * 64 * 4, 4))
    assert blue == {255}, "RGB must be white"
    last = 63
    assert _alpha_at(path, 0, 0) == 0
    assert _alpha_at(path, last, last) == 0
    assert _alpha_at(path, last, 0) == 255
    assert _alpha_at(path, 0, last) == 255
    assert _alpha_at(path, 32, 32) == 255


def test_glow_cut2_follows_the_chamfer_on_top_left_and_bottom_right(cut_outputs: Path) -> None:
    path = cut_outputs / "slice_cut2_glow.tga"
    last = CUT_SIZE - 1
    near = GLOW_PAD + 2
    # Where a square corner would have been, the cut leaves a lit gap at TL/BR...
    assert _alpha_at(path, near, near) > 128
    assert _alpha_at(path, last - near, last - near) > 128
    # ...while the square TR/BL corners are inside the shape, hence hollow.
    assert _alpha_at(path, last - near, near) == 0
    assert _alpha_at(path, near, last - near) == 0
    # Hollow inside, near dark at the texture edge, lit just outside a straight run.
    assert _alpha_at(path, CUT_SIZE // 2, CUT_SIZE // 2) == 0
    assert _alpha_at(path, CUT_SIZE // 2, 0) < 16
    assert _alpha_at(path, CUT_SIZE // 2, GLOW_PAD - 1) > 128


# ---------------------------------------------------------------------------
# generate_cast_chevron.py: cast bar chevron textures
#
# Geometry is hardcoded here, not read from the generator: the chevron fills a
# 64x64 box (45 degree arms, notch at the vertical middle), the glow and burst
# canvases are 128x128 with that box centred (32 texel pad), and the strip is a
# 32x16 tile holding 2 chevrons at a 16 texel pitch. Prototype:
# the design mockup (segsChev).
# ---------------------------------------------------------------------------

CHEVRON_GENERATOR = GENERATOR_DIR / "generate_cast_chevron.py"
CHEVRON_BOX = 64
CHEVRON_PAD = 32
STRIP_W = 32
STRIP_PITCH = 16


@pytest.fixture(scope="module")
def chevron_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("cast_chevron")
    _run_generator(CHEVRON_GENERATOR, work)
    return work


def test_chevron_fill_has_white_rgb_solid_tip_and_open_notch(chevron_outputs: Path) -> None:
    path = chevron_outputs / "cast_chevron_fill.tga"
    data = path.read_bytes()
    blue = set(data[TGA_HEADER_SIZE + i] for i in range(0, CHEVRON_BOX * CHEVRON_BOX * 4, 4))
    assert blue == {255}
    mid = CHEVRON_BOX // 2
    assert _alpha_at(path, CHEVRON_BOX - 4, mid) == 255, "tip must be opaque"
    assert _alpha_at(path, 8, mid) == 0, "notch must be transparent"
    assert _alpha_at(path, 8, 2) == 255, "top arm must be solid"
    assert _alpha_at(path, 0, mid) == 0, "left edge at mid height is the notch"


def test_chevron_outline_is_hollow_inside_with_stroke_on_the_tip(chevron_outputs: Path) -> None:
    path = chevron_outputs / "cast_chevron_outline.tga"
    mid = CHEVRON_BOX // 2
    assert _alpha_at(path, CHEVRON_BOX - 4, mid) == 255, "stroke must carry to the tip"
    assert _alpha_at(path, 48, mid) == 0, "interior must be hollow"
    assert _alpha_at(path, 8, mid) == 0, "notch must be transparent"


@pytest.mark.parametrize("name", ["cast_chevron_glow", "cast_chevron_burst"])
def test_chevron_glow_canvases_reach_past_the_chevron_box(chevron_outputs: Path, name: str) -> None:
    path = chevron_outputs / f"{name}.tga"
    mid = CHEVRON_BOX  # centre of the 128 canvas
    # Soft halo lit outside the box (a plain outline texture has nothing there)
    # and fading out before the canvas edge.
    assert _alpha_at(path, CHEVRON_PAD + 16, CHEVRON_PAD - 4) > 0, "lit just above the top arm"
    assert _alpha_at(path, 0, mid) < 8
    assert _alpha_at(path, mid, 0) < 8


def test_chevron_burst_is_solid_in_the_chevron_and_glow_is_not(chevron_outputs: Path) -> None:
    mid = CHEVRON_BOX
    solid_px = (CHEVRON_PAD + CHEVRON_BOX - 8, mid)
    assert _alpha_at(chevron_outputs / "cast_chevron_burst.tga", *solid_px) == 255
    assert _alpha_at(chevron_outputs / "cast_chevron_glow.tga", *solid_px) < 255


def test_chevron_strip_tiles_seamlessly(chevron_outputs: Path) -> None:
    path = chevron_outputs / "cast_chevron_strip.tga"
    data = path.read_bytes()
    w, h = struct.unpack_from("<HH", data, 12)
    assert (w, h) == (STRIP_W, 16)

    def column(x: int) -> bytes:
        return b"".join(
            data[TGA_HEADER_SIZE + (y * w + x) * 4:TGA_HEADER_SIZE + (y * w + x) * 4 + 4]
            for y in range(h)
        )

    # Two chevrons per tile: the pattern repeats every STRIP_PITCH columns, so
    # the column after the last (the first of the next tile) is the one that
    # follows column STRIP_PITCH - 1 inside the tile.
    for x in range(w):
        assert column(x) == column((x + STRIP_PITCH) % w), x
    assert column(0) == column(STRIP_PITCH)
    assert column(w - 1) == column(STRIP_PITCH - 1)
    assert any(data[TGA_HEADER_SIZE + i + 3] == 0 for i in range(0, w * h * 4, 4)), "needs gaps"
    assert any(data[TGA_HEADER_SIZE + i + 3] == 255 for i in range(0, w * h * 4, 4)), "needs shape"

# ---------------------------------------------------------------------------
# generate_cut_pieces.py: cut-corner (chamfer) pieces and nine-slice sets
#
# Everything below is hardcoded from the design, not read from the generator.
# Composed pieces: 16x16 canvas, the c x c piece sits top-left at native texels
# (callers SetTexCoord(0, c/16, 0, c/16)), and the canvas keeps going as the
# plate it is a corner of, so bilinear filtering at the region edge samples the
# straight run rather than a transparent border. Nine-slice sets: 32x32, slice
# margin == the baked chamfer (glow: GLOW_PAD + chamfer).
# ---------------------------------------------------------------------------

PIECES_GENERATOR = GENERATOR_DIR / "generate_cut_pieces.py"
PIECE_N = 16
SLICE_N = 32
CHAMFERS = (2, 3, 4, 6)
EXTRA_CHAMFERS = (2, 3, 4)
ANTI_INSET = 2.0 - 2 ** 0.5   # leg = c - ANTI_INSET at inset 1 (c - 0.586)


@pytest.fixture(scope="module")
def piece_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("cut_pieces")
    _run_generator(PIECES_GENERATOR, work)
    return work


def _tri_area(s: float) -> float:
    """Area of {u + v < s} inside the unit square."""
    if s <= 0:
        return 0.0
    if s <= 1:
        return s * s / 2
    if s <= 2:
        return 1 - (2 - s) ** 2 / 2
    return 1.0


def _alpha_grid(path: Path) -> list[list[int]]:
    data = path.read_bytes()
    width, height = struct.unpack_from("<HH", data, 12)
    return [
        [data[TGA_HEADER_SIZE + (y * width + x) * 4 + 3] for x in range(width)]
        for y in range(height)
    ]


@pytest.mark.parametrize("c", CHAMFERS)
def test_fill_cut_is_the_triangle_x_plus_y_at_least_c(piece_outputs: Path, c: int) -> None:
    grid = _alpha_grid(piece_outputs / f"fill_cut_c{c}.tga")
    for y in range(PIECE_N):
        for x in range(PIECE_N):
            expected = 255 * (1 - _tri_area(c - x - y))
            assert abs(grid[y][x] - expected) <= 4, (c, x, y, grid[y][x], expected)
    # Spot the contract in plain numbers: solid at x+y>=c, clear well outside.
    assert grid[0][c] == 255 and grid[c][0] == 255
    assert grid[0][0] == 0


@pytest.mark.parametrize("c", CHAMFERS)
def test_anti_cut_is_the_erase_triangle_with_the_fractional_leg(
    piece_outputs: Path, c: int
) -> None:
    leg = c - ANTI_INSET
    grid = _alpha_grid(piece_outputs / f"anti_cut_c{c}.tga")
    for y in range(PIECE_N):
        for x in range(PIECE_N):
            expected = 255 * _tri_area(leg - x - y)
            assert abs(grid[y][x] - expected) <= 4, (c, x, y, grid[y][x], expected)
    assert grid[0][0] > 200, "the very corner is erased"
    assert grid[0][c] == 0 and grid[c - 1][1] == 0, "x+y>=c is untouched"
    # The leg is fractional: the c-1 anti-diagonal is a partial sliver, not 0 or 255.
    assert 0 < grid[0][c - 1] < 64


@pytest.mark.parametrize("c", CHAMFERS)
def test_anti_cut_is_the_complement_of_fill_cut_inside_the_inset(
    piece_outputs: Path, c: int
) -> None:
    fill = _alpha_grid(piece_outputs / f"fill_cut_c{c}.tga")
    anti = _alpha_grid(piece_outputs / f"anti_cut_c{c}.tga")
    for y in range(PIECE_N):
        for x in range(PIECE_N):
            if x + y + 2 <= c - ANTI_INSET:
                assert anti[y][x] == 255 and fill[y][x] == 0


BORDER_PIECES = [(c, 1) for c in CHAMFERS] + [(6, 2)]


@pytest.mark.parametrize("c,t", BORDER_PIECES)
def test_border_cut_diagonal_stroke_is_unbroken_and_as_wide_as_the_straight_run(
        piece_outputs: Path, c: int, t: int) -> None:
    grid = _alpha_grid(piece_outputs / f"border_cut_c{c}_t{t}.tga")
    # Every anti-diagonal across the stroke band holds stroke (no gap in the cut).
    for d in range(c, c + t + 1):
        along = [grid[d - x][x] for x in range(0, d + 1) if d - x < PIECE_N]
        assert max(along) > 128, (c, t, d)
    # Nothing outside the cut, hollow inside, straight strokes carry to the canvas edge.
    for d in range(0, c - 1):
        assert all(grid[d - x][x] == 0 for x in range(d + 1)), (c, t, d)
    assert grid[PIECE_N - 1][PIECE_N - 1] == 0
    assert all(grid[y][PIECE_N - 1] == 255 for y in range(0, t))      # top run
    assert all(grid[PIECE_N - 1][x] == 255 for x in range(0, t))      # left run
    # Same width on the diagonal as on the straight runs: a column that only crosses
    # the diagonal holds t*sqrt(2) texels of stroke (vertical extent of a 45 degree band).
    for x in range(math.ceil(t * 2 ** 0.5), c - 1):
        total = sum(grid[y][x] for y in range(PIECE_N)) / 255
        assert abs(total - t * 2 ** 0.5) < 0.15, (c, t, x, total)
    # The cut must not bleed into the run it hands over to: past the chamfer the
    # stroke is exactly t texels (rails start at c, so a leak would double-line).
    for x in range(c, PIECE_N):
        assert all(grid[y][x] == 0 for y in range(t, PIECE_N)), (c, t, x)
        assert grid[t - 1][x] == 255


@pytest.mark.parametrize("c", EXTRA_CHAMFERS)
def test_cut2_extra_sets_cut_top_left_and_bottom_right_only(piece_outputs: Path, c: int) -> None:
    last = SLICE_N - 1
    for kind in ("fill", "button"):
        grid = _alpha_grid(piece_outputs / f"slice_cut2_{kind}_c{c}.tga")
        assert (grid[0][0], grid[last][last]) == (0, 0), (kind, c)
        assert (grid[0][last], grid[last][0]) == (255, 255), (kind, c)
        assert grid[16][16] == 255
    outline = _alpha_grid(piece_outputs / f"slice_cut2_outline_c{c}.tga")
    assert (outline[0][0], outline[last][last]) == (0, 0)
    assert (outline[0][last], outline[last][0]) == (255, 255)
    assert outline[16][16] == 0 and outline[0][16] == 255
    for d in range(c, c + 2):
        assert max(outline[d - x][x] for x in range(d + 1)) > 128, (c, d)
    # TL + BR cut means the shape is symmetric under transpose.
    for kind in ("fill", "outline", "button", "glow"):
        grid = _alpha_grid(piece_outputs / f"slice_cut2_{kind}_c{c}.tga")
        assert all(
            grid[y][x] == grid[x][y] for y in range(SLICE_N) for x in range(SLICE_N)
        ), (kind, c)
    glow = _alpha_grid(piece_outputs / f"slice_cut2_glow_c{c}.tga")
    near = GLOW_PAD + 1
    assert glow[16][16] == 0, "hollow inside"
    # The last diagonal texel whose centre is outside the cut (cut line u + v = 2 * GLOW_PAD + c).
    k = math.ceil((2 * GLOW_PAD - 1 + c) / 2) - 1
    assert glow[k][k] > 64, "lit where the cut leaves a gap"
    assert (
        glow[near][last - near] == 0 and glow[last - near][near] == 0
    ), "square corners stay hollow"


def _assert_nine_slice_uniform(grid: list[list[int]], margin: int, label: str) -> None:
    """The stretched slices (edges, centre) must be constant along their stretch
    direction, or the nine-slice smears a corner artefact across the whole edge."""
    lo, hi = margin, SLICE_N - margin
    for y in range(SLICE_N):
        row = grid[y]
        if y < lo or y >= hi:
            assert len({row[x] for x in range(lo, hi)}) == 1, (label, "horizontal slice", y)
    for x in range(SLICE_N):
        if x < lo or x >= hi:
            assert len({grid[y][x] for y in range(lo, hi)}) == 1, (label, "vertical slice", x)


@pytest.mark.parametrize("c", CHAMFERS)
def test_cut2_border_is_a_two_corner_unit_stroke(piece_outputs: Path, c: int) -> None:
    last = SLICE_N - 1
    border = _alpha_grid(piece_outputs / f"slice_cut2_border_c{c}.tga")
    assert (border[0][0], border[last][last]) == (0, 0), "TL and BR are cut"
    assert (border[0][last], border[last][0]) == (255, 255), "TR and BL stay square"
    assert border[16][16] == 0 and border[0][16] == 255 and border[16][0] == 255
    assert all(border[y][x] == border[x][y] for y in range(SLICE_N) for x in range(SLICE_N))
    for d in range(c, c + 2):
        assert max(border[d - x][x] for x in range(d + 1)) > 128, (c, d)
    # 1.0 stroke on the straight runs, nothing leaking inward past the chamfer.
    assert all(border[1][x] == 0 for x in range(c, SLICE_N - 1)), c
    assert all(border[0][x] == 255 for x in range(c, SLICE_N))
    _assert_nine_slice_uniform(border, c, "border")


@pytest.mark.parametrize("c", EXTRA_CHAMFERS)
def test_cut2_extra_slice_margins_equal_the_baked_chamfer(piece_outputs: Path, c: int) -> None:
    for kind in ("fill", "button", "outline"):
        _assert_nine_slice_uniform(
            _alpha_grid(piece_outputs / f"slice_cut2_{kind}_c{c}.tga"), c, kind)
    _assert_nine_slice_uniform(
        _alpha_grid(piece_outputs / f"slice_cut2_glow_c{c}.tga"), GLOW_PAD + c, "glow")


# The fill erase for a nine-sliced stroke (slice_cut2_erase_c{4,6}): a nine-slice whose only opaque
# texels are a wedge in each cut corner, drawn over the SAME rect, at the SAME slice margin, as the
# stroke it sits inside (c6: the nameplate's slice_cut2_border_c6 over the plate root; c4: the party
# pet column's slice_cut2_outline_c4 ring over its box). The engine slices both from one rect at one
# margin, so the wedge's hypotenuse stays the same distance from the stroke's diagonal in screen
# pixels at ANY scale; the wedge is baked H = c + 1.25 texels from the corner, 0.164 inside the
# stroke's inner edge (c + sqrt 2). Expected numbers are derived here, not read from the generator.
ERASE_CHAMFERS = (4, 6)
ERASE_RING = {4: "slice_cut2_outline_c4", 6: "slice_cut2_border_c6"}   # the committed stroke per chamfer
ERASE_TOLERANCE = 0.15                      # texels on H
ERASE_MAX_INNER_GAP = 0.2                   # texels; a 1.2 px texel then leaves under 0.25 px


def _wedge_area(h: float, c: int) -> float:
    """Area of x + y < h clipped to the c x c corner slice."""
    return h * h / 2 - max(h - c, 0) ** 2


def _erase_hypotenuse(grid: list[list[int]], corner: str, c: int) -> float:
    """The cut line x + y = H of one corner's wedge, solved from its measured area."""
    area = 0.0
    for y in range(c):
        for x in range(c):
            tx, ty = (x, y) if corner == "tl" else (SLICE_N - 1 - x, SLICE_N - 1 - y)
            area += grid[ty][tx] / 255
    lo, hi = 0.0, 12.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if _wedge_area(mid, c) < area else (lo, mid)
    return (lo + hi) / 2


@pytest.mark.parametrize("c", ERASE_CHAMFERS)
def test_cut2_erase_is_one_wedge_per_cut_corner_and_nothing_else(piece_outputs: Path, c: int) -> None:
    grid = _alpha_grid(piece_outputs / f"slice_cut2_erase_c{c}.tga")
    last = SLICE_N - 1
    assert grid[0][0] == 255 and grid[last][last] == 255, "both cut corners are erased at the tip"
    assert grid[0][last] == 0 and grid[last][0] == 0, "square corners stay clear"
    assert grid[16][16] == 0, "centre is clear"
    # Nothing outside the two corner slices (margin c), so the stretched edges are empty.
    for y in range(SLICE_N):
        for x in range(SLICE_N):
            if not ((x < c and y < c) or (x >= SLICE_N - c and y >= SLICE_N - c)):
                assert grid[y][x] == 0, (x, y)
    # The BR wedge mirrors the TL one.
    assert all(grid[y][x] == grid[last - y][last - x] for y in range(c) for x in range(c))
    _assert_nine_slice_uniform(grid, c, "erase")


@pytest.mark.parametrize("corner", ("tl", "br"))
@pytest.mark.parametrize("c", ERASE_CHAMFERS)
def test_cut2_erase_hypotenuse_is_baked_inside_the_stroke_inner_edge(
    piece_outputs: Path, c: int, corner: str
) -> None:
    h = _erase_hypotenuse(_alpha_grid(piece_outputs / f"slice_cut2_erase_c{c}.tga"), corner, c)
    assert abs(h - (c + 1.25)) <= ERASE_TOLERANCE, (c, corner, round(h, 3))
    # The supported window, stated once: at or past the stroke's outer cut line (nothing of the
    # fill shows outside the violet line) and not past its inner edge (no dark sliver between
    # the stroke and the fill), and close enough to that edge that the gap stays sub-pixel.
    inner = c + 2 ** 0.5
    assert c <= h <= inner, (c, corner, round(h, 3))
    assert inner - h <= ERASE_MAX_INNER_GAP, (c, corner, round(inner - h, 3))


@pytest.mark.parametrize("c", ERASE_CHAMFERS)
def test_cut2_erase_covers_the_committed_stroke_it_sits_inside(piece_outputs: Path, c: int) -> None:
    """Cross-check against the committed ring: every stroked texel of a cut corner whose centre lies
    well inside the stroke band is also erased, so the stroke never sits over an uncovered fill."""
    ring = _alpha_grid(MEDIA_DIR / f"{ERASE_RING[c]}.tga")
    erase = _alpha_grid(piece_outputs / f"slice_cut2_erase_c{c}.tga")
    for y in range(c):
        for x in range(c):
            if ring[y][x] > 0 and x + y + 1 < c + 2 ** 0.5 - 0.5:
                assert erase[y][x] > 0, (c, x, y)


@pytest.mark.parametrize("corner", ("tl", "br"))
def test_c6_erase_hides_the_icon_outside_the_bag_slot_cut(piece_outputs: Path, corner: str) -> None:
    """The bag slot cuts its square icon with slice_cut2_erase_c6 laid over the rect of the slot plate
    (slice_cut2_button) and ring (slice_cut2_outline), the file the ring is sliced from. In each cut corner
    slice every texel the plate does not fully cover is fully erased, so no icon corner shows outside the
    cut, and the ring's stroke body is erased too, so no icon shows between the stroke and the cut."""
    plate = _alpha_grid(MEDIA_DIR / "slice_cut2_button.tga")
    ring = _alpha_grid(MEDIA_DIR / "slice_cut2_outline.tga")
    erase = _alpha_grid(piece_outputs / "slice_cut2_erase_c6.tga")
    for y in range(6):
        for x in range(6):
            tx, ty = (x, y) if corner == "tl" else (SLICE_N - 1 - x, SLICE_N - 1 - y)
            if plate[ty][tx] < 255:
                assert erase[ty][tx] == 255, ("outside the plate", x, y)
            if ring[ty][tx] > 0 and x + y + 1 < 6 + 2 ** 0.5 - 0.5:
                assert erase[ty][tx] > 0, ("under the stroke", x, y)


def test_c6_erase_stays_byte_identical_to_the_committed_file(piece_outputs: Path) -> None:
    """The nameplate's c6 erase must not move when the generator learns a second chamfer."""
    assert (piece_outputs / "slice_cut2_erase_c6.tga").read_bytes() == (
        MEDIA_DIR / "slice_cut2_erase_c6.tga").read_bytes()


def test_c4_fill_slice_corners_equal_the_unit_sized_fill_pieces_at_one_texel_per_unit(
    piece_outputs: Path,
) -> None:
    """The party pet box fill is slice_cut2_fill_c4 at margin 4 instead of flat rects plus
    fill_cut_c4 triangles (AddRoundedFill). At one texel per unit the two must be the same pixels:
    each cut corner cell of the slice equals the 4 x 4 piece (TL as baked, BR flipped both ways),
    and everything else is opaque, as the flat rects are."""
    c = 4
    piece = _alpha_grid(piece_outputs / f"fill_cut_c{c}.tga")
    grid = _alpha_grid(piece_outputs / f"slice_cut2_fill_c{c}.tga")
    last = SLICE_N - 1
    for y in range(c):
        for x in range(c):
            assert grid[y][x] == piece[y][x], ("TL", x, y)
            assert grid[last - y][last - x] == piece[y][x], ("BR", x, y)
    for y in range(SLICE_N):
        for x in range(SLICE_N):
            in_tl = x < c and y < c
            in_br = x >= SLICE_N - c and y >= SLICE_N - c
            if not (in_tl or in_br):
                assert grid[y][x] == 255, (x, y)


@pytest.mark.parametrize("c", CHAMFERS)
def test_anti_cut_br_is_anti_cut_flipped_both_ways(piece_outputs: Path, c: int) -> None:
    """The gated mid-plate wedge: a StatusBar fill shows its file unflipped, so the
    BOTTOM-RIGHT erase triangle is baked into the file instead of sampled with flipped
    texcoords (SetTexCoord on a StatusBar fill is not reliable)."""
    anti = _alpha_grid(piece_outputs / f"anti_cut_c{c}.tga")
    br = _alpha_grid(piece_outputs / f"anti_cut_br_c{c}.tga")
    last = PIECE_N - 1
    for y in range(PIECE_N):
        for x in range(PIECE_N):
            assert abs(br[y][x] - anti[last - y][last - x]) <= 1, (c, x, y)
    assert br[last][last] > 200 and br[0][0] == 0


def test_cut2_button_extra_sizes_bake_the_action_button_gradient(piece_outputs: Path) -> None:
    # Same #241640 -> #160c2b top-to-bottom gradient as slice_cut2_button (c=6).
    for c in EXTRA_CHAMFERS:
        data = (piece_outputs / f"slice_cut2_button_c{c}.tga").read_bytes()

        def rgb(y: int) -> tuple[int, int, int]:
            off = TGA_HEADER_SIZE + (y * SLICE_N + 16) * 4
            return data[off + 2], data[off + 1], data[off]

        assert rgb(0) == (0x24, 0x16, 0x40), c
        assert rgb(SLICE_N - 1) == (0x16, 0x0C, 0x2B), c


def test_glow_corner_cut_halos_the_cut_and_matches_the_straight_strip(piece_outputs: Path) -> None:
    # 6:8 chamfer:glow, baked on a 32 canvas: the panel corner box is 14 display px.
    grid = _alpha_grid(piece_outputs / "glow_corner_cut.tga")
    last = SLICE_N - 1
    assert all(
        grid[y][x] == grid[x][y] for y in range(SLICE_N) for x in range(SLICE_N)
    ), "symmetric"
    assert grid[last][last] == 0, "hollow inside the plate"
    assert grid[0][0] < 8, "faded out at the far corner"
    assert grid[24][24] > 200, "peaks right outside the cut"
    assert grid[24][24] >= grid[20][20] >= grid[16][16] >= grid[10][10], "falls off outward"
    # Where the straight run begins (panel y = 0, box x = c) the strip peaks, so the
    # piece must too, or the halo steps at the join.
    assert grid[18][last] > 235 and grid[last][18] > 235


HUD_GENERATOR = GENERATOR_DIR / "generate_hud_tile.py"


@pytest.fixture(scope="module")
def hud_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("hud_tile")
    _run_generator(HUD_GENERATOR, work)
    return work


def _bgra_at(path: Path, x: int, y: int) -> tuple[int, int, int, int]:
    data = path.read_bytes()
    width, _ = struct.unpack_from("<HH", data, 12)
    off = TGA_HEADER_SIZE + (y * width + x) * 4
    return data[off], data[off + 1], data[off + 2], data[off + 3]


def test_hud_tile_unchanged_and_cut2_twin_shares_its_gradient(hud_outputs: Path) -> None:
    assert (hud_outputs / "hud_tile.tga").read_bytes() == (MEDIA_DIR / "hud_tile.tga").read_bytes()
    generated = (hud_outputs / "hud_tile_cut2.tga").read_bytes()
    assert generated == (MEDIA_DIR / "hud_tile_cut2.tga").read_bytes()
    plain, cut = hud_outputs / "hud_tile.tga", hud_outputs / "hud_tile_cut2.tga"
    last = 63
    assert _bgra_at(cut, 0, 0)[3] == 0 and _bgra_at(cut, last, last)[3] == 0
    assert _bgra_at(cut, last, 0)[3] == 255 and _bgra_at(cut, 0, last)[3] == 255
    assert _bgra_at(cut, 32, 32)[3] == 255
    # RGB is the same 135 degree gradient everywhere the tile is solid.
    for x, y in ((last, 0), (0, last), (32, 32), (40, 12), (12, 40)):
        assert _bgra_at(cut, x, y) == _bgra_at(plain, x, y), (x, y)
    # The chamfer is a fraction of the tile (it is stretched over 24 to 56 px tiles):
    # 6 px on the 36 px tile = 1/6 of it = ~10.7 of 64 texels.
    assert _bgra_at(cut, 10, 0)[3] < 255 and _bgra_at(cut, 12, 0)[3] == 255
    assert _bgra_at(cut, 0, 10)[3] < 255 and _bgra_at(cut, 0, 12)[3] == 255


def test_existing_cut_corner_and_round_textures_are_untouched(tmp_path: Path) -> None:
    # The cut2 set the action bars consume (c=6) is pinned beside the four-corner pair.
    _run_generator(CUT_GENERATOR, tmp_path)
    for name in ("slice_cut2_outline", "slice_cut2_fill", "slice_cut2_button",
                 "slice_cut2_glow", "mask_cut2_square"):
        generated = (tmp_path / f"{name}.tga").read_bytes()
        assert generated == (MEDIA_DIR / f"{name}.tga").read_bytes(), name


def test_committed_cut_pieces_match_the_generator(piece_outputs: Path) -> None:
    # Guards a stale commit: every generated piece is checked in byte for byte.
    for out in sorted(piece_outputs.glob("*.tga")):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


def test_cut_pieces_never_overwrite_a_pre_existing_texture(piece_outputs: Path) -> None:
    protected = {
        "slice_cut_outline", "slice_cut_fill", "slice_cut2_outline", "slice_cut2_fill",
        "slice_cut2_button", "slice_cut2_glow", "mask_cut2_square", "fill_corner",
        "anti_corner", "border_corner", "glow_corner_round", "mask_minimap", "hud_tile",
        "slice_fill", "slice_button", "slice_border", "slice_glow",
    }
    assert not protected & {p.stem for p in piece_outputs.glob("*.tga")}



# ---------------------------------------------------------------------------
# mask_minimap: 64px map-face mask, chamfer 6/250 of the side (about 1.5 texels),
# top-left and bottom-right cut, top-right and bottom-left square.
# ---------------------------------------------------------------------------

MINIMAP_GENERATOR = GENERATOR_DIR / "generate_mask_minimap.py"


def test_mask_minimap_cuts_top_left_and_bottom_right_only(tmp_path: Path) -> None:
    _run_generator(MINIMAP_GENERATOR, tmp_path)
    path = tmp_path / "mask_minimap.tga"
    last = 63
    # The chamfer is only ~1.5 texels, so the corner texel is mostly (not fully) clear.
    assert _alpha_at(path, 0, 0) < 64, "top-left must be cut"
    assert _alpha_at(path, last, last) < 64, "bottom-right must be cut"
    assert _alpha_at(path, last, 0) == 255, "top-right must stay square"
    assert _alpha_at(path, 0, last) == 255, "bottom-left must stay square"
    assert _alpha_at(path, 32, 32) == 255
    for x, y in ((32, 0), (32, last), (0, 32), (last, 32)):
        assert _alpha_at(path, x, y) == 255, (x, y)


# ---------------------------------------------------------------------------
# mask_minimap_tl: the same mask with ONLY the top-left cut (the body's bottom-right is its last row's).
# ---------------------------------------------------------------------------

MINIMAP_TL_GENERATOR = GENERATOR_DIR / "generate_mask_minimap_tl.py"


def test_mask_minimap_tl_cuts_only_the_top_left(tmp_path: Path) -> None:
    _run_generator(MINIMAP_TL_GENERATOR, tmp_path)
    path = tmp_path / "mask_minimap_tl.tga"
    last = 255
    # the cut runs about 7.7 texels down each edge (7.5/250 of 256), so the corner and the texel just inside it are clear
    assert _alpha_at(path, 0, 0) < 64 and _alpha_at(path, 3, 3) < 64, "top-left must be cut"
    for x, y in ((last, last), (last, 0), (0, last), (128, 128), (128, 0), (128, last), (0, 128), (last, 128), (8, 8)):
        assert _alpha_at(path, x, y) == 255, (x, y)
    assert _is_white(path)


# ---------------------------------------------------------------------------
# icon_stu: the STU key's icon A (STU lettering over a tilted triangle), 22 texels of art in a 32 canvas.
# Hardcoded from the mockup's `ic-a` symbol: cyan over pink lettering bands on a violet outlined triangle.
# ---------------------------------------------------------------------------

STU_GENERATOR = GENERATOR_DIR / "generate_icon_stu.py"


def test_icon_stu_is_the_lettering_on_a_triangle_inside_a_clear_margin(tmp_path: Path) -> None:
    _run_generator(STU_GENERATOR, tmp_path)
    grid = _rgba_grid(tmp_path / "icon_stu.tga")
    size = len(grid)
    assert size == 32
    # 5 clear texels on every side: the art box is 22 of the 32.
    for i in range(size):
        for edge in range(5):
            assert grid[edge][i][3] == 0 and grid[size - 1 - edge][i][3] == 0, ("rows", edge, i)
            assert grid[i][edge][3] == 0 and grid[i][size - 1 - edge][3] == 0, ("cols", edge, i)
    inked = [px for row in grid for px in row if px[3] > 200]
    assert 150 <= len(inked) <= 450, "the art is a mass of ink, not a hairline and not a block"

    def is_cyan(px):
        return px[3] > 200 and px[2] > 200 and px[1] > 150 and px[0] < 100

    def is_pink(px):
        return px[3] > 200 and px[0] > 200 and px[1] < 100 and px[2] > 100

    cyan_rows = [y for y in range(size) for px in grid[y] if is_cyan(px)]
    pink_rows = [y for y in range(size) for px in grid[y] if is_pink(px)]
    assert len(cyan_rows) >= 10, "cyan upper band of the lettering"
    assert len(pink_rows) >= 10, "pink lower band of the lettering"
    # The lettering's bands are by height: cyan above pink.
    assert sum(cyan_rows) / len(cyan_rows) < sum(pink_rows) / len(pink_rows)


def test_icon_stu_solid_ink_ends_where_the_key_hangs_it(tmp_path: Path) -> None:
    """Minimap.lua STU_INK_BOTTOM (25 / 32) is the bottom edge of this icon's last solid texel row: the key hangs the canvas
    from that line, so a change to the art that moves it has to move the constant too."""
    _run_generator(STU_GENERATOR, tmp_path)
    grid = _rgba_grid(tmp_path / "icon_stu.tga")
    solid_rows = [y for y, row in enumerate(grid) if any(px[3] > 200 for px in row)]
    assert solid_rows[-1] + 1 == 25, solid_rows
    assert "STU_INK_BOTTOM = 25 / 32" in (REPO / "forever-stuwave" / "Modules/Minimap/Minimap.lua").read_text(encoding="utf-8")


def test_icon_stu_bleeds_colour_into_clear_texels(tmp_path: Path) -> None:
    _run_generator(STU_GENERATOR, tmp_path)
    grid = _rgba_grid(tmp_path / "icon_stu.tga")
    size = len(grid)
    checked = 0
    for y in range(1, size - 1):
        for x in range(1, size - 1):
            if grid[y][x][3] == 0 and any(grid[yy][xx][3] > 0 for yy in (y - 1, y, y + 1) for xx in (x - 1, x, x + 1)):
                assert grid[y][x][:3] != (0, 0, 0), (x, y)
                checked += 1
    assert checked > 10, "the art has a rim of clear texels beside inked ones"


# ---------------------------------------------------------------------------
# minimap_keys: the key row's glyphs: white RGB, shape in alpha, one texel a screen pixel.
# ---------------------------------------------------------------------------

KEYS_GENERATOR = GENERATOR_DIR / "generate_minimap_keys.py"


def test_minimap_key_glyphs_are_white_alpha_shapes(tmp_path: Path) -> None:
    _run_generator(KEYS_GENERATOR, tmp_path)
    for name in ("icon_key_search", "icon_key_calendar", "icon_key_chevron"):
        path = tmp_path / f"{name}.tga"
        assert _is_white(path), name
        assert any(px[3] > 150 for row in _rgba_grid(path) for px in row), name


def test_minimap_key_calendar_is_a_pixel_snapped_frame_with_pegs_and_dates(tmp_path: Path) -> None:
    _run_generator(KEYS_GENERATOR, tmp_path)
    path = tmp_path / "icon_key_calendar.tga"
    # The frame is one crisp texel wide: left column 1, right column 14, top row 3, bottom row 14, the rule on row 6.
    for x, y in ((1, 3), (14, 3), (1, 14), (14, 14), (1, 8), (14, 8), (8, 3), (8, 14), (8, 6)):
        assert _alpha_at(path, x, y) == 255, (x, y)
    # Inside the frame and outside it stay clear; the pegs stand above the frame at columns 4 and 11.
    for x, y in ((0, 8), (15, 8), (8, 4), (8, 5), (3, 8), (13, 12), (8, 2), (0, 0), (15, 15)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    for x, y in ((4, 1), (4, 2), (11, 1), (11, 2), (4, 9), (5, 9), (7, 9), (10, 9), (4, 11), (8, 11)):
        assert _alpha_at(path, x, y) == 255, (x, y)
    assert _alpha_at(path, 6, 9) == 0 and _alpha_at(path, 9, 9) == 0, "a gap between the date dashes"


def test_minimap_key_search_is_a_lens_with_a_handle_on_the_diagonal(tmp_path: Path) -> None:
    _run_generator(KEYS_GENERATOR, tmp_path)
    path = tmp_path / "icon_key_search.tga"
    assert _alpha_at(path, 6, 6) == 0, "the lens is hollow"
    assert _alpha_at(path, 6, 2) > 150 and _alpha_at(path, 2, 6) > 150, "the ring's top and left"
    assert _alpha_at(path, 12, 12) > 100, "the handle runs down and right of the ring"
    assert _alpha_at(path, 14, 2) == 0 and _alpha_at(path, 2, 14) == 0, "the other corners are clear"


def test_minimap_key_chevron_points_down(tmp_path: Path) -> None:
    _run_generator(KEYS_GENERATOR, tmp_path)
    path = tmp_path / "icon_key_chevron.tga"
    top = [_alpha_at(path, x, 0) for x in range(8)]
    bottom = [_alpha_at(path, x, 3) for x in range(8)]
    assert top[0] > 100 and top[7] > 100 and top[3] == 0 and top[4] == 0, "the arms start at the top corners"
    assert bottom[3] > 100 and bottom[4] > 100 and bottom[0] == 0 and bottom[7] == 0, "and meet at the bottom centre"


# ---------------------------------------------------------------------------
# Gunsight HUD textures (the design mockup): vertical cast tape
# chevron, toggle key glyphs and ring arcs, Console chassis chrome.
#
# Every number below is hardcoded from the mockup, never read from a generator.
# ---------------------------------------------------------------------------

def _rgba_grid(path: Path) -> list[list[tuple[int, int, int, int]]]:
    data = path.read_bytes()
    width, height = struct.unpack_from("<HH", data, 12)
    out = []
    for y in range(height):
        row = []
        for x in range(width):
            o = TGA_HEADER_SIZE + (y * width + x) * 4
            row.append((data[o + 2], data[o + 1], data[o], data[o + 3]))
        out.append(row)
    return out


def _is_white(path: Path) -> bool:
    return all(px[:3] == (255, 255, 255) for row in _rgba_grid(path) for px in row)


def _seg_dist(px: float, py: float, a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    if dx == 0 and dy == 0:
        return math.hypot(px - a[0], py - a[1])
    t = ((px - a[0]) * dx + (py - a[1]) * dy) / (dx * dx + dy * dy)
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (a[0] + t * dx), py - (a[1] + t * dy))


def _poly_dist(px: float, py: float, pts: list[tuple[float, float]], closed: bool = True) -> float:
    n = len(pts) if closed else len(pts) - 1
    return min(_seg_dist(px, py, pts[i], pts[(i + 1) % len(pts)]) for i in range(n))


def _poly_inside(px: float, py: float, pts: list[tuple[float, float]]) -> bool:
    inside = False
    for i in range(len(pts)):
        (x1, y1), (x2, y2) = pts[i], pts[(i + 1) % len(pts)]
        if (y1 > py) != (y2 > py) and px < x1 + (py - y1) * (x2 - x1) / (y2 - y1):
            inside = not inside
    return inside


# --- vertical cast tape chevron --------------------------------------------

CHEVRON_UP_GENERATOR = GENERATOR_DIR / "generate_cast_chevron_up.py"
UP_W, UP_H = 64, 32          # fill / outline box (2:1, hw 14 tape chevron: 28 x 13.5)
UP_PAD_X, UP_PAD_Y = 32, 16  # glow and burst canvases are 128x64, box centred
# Tape chevron: depth d 8, thickness t 5.5 over a 13.5 high box (drawTape).
UP_FILL_D = 8.0 / 13.5
# Caret chevron: depth 9, thickness 7 over 16 (chevPath(cx, tipY - 1, hw + 3, d + 1, 7)).
UP_CARET_D = 9.0 / 16.0


def _up_poly(w: float, h: float, d_frac: float, ox: float = 0.0, oy: float = 0.0):
    d = d_frac * h
    return [(ox + w / 2, oy), (ox + w, oy + d), (ox + w, oy + h),
            (ox + w / 2, oy + (h - d)), (ox, oy + h), (ox, oy + d)]


@pytest.fixture(scope="module")
def chevron_up_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("cast_chevron_up")
    _run_generator(CHEVRON_UP_GENERATOR, work)
    return work


@pytest.mark.parametrize("name", ["fill", "outline", "glow", "burst", "strip", "cap"])
def test_chevron_up_textures_are_white_with_shape_in_alpha(
        chevron_up_outputs: Path, name: str) -> None:
    path = chevron_up_outputs / f"cast_chevron_up_{name}.tga"
    assert _is_white(path)
    alphas = [px[3] for row in _rgba_grid(path) for px in row]
    # A blurred halo never quite reaches full alpha; the crisp shapes do.
    assert max(alphas) >= (150 if name == "glow" else 255) and min(alphas) == 0


@pytest.mark.parametrize("name", ["fill", "outline", "glow", "burst", "cap"])
def test_chevron_up_is_mirror_symmetric(chevron_up_outputs: Path, name: str) -> None:
    grid = _alpha_grid(chevron_up_outputs / f"cast_chevron_up_{name}.tga")
    w = len(grid[0])
    for y, row in enumerate(grid):
        for x in range(w):
            assert abs(row[x] - row[w - 1 - x]) <= 2, (name, x, y)


def test_chevron_up_fill_points_up_with_an_open_notch_below(chevron_up_outputs: Path) -> None:
    path = chevron_up_outputs / "cast_chevron_up_fill.tga"
    assert _alpha_at(path, 32, 6) >= 250, "the band under the tip is solid"
    assert _alpha_at(path, 32, 24) == 0, "below the notch is open"
    assert _alpha_at(path, 3, 28) == 255, "the arm foot is solid"
    assert _alpha_at(path, 3, 10) == 0, "above the arm is empty (the tip is the top)"
    # Same polygon as drawTape's chevPath, normalised into the 64x32 box.
    poly = _up_poly(UP_W, UP_H, UP_FILL_D)
    for y in range(UP_H):
        for x in range(UP_W):
            if _poly_dist(x + 0.5, y + 0.5, poly) < 0.9:
                continue
            want = 255 if _poly_inside(x + 0.5, y + 0.5, poly) else 0
            assert abs(_alpha_at(path, x, y) - want) <= 4, (x, y)


def test_chevron_up_outline_is_a_hollow_caret(chevron_up_outputs: Path) -> None:
    path = chevron_up_outputs / "cast_chevron_up_outline.tga"
    assert _alpha_at(path, 32, 1) >= 250, "the stroke carries to the tip"
    assert _alpha_at(path, 32, 7) <= 8, "the band interior is hollow"
    assert _alpha_at(path, 32, 24) == 0, "below the notch is open"
    poly = _up_poly(UP_W, UP_H, UP_CARET_D)
    # Stroke lives inside the polygon and never leaves it.
    for y in range(UP_H):
        for x in range(UP_W):
            if not _poly_inside(x + 0.5, y + 0.5, poly) and _poly_dist(x + 0.5, y + 0.5, poly) > 0.9:
                assert _alpha_at(path, x, y) == 0, (x, y)


# The cap is the caret's roof (same tip, same arm ends) filled solid down to CAP_APEX rows under the
# tip: the lit fill under the caret ends 9.2 caret units under the tip, and the cap hides that cut.
UP_CAP_ROOF_END = UP_CARET_D * UP_H     # row of the arm ends: the roof falls this far over half the box
UP_CAP_APEX = 23                        # rows under the tip where the cap's lower edge crosses the centre
UP_CAP_CUT_ROW = 18.4                   # the lit fill's flat top: 9.2 of the caret's 16 units (two rows a unit) under the tip
UP_LIT_W, UP_CARET_W = 20.0, 26.0       # image px: the lit chevron inside the caret box


def _roof_row(x: float) -> float:
    return UP_CAP_ROOF_END * abs(x - UP_W / 2) / (UP_W / 2)


def test_chevron_up_cap_follows_the_caret_roof_and_never_rises_above_it(
        chevron_up_outputs: Path) -> None:
    path = chevron_up_outputs / "cast_chevron_up_cap.tga"
    assert _alpha_at(path, 32, 1) >= 250, "solid to the tip"
    assert _alpha_at(path, 3, 3) == 0, "above the arm is empty"
    for y in range(UP_H):
        for x in range(UP_W):
            if y + 0.5 < _roof_row(x + 0.5) - 0.9:
                assert _alpha_at(path, x, y) == 0, ("above the roof", x, y)
            if _roof_row(x + 0.5) + 0.9 < y + 0.5 < min(UP_H, UP_CAP_APEX + _roof_row(x + 0.5)) - 0.9:
                assert _alpha_at(path, x, y) >= 250, ("inside the band", x, y)
    assert _alpha_at(path, 32, UP_CAP_APEX + 2) == 0, "open under the lower edge at the centre"


def test_chevron_up_cap_covers_the_lit_fills_flat_top_across_the_lit_column(
        chevron_up_outputs: Path) -> None:
    path = chevron_up_outputs / "cast_chevron_up_cap.tga"
    # The lit chevron is 20 image px wide inside the caret's 26, centred: texel columns 7.38 .. 56.62, so
    # columns 7 .. 56 (edge columns included). Every row within 2 caret units (4 rows) of the cut must be
    # solid in each, whole rows only: 15 .. 22.
    edge = (UP_W - UP_W * UP_LIT_W / UP_CARET_W) / 2
    first, last = int(edge), int(UP_W - edge)
    assert (first, last) == (7, 56)
    top, bottom = math.ceil(UP_CAP_CUT_ROW - 4), math.floor(UP_CAP_CUT_ROW + 4)
    assert (top, bottom) == (15, 22) and bottom + 1 <= UP_CAP_APEX
    for x in range(first, last + 1):
        for y in range(top, bottom + 1):
            assert _alpha_at(path, x, y) >= 250, (x, y)


@pytest.mark.parametrize("name", ["glow", "burst"])
def test_chevron_up_glow_canvases_reach_past_the_box(chevron_up_outputs: Path, name: str) -> None:
    path = chevron_up_outputs / f"cast_chevron_up_{name}.tga"
    assert _alpha_at(path, UP_PAD_X + UP_W // 2, UP_PAD_Y - 3) > 0, "lit just above the tip"
    assert _alpha_at(path, 0, 0) < 8 and _alpha_at(path, 64, 0) < 8
    assert _alpha_at(path, 0, 63) < 8 and _alpha_at(path, 127, 32) < 8


def test_chevron_up_burst_is_solid_in_the_chevron_and_glow_is_not(
        chevron_up_outputs: Path) -> None:
    px = (UP_PAD_X + UP_W // 2, UP_PAD_Y + 6)
    assert _alpha_at(chevron_up_outputs / "cast_chevron_up_burst.tga", *px) == 255
    assert _alpha_at(chevron_up_outputs / "cast_chevron_up_glow.tga", *px) < 255


def test_chevron_up_strip_is_one_chevron_per_tile_and_wraps_vertically(
        chevron_up_outputs: Path) -> None:
    path = chevron_up_outputs / "cast_chevron_up_strip.tga"
    pitch, width = 16.0, 32.0
    d, t = pitch * 8.0 / 12.2, pitch * 5.5 / 12.2   # mockup d, t over its 12.2 pitch
    polys = [
        [(ox + width / 2, oy), (ox + width, oy + d), (ox + width, oy + d + t),
         (ox + width / 2, oy + t), (ox, oy + d + t), (ox, oy + d)]
        for ox, oy in ((0.0, -pitch), (0.0, 0.0), (0.0, pitch))
    ]
    seen_in = seen_out = 0
    for y in range(16):
        for x in range(32):
            cx, cy = x + 0.5, y + 0.5
            if min(_poly_dist(cx, cy, p) for p in polys) < 0.9:
                continue
            inside = any(_poly_inside(cx, cy, p) for p in polys)
            seen_in += inside
            seen_out += not inside
            assert abs(_alpha_at(path, x, y) - (255 if inside else 0)) <= 4, (x, y)
    assert seen_in > 100 and seen_out > 100


# --- Settings key gear -------------------------------------------------------

GEAR_GENERATOR = GENERATOR_DIR / "generate_icon_gear.py"
# The mockup's `gear` glyph (control-deck-v1, ICONS.menu), 16 unit viewBox on 32 texels (2 per unit): a hub ring r 2 and a
# rim ring r 4.5, both 1.6 wide, and eight butt-capped spokes 2.3 wide running r 4.5 to r 6.8 every 45 degrees from east.
GEAR_CENTRE = 16.0
GEAR_RINGS = ((2.0, 1.6), (4.5, 1.6))
GEAR_SPOKE = (4.5, 6.8, 2.3)


def _gear_signed_distance(tx: float, ty: float) -> float:
    """Texels from (tx, ty) to the gear's edge, negative inside (rings and spokes in design units, scaled back)."""
    x, y = (tx - GEAR_CENTRE) / 2.0, (ty - GEAR_CENTRE) / 2.0
    r = math.hypot(x, y)
    best = min(abs(r - radius) - width / 2 for radius, width in GEAR_RINGS)
    r0, r1, width = GEAR_SPOKE
    for k in range(8):
        a = k * math.pi / 4
        along = x * math.cos(a) + y * math.sin(a)
        across = -x * math.sin(a) + y * math.cos(a)
        dx = max(r0 - along, along - r1, 0.0)
        dy = max(abs(across) - width / 2, 0.0)
        inside = max(max(r0 - along, along - r1), abs(across) - width / 2)
        best = min(best, inside if inside < 0 else math.hypot(dx, dy))
    return best * 2.0


@pytest.fixture(scope="module")
def gear_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("icon_gear")
    _run_generator(GEAR_GENERATOR, work)
    return work


def test_gear_is_white_ink_on_clear_with_room_round_it(gear_outputs: Path) -> None:
    path = gear_outputs / "icon_gear.tga"
    assert _is_white(path)
    grid = _alpha_grid(path)
    flat = [a for row in grid for a in row]
    assert max(flat) == 255 and min(flat) == 0
    assert 0.12 < sum(1 for a in flat if a >= 128) / len(flat) < 0.4, "a line gear, not blank or a filled disc"
    # the spokes end 6.8 units out of 8, so the canvas edge is clear and the key never sees a clipped tooth
    edge = grid[0] + grid[-1] + [row[0] for row in grid] + [row[-1] for row in grid]
    assert max(edge) == 0


def test_gear_matches_the_mockup_geometry_texel_by_texel(gear_outputs: Path) -> None:
    grid = _alpha_grid(gear_outputs / "icon_gear.tga")
    checked = 0
    for y in range(32):
        for x in range(32):
            d = _gear_signed_distance(x + 0.5, y + 0.5)
            if abs(d) < 0.9:
                continue   # an antialiased edge texel: any alpha
            checked += 1
            if d < 0:
                assert grid[y][x] >= 250, (x, y, d, grid[y][x])
            else:
                assert grid[y][x] <= 5, (x, y, d, grid[y][x])
    assert checked > 500


def test_gear_has_an_open_hub_a_clear_gap_between_the_rings_and_eight_teeth(gear_outputs: Path) -> None:
    path = gear_outputs / "icon_gear.tga"
    assert _alpha_at(path, 15, 15) == 0 and _alpha_at(path, 16, 16) == 0, "open hub"
    assert _alpha_at(path, 20, 15) == 255, "hub ring"
    assert _alpha_at(path, 22, 15) == 0, "gap between the rings"
    assert _alpha_at(path, 25, 15) == 255, "rim ring"
    # one tooth on each of the eight spokes, clear between them
    teeth = [(28, 15), (24, 24), (15, 28), (7, 24), (3, 15), (7, 7), (15, 3), (24, 7)]
    assert all(_alpha_at(path, x, y) >= 250 for x, y in teeth), teeth
    assert _alpha_at(path, 27, 10) == 0, "between two teeth, outside the rim"


def test_gear_is_eightfold_symmetric(gear_outputs: Path) -> None:
    grid = _alpha_grid(gear_outputs / "icon_gear.tga")
    for y in range(32):
        for x in range(32):
            assert abs(grid[y][x] - grid[y][31 - x]) <= 24, ("mirror x", x, y)
            assert abs(grid[y][x] - grid[31 - y][x]) <= 24, ("mirror y", x, y)
            assert abs(grid[y][x] - grid[x][y]) <= 24, ("diagonal", x, y)


def test_committed_gear_matches_its_generator(gear_outputs: Path) -> None:
    out = gear_outputs / "icon_gear.tga"
    assert out.read_bytes() == (MEDIA_DIR / "icon_gear.tga").read_bytes()


# --- toggle key glyphs ------------------------------------------------------

GLYPH_HUD_NAMES = ("chev", "play", "diamond", "shield", "cross", "clock", "bolt", "group", "list", "chat")
GLYPH_HUD_GENERATOR = GENERATOR_DIR / "generate_hud_key_glyphs.py"


@pytest.fixture(scope="module")
def hud_glyph_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("hud_key_glyphs")
    _run_generator(GLYPH_HUD_GENERATOR, work)
    return work


def test_hud_key_glyph_count_is_ten(hud_glyph_outputs: Path) -> None:
    assert len(list(hud_glyph_outputs.glob("*.tga"))) == 10
    assert {p.stem for p in hud_glyph_outputs.glob("*.tga")} == {
        f"glyph_hud_{n}" for n in GLYPH_HUD_NAMES}


@pytest.mark.parametrize("name", GLYPH_HUD_NAMES)
def test_hud_key_glyph_is_white_ink_on_transparent_with_padding(
        hud_glyph_outputs: Path, name: str) -> None:
    path = hud_glyph_outputs / f"glyph_hud_{name}.tga"
    assert _is_white(path)
    grid = _alpha_grid(path)
    flat = [a for row in grid for a in row]
    assert max(flat) == 255, "crisp ink"
    assert min(flat) == 0
    assert 0.04 < sum(1 for a in flat if a > 0) / len(flat) < 0.6, "a line icon, not blank or filled"
    # The 16 unit viewBox maps onto 32 texels and every stroke (half width 1.6 texels)
    # ends inside it, so the outermost texels hold at most a thin tail, never a clipped edge.
    edge = grid[0] + grid[-1] + [row[0] for row in grid] + [row[-1] for row in grid]
    assert max(edge) <= 170


@pytest.mark.parametrize("name,horizontal,vertical", [
    ("cross", True, True), ("diamond", True, False),
])
def test_hud_key_glyph_symmetry(
        hud_glyph_outputs: Path, name: str, horizontal: bool, vertical: bool) -> None:
    grid = _alpha_grid(hud_glyph_outputs / f"glyph_hud_{name}.tga")
    for y in range(32):
        for x in range(32):
            if horizontal:
                assert abs(grid[y][x] - grid[y][31 - x]) <= 24, (name, x, y)
            if vertical:
                assert abs(grid[y][x] - grid[31 - y][x]) <= 24, (name, x, y)


def test_hud_key_chev_second_line_is_baked_at_its_stroke_opacity(hud_glyph_outputs: Path) -> None:
    # GLY.chev: first path full strength, second path stroke-opacity .55.
    path = hud_glyph_outputs / "glyph_hud_chev.tga"
    assert _alpha_at(path, 11, 14) == 255
    assert abs(_alpha_at(path, 11, 23) - round(0.55 * 255)) <= 2


def test_hud_key_cross_dot_is_filled_and_ring_is_hollow(hud_glyph_outputs: Path) -> None:
    path = hud_glyph_outputs / "glyph_hud_cross.tga"
    assert _alpha_at(path, 15, 15) == 255 and _alpha_at(path, 16, 16) == 255, "centre dot"
    assert _alpha_at(path, 12, 12) == 0, "inside the ring, off the dot and ticks"
    assert _alpha_at(path, 16, 7) == 255, "the ring's top"


# --- toggle key ring arcs ---------------------------------------------------

RING_GENERATOR = GENERATOR_DIR / "generate_hud_key_ring.py"
RING_N = 16
RING_CANVAS = (128, 64)
RING_KEY = (34.0, 26.0)
RING_PAD = 4.0   # design units of room round the 34 x 26 key for the glow
_RING_INS, _RING_C = 1.8, 6.0
_RING_CP = _RING_C - 0.586 * _RING_INS
# buildRing's polygon, from the top middle, clockwise.
RING_PTS = [
    (17.0, _RING_INS), (34.0 - _RING_INS, _RING_INS),
    (34.0 - _RING_INS, 26.0 - _RING_CP - _RING_INS),
    (34.0 - _RING_CP - _RING_INS, 26.0 - _RING_INS), (_RING_INS, 26.0 - _RING_INS),
    (_RING_INS, _RING_CP + _RING_INS), (_RING_CP + _RING_INS, _RING_INS),
]


def _ring_at(f: float) -> tuple[float, float]:
    """The ring centreline at perimeter fraction f (0 = top middle, clockwise)."""
    segs = [(RING_PTS[i], RING_PTS[(i + 1) % len(RING_PTS)]) for i in range(len(RING_PTS))]
    lens = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in segs]
    d = (f % 1.0) * sum(lens)
    for (a, b), n in zip(segs, lens):
        if d <= n:
            return a[0] + (b[0] - a[0]) * d / n, a[1] + (b[1] - a[1]) * d / n
        d -= n
    return RING_PTS[0]


def _ring_texel(kx: float, ky: float) -> tuple[int, int]:
    return (int((kx + RING_PAD) * RING_CANVAS[0] / (RING_KEY[0] + 2 * RING_PAD)),
            int((ky + RING_PAD) * RING_CANVAS[1] / (RING_KEY[1] + 2 * RING_PAD)))


@pytest.fixture(scope="module")
def ring_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("hud_key_ring")
    _run_generator(RING_GENERATOR, work)
    return work


def test_ring_has_sixteen_distinct_nonempty_white_arcs(ring_outputs: Path) -> None:
    files = sorted(ring_outputs.glob("hud_key_ring_*.tga"))
    assert [p.stem for p in files] == [f"hud_key_ring_{i:02d}" for i in range(RING_N)]
    assert len({p.read_bytes() for p in files}) == RING_N
    for p in files:
        assert _is_white(p)
        assert max(a for row in _alpha_grid(p) for a in row) == 255, p.name


def test_ring_arcs_run_clockwise_from_the_top_middle(ring_outputs: Path) -> None:
    grids = [_alpha_grid(ring_outputs / f"hud_key_ring_{i:02d}.tga") for i in range(RING_N)]
    for i in range(RING_N):
        x, y = _ring_texel(*_ring_at((i + 0.5) / RING_N))
        assert grids[i][y][x] >= 250, f"arc {i} lit at its own midpoint"
        for j in range(RING_N):
            if j != i:
                assert grids[j][y][x] <= 64, f"arc {j} must stay off arc {i}'s midpoint"


def test_ring_arcs_together_cover_the_whole_ring(ring_outputs: Path) -> None:
    grids = [_alpha_grid(ring_outputs / f"hud_key_ring_{i:02d}.tga") for i in range(RING_N)]
    for k in range(512):
        x, y = _ring_texel(*_ring_at(k / 512))
        assert max(g[y][x] for g in grids) >= 250, f"gap in the ring at fraction {k}/512"


def test_ring_stroke_is_crisp_with_a_soft_glow_edge_and_room_to_fade(ring_outputs: Path) -> None:
    grid = _alpha_grid(ring_outputs / "hud_key_ring_00.tga")  # arc 0 covers x 17..23 on the top run
    kx = 20.0
    cx, cy = _ring_texel(kx, _RING_INS)
    assert grid[cy][cx] == 255
    gx, gy = _ring_texel(kx, _RING_INS - 1.5)
    assert 10 < grid[gy][gx] < 200, "glow edge sits between crisp and nothing"
    assert grid[0][cx] < 8, "faded out before the canvas edge"
    ix, iy = _ring_texel(kx, 13.0)
    assert grid[iy][ix] == 0, "nothing in the middle of the key"
    # The stroke is 1.4 units thick: the solid run across it is about 1.4 * (64 / 34) texels.
    solid = sum(1 for y in range(64) if grid[y][cx] >= 250)
    assert 1 <= solid <= 4


def test_committed_ring_and_glyphs_match_their_generators(
        ring_outputs: Path, hud_glyph_outputs: Path, chevron_up_outputs: Path) -> None:
    for out_dir in (ring_outputs, hud_glyph_outputs, chevron_up_outputs):
        for out in sorted(out_dir.glob("*.tga")):
            assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# --- Console panel chrome ---------------------------------------------------

CONSOLE_GENERATOR = GENERATOR_DIR / "generate_console_chrome.py"
CN_CHAMFER = 14
CN_PAD = 11
# cnBake halo: HALO = [[width, alpha]...] stroke widths over a 0.9 core stroke, alpha x gk 1.7
# x the .7 overall alpha, image px to design px x 1.28.
CN_HALO = [(1.5, 0.26), (3.2, 0.17), (5.0, 0.10), (7.0, 0.055)]


def _console_glow_alpha(dist: float) -> float:
    keep = 1.0
    for w, a in CN_HALO:
        if dist <= (w + 0.45) * 1.28:
            keep *= 1.0 - min(1.0, a * 1.7 * 0.7)
    return 1.0 - keep


@pytest.fixture(scope="module")
def console_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("console_chrome")
    _run_generator(CONSOLE_GENERATOR, work)
    return work


def test_console_fill_cuts_top_left_and_bottom_right_by_14(console_outputs: Path) -> None:
    path = console_outputs / "console_fill_c14.tga"
    assert _is_white(path)
    assert _alpha_at(path, 5, 5) == 0 and _alpha_at(path, 58, 58) == 0
    assert _alpha_at(path, 63, 0) == 255 and _alpha_at(path, 0, 63) == 255
    assert _alpha_at(path, 20, 0) == 255 and _alpha_at(path, 0, 20) == 255
    assert _alpha_at(path, 32, 32) == 255
    # The cut leg is 14: x + y < 14 is clear, x + y > 15 is solid, along the whole diagonal.
    for k in range(1, 13):
        assert _alpha_at(path, k, 12 - k) == 0, k
        assert _alpha_at(path, k, 16 - k) == 255, k


def test_console_outline_is_a_one_texel_two_corner_stroke(console_outputs: Path) -> None:
    path = console_outputs / "console_outline_c14.tga"
    assert _is_white(path)
    assert _alpha_at(path, 32, 0) == 255 and _alpha_at(path, 0, 32) == 255
    assert _alpha_at(path, 63, 32) == 255 and _alpha_at(path, 32, 63) == 255
    assert _alpha_at(path, 32, 32) == 0, "hollow"
    assert _alpha_at(path, 63, 0) == 255 and _alpha_at(path, 0, 63) == 255, "square corners"
    grid = _alpha_grid(path)
    # The diagonal stroke is as thick as the straight run (1 texel, 1.41 measured down a column).
    for x in range(1, 13):
        column = sum(grid[y][x] for y in range(0, 16)) / 255
        assert 1.2 <= column <= 1.6, (x, column)


def test_console_glow_is_the_mockup_halo_outside_the_cut_chassis_only(
        console_outputs: Path) -> None:
    path = console_outputs / "console_glow_c14.tga"
    assert _is_white(path)
    lo, hi = CN_PAD, 64 - CN_PAD
    poly = [(lo, lo + CN_CHAMFER), (lo + CN_CHAMFER, lo), (hi, lo), (hi, hi - CN_CHAMFER),
            (hi - CN_CHAMFER, hi), (lo, hi)]
    assert _alpha_at(path, 32, 32) == 0, "hollow inside the chassis"
    checked = 0
    for y in range(64):
        for x in range(64):
            cx, cy = x + 0.5, y + 0.5
            dist = _poly_dist(cx, cy, poly)
            if dist < 0.8:
                continue  # a texel straddling the outline is anti-aliased
            if _poly_inside(cx, cy, poly):
                assert _alpha_at(path, x, y) == 0, ("inside", x, y)
                continue
            steps = [(w + 0.45) * 1.28 for w, _ in CN_HALO]
            if min(abs(dist - s) for s in steps) < 0.8:
                continue  # an anti-aliased step boundary
            assert abs(_alpha_at(path, x, y) - 255 * _console_glow_alpha(dist)) <= 6, (x, y)
            checked += 1
    assert checked > 1000
    # Faded out before the canvas edge, so a nine-slice has no hard cutoff.
    assert all(_alpha_at(path, x, 0) == 0 and _alpha_at(path, 0, x) == 0 for x in range(64))
    assert all(_alpha_at(path, x, 63) == 0 and _alpha_at(path, 63, x) == 0 for x in range(64))


# The tab foot canvas covers 59.2 x 50.2 design units: a 39.2 high tab foot (CN_TH) plus a halo pad
# of 10 to the left and 11 above (the strip's reach, 10.5 past the line's outer edge), and a 10 unit
# stub of the top edge so the corner joins.
FOOT_W, FOOT_H, FOOT_PAD, FOOT_TH, FOOT_TOP = 59.2, 50.2, 10.0, 39.2, 11.0


def _foot_design(x: int, y: int) -> tuple[float, float]:
    return (x + 0.5) * FOOT_W / 128, (y + 0.5) * FOOT_H / 128


def test_console_tab_foot_runs_at_45_degrees_with_halo_outside_only(
        console_outputs: Path) -> None:
    path = console_outputs / "console_tab_foot.tga"
    assert _is_white(path)
    grid = _alpha_grid(path)
    # Core pixels (the halo never exceeds 0.6) sit on x + y = FOOT_PAD + FOOT_H in design units.
    rows_with_core = 0
    for y in range(128):
        sums = [sum(_foot_design(x, y)) for x in range(128)
                if grid[y][x] >= 230 and _foot_design(x, y)[0] < FOOT_PAD + FOOT_TH - 2]
        if sums:
            rows_with_core += 1
            assert abs(sum(sums) / len(sums) - (FOOT_PAD + FOOT_H)) < 0.9, y
    assert rows_with_core > 70, "the whole diagonal is stroked"
    # The top edge stub continues the line to the right of the corner.
    top = [x for x in range(128) if grid[int(FOOT_TOP * 128 / FOOT_H)][x] >= 230]
    assert top and max(top) == 127
    poly = [(FOOT_PAD, FOOT_H), (FOOT_PAD + FOOT_TH, FOOT_TOP), (FOOT_W, FOOT_TOP), (FOOT_W, FOOT_H)]
    for y in range(128):
        for x in range(128):
            dx, dy = _foot_design(x, y)
            if _poly_inside(dx, dy, poly) and _poly_dist(dx, dy, poly[:3], closed=False) > 1.2:
                assert grid[y][x] == 0, ("halo leaked inside the tab", x, y)
    # Outside the tab the halo follows the mockup profile at a perpendicular offset of 3.
    ox, oy = _foot_design(0, 0)
    nx = 30.0 - 3 / math.sqrt(2)
    ny = (FOOT_PAD + FOOT_H) - 30.0 - 3 / math.sqrt(2)
    tx, ty = int(nx * 128 / FOOT_W), int(ny * 128 / FOOT_H)
    want = 255 * _console_glow_alpha(3.0)
    assert abs(grid[ty][tx] - want) <= 14, (grid[ty][tx], want)


FOOT_SEAM = 0.5   # the foot ends half way down the 1 texel chassis top line (Console.lua SEAM)
FOOT_EDGE_Y = FOOT_H - FOOT_SEAM   # the chassis top line's outer edge in foot design y


FOOT_RAIL = [(FOOT_PAD, FOOT_H), (FOOT_PAD + FOOT_TH, FOOT_TOP), (FOOT_W, FOOT_TOP)]


def _strip_alpha(strip: list[list[int]], dist: float) -> float:
    """The Console glow's straight strip (column 32) as drawn 1:1 with bilinear filtering, 0..255,
    `dist` design units outside the outline's outer edge."""
    pos = CN_PAD - 0.5 - dist
    if pos <= 0:
        return strip[0][32]
    if pos >= CN_PAD - 1:
        return strip[CN_PAD - 1][32]
    lo = int(pos)
    return strip[lo][32] + (strip[lo + 1][32] - strip[lo][32]) * (pos - lo)


FOOT_STUB_EDGE_Y = FOOT_TOP - 0.5   # the tab top line's outer edge in foot design y
FOOT_JOIN_TOLERANCE = 3             # max abs alpha step (of 255) across a strip/foot boundary


def test_console_tab_foot_halo_matches_the_strip_row_by_row_at_the_left_edge(
        console_outputs: Path) -> None:
    # Left of the foot's first vertex the nearest outline is the chassis top line, so every row of the
    # foot must carry the SAME alpha as the Console glow strip that ends where the foot begins.
    foot = _alpha_grid(console_outputs / "console_tab_foot.tga")
    strip = _alpha_grid(MEDIA_DIR / "console_glow_c14.tga")
    worst, rows = 0.0, 0
    for fy in range(128):
        _, dy = _foot_design(0, fy)
        dist = FOOT_EDGE_Y - dy
        if not 0.4 < dist < CN_PAD:
            continue
        for design_x in (0.3, 2.0, 4.0):
            fx = int(design_x * 128 / FOOT_W)
            worst = max(worst, abs(foot[fy][fx] - _strip_alpha(strip, dist)))
        rows += 1
    assert rows > 22, "every row of the strip's reach is compared"
    assert worst <= FOOT_JOIN_TOLERANCE, worst


def test_console_tab_foot_halo_matches_the_strip_row_by_row_at_the_right_edge(
        console_outputs: Path) -> None:
    # The stub's halo ends at the texture's right edge, where the tab top strip carries on: the same
    # per-row profile, measured from the stub line's outer edge and not its centreline.
    foot = _alpha_grid(console_outputs / "console_tab_foot.tga")
    strip = _alpha_grid(MEDIA_DIR / "console_glow_c14.tga")
    worst, rows = 0.0, 0
    for fy in range(128):
        _, dy = _foot_design(127, fy)
        dist = FOOT_STUB_EDGE_Y - dy
        if not 0.4 < dist < CN_PAD:
            continue
        for design_x in (FOOT_W - 0.3, FOOT_W - 2.0, FOOT_W - 4.0):
            fx = int(design_x * 128 / FOOT_W)
            worst = max(worst, abs(foot[fy][fx] - _strip_alpha(strip, dist)))
        rows += 1
    assert rows > 24, "every row of the strip's reach above the stub is compared"
    assert worst <= FOOT_JOIN_TOLERANCE, worst


def test_console_tab_foot_stub_core_is_the_tab_top_lines_stroke(console_outputs: Path) -> None:
    # The stub continues into lineTabTop, a 1 unit rect centred FOOT_TOP down the canvas: the same
    # edges (to within a texel's blur) and a full alpha peak.
    grid = _alpha_grid(console_outputs / "console_tab_foot.tga")
    row_h = FOOT_H / 128
    for design_x in (FOOT_W - 0.3, FOOT_W - 3.0, FOOT_W - 6.0):
        fx = int(design_x * 128 / FOOT_W)
        col = [grid[fy][fx] / 255 for fy in range(128)]
        assert max(col) == 1.0
        above = col[int((FOOT_TOP - 0.5 - 1.5) / row_h)]       # halo just above the stroke
        top_edge = next(fy for fy in range(128) if col[fy] >= (1.0 + above) / 2) * row_h
        bottom_edge = (max(fy for fy in range(128) if col[fy] >= 0.5) + 1) * row_h
        assert abs(top_edge - (FOOT_TOP - 0.5)) <= row_h, (design_x, top_edge)
        assert abs(bottom_edge - (FOOT_TOP + 0.5)) <= row_h, (design_x, bottom_edge)


def test_console_tab_foot_halo_is_one_field_of_the_rail_and_the_chassis_line(
        console_outputs: Path) -> None:
    # Outside the tab the halo is the stepped profile of the diagonal (from its centreline) or the
    # strip profile of the straight runs (from their outer edge), whichever is stronger: never a stack.
    grid = _alpha_grid(console_outputs / "console_tab_foot.tga")
    strip = _alpha_grid(MEDIA_DIR / "console_glow_c14.tga")
    diag = [(FOOT_PAD, FOOT_H), (FOOT_PAD + FOOT_TH, FOOT_TOP)]
    top = [(-100.0, FOOT_EDGE_Y), (FOOT_PAD, FOOT_EDGE_Y)]
    stub = [(FOOT_PAD + FOOT_TH, FOOT_STUB_EDGE_Y), (FOOT_W, FOOT_STUB_EDGE_Y)]
    tab = FOOT_RAIL + [(FOOT_W, FOOT_H)]
    checked = 0
    for fy in range(128):
        for fx in range(128):
            dx, dy = _foot_design(fx, fy)
            if _poly_inside(dx, dy, tab):
                continue
            if _poly_dist(dx, dy, FOOT_RAIL, closed=False) < 1.2 or abs(dy - FOOT_EDGE_Y) < 0.4:
                continue  # the stroke, and the texels straddling the chassis line's outer edge
            d_diag = _poly_dist(dx, dy, diag, closed=False)
            want = max(255 * _console_glow_alpha(d_diag),
                       _strip_alpha(strip, _poly_dist(dx, dy, top, closed=False)),
                       _strip_alpha(strip, _poly_dist(dx, dy, stub, closed=False)))
            if any(abs(d_diag - (w + 0.45) * 1.28) < 0.4 for w, _ in CN_HALO):
                continue  # an anti-aliased step boundary of the diagonal's own profile
            assert abs(grid[fy][fx] - want) <= 8, (fx, fy, grid[fy][fx], want)
            checked += 1
    assert checked > 3000


def test_console_textures_do_not_overwrite_existing_ones(console_outputs: Path) -> None:
    protected = {"slice_cut2_outline", "slice_cut2_fill", "slice_cut2_glow",
                 "tab_slant", "slice_cut2_border_c6", "slice_cut2_glow_c4"}
    assert not protected & {p.stem for p in console_outputs.glob("*.tga")}


def test_committed_console_textures_match_the_generator(console_outputs: Path) -> None:
    for out in sorted(console_outputs.glob("*.tga")):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# --- Paladin shoulder halo ---------------------------------------------------
#
# Every number is hardcoded from the mockup (HALO, CN_GK, A(.7), LS_C 6, LS_F 10) and from the
# Console's own committed glow texture, never read from the generator. The shoulder is haloed in the
# mockup by the SAME stepped profile as the chassis; console_glow_c14.tga draws the straight runs and
# the square corner, shoulder_glow.tga the places it cannot.

SHOULDER_GLOW_GENERATOR = GENERATOR_DIR / "generate_shoulder_glow.py"
SG_PIECES = {"TL": (2, 2, 17, 17), "STAIR": (2, 30, 17, 17), "FLARE": (26, 2, 15, 22), "BL": (48, 2, 11, 11)}  # x, y, w, h
SG_STAIR_EDGE = [(0.0, 6.0), (3.0, 6.0), (3.0, 3.0), (6.0, 3.0), (6.0, 0.0)]   # the stair stroke's outer edge, plate texels
SG_MARGIN = 2
SG_PAD = 11           # texels from the Console glow's edge to its outline
SG_CUT = 6.0          # LS_C
SG_FLARE = 10.0       # LS_F
SG_ABOVE = 12.0       # side shown above the foot's vertex
SG_FAR = 60.0
SG_STROKE_OFF = 0.5 * math.sqrt(2.0) - 0.5   # the 1 px foot stroke's outer edge, above its centreline vertex


@pytest.fixture(scope="module")
def shoulder_glow_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("shoulder_glow")
    _run_generator(SHOULDER_GLOW_GENERATOR, work)
    return work


def _shoulder_piece_paths() -> dict[str, tuple[list, list]]:
    """name -> (outline path, closing points that make it a region), piece-local texels, y down."""
    g, c, f = float(SG_PAD), SG_CUT, SG_FLARE
    return {
        "TL": ([(g, g + SG_FAR), (g, g + c), (g + c, g), (g + SG_FAR, g)], [(g + SG_FAR, g + SG_FAR)]),
        "STAIR": ([(g, g + SG_FAR)] + [(g + x, g + y) for x, y in SG_STAIR_EDGE] + [(g + SG_FAR, g)],
                  [(g + SG_FAR, g + SG_FAR)]),
        "FLARE": ([(0.0, -SG_FAR), (0.0, SG_ABOVE - SG_STROKE_OFF), (f + SG_STROKE_OFF, SG_ABOVE + f),
                   (SG_FAR, SG_ABOVE + f)], [(SG_FAR, SG_FAR), (-SG_FAR, SG_FAR), (-SG_FAR, -SG_FAR)]),
        "BL": ([(-SG_FAR, g), (g, g), (g, -SG_FAR)], [(SG_FAR, -SG_FAR), (SG_FAR, SG_FAR), (-SG_FAR, SG_FAR)]),
    }


def _oracle_texel(path: list, closing: list, x0: int, y0: int) -> float:
    """The mockup's halo around the outline, averaged over the 1 x 1 texel at (x0, y0) on a 4 x 4 grid (the
    sub-sample grid the Console's own bake uses), 0 inside the shape."""
    shape = path + closing
    total = 0.0
    for sy in range(4):
        for sx in range(4):
            px, py = x0 + (sx + 0.5) / 4, y0 + (sy + 0.5) / 4
            if not _poly_inside(px, py, shape):
                total += _console_glow_alpha(_poly_dist(px, py, path, closed=False))
    return total / 16


def test_shoulder_glow_is_white_and_lights_only_its_four_pieces(shoulder_glow_outputs: Path) -> None:
    path = shoulder_glow_outputs / "shoulder_glow.tga"
    assert _is_white(path)
    grid = _alpha_grid(path)
    lit = set()
    for x, y, w, h in SG_PIECES.values():
        for j in range(y - SG_MARGIN, y + h + SG_MARGIN):
            for i in range(x - SG_MARGIN, x + w + SG_MARGIN):
                lit.add((i, j))
    for j in range(64):
        for i in range(64):
            if (i, j) not in lit:
                assert grid[j][i] == 0, (i, j)
    # the pieces do not touch: their margins stay apart, so the filter never reads a neighbour
    boxes = [(x - SG_MARGIN, y - SG_MARGIN, x + w + SG_MARGIN, y + h + SG_MARGIN) for x, y, w, h in SG_PIECES.values()]
    for i, a in enumerate(boxes):
        for b in boxes[i + 1:]:
            assert a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], (a, b)


@pytest.mark.parametrize("name", sorted(SG_PIECES))
def test_shoulder_glow_piece_is_the_mockup_halo_around_its_outline(
        shoulder_glow_outputs: Path, name: str) -> None:
    grid = _alpha_grid(shoulder_glow_outputs / "shoulder_glow.tga")
    x, y, w, h = SG_PIECES[name]
    path, closing = _shoulder_piece_paths()[name]
    worst = 0.0
    for j in range(-SG_MARGIN, h + SG_MARGIN):
        for i in range(-SG_MARGIN, w + SG_MARGIN):
            want = 255 * _oracle_texel(path, closing, i, j)
            got = grid[y + j][x + i]
            worst = max(worst, abs(got - want))
            assert abs(got - want) <= 2, (name, i, j, got, want)
    assert worst <= 2


def test_shoulder_glow_straight_texels_equal_the_consoles_own(shoulder_glow_outputs: Path,
                                                              console_outputs: Path) -> None:
    """The profile is not just like the Console's, it IS the Console's texel for texel wherever the outline is
    a straight run: the flare piece's side above the vertex against the glow's right edge, the corner piece's
    left arm and top arm against its left and top edges."""
    sg = _alpha_grid(shoulder_glow_outputs / "shoulder_glow.tga")
    cg = _alpha_grid(console_outputs / "console_glow_c14.tga")
    fx, fy, _, _ = SG_PIECES["FLARE"]
    bx, by, _, _ = SG_PIECES["BL"]
    for k in range(SG_PAD):
        for row in range(3):          # three rows of the side, far above the vertex at row 11.8
            assert abs(sg[fy + row][fx + k] - cg[32][53 + k]) <= 2, ("right edge", k, row)
        assert abs(sg[by][bx + k] - cg[32][k]) <= 2, ("left edge", k)
        assert abs(sg[by + k][bx] - cg[k][32]) <= 2, ("top edge", k)
    assert cg[32][53] > 120 and cg[32][53] == max(cg[32][53 + k] for k in range(SG_PAD)), "the peak is at the edge"


def test_shoulder_glow_cut_corner_is_a_45_degree_cut_of_6(shoulder_glow_outputs: Path) -> None:
    sg = _alpha_grid(shoulder_glow_outputs / "shoulder_glow.tga")
    x, y, _, _ = SG_PIECES["TL"]
    g = SG_PAD
    # inside the block, below the cut x + y = 6 (art), nothing; just outside it the peak profile
    for k in range(1, 5):
        assert sg[y + g + k][x + g + 6 - k + 2] == 0, ("inside the shoulder", k)
        assert sg[y + g + k][x + g + 6 - k - 2] > 120, ("just outside the cut", k)


def test_shoulder_glow_pieces_agree_with_petdock_lua() -> None:
    """PetDock.C.SHOULDER_GLOW carries the same rects, the canvas and the pad as this file."""
    text = (REPO / "forever-stuwave" / "Modules/Pet/PetDock.lua").read_text(encoding="utf-8")
    block = re.search(r"SHOULDER_GLOW = \{(.*?)\n    \},", text, re.S)
    assert block, "PetDock.C.SHOULDER_GLOW is gone"
    body = block.group(1)
    for key, want in (("CANVAS", 64), ("PAD", SG_PAD), ("ABOVE", int(SG_ABOVE))):
        assert re.search(rf"\b{key} = {want},", body), key
    for key, rect in (("TL", "TL"), ("STAIR", "STAIR"), ("FLARE", "FLARE"), ("BL", "BL")):
        nums = tuple(int(n) for n in re.search(rf"\b{key} = \{{ ([\d, ]+) \}}", body).group(1).split(","))
        assert nums == SG_PIECES[rect], (key, nums)


@pytest.mark.parametrize("theme", ("viking", "runestone", "ice"))
def test_shoulder_glow_stair_edge_is_the_outer_edge_of_the_baked_stair_stroke(theme: str) -> None:
    """The STAIR piece measures its halo from (0, 6) (3, 6) (3, 3) (6, 3) (6, 0): the outer boundary of the
    stair stroke every stair theme bakes (border_cut_c6_t1). A texel outside that boundary is empty and the
    texel just inside it, along every step, is lit, so a changed stair would fail here and not drift."""
    art = _alpha_grid(MEDIA_DIR / "themes" / theme / "border_cut_c6_t1.tga")
    for x in range(0, 7):
        # walk the plate's top rows: the first lit texel of column x is the edge's row
        first = next((y for y in range(0, 7) if art[y][x] > 0), None)
        edge = 6 if x < 3 else 3 if x < 6 else 0
        assert first == edge, (theme, "column", x, first, edge)
    for y in range(0, 7):
        first = next((x for x in range(0, 7) if art[y][x] > 0), None)
        edge = 6 if y < 3 else 3 if y < 6 else 0
        assert first == edge, (theme, "row", y, first, edge)


def test_committed_shoulder_glow_matches_the_generator(shoulder_glow_outputs: Path) -> None:
    out = shoulder_glow_outputs / "shoulder_glow.tga"
    assert out.read_bytes() == (MEDIA_DIR / "shoulder_glow.tga").read_bytes()


def test_shoulder_glow_does_not_overwrite_existing_textures(shoulder_glow_outputs: Path) -> None:
    assert {p.stem for p in shoulder_glow_outputs.glob("*.tga")} == {"shoulder_glow"}


# --- Shaman totem tab glyphs ------------------------------------------------

TOTEM_GENERATOR = GENERATOR_DIR / "generate_totem_glyphs.py"
TOTEM_GLYPHS = ("fire", "earth", "water", "air", "set", "recall")


@pytest.fixture(scope="module")
def totem_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("totem_glyphs")
    _run_generator(TOTEM_GENERATOR, work)
    return work


@pytest.mark.parametrize("name", TOTEM_GLYPHS)
def test_totem_glyph_is_white_ink_with_padding(totem_outputs: Path, name: str) -> None:
    path = totem_outputs / f"totem_{name}.tga"
    assert _is_white(path)
    flat = [a for row in _alpha_grid(path) for a in row]
    assert max(flat) == 255 and min(flat) == 0
    assert 0.04 < sum(1 for a in flat if a > 0) / len(flat) < 0.5
    grid = _alpha_grid(path)
    edge = grid[0] + grid[-1] + [row[0] for row in grid] + [row[-1] for row in grid]
    assert max(edge) <= 170, "ink reaches the texture edge and would clip"


@pytest.mark.parametrize("name", ["fire", "earth", "water", "air"])
def test_totem_crowns_are_mirror_symmetric_about_the_pole(totem_outputs: Path, name: str) -> None:
    # Fire, earth and air are mirror images about the pole. The wave of four half waves is not
    # (it is point symmetric), so water is held to the same ink either side instead.
    grid = _alpha_grid(totem_outputs / f"totem_{name}.tga")
    if name == "water":
        left = sum(grid[y][x] for y in range(32) for x in range(16))
        right = sum(grid[y][x] for y in range(32) for x in range(16, 32))
        assert abs(left - right) <= 0.1 * (left + right)
        return
    for y in range(32):
        for x in range(32):
            assert abs(grid[y][x] - grid[y][31 - x]) <= 24, (name, x, y)


def test_totem_set_holds_one_crown_per_quadrant(totem_outputs: Path) -> None:
    grid = _alpha_grid(totem_outputs / "totem_set.tga")
    for y0, x0 in ((0, 0), (0, 16), (16, 0), (16, 16)):
        ink = sum(1 for y in range(y0, y0 + 16) for x in range(x0, x0 + 16) if grid[y][x] > 0)
        assert ink > 20, f"quadrant ({x0},{y0}) is empty"


def test_totem_mold_is_dotted_with_two_chamfers(totem_outputs: Path) -> None:
    grid = _alpha_grid(totem_outputs / "totem_mold.tga")
    assert max(a for row in grid for a in row) == 255
    # nothing inside, nothing at the sharp top right / bottom left corners beyond the dots on the edges
    assert all(grid[y][x] == 0 for y in range(20, 44) for x in range(20, 44)), "the middle must be empty"
    # the top left and bottom right corners are cut: no ink at the very corner texels
    for x, y in ((3, 3), (4, 4), (60, 60), (59, 59)):
        assert grid[y][x] == 0, (x, y)
    # dotted, not a continuous line: along the top edge there are gaps
    top = [max(grid[y][x] for y in range(0, 8)) for x in range(14, 62)]
    assert any(v == 0 for v in top) and any(v == 255 for v in top)


def test_committed_totem_glyphs_match_their_generator(totem_outputs: Path) -> None:
    outs = sorted(totem_outputs.glob("*.tga"))
    assert len(outs) == 7
    for out in outs:
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# --- the totem tab's hover piece, chevron and bump ---------------------------
#
# Hardcoded from the design mockup (V1 "As drawn"): design px relative to the
# element button's top left, y down. The piece canvases are 4 texels per px, the piece canvas' top left at
# (-13, -21), the chevron canvas' at (-13, -23.3).

TOTEM_PIECE_GENERATOR = GENERATOR_DIR / "generate_totem_piece.py"
TOTEM_K = 4


@pytest.fixture(scope="module")
def totem_piece_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("totem_piece")
    _run_generator(TOTEM_PIECE_GENERATOR, work)
    return work


def _at(grid, ox: float, oy: float, x: float, y: float) -> int:
    return grid[int((y - oy) * TOTEM_K)][int((x - ox) * TOTEM_K)]


def test_totem_piece_layers_are_white_with_shape_in_alpha(totem_piece_outputs: Path) -> None:
    for path in sorted(totem_piece_outputs.glob("totem_*.tga")):
        assert _is_white(path), path.name
        assert max(px[3] for row in _rgba_grid(path) for px in row) > 100, f"{path.name} is empty"


def test_totem_piece_is_square_on_three_sides_with_one_slanted_edge(totem_piece_outputs: Path) -> None:
    fill = _alpha_grid(totem_piece_outputs / "totem_piece_fill.tga")
    solid = lambda x, y: _at(fill, -13, -21, x, y) >= 250
    empty = lambda x, y: _at(fill, -13, -21, x, y) <= 5
    # the bar: x 0..38, y -13..-2, vertical left and right edges flush with the button, horizontal top and bottom
    assert solid(0.3, -12.7) and solid(37.7, -12.7) and solid(0.3, -2.3) and solid(37.7, -2.3) and solid(19, -7)
    assert empty(-0.3, -7) and empty(38.3, -7) and empty(19, -13.3) and empty(19, -1.7), "the bar is not 38 x 11"
    # the seam to the button top (y = 0) is 2 px; the wedge reaches under the bar's bottom line only on the left
    assert empty(30, 0.5) and empty(19, -1)
    # the one slanted edge runs x + y = 5 - 2 sqrt 2 = 2.17, 45 degrees like the chamfer cut x + y = 5, 2 px away
    assert solid(0.4, 1.4) and empty(0.4, 2.4), "the wedge tip is not where the seam says"
    for x in (0.6, 1.5, 2.5, 3.5):
        y_edge = 5 - 2 * math.sqrt(2) - x
        assert solid(x, y_edge - 0.5) and empty(x, y_edge + 0.5), f"the slanted edge drifts at x {x}"


def test_totem_piece_edge_is_a_one_px_stroke_inside_the_polygon(totem_piece_outputs: Path) -> None:
    edge = _alpha_grid(totem_piece_outputs / "totem_piece_edge.tga")
    assert _at(edge, -13, -21, 0.5, -7) >= 250 and _at(edge, -13, -21, 37.5, -7) >= 250
    assert _at(edge, -13, -21, 19, -12.5) >= 250 and _at(edge, -13, -21, 19, -2.5) >= 250
    assert _at(edge, -13, -21, 19, -7) == 0 and _at(edge, -13, -21, 1.5, -7) == 0, "the stroke is wider than 1 px"
    assert _at(edge, -13, -21, -0.5, -7) == 0, "the stroke leaks outside the polygon"


def test_totem_chevron_is_30_wide_bold_and_magenta_at_the_apex(totem_piece_outputs: Path) -> None:
    body = _alpha_grid(totem_piece_outputs / "totem_chev_body.tga")
    pink = _alpha_grid(totem_piece_outputs / "totem_chev_pink.tga")
    at = lambda grid, x, y: _at(grid, -13, -23.3, x, y)
    # apex (19, -11.6), arms to x 4 and 34, 5.2 down, 3.4 thick
    assert at(body, 19, -11.0) >= 250 and at(body, 5, -5.0) >= 250 and at(body, 33, -5.0) >= 250
    assert at(body, 2, -5.0) == 0 and at(body, 36, -5.0) == 0 and at(body, 19, -12.5) == 0
    assert at(body, 19, -6.0) == 0, "the notch under the apex is open"
    # the magenta share: nothing at the arm feet, most of it at the apex
    assert at(pink, 6, -3.6) < 60 and at(pink, 19, -10.8) > 200


def test_totem_chevron_flips_into_the_down_chevron_about_its_own_canvas_centre(totem_piece_outputs: Path) -> None:
    # the chevron spans y -11.6 .. -3.0, centre -7.3; its canvas is centred on -7.3 (origin -23.3 + 16)
    body = _alpha_grid(totem_piece_outputs / "totem_chev_body.tga")
    flipped = body[::-1]
    assert _at(flipped, -13, -23.3, 19, -3.6) >= 250, "the flipped chevron's apex is not where the open state wants it (-3)"
    assert _at(flipped, -13, -23.3, 19, -11.0) == 0


def test_totem_bump_stroke_walls_top_and_foot(totem_piece_outputs: Path) -> None:
    stroke = _alpha_grid(totem_piece_outputs / "totem_bump_stroke.tga")
    # normal variant: region origin (-5, -18) at texel (2, 2). Walls 4 px out (x -4 and 42), top -17, rail -6.
    at = lambda x, y: stroke[2 + int((y + 18) * 4)][2 + int((x + 5) * 4)]
    assert at(-3.5, -12) >= 250 and at(41.5, -14) >= 250 and at(20, -16.5) >= 250, "walls and top"
    assert at(20, -12) == 0 and at(-4.5, -12) == 0 and at(42.5, -14) == 0
    # the foot runs from the wall's vertex (41.5, -12) at 45 degrees to the rail (47.5, -6)
    for t in (1.0, 3.0, 5.0):
        assert at(41.5 + t, -12 + t) >= 200, f"the foot has a gap at {t}"
    assert at(45, -12) == 0, "the foot is not a diagonal"
    # the leftmost variant: region origin (-7, -18) at texel (2, 64); its left wall is 6 px out and runs down to y 0
    fire = lambda x, y: stroke[64 + int((y + 18) * 4)][2 + int((x + 7) * 4)]
    assert fire(-5.5, -12) >= 250 and fire(-5.5, -0.5) >= 250 and fire(-3.5, -12) == 0


def test_totem_bump_halo_is_the_consoles_profile_around_the_outline(totem_piece_outputs: Path) -> None:
    halo = _alpha_grid(totem_piece_outputs / "totem_bump_halo.tga")
    # normal variant: region origin (-15, -28) at texel (2, 2), one texel per px
    at = lambda x, y: halo[2 + int(y + 28)][2 + int(x + 15)]
    assert at(10, -3) == 0 and at(10, -10) == 0, "nothing inside the bump or the tab"
    # outside the top wall (y -17) the halo steps down with distance; the profile reaches about 9.5 px
    near, mid, far = at(10, -17.5 - 0.0), at(10, -20.5), at(10, -26.5)
    assert near > mid > far >= 0 and near > 100
    # beside the left wall (x -4), and the concave corner where it meets the rail does not double up
    assert at(-5, -10) > 0 and at(-14.5, -6.5) > 0
    corner, side, rail = at(-5.5, -6.5), at(-5.5, -12), at(-14, -6.5)
    assert corner >= max(side, rail) - 1 and corner <= 255
    # the rail's own halo resumes either side: the same profile at the piece's two far edges
    assert at(-14.5, -6.5) == at(52.5, -6.5) or abs(at(-14.5, -6.5) - at(52.5, -6.5)) <= 2


def test_totem_flyout_halo_is_the_open_outlines_profile_at_the_walls(totem_piece_outputs: Path) -> None:
    halo = _alpha_grid(totem_piece_outputs / "totem_flyout_halo.tga")
    # left piece (normal): region origin (-15, -28) at texel (2, 2), one texel per px; right piece: (38, -28) at (44, 2)
    left = lambda x, y: halo[2 + int(y + 28)][2 + int(x + 15)]
    right = lambda x, y: halo[2 + int(y + 28)][44 + int(x - 38)]
    # beside the chimney's wall (x 0) above the bump top (y -17) the profile is the wall's, the same at every height
    assert left(-0.5, -27.5) == left(-0.5, -20.5) > 100, "the wall's halo is not constant above the shoulder"
    assert left(-0.5, -27.5) > left(-3.5, -27.5) > left(-8.5, -27.5) >= 0
    assert right(38.5, -27.5) == right(38.5, -20.5) > 100
    # inside the shoulder (x -4..0, y below -17) and inside the chimney there is no halo
    assert left(-2, -14) == 0 and left(-2, -10) == 0, "the shoulder is lit inside"
    # just over the shoulder's top the wall and the top line share one composite, not two
    corner, side, over = left(-0.5, -17.5), left(-0.5, -22), left(-2, -17.5)
    assert corner >= max(side, over) - 1 and corner <= 255
    assert left(-3.5, -17.5) > 0 and left(-14.5, -10) > 0, "the halo beside the bump's left wall is gone"
    # the leftmost piece: region origin (-17, -28) at texel (22, 2); its wall goes down to y 0
    fire = lambda x, y: halo[2 + int(y + 28)][22 + int(x + 17)]
    assert fire(-0.5, -24) == left(-0.5, -24) and fire(-6.5, -10) > 0 and fire(-3, -10) == 0


def test_committed_totem_piece_textures_match_their_generator(totem_piece_outputs: Path) -> None:
    outs = sorted(totem_piece_outputs.glob("*.tga"))
    assert len(outs) == 12
    for out in outs:
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


if __name__ == "__main__":
    sys.exit(pytest.main([str(Path(__file__).resolve()), "-v"]))


# --- Shaman Gunsight totem pole art -----------------------------------------

POLE_GENERATOR = GENERATOR_DIR / "generate_totem_pole.py"
# name -> (art width, art height) in texels, the oracle written out by hand: 4 texels per image px, a 1 px margin on stroked pieces
POLE_ART = {
    "pole_block_40": (160, 20), "pole_block_26": (104, 20),
    "pole_mold_40": (168, 196), "pole_mold_26": (112, 196),
    "pole_dash_48": (200, 44), "pole_dash_30": (128, 44),
}


@pytest.fixture(scope="module")
def pole_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("totem_pole")
    _run_generator(POLE_GENERATOR, work)
    return work


def _rgba_grid(path: Path) -> list[list[tuple[int, int, int, int]]]:
    data = path.read_bytes()
    width, height = struct.unpack("<HH", data[12:16])
    body = data[TGA_HEADER_SIZE:]
    grid = []
    for y in range(height):
        row = []
        for x in range(width):
            b, g, r, a = body[(y * width + x) * 4:(y * width + x) * 4 + 4]
            row.append((r, g, b, a))
        grid.append(row)
    return grid


@pytest.mark.parametrize("name", sorted(POLE_ART))
def test_pole_art_sits_in_the_top_left_and_the_rest_is_clear(pole_outputs: Path, name: str) -> None:
    grid = _rgba_grid(pole_outputs / f"{name}.tga")
    art_w, art_h = POLE_ART[name]
    assert max(a for row in grid[:art_h] for (_, _, _, a) in row[:art_w]) == 255
    outside = [a for y, row in enumerate(grid) for x, (_, _, _, a) in enumerate(row) if x >= art_w or y >= art_h]
    assert not any(outside), "ink outside the art area would show through the crop"


@pytest.mark.parametrize("name,w", [("pole_block_40", 40), ("pole_block_26", 26)])
def test_pole_block_is_opaque_with_the_dark_line_baked_in(pole_outputs: Path, name: str, w: int) -> None:
    grid = _rgba_grid(pole_outputs / f"{name}.tga")
    assert all(grid[y][x][3] == 255 for y in range(20) for x in range(w * 4))
    assert grid[0][0][:3] == (255, 255, 255) and grid[19][w * 4 - 1][:3] == (255, 255, 255)
    # the line: 1 image px tall at y 2, from x 3 to w - 3, a 45% blend of #0a0416 over white
    line = grid[2 * 4 + 1][(w // 2) * 4]
    assert line[:3] == (146, 142, 151), line
    assert grid[2 * 4 + 1][2 * 4][:3] == (255, 255, 255), "the line is inset 3 px"
    assert grid[3 * 4 + 1][(w // 2) * 4][:3] == (255, 255, 255), "and 1 px tall"


@pytest.mark.parametrize("name", ["pole_mold_40", "pole_mold_26"])
def test_pole_mold_is_a_dashed_rectangle_with_an_empty_middle(pole_outputs: Path, name: str) -> None:
    grid = _rgba_grid(pole_outputs / f"{name}.tga")
    art_w, art_h = POLE_ART[name]
    assert all(grid[y][x][3] == 0 for y in range(24, art_h - 24) for x in range(24, art_w - 24)), "the middle must be empty"
    top = [max(grid[y][x][3] for y in range(0, 8)) for x in range(8, art_w - 8)]
    assert any(v == 0 for v in top) and any(v == 255 for v in top), "dashed, not continuous"
    # the dash runs 2 on, 3 off along the top: 8 texels on, 12 off
    ink = sum(1 for v in top if v > 128)
    assert 0.3 < ink / len(top) < 0.5, ink / len(top)


@pytest.mark.parametrize("name", ["pole_dash_48", "pole_dash_30"])
def test_pole_head_dash_is_chamfered_top_left_and_bottom_right(pole_outputs: Path, name: str) -> None:
    grid = _rgba_grid(pole_outputs / f"{name}.tga")
    art_w, art_h = POLE_ART[name]
    # the cut corners carry no ink at their very corner, the sharp ones (top right, bottom left) do
    assert all(grid[y][x][3] == 0 for y in range(0, 4) for x in range(0, 4))
    assert all(grid[y][x][3] == 0 for y in range(art_h - 4, art_h) for x in range(art_w - 4, art_w))
    assert max(grid[y][x][3] for y in range(0, 10) for x in range(art_w - 10, art_w)) > 128
    assert max(grid[y][x][3] for y in range(art_h - 10, art_h) for x in range(0, 10)) > 128


def test_committed_pole_art_matches_the_generator(pole_outputs: Path) -> None:
    outs = sorted(pole_outputs.glob("*.tga"))
    assert len(outs) == len(POLE_ART)
    for out in outs:
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_led_segments.py: the LED atlas
#
# Expectations hardcoded here: slot n of the 64x64 atlas (column n % 4, row n // 4, 16x16 texels) holds segment n of
# a, b, c, d, e, f, g1, g2, i, l, h, j, k, m with this many opaque texels, inside the 10x12 cell, alpha only 0 or 255,
# and no texel of any slot is shared between two segments (the atlas has one segment per slot, and a cell drawn from
# all fourteen has 112 distinct texels).
# ---------------------------------------------------------------------------

LED_SEGMENT_TEXELS = [12, 8, 8, 12, 8, 8, 6, 6, 6, 6, 8, 8, 8, 8]


@pytest.fixture(scope="module")
def led_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("led_segments")
    _run_generator(GENERATOR_DIR / "generate_led_segments.py", work)
    return work


def test_led_atlas_slots_hold_the_fourteen_disjoint_segments(led_outputs: Path) -> None:
    path = led_outputs / "led_segments.tga"
    union: set[tuple[int, int]] = set()
    for slot, expected in enumerate(LED_SEGMENT_TEXELS):
        ox, oy = (slot % 4) * 16, (slot // 4) * 16
        cell = {
            (x, y)
            for y in range(16)
            for x in range(16)
            if _alpha_at(path, ox + x, oy + y) > 0
        }
        assert len(cell) == expected, f"slot {slot}: {len(cell)} opaque texels, expected {expected}"
        assert all(x < 10 and y < 12 for x, y in cell), f"slot {slot} leaves the 10 x 12 cell"
        assert all(_alpha_at(path, ox + x, oy + y) == 255 for x, y in cell), f"slot {slot} has partial alpha"
        assert not (union & cell), f"slot {slot} shares texels with an earlier segment"
        union |= cell
    assert len(union) == 112
    for slot in (14, 15):
        ox, oy = (slot % 4) * 16, (slot // 4) * 16
        assert all(_alpha_at(path, ox + x, oy + y) == 0 for x in range(16) for y in range(16)), f"slot {slot} not empty"


def test_led_segment_glow_atlas_is_the_segments_blurred_with_a_two_texel_margin(led_outputs: Path) -> None:
    seg = led_outputs / "led_segments.tga"
    glow = led_outputs / "led_segment_glow.tga"
    for slot, texels in enumerate(LED_SEGMENT_TEXELS):
        ox, oy = (slot % 4) * 16, (slot // 4) * 16
        total, peak, outside = 0, 0, 0
        for y in range(16):
            for x in range(16):
                a = _alpha_at(glow, ox + x, oy + y)
                total += a
                peak = max(peak, a)
                if x >= 14 or y >= 16:
                    outside += a
        # a blur keeps the mass: the segment's texels, to a few percent (a little reaches the slot's edge)
        assert abs(total / 255 - texels) < 0.06 * texels, f"slot {slot}: mass {total / 255:.1f} vs {texels} texels"
        assert 0.45 * 255 < peak < 0.95 * 255, f"slot {slot}: peak {peak}"
        assert outside == 0, f"slot {slot} spills past the 14 x 16 glow rect"
        # the glow reaches past the segment into the margin, soft: no segment texel is fully opaque
        halo = 0
        for y in range(16):
            for x in range(14):
                if _alpha_at(glow, ox + x, oy + y) > 0 and not (
                    x >= 2 and y >= 2 and _alpha_at(seg, ox + x - 2, oy + y - 2) > 0
                ):
                    halo += 1
        assert halo > texels, f"slot {slot} has no halo"
    block = sum(_alpha_at(glow, 2 * 16 + x, 3 * 16 + y) for x in range(16) for y in range(16))
    assert abs(block / 255 - 4) < 0.25, "slot 14: the 2 x 2 block's mass"
    assert all(_alpha_at(glow, 3 * 16 + x, 3 * 16 + y) == 0 for x in range(16) for y in range(16)), "slot 15 not empty"


def test_led_glow_is_a_soft_box_with_no_hard_edge(led_outputs: Path) -> None:
    path = led_outputs / "led_glow.tga"
    centre = _alpha_at(path, 32, 16)
    assert 0.9 * 255 < centre <= 255, centre
    for x, y in ((0, 0), (63, 0), (0, 31), (63, 31), (0, 16), (63, 16), (32, 0), (32, 31)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    row = [_alpha_at(path, x, 16) for x in range(64)]
    col = [_alpha_at(path, 32, y) for y in range(32)]
    assert max(abs(a - b) for a, b in zip(row, row[1:])) < 0.16 * 255, "a hard step along the middle row"
    assert max(abs(a - b) for a, b in zip(col, col[1:])) < 0.16 * 255, "a hard step along the middle column"
    assert row[:32] == sorted(row[:32]) and row[32:] == sorted(row[32:], reverse=True), "not a single soft hump"


def test_led_well_is_the_pages_violet_gradient_in_a_two_corner_cut_plate(led_outputs: Path) -> None:
    path = led_outputs / "led_well.tga"
    # the page's tile fill: #3a2860 at 0.62 through #1a1236 at 0.8 to #0a0516 at 0.9, top to bottom, chamfer 6 at the top
    # left and the bottom right
    r0, g0, b0, a0 = _pixel(path, 20, 0)
    assert abs(r0 - 0x3a) <= 6 and abs(g0 - 0x28) <= 6 and abs(b0 - 0x60) <= 6, (r0, g0, b0)
    assert abs(a0 - 0.62 * 255) <= 10, a0
    r1, g1, b1, a1 = _pixel(path, 12, 31)
    assert abs(r1 - 0x0a) <= 6 and abs(g1 - 0x05) <= 6 and abs(b1 - 0x16) <= 6, (r1, g1, b1)
    assert abs(a1 - 0.9 * 255) <= 10, a1
    # the middle row of the texture is the page's 0.5 stop
    rm, gm, bm, am = _pixel(path, 16, 16)
    assert abs(rm - 0x1a) <= 12 and abs(am - 0.8 * 255) <= 12, (rm, gm, bm, am)
    assert _pixel(path, 0, 0)[3] == 0 and _pixel(path, 31, 31)[3] == 0, "the cut corners are clear"
    assert _pixel(path, 31, 0)[3] > 150 and _pixel(path, 0, 31)[3] > 200, "the square corners are filled"


# --- the runtime icon style: ramps and key covers ----------------------------

ICON_STYLE_GENERATOR = GENERATOR_DIR / "generate_icon_style.py"
ICON_FAMILIES = ("house_cyan", "house_violet", "house_pink", "fire", "earth", "frost", "air", "lightning", "water")


@pytest.fixture(scope="module")
def icon_style_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("icon_style")
    _run_generator(ICON_STYLE_GENERATOR, work)
    return work


def _pixel(path: Path, x: int, y: int) -> tuple[int, int, int, int]:
    """(r, g, b, a) of a texel of a 32 bit top-left TGA."""
    data = path.read_bytes()
    width = struct.unpack_from("<H", data, 12)[0]
    o = 18 + (y * width + x) * 4
    return data[o + 2], data[o + 1], data[o], data[o + 3]


def _synthwave_families():
    spec = importlib.util.spec_from_file_location("synthwave_icons_for_test", GENERATOR_DIR / "synthwave_icons.py")
    module = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(GENERATOR_DIR))
    try:
        spec.loader.exec_module(module)
    finally:
        sys.path.remove(str(GENERATOR_DIR))
    return module.FAMILIES


@pytest.mark.parametrize("family", ICON_FAMILIES)
def test_icon_ramp_runs_from_the_hot_colour_to_the_mid_colour(icon_style_outputs: Path, family: str) -> None:
    mid, hot = (tuple(round(float(c) * 255) for c in rgb) for rgb in _synthwave_families()[family][1:])
    path = icon_style_outputs / f"iconramp_{family}.tga"
    top_left, bottom_right = _pixel(path, 0, 0), _pixel(path, 7, 7)
    assert top_left[3] == bottom_right[3] == 255, "a ramp is opaque (MOD ignores alpha, and the ramp must not punch holes)"
    # the corners are one texel from the ends of the diagonal: close to hot at the top left, close to mid at the bottom right
    assert all(abs(a - b) <= 28 for a, b in zip(top_left[:3], hot)), (top_left, hot)
    assert all(abs(a - b) <= 28 for a, b in zip(bottom_right[:3], mid)), (bottom_right, mid)
    # and it really is a gradient, mostly top to bottom
    assert _pixel(path, 0, 0)[:3] != _pixel(path, 0, 7)[:3] and _pixel(path, 0, 3)[:3] != _pixel(path, 0, 4)[:3]


def test_icon_cover_is_clear_inside_the_key_and_solid_outside_it(icon_style_outputs: Path) -> None:
    path = icon_style_outputs / "iconcover_key.tga"
    alpha = lambda x, y: _pixel(path, x, y)[3]  # noqa: E731
    # the cover spans the whole key box; the middle of the key is the icon's: nothing over it
    assert alpha(64, 64) == 0
    # the key leans /: its top left and bottom right wedges are outside the shape, solid there
    assert alpha(3, 4) == 255 and alpha(124, 123) == 255 and alpha(10, 20) == 255 and alpha(117, 108) == 255
    # the top right and the bottom left corners of the box are inside the key: clear (this is what a mirrored cover gets wrong)
    assert alpha(104, 30) <= 8 and alpha(30, 98) <= 8 and alpha(100, 20) <= 8 and alpha(22, 108) <= 8, (
        alpha(104, 30), alpha(30, 98), alpha(100, 20), alpha(22, 108))


def test_icon_rectangle_is_the_bounding_box_of_the_keys_inside(icon_style_outputs: Path) -> None:
    """The icon is a rectangle over key columns COVER_RECTS["key"]; no part of the key's inside may lie outside it (that would
    be an uncovered plate wedge) and the rectangle may not be wider than the inside by more than a design px each side."""
    gen = importlib.util.module_from_spec(importlib.util.spec_from_file_location("gis", ICON_STYLE_GENERATOR))
    gen.__spec__.loader.exec_module(gen)
    inside = gen.key_inside(MEDIA_DIR)
    cols = [x for x in range(inside.shape[1]) if inside[:, x].max() > 0.02]
    x0, x1 = gen.COVER_RECTS["key"]
    assert x0 * gen.SCALE <= cols[0] and (cols[-1] + 1) <= x1 * gen.SCALE, (cols[0] / gen.SCALE, (cols[-1] + 1) / gen.SCALE, x0, x1)
    assert cols[0] - x0 * gen.SCALE < gen.SCALE and x1 * gen.SCALE - (cols[-1] + 1) < gen.SCALE
    # and the slant: the inside leans / (its top row sits right of its bottom row)
    top, bottom = inside[0:8, :].sum(axis=0), inside[-8:, :].sum(axis=0)
    centre = lambda v: float((v * range(len(v))).sum() / v.sum())  # noqa: E731
    assert centre(top) > centre(bottom) + 40, (centre(top), centre(bottom))


def test_icon_cover_is_symmetric_under_a_half_turn(icon_style_outputs: Path) -> None:
    # the key is a parallelogram and the box is its bounding box
    path = icon_style_outputs / "iconcover_key.tga"
    worst = max(abs(_pixel(path, x, y)[3] - _pixel(path, 127 - x, 127 - y)[3]) for y in range(128) for x in range(128))
    assert worst <= 40, worst


def test_icon_cover_is_the_plate_colour_everywhere(icon_style_outputs: Path) -> None:
    path = icon_style_outputs / "iconcover_key.tga"
    assert {_pixel(path, x, y)[:3] for x in range(0, 128, 7) for y in range(0, 128, 7)} == {(0x0D, 0x06, 0x20)}


def test_committed_ramps_and_covers_match_their_generator(icon_style_outputs: Path) -> None:
    outs = sorted(icon_style_outputs.glob("*.tga"))
    assert len(outs) == 10
    for out in outs:
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# --- the Priest shield's ghost (the calm, empty look) ---------------------------

PRIEST_GENERATOR = GENERATOR_DIR / "generate_priest_shield.py"
PRIEST_FILES = ("priest_shield", "priest_shield_glint", "priest_shield_rays", "priest_shield_ws", "priest_shield_lit",
                "priest_mending", "priest_heart_cd", "priest_medallion")
# priest_shield.tga is 4 x 4 cells of 128 texels; the shield centre is 64 texels into a cell; one sprite px is 2 x 2 texels.
# The cell numbers are the atlas order the Lua module reads (appended: the ghost cells never move an old cell).
CELL_DARK, CELL_RIM_CLEAR, CELL_RIM_DASH, CELL_FLASH, CELL_GHOST, CELL_GHOST_RIM = 0, 1, 4, 7, 10, 11
RIM_ICE = (0x5F, 0xD4, 0xE8)
GHOST_FACE = (6, 14, 30, 115)       # rgba(6,14,30,.45) of the mockup's option C
GHOST_BAND = (0x4A, 0x6A, 0x8C, 140)  # #4a6a8c at .55
GHOST_BOSS = (*RIM_ICE, 115)        # #5fd4e8 at .45


@pytest.fixture(scope="module")
def priest_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("priest_shield")
    _run_generator(PRIEST_GENERATOR, work)
    return work


def _shield_texel(path: Path, cell: int, x: int, y: int) -> tuple[int, int, int, int]:
    """The texel at the top left of sprite px (x, y) (from the shield centre) in cell `cell` of priest_shield.tga."""
    return _pixel(path, (cell % 4) * 128 + 64 + 2 * x, (cell // 4) * 128 + 64 + 2 * y)


def _shield_alpha_set(path: Path, cell: int) -> set[tuple[int, int]]:
    """The sprite px of a cell that carry any alpha."""
    return {(x, y) for y in range(-32, 32) for x in range(-32, 32) if _shield_texel(path, cell, x, y)[3] > 0}


def test_committed_priest_art_matches_its_generator(priest_outputs: Path) -> None:
    for name in PRIEST_FILES:
        assert (priest_outputs / f"{name}.tga").read_bytes() == (MEDIA_DIR / f"{name}.tga").read_bytes(), name


def test_priest_atlas_keeps_the_dark_shield_the_other_states_share(priest_outputs: Path) -> None:
    path = priest_outputs / "priest_shield.tga"
    assert _shield_texel(path, CELL_DARK, 0, -17) == (0x0E, 0x1A, 0x34, 255), "a plank"
    assert _shield_texel(path, CELL_DARK, -19, -5) == (0x05, 0x0A, 0x18, 255), "a seam"
    assert _shield_texel(path, CELL_DARK, 0, 0) == (0x10, 0x1C, 0x3A, 255), "the boss"
    assert _shield_texel(path, CELL_DARK, 0, -25) == (0x1E, 0x2A, 0x4A, 255), "the band"
    dash = _shield_alpha_set(path, CELL_RIM_DASH)
    assert dash and dash < _shield_alpha_set(path, CELL_RIM_CLEAR), "the dashed rim keeps its gaps"


def test_priest_ghost_face_is_one_faint_wash_no_planks_and_no_seams(priest_outputs: Path) -> None:
    path = priest_outputs / "priest_shield.tga"
    for x, y in ((0, -17), (-19, -5), (-10, 17), (10, -5), (19, 12), (0, 0), (4, 4), (-5, -9), (0, -24), (5, -24)):
        assert _shield_texel(path, CELL_GHOST, x, y) == GHOST_FACE, (x, y)
    flash = _shield_alpha_set(path, CELL_FLASH)           # the flash disc is the whole interior, rim excluded
    assert _shield_alpha_set(path, CELL_GHOST) == flash, "the wash covers the interior and nothing else"


def test_priest_ghost_band_and_boss_are_thin_rings(priest_outputs: Path) -> None:
    path = priest_outputs / "priest_shield.tga"
    for x, y in ((0, -25), (0, 25), (-25, 0), (25, 0), (14, -21), (-14, 21)):
        assert _shield_texel(path, CELL_GHOST, x, y) == GHOST_BAND, ("band", x, y)
    for x, y in ((10, 0), (-11, 0), (0, 10), (0, -11)):
        assert _shield_texel(path, CELL_GHOST, x, y) == GHOST_BOSS, ("boss edge", x, y)
    # only the outermost band row and only the boss's own edge: the bands' inner px and the boss's body stay the wash
    assert sum(1 for xy in _shield_alpha_set(path, CELL_GHOST)
               if _shield_texel(path, CELL_GHOST, *xy) == GHOST_BOSS) in range(50, 90)


def test_priest_ghost_rivets_are_single_dots_with_no_shadow(priest_outputs: Path) -> None:
    path = priest_outputs / "priest_shield.tga"
    # the rivet (a8d8f0 at .7) over the band ring (4a6a8c at .55): alpha .865, colour mixed by their weights
    expected = (150, 195, 221, 221)
    rivets = [(sx * dx, sy * dy) for dx, dy in ((10, 23), (23, 10)) for sx in (1, -1) for sy in (1, -1)]
    assert len(set(rivets)) == 8
    for x, y in rivets:
        got = _shield_texel(path, CELL_GHOST, x, y)
        assert all(abs(a - b) <= 2 for a, b in zip(got, expected)), ((x, y), got)
        # no shadow one px down and right: that px is the plain wash again
        assert _shield_texel(path, CELL_GHOST, x + 1, y + 1)[3] <= GHOST_BAND[3], ((x, y), "shadow")
    dots = [xy for xy in _shield_alpha_set(path, CELL_GHOST) if _shield_texel(path, CELL_GHOST, *xy)[3] > 200]
    assert sorted(dots) == sorted(rivets), "nothing else in the ghost is that solid"


def test_priest_ghost_rim_is_solid_two_px_and_fainter_inside(priest_outputs: Path) -> None:
    path = priest_outputs / "priest_shield.tga"
    ghost = _shield_alpha_set(path, CELL_GHOST_RIM)
    assert ghost == _shield_alpha_set(path, CELL_RIM_CLEAR), "the same 2 px ring as the clear rim: solid, no dashes"
    assert not ghost & _shield_alpha_set(path, CELL_GHOST), "the rim and the wash never overlap"
    assert len(ghost) > len(_shield_alpha_set(path, CELL_RIM_DASH))
    outer, inner = (*RIM_ICE, 191), (*RIM_ICE, 77)
    for x, y in ((0, -27), (0, 27), (-27, 0), (27, 0)):
        assert _shield_texel(path, CELL_GHOST_RIM, x, y) == outer, ("outer", x, y)
    for x, y in ((0, -26), (0, 26), (-26, 0), (26, 0)):
        got = _shield_texel(path, CELL_GHOST_RIM, x, y)
        assert got[:3] == RIM_ICE and abs(got[3] - 77) <= 1, ("inner", x, y, got)
    seen = {_shield_texel(path, CELL_GHOST_RIM, *xy)[3] for xy in ghost}
    assert len(seen) == 2 and max(seen) == 191 and abs(min(seen) - 77) <= 1, seen


# --- the Priest right slot's medallions (design mockup "Priest right slot", variant A) ------------------------------------

# priest_medallion.tga is 6 x 3 cells of 80 texels (a 40 sprite px box); the ring's centre pixel is sprite px 20 of a cell. The
# cell numbers are the order the Lua module reads (MEDALLION_CELLS of the generator).
MED_CELLS = ["ghost", "body", "rimOuter", "rimInner", "dash", "glow", "skullLit", "skullDim", "skullDots", "skullHalo",
             "shieldLit", "shieldAmber", "shieldDim", "shieldDots", "shieldHalo"]
MED_C = 20


def _med_alpha_set(path: Path, cell: int) -> set[tuple[int, int]]:
    """The sprite px (from the cell's top left) of a medallion cell that carry any alpha."""
    ox, oy = (cell % 6) * 80, (cell // 6) * 80
    return {(x, y) for y in range(40) for x in range(40) if _pixel(path, ox + 2 * x, oy + 2 * y)[3] > 0}


def test_priest_medallion_cell_order_matches_the_generator() -> None:
    src = PRIEST_GENERATOR.read_text(encoding="utf-8")
    m = re.search(r"MEDALLION_CELLS = \[(.*?)\]", src, re.S)
    assert m and re.findall(r'"(\w+)"', m.group(1)) == MED_CELLS


def test_priest_medallion_cells_are_centred_on_the_rings_centre_pixel(priest_outputs: Path) -> None:
    """Both glyphs are 15 px wide in a 35 px ring: an odd width on an odd width, so the margins left and right (and top and
    bottom) are equal to the pixel, and nothing sits half a pixel off. The dotted looks are a checkerboard of the glyph and are
    not held to its bounding box."""
    path = priest_outputs / "priest_medallion.tga"
    for i, name in enumerate(MED_CELLS):
        if name.endswith("Dots"):
            continue
        xs = _med_alpha_set(path, i)
        assert xs, name
        x0, x1 = min(x for x, _ in xs), max(x for x, _ in xs)
        y0, y1 = min(y for _, y in xs), max(y for _, y in xs)
        assert x0 + x1 == 2 * MED_C and y0 + y1 == 2 * MED_C, (name, x0, x1, y0, y1)
        if name == "dash":                                # the dashes run round the ring by angle: not a mirror image
            continue
        assert {(2 * MED_C - x, y) for x, y in xs} == xs, (name, "mirror symmetric left to right")
        if name in ("ghost", "body", "rimOuter", "rimInner", "glow"):
            assert {(x, 2 * MED_C - y) for x, y in xs} == xs, (name, "mirror symmetric top to bottom")


def test_priest_medallion_glyphs_are_15_px_and_the_ring_is_35(priest_outputs: Path) -> None:
    path = priest_outputs / "priest_medallion.tga"
    for name in ("skullLit", "skullDim", "shieldLit", "shieldAmber", "shieldDim"):
        xs = _med_alpha_set(path, MED_CELLS.index(name))
        assert max(x for x, _ in xs) - min(x for x, _ in xs) + 1 == 15, name
        assert max(y for _, y in xs) - min(y for _, y in xs) + 1 == 15, name
    ring = _med_alpha_set(path, MED_CELLS.index("rimOuter"))
    assert max(x for x, _ in ring) - min(x for x, _ in ring) + 1 == 35
    body = _med_alpha_set(path, MED_CELLS.index("body"))
    assert not body & ring, "the body stops where the rim starts"
    assert {(x, y) for x, y in ring if not (x, y) in _med_alpha_set(path, MED_CELLS.index("dash"))}, "the dashed rim keeps gaps"


def test_priest_medallion_boss_is_centred_on_the_ring(priest_outputs: Path) -> None:
    """The boss disc is centred on the ring's centre pixel (odd, 25 px), not on the corner between two pixels."""
    path = priest_outputs / "priest_medallion.tga"
    boss_edge = (0x3A, 0x5A, 0x88, 255)
    ox, oy = (MED_CELLS.index("body") % 6) * 80, (MED_CELLS.index("body") // 6) * 80
    row = [x for x in range(40) if _pixel(path, ox + 2 * x, oy + 2 * MED_C)[:4] == boss_edge]
    col = [y for y in range(40) if _pixel(path, ox + 2 * MED_C, oy + 2 * y)[:4] == boss_edge]
    assert row == [MED_C - 12, MED_C + 12] and col == [MED_C - 12, MED_C + 12], (row, col)


# --- nothing derived from the game's art is shipped ----------------------------

# The only textures that are not written by a generate_*.py: the two micro keys drawn from our own hand drawn shapes
# (tools/assets/deck_glyph_sources.py), baked by `synthwave_icons.py --bake-own`. No game art goes into them.
OWN_BAKED = {"glyphart_character", "glyphart_legacy"}
# The talent spec backgrounds: procedural scenes in tools/assets/talentbg/scenes/*.js, baked by bake.mjs (talentbg-harness.py
# checks the committed sheets equal a fresh bake). The manifest it writes names every one.
TALENTBG_MANIFEST = MEDIA_DIR.parent.parent / "Modules/Skins/TalentBgArt.lua"
# The character window backdrop: the same kind of procedural scene in tools/assets/charbg/scenes/*.js, baked by its bake.mjs
# (charbg-harness.py checks it). Its manifest names the one sheet.
# ---------------------------------------------------------------------------
# generate_led_segments_tall.py: the ammo tab's tall LED atlas
#
# Hardcoded: slot n of the 128x128 atlas (column n % 4, row n // 4, 32x32 texels) holds segment n of a, b, c, d, e, f,
# g1, g2, i, l, h, j, k, m with this many opaque texels, inside the 11x22 cell, alpha 0 or 255, no texel shared.
# ---------------------------------------------------------------------------

LED_TALL_TEXELS = [14, 16, 16, 14, 16, 16, 6, 6, 6, 6, 8, 8, 8, 8]


@pytest.fixture(scope="module")
def led_tall_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("led_segments_tall")
    _run_generator(GENERATOR_DIR / "generate_led_segments_tall.py", work)
    return work


def test_led_tall_atlas_slots_hold_the_fourteen_disjoint_segments(led_tall_outputs: Path) -> None:
    path = led_tall_outputs / "led_segments_tall.tga"
    union: set[tuple[int, int]] = set()
    for slot, expected in enumerate(LED_TALL_TEXELS):
        ox, oy = (slot % 4) * 32, (slot // 4) * 32
        cell = {(x, y) for y in range(32) for x in range(32) if _alpha_at(path, ox + x, oy + y) > 0}
        assert len(cell) == expected, f"slot {slot}: {len(cell)} opaque texels, expected {expected}"
        assert all(x < 11 and y < 22 for x, y in cell), f"slot {slot} leaves the 11 x 22 cell"
        assert all(_alpha_at(path, ox + x, oy + y) == 255 for x, y in cell), f"slot {slot} has partial alpha"
        assert not (union & cell), f"slot {slot} shares texels with an earlier segment"
        union |= cell
    for slot in (14, 15):
        ox, oy = (slot % 4) * 32, (slot // 4) * 32
        assert all(_alpha_at(path, ox + x, oy + y) == 0 for x in range(32) for y in range(32)), f"slot {slot} not empty"


def test_led_tall_glow_is_the_segments_blurred_inside_a_15_by_26_rect(led_tall_outputs: Path) -> None:
    glow = led_tall_outputs / "led_segment_glow_tall.tga"
    for slot, texels in enumerate(LED_TALL_TEXELS):
        ox, oy = (slot % 4) * 32, (slot // 4) * 32
        total = outside = peak = 0
        for y in range(32):
            for x in range(32):
                a = _alpha_at(glow, ox + x, oy + y)
                total += a
                peak = max(peak, a)
                if x >= 15 or y >= 26:
                    outside += a
        assert abs(total / 255 - texels) < 0.08 * texels, f"slot {slot}: mass {total / 255:.1f} vs {texels} texels"
        assert 0.3 * 255 < peak < 0.95 * 255, f"slot {slot}: peak {peak}"
        assert outside == 0, f"slot {slot} spills past the 15 x 26 glow rect"


CHARBG_MANIFEST = MEDIA_DIR.parent.parent / "Modules/Skins/CharBgArt.lua"
# The Help page picture atlas: our own module art cut from the showcase renders (tools/assets/help_frames/), baked by
# help_pictures.py (helppage-harness.py checks the committed atlas equals a fresh bake). Its manifest names the file.
HELP_MANIFEST = MEDIA_DIR.parent.parent / "Modules/Config/HelpPicturesArt.lua"


def _generated_stems() -> set[str]:
    stems: set[str] = set()
    for name, dims in EXPECTED_DIMS.items():
        stems |= set(dims) if isinstance(dims, dict) else {name}
    return stems


def test_every_shipped_texture_is_our_own_art() -> None:
    """The manifest of allowed texture files: what a generator in this directory writes, and the two own-art baked keys.
    A texture that came from a game file (a spell icon, a micro button, a class icon) is neither, so this fails."""
    shipped = {p.stem for p in MEDIA_DIR.glob("*.tga")}
    talentbg = set(re.findall(r'"(talentbg_[a-z_]+)"', TALENTBG_MANIFEST.read_text(encoding="utf-8")))
    charbg = set(re.findall(r'"(charbg_[a-z_]+)"', CHARBG_MANIFEST.read_text(encoding="utf-8")))
    helppics = set(re.findall(r'file = "([a-z_]+)"', HELP_MANIFEST.read_text(encoding="utf-8")))
    unknown = sorted(shipped - _generated_stems() - OWN_BAKED - talentbg - charbg - helppics)
    assert not unknown, f"textures with no own-art source (a generator or the own-art bake): {unknown[:10]} ({len(unknown)})"
    assert OWN_BAKED <= shipped


def test_no_other_image_format_is_shipped_in_the_textures_folder() -> None:
    other = sorted(p.name for p in MEDIA_DIR.iterdir() if p.is_file() and p.suffix != ".tga")
    assert not other, other


def test_the_own_art_bake_writes_exactly_the_two_own_keys(tmp_path: Path) -> None:
    result = subprocess.run(
        [sys.executable, str(GENERATOR_DIR / "synthwave_icons.py"), "--bake-own"],
        env={**os.environ, "FS_ASSET_OUTPUT_DIR": str(tmp_path)}, capture_output=True, text=True, timeout=120,
    )
    assert result.returncode == 0, result.stderr
    assert {p.stem for p in tmp_path.glob("*.tga")} == OWN_BAKED
    for out in tmp_path.glob("*.tga"):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_control_checks.py: the shared controls kit's checkbox and radio art.
#
# Every number is the mockup's (mockups/shared-controls-2026-11-12.html, check() and radio()), hardcoded here.
# ---------------------------------------------------------------------------

CONTROL_CHECKS_GENERATOR = GENERATOR_DIR / "generate_control_checks.py"


@pytest.fixture(scope="module")
def control_check_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("control_checks")
    _run_generator(CONTROL_CHECKS_GENERATOR, out)
    return out


def _alpha_sum(path: Path) -> float:
    return sum(px[3] for row in _rgba_grid(path) for px in row) / 255


def test_control_check_textures_are_white_alpha_shapes(control_check_outputs: Path) -> None:
    for path in sorted(control_check_outputs.glob("ctl_*.tga")):
        assert _is_white(path), path.name
        assert _alpha_sum(path) > 5, path.name


def test_radio_diamond_fill_is_the_16_px_rhombus_through_the_side_midpoints(control_check_outputs: Path) -> None:
    path = control_check_outputs / "ctl_diamond_fill.tga"
    # |x - 8| + |y - 8| <= 8 has area 2 * 8 * 8 = 128 texels.
    assert abs(_alpha_sum(path) - 128) < 1.0
    for x, y in ((7, 7), (8, 8), (7, 8), (8, 7), (4, 8), (8, 3), (11, 8)):
        assert _alpha_at(path, x, y) == 255, (x, y)
    for x, y in ((0, 0), (15, 0), (0, 15), (15, 15), (2, 2), (13, 13)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    # mirror symmetric both ways and across the diagonal
    for y in range(16):
        for x in range(16):
            a = _alpha_at(path, x, y)
            assert a == _alpha_at(path, 15 - x, y) == _alpha_at(path, x, 15 - y) == _alpha_at(path, y, x), (x, y)


@pytest.mark.parametrize("name,stroke", (("ctl_diamond_ring1", 1.0), ("ctl_diamond_ring2", 2.0)))
def test_radio_diamond_rings_are_hollow_strokes_of_the_stated_width(
    control_check_outputs: Path, name: str, stroke: float
) -> None:
    path = control_check_outputs / f"{name}.tga"
    # a stroke of width w along a 45 degree edge is w * sqrt(2) wide measured along the axes, so the inner rhombus
    # has half-diagonal 8 - w * sqrt(2) and the ring is 128 minus 2 * that squared.
    inner = 8 - stroke * math.sqrt(2)
    assert abs(_alpha_sum(path) - (128 - 2 * inner * inner)) < 1.5
    assert _alpha_at(path, 8, 8) == 0 and _alpha_at(path, 7, 7) == 0, "hollow in the middle"
    assert _alpha_at(path, 1, 7) > 100 and _alpha_at(path, 14, 8) > 100, "the edge runs along the diagonal"


def test_radio_node_is_the_6_px_rhombus_at_the_top_left_of_its_canvas(control_check_outputs: Path) -> None:
    path = control_check_outputs / "ctl_diamond_node.tga"
    assert abs(_alpha_sum(path) - 18) < 0.8  # 2 * 3 * 3
    assert _alpha_at(path, 2, 2) == 255 and _alpha_at(path, 3, 3) == 255 and _alpha_at(path, 2, 3) == 255
    for x in range(8):
        for y in range(8):
            if x >= 6 or y >= 6:
                assert _alpha_at(path, x, y) == 0, (x, y)


def test_checkbox_tick_is_the_mockup_polyline_at_stroke_2(control_check_outputs: Path) -> None:
    path = control_check_outputs / "ctl_tick.tga"
    # (3, 8) -> (6, 11) -> (11, 6): pixels whose centre is on the stroke axis are solid.
    for x, y in ((3, 8), (4, 9), (5, 10), (6, 10), (7, 9), (8, 8), (9, 7), (10, 6)):
        assert _alpha_at(path, x, y) == 255, (x, y)
    for x, y in ((0, 0), (15, 15), (3, 3), (12, 12), (12, 6), (2, 7), (13, 4), (8, 3)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    assert _alpha_at(path, 6, 6) == 0, "open above the vertex"


def test_committed_control_check_textures_match_the_generator(control_check_outputs: Path) -> None:
    for out in control_check_outputs.glob("*.tga"):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_control_chevrons.py: the marching chevron strips of the shared controls kit.
#
# Mockup chevs(): "M x+i*8 y l4 h/2 l-4 h/2" at stroke 2, clipped to the strip, on a pitch of 8. Numbers hardcoded here.
# ---------------------------------------------------------------------------

CONTROL_CHEVRONS_GENERATOR = GENERATOR_DIR / "generate_control_chevrons.py"


@pytest.fixture(scope="module")
def control_chevron_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("control_chevrons")
    _run_generator(CONTROL_CHEVRONS_GENERATOR, out)
    return out


def test_control_chevrons_are_white_alpha_shapes(control_chevron_outputs: Path) -> None:
    for path in sorted(control_chevron_outputs.glob("ctl_chevron_*.tga")):
        assert _is_white(path), path.name
        assert _alpha_sum(path) > 4, path.name


def test_h8_chevron_follows_the_diagonals_of_the_mockup_polyline(control_chevron_outputs: Path) -> None:
    path = control_chevron_outputs / "ctl_chevron_h8.tga"
    # (0, 0) -> (4, 4) -> (0, 8): the axis pixels are solid, the tip reaches x 4 + sqrt(2) = 5.4 at row 3 and 4
    for x, y in ((1, 1), (2, 2), (3, 3), (3, 4), (2, 5), (1, 6)):
        assert _alpha_at(path, x, y) == 255, (x, y)
    # the stroke is 2 wide, so a pixel two columns off the axis is clear: the chevron opens to the left of the tip
    for x, y in ((0, 3), (0, 4), (6, 3), (7, 4), (6, 4)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    assert 0 < _alpha_at(path, 5, 3) < 255, "the mitred tip is anti-aliased"


def test_h8_chevron_is_mirror_symmetric_top_to_bottom(control_chevron_outputs: Path) -> None:
    path = control_chevron_outputs / "ctl_chevron_h8.tga"
    for y in range(8):
        for x in range(8):
            assert abs(_alpha_at(path, x, y) - _alpha_at(path, x, 7 - y)) <= 2, (x, y)


def test_chevron_tiles_repeat_every_8_pixels_so_a_strip_marches_seamlessly(control_chevron_outputs: Path) -> None:
    # the stroke that leaves the right edge of a tile continues into the left edge of the next: the first column has ink
    # exactly where the chevron's trailing arm crosses it, and that ink matches the arm's own slope
    path = control_chevron_outputs / "ctl_chevron_h8.tga"
    column0 = [_alpha_at(path, 0, y) for y in range(8)]
    assert column0[0] == 255 and column0[7] == 255, "the arm ends cross the left edge solid"
    assert column0[3] == 0 and column0[4] == 0, "and the tip row is clear at the left edge"


def test_h4_and_h3_chevrons_follow_their_shallower_arms(control_chevron_outputs: Path) -> None:
    h4 = control_chevron_outputs / "ctl_chevron_h4.tga"
    # (0, 0) -> (4, 2) -> (0, 4): the tip is two rows tall, the ends are cut by the strip
    assert _alpha_at(h4, 3, 1) == 255 and _alpha_at(h4, 3, 2) == 255
    assert _alpha_at(h4, 6, 1) < 8 and _alpha_at(h4, 7, 2) < 8, "clear of the arm, bar the next chevron's tail"
    h3 = control_chevron_outputs / "ctl_chevron_h3.tga"
    # the art stops at row 3: the fourth row of the canvas is clear
    assert all(_alpha_at(h3, x, 3) == 0 for x in range(8))
    assert any(_alpha_at(h3, x, 1) == 255 for x in range(8))


def test_committed_control_chevron_textures_match_the_generator(control_chevron_outputs: Path) -> None:
    for out in control_chevron_outputs.glob("*.tga"):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_control_inset.py: the inset's scanline tile.
#
# Mockup inset(): a 1 px line every 4 px, the first at y + 3 (for i = y + 3; i < y + h; i += 4). Tiled from the top left of the
# inset, the line is row 3 of every 4 row tile. Numbers hardcoded here.
# ---------------------------------------------------------------------------

CONTROL_INSET_GENERATOR = GENERATOR_DIR / "generate_control_inset.py"


@pytest.fixture(scope="module")
def control_inset_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("control_inset")
    _run_generator(CONTROL_INSET_GENERATOR, out)
    return out


def test_inset_scanline_is_a_white_alpha_tile_with_one_solid_row_in_four(control_inset_outputs: Path) -> None:
    path = control_inset_outputs / "ctl_scanline.tga"
    assert _is_white(path)
    for x in range(4):
        assert [_alpha_at(path, x, y) for y in range(4)] == [0, 0, 0, 255], x


def test_committed_inset_scanline_matches_the_generator(control_inset_outputs: Path) -> None:
    for out in control_inset_outputs.glob("*.tga"):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_control_glyphs.py: the field and dropdown glyphs of the shared controls kit.
#
# Mockup glyph() and the radar lens of field(), on a 16 x 16 canvas. A stroke of width 2 with butt ends and a mitred bend covers
# its centreline length x 2 texels. Numbers hardcoded here.
# ---------------------------------------------------------------------------

CONTROL_GLYPHS_GENERATOR = GENERATOR_DIR / "generate_control_glyphs.py"


@pytest.fixture(scope="module")
def control_glyph_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("control_glyphs")
    _run_generator(CONTROL_GLYPHS_GENERATOR, out)
    return out


def test_control_glyphs_are_white_alpha_shapes(control_glyph_outputs: Path) -> None:
    names = sorted(path.name for path in control_glyph_outputs.glob("ctl_*.tga"))
    assert names == ["ctl_chev.tga", "ctl_cross.tga", "ctl_lens.tga", "ctl_prompt.tga", "ctl_radar.tga", "ctl_radar_arm.tga"]
    for name in names:
        path = control_glyph_outputs / name
        assert _is_white(path), name
        assert _alpha_sum(path) > 8, name


def test_prompt_chevron_is_the_mockup_polyline_at_stroke_2(control_glyph_outputs: Path) -> None:
    path = control_glyph_outputs / "ctl_prompt.tga"
    # (5, 4) -> (10, 8) -> (5, 12): two arms of sqrt(41) = 6.40, so 2 * 2 * 6.40 = 25.6 texels of ink
    assert abs(_alpha_sum(path) - 25.6) < 1.0
    for x, y in ((7, 5), (7, 10), (8, 6), (8, 9)):
        assert _alpha_at(path, x, y) >= 200, (x, y)
    for x, y in ((0, 8), (3, 8), (5, 8), (12, 8), (7, 2), (7, 13)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    assert 0 < _alpha_at(path, 11, 7) < 255, "the mitred tip reaches x 11.6 and is anti-aliased"
    for y in range(16):
        for x in range(16):
            assert abs(_alpha_at(path, x, y) - _alpha_at(path, x, 15 - y)) <= 2, (x, y)


def test_dropdown_chevron_is_the_mockup_polyline_at_stroke_2(control_glyph_outputs: Path) -> None:
    path = control_glyph_outputs / "ctl_chev.tga"
    # (3, 6) -> (8, 11) -> (13, 6): two arms of 5 * sqrt(2), so 2 * 2 * 7.07 = 28.3 texels of ink
    assert abs(_alpha_sum(path) - 28.28) < 1.0
    for x, y in ((5, 8), (6, 9), (7, 10), (8, 10), (9, 9), (10, 8)):
        assert _alpha_at(path, x, y) >= 250, (x, y)
    for x, y in ((8, 6), (8, 7), (0, 6), (15, 6), (8, 13)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    for y in range(16):
        for x in range(16):
            assert abs(_alpha_at(path, x, y) - _alpha_at(path, 15 - x, y)) <= 2, (x, y)


def test_clear_cross_is_two_diagonals_through_the_centre(control_glyph_outputs: Path) -> None:
    path = control_glyph_outputs / "ctl_cross.tga"
    # two strokes of 8 * sqrt(2) = 11.31 at width 2 cross in a 2 x 2 square: 2 * 22.63 - 4 = 41.25 texels
    assert abs(_alpha_sum(path) - 41.25) < 1.5
    for x, y in ((7, 7), (8, 8), (7, 8), (8, 7), (5, 5), (10, 10), (10, 5), (5, 10)):
        assert _alpha_at(path, x, y) >= 250, (x, y)
    for x, y in ((3, 3), (12, 12), (8, 3), (3, 8), (8, 13)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    for y in range(16):
        for x in range(16):
            assert abs(_alpha_at(path, x, y) - _alpha_at(path, 15 - x, y)) <= 2, (x, y)


def test_search_lens_is_a_ring_about_7_7_and_a_handle_to_the_corner(control_glyph_outputs: Path) -> None:
    path = control_glyph_outputs / "ctl_lens.tga"
    # ring r 4.5 at stroke 2: pi * (5.5^2 - 3.5^2) = 56.5, the handle (10.5, 10.5) -> (14, 14) adds 9.9 less the 1.1 it shares
    assert abs(_alpha_sum(path) - 65.35) < 1.5
    for x, y in ((7, 2), (2, 7), (11, 7), (7, 11), (12, 12)):
        assert _alpha_at(path, x, y) >= 250, (x, y)
    for x, y in ((7, 7), (6, 6), (14, 14), (15, 15), (1, 1)):
        assert _alpha_at(path, x, y) == 0, (x, y)


def test_radar_lens_is_a_full_ring_and_an_inner_ring_at_half_alpha(control_glyph_outputs: Path) -> None:
    path = control_glyph_outputs / "ctl_radar.tga"
    # ring r 7 at stroke 1 is 2 pi 7 = 44.0 texels, the inner ring r 3 at half alpha 2 pi 3 / 2 = 9.4
    assert abs(_alpha_sum(path) - 53.4) < 1.5
    centre = [_alpha_at(path, x, y) for x in (7, 8) for y in (7, 8)]
    assert centre == [0, 0, 0, 0], "the lens is open"
    inner = max(_alpha_at(path, x, y) for x in range(4, 12) for y in range(4, 12))
    assert 40 <= inner <= 140, "the inner ring is at half alpha"
    for y in range(16):
        for x in range(16):
            assert abs(_alpha_at(path, x, y) - _alpha_at(path, 15 - x, y)) <= 2, (x, y)
            assert abs(_alpha_at(path, x, y) - _alpha_at(path, x, 15 - y)) <= 2, (x, y)


def test_radar_arm_is_a_2_px_line_from_the_centre_to_the_ring(control_glyph_outputs: Path) -> None:
    path = control_glyph_outputs / "ctl_radar_arm.tga"
    # (8, 8) -> (15, 8) at stroke 2: rows 7 and 8, columns 8 to 14, all solid; it turns about the canvas centre in Lua
    for x in range(8, 15):
        assert _alpha_at(path, x, 7) == 255 and _alpha_at(path, x, 8) == 255, x
    for x, y in ((7, 7), (7, 8), (15, 7), (15, 8), (10, 6), (10, 9), (0, 0)):
        assert _alpha_at(path, x, y) == 0, (x, y)


def test_committed_control_glyph_textures_match_the_generator(control_glyph_outputs: Path) -> None:
    for out in control_glyph_outputs.glob("*.tga"):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_gossip_glyphs.py: the NPC dialog's row glyphs.
#
# One 64 x 64 atlas, 4 x 4 cells of 16 x 16 texels in the order bubble, bag, book, house / plane, bang, qmark, coin / vault, swords,
# shield, cross / gavel, scroll, hanger, hammer. Each glyph is
# a 12 x 12 drawing at (2, 2) inside its cell, one texel a screen pixel. Numbers hardcoded here.
# ---------------------------------------------------------------------------

GOSSIP_GLYPHS_GENERATOR = GENERATOR_DIR / "generate_gossip_glyphs.py"
GOSSIP_GLYPH_ORDER = ("bubble", "bag", "book", "house", "plane", "bang", "qmark", "coin",
                      "vault", "swords", "shield", "cross", "gavel", "scroll", "hanger", "hammer")


@pytest.fixture(scope="module")
def gossip_glyph_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("gossip_glyphs")
    _run_generator(GOSSIP_GLYPHS_GENERATOR, out)
    return out


def _cell_alpha(path: Path, index: int) -> list[list[int]]:
    grid = _rgba_grid(path)
    cx, cy = index % 4, index // 4
    return [[grid[cy * 16 + y][cx * 16 + x][3] for x in range(16)] for y in range(16)]


def test_gossip_glyphs_are_white_alpha_shapes(gossip_glyph_outputs: Path) -> None:
    path = gossip_glyph_outputs / "gossip_glyphs.tga"
    assert [p.name for p in gossip_glyph_outputs.glob("*.tga")] == ["gossip_glyphs.tga"]
    assert _is_white(path)
    for index, name in enumerate(GOSSIP_GLYPH_ORDER):
        total = sum(sum(row) for row in _cell_alpha(path, index)) / 255
        assert 14 < total < 90, f"{name} carries {total:.1f} texels of ink"


def test_gossip_glyphs_stay_inside_their_12_px_box_and_never_touch_a_neighbour(gossip_glyph_outputs: Path) -> None:
    path = gossip_glyph_outputs / "gossip_glyphs.tga"
    for index, name in enumerate(GOSSIP_GLYPH_ORDER):
        cell = _cell_alpha(path, index)
        for y in range(16):
            for x in range(16):
                if x < 2 or x >= 14 or y < 2 or y >= 14:
                    assert cell[y][x] == 0, (name, x, y)
        # the drawing spans most of its box along one side, so a row of the dialog reads one size of glyph
        xs = [x for y in range(16) for x in range(16) if cell[y][x]]
        ys = [y for y in range(16) for x in range(16) if cell[y][x]]
        assert max(max(xs) - min(xs), max(ys) - min(ys)) >= 9, name


def test_quest_marks_are_the_bold_bang_and_hook(gossip_glyph_outputs: Path) -> None:
    path = gossip_glyph_outputs / "gossip_glyphs.tga"
    bang = _cell_alpha(path, 5)
    # a stem 4 texels wide at the head narrowing to 2 at the foot, then a 2 x 2 dot: 5 rows of solid ink in the middle
    for y in range(3, 9):
        assert bang[y][7] == 255 and bang[y][8] == 255, y
    assert bang[2][6] > 0 and bang[2][9] > 0, "the head is wider than the foot"
    assert bang[10][6] == 0 and bang[10][9] == 0
    assert all(bang[y][x] == 255 for y in (12, 13) for x in (7, 8)), "the dot is 2 x 2"
    assert all(bang[11][x] == 0 for x in range(16)), "a gap between the stem and the dot"
    for y in range(16):
        for x in range(8):
            assert abs(bang[y][x] - bang[y][15 - x]) <= 2, (x, y)
    qmark = _cell_alpha(path, 6)
    assert all(qmark[y][x] == 255 for y in (12, 13) for x in (7, 8)), "the dot is 2 x 2"
    assert any(qmark[y][x] > 200 for y in (2, 3) for x in (7, 8)), "the hook has a crown"
    assert qmark[6][8] == 0 or qmark[6][7] == 0, "the hook is open in the middle"


def test_coin_is_a_ring_with_a_mark(gossip_glyph_outputs: Path) -> None:
    path = gossip_glyph_outputs / "gossip_glyphs.tga"
    coin = _cell_alpha(path, 7)
    # ring about (8, 8) of radius 5.5 at stroke 1 is 2 pi 5.5 = 34.6 texels, the bars add about 13
    assert 44 < sum(sum(row) for row in coin) / 255 < 54
    for x, y in ((8, 2), (8, 13), (2, 8), (13, 8)):
        assert coin[y][x] > 150, (x, y)
    assert all(coin[y][x] == 0 for x, y in ((2, 2), (13, 2), (2, 13), (13, 13))), "the ring is round, the corners are open"


def test_committed_gossip_glyph_texture_matches_the_generator(gossip_glyph_outputs: Path) -> None:
    for out in gossip_glyph_outputs.glob("*.tga"):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_control_slot.py: the item slot's hazard tape, glint and lock glyph.
#
# Mockup slot(): the locked slot's three 3 px strokes, the epic glint band and the lock glyph. Numbers hardcoded here.
# ---------------------------------------------------------------------------

CONTROL_SLOT_GENERATOR = GENERATOR_DIR / "generate_control_slot.py"


@pytest.fixture(scope="module")
def control_slot_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("control_slot")
    _run_generator(CONTROL_SLOT_GENERATOR, out)
    return out


def test_control_slot_textures_are_white_alpha_shapes(control_slot_outputs: Path) -> None:
    names = sorted(path.name for path in control_slot_outputs.glob("ctl_*.tga"))
    assert names == ["ctl_glint.tga", "ctl_hazard.tga", "ctl_lock.tga"]
    for name in names:
        path = control_slot_outputs / name
        assert _is_white(path), name
        assert _alpha_sum(path) > 8, name


def _alpha_window_sum(path: Path, width: int, height: int) -> float:
    """The alpha of the top left width x height texels, in texel equivalents."""
    return sum(px[3] for row in _rgba_grid(path)[:height] for px in row[:width]) / 255


def test_hazard_tape_is_3_px_diagonals_on_x_plus_y_20_40_58_and_on_for_a_larger_icon(control_slot_outputs: Path) -> None:
    path = control_slot_outputs / "ctl_hazard.tga"
    # lines x + y = 20, 40 and 58 in icon coordinates, 3 px across (|x + y - c| <= 2.12 at the pixel centre)
    for x, y in ((10, 10), (5, 15), (20, 20), (25, 15), (28, 29)):
        assert _alpha_at(path, x, y) >= 240, (x, y)
    for x, y in ((3, 3), (0, 0), (10, 3), (5, 25), (31, 0), (15, 20)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    # a taller or wider icon is taped to its far corner too: the next lines are x + y = 78, 98 and 118
    for x, y in ((39, 39), (49, 49), (59, 59), (40, 38)):
        assert _alpha_at(path, x, y) >= 240, (x, y)
    # inside the mockup's 32 x 30 icon area the strokes are 3 wide and about 20 * sqrt(2) = 28.3 (x + y = 20, corner to
    # corner of the upper left triangle), 22 * sqrt(2) = 31.1 (x + y = 40, from (10, 30) to (32, 8)) and 4 * sqrt(2) = 5.7 (x + y
    # = 58, a corner nick at the lower right) long: 3 * (28.3 + 31.1 + 5.7) = 195 texels, less what the box edges trim off
    assert 170 < _alpha_window_sum(path, 32, 30) < 210


def test_glint_is_the_mockups_6_px_wide_slant_carried_down_the_canvas(control_slot_outputs: Path) -> None:
    path = control_slot_outputs / "ctl_glint.tga"
    # (4, 30) -> (14, 0) -> (20, 0) -> (10, 30): a parallelogram 6 wide and 30 tall inside the mockup's icon area
    assert abs(_alpha_window_sum(path, 32, 30) - 180) < 2
    for x, y in ((16, 1), (11, 15), (12, 15), (7, 28)):
        assert _alpha_at(path, x, y) >= 250, (x, y)
    for x, y in ((5, 15), (18, 15), (0, 0), (31, 31), (10, 1), (6, 2), (40, 10)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    # the same slope on down the canvas for a taller icon: 10 px left per 30 down, so row 40 holds x 0.7 to 6.7
    assert _alpha_at(path, 3, 40) >= 250 and _alpha_at(path, 12, 40) == 0


def test_lock_glyph_is_a_shackle_over_a_10_by_7_body(control_slot_outputs: Path) -> None:
    path = control_slot_outputs / "ctl_lock.tga"
    for x, y in ((5, 9), (8, 10), (12, 13), (3, 7), (12, 7)):
        assert _alpha_at(path, x, y) >= 250, (x, y)
    for x, y in ((8, 4), (8, 5), (0, 0), (15, 15), (2, 10), (14, 10)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    assert _alpha_at(path, 8, 1) >= 150 and _alpha_at(path, 8, 2) >= 150, "the arc's top"
    # body 70 texels, two legs 1.5 x 2 each, the arc half a ring of mean radius 3 at width 1.5: pi * 3 * 1.5 = 14.1
    assert abs(_alpha_sum(path) - (70 + 6 + 14.1)) < 3


def test_committed_control_slot_textures_match_the_generator(control_slot_outputs: Path) -> None:
    for out in control_slot_outputs.glob("*.tga"):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_control_tab.py: the slanted tab's caps.
#
# Mockup slant(): a tab 28 tall with a slant of 8; the leading cap is the 8 x 28 box at the top left of its canvas. Numbers hardcoded here.
# ---------------------------------------------------------------------------

CONTROL_TAB_GENERATOR = GENERATOR_DIR / "generate_control_tab.py"


@pytest.fixture(scope="module")
def control_tab_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("control_tab")
    _run_generator(CONTROL_TAB_GENERATOR, out)
    return out


def test_control_tab_textures_are_white_alpha_shapes_inside_the_8_by_28_cap(control_tab_outputs: Path) -> None:
    names = sorted(path.name for path in control_tab_outputs.glob("ctl_*.tga"))
    assert names == ["ctl_tab_diag.tga", "ctl_tab_edge.tga", "ctl_tab_fill.tga"]
    for name in names:
        path = control_tab_outputs / name
        assert _is_white(path), name
        assert _alpha_window_sum(path, 32, 32) == _alpha_window_sum(path, 8, 28), f"{name} has art outside the cap box"


def test_tab_fill_is_the_inside_of_the_diagonal_from_8_0_to_0_28(control_tab_outputs: Path) -> None:
    path = control_tab_outputs / "ctl_tab_fill.tga"
    for x, y in ((7, 10), (7, 27), (5, 16), (1, 27), (3, 22), (6, 9)):
        assert _alpha_at(path, x, y) >= 250, (x, y)
    for x, y in ((0, 0), (3, 5), (2, 14), (0, 20), (5, 3), (7, 28), (8, 10)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    # half of the 8 x 28 box
    assert abs(_alpha_window_sum(path, 8, 28) - 112) < 2


def test_tab_edge_is_a_1_px_diagonal_and_the_1_px_run_along_the_bottom(control_tab_outputs: Path) -> None:
    path = control_tab_outputs / "ctl_tab_edge.tga"
    for x in range(8):
        assert _alpha_at(path, x, 27) == 255 and _alpha_at(path, x, 28) == 0, x
    for x, y in ((7, 3), (6, 7), (4, 13), (1, 24)):
        assert _alpha_at(path, x, y) >= 150, (x, y)
    for x, y in ((5, 20), (7, 15), (2, 5), (0, 0)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    # the diagonal runs 28.2 long and 1 wide, the bottom run is 8 long, the two share about a texel at the corner
    assert 33 < _alpha_window_sum(path, 8, 28) < 38


def test_tab_diag_is_the_selected_tabs_1_px_pink_diagonal_alone(control_tab_outputs: Path) -> None:
    path = control_tab_outputs / "ctl_tab_diag.tga"
    for x, y in ((7, 1), (4, 10), (2, 17), (0, 25)):
        assert _alpha_at(path, x, y) >= 150, (x, y)
    for x in range(1, 8):
        assert _alpha_at(path, x, 27) <= 100, "no bottom run"
    for x, y in ((5, 20), (0, 0), (7, 15)):
        assert _alpha_at(path, x, y) == 0, (x, y)
    assert _alpha_at(path, 7, 0) <= 20, "it starts a texel below the top"
    assert 26 < _alpha_window_sum(path, 8, 28) < 30


def test_committed_control_tab_textures_match_the_generator(control_tab_outputs: Path) -> None:
    for out in control_tab_outputs.glob("*.tga"):
        assert out.read_bytes() == (MEDIA_DIR / out.name).read_bytes(), out.name


# ---------------------------------------------------------------------------
# generate_grid.py --theme: the per theme floors behind the action bars
#
# The default run (no argument) is Synthwave's grid.tga and is covered above by test_generator_writes_valid_tga plus the
# byte for byte pin in tools/themefloors-harness.py. `--theme all` bakes the other themes' floors under themes/<dir>/ of the
# output folder: these are the same files committed under Media/Textures/themes/, so a change to the generator that is not
# re-baked fails here.
# ---------------------------------------------------------------------------

FLOOR_GENERATOR = GENERATOR_DIR / "generate_grid.py"
# Independent oracle (not read from the generator): which floor files each themed folder holds.
FLOOR_FILES = {
    "viking": ("grid.tga",),        # Hearth, the iron and gold colourway: gold runes
    "runestone": ("grid.tga",),     # the red colourway: red runes
    "classic": ("grid.tga",),       # the stone hall with the bronze inlay
    "keep": ("grid.tga",),          # flagstones and the crimson runner
    "tome": ("grid.tga",),          # the gold lattice on oxblood
    "shades": ("grid.tga",),
    "neon25": ("grid.tga",), "neon50": ("grid.tga",), "neon75": ("grid.tga",),
    "ice": ("grid.tga",),
    "fire": ("grid.tga",),
    "mini": ("grid.tga",),
}


@pytest.fixture(scope="module")
def floor_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    pytest.importorskip("numpy")
    out = tmp_path_factory.mktemp("theme_floors")
    shutil.copyfile(FLOOR_GENERATOR, out / FLOOR_GENERATOR.name)
    result = subprocess.run(
        [sys.executable, FLOOR_GENERATOR.name, "--theme", "all"], cwd=out, capture_output=True, text=True, timeout=600,
        env={**os.environ, "FS_ASSET_OUTPUT_DIR": str(out)},
    )
    assert result.returncode == 0, result.stdout + result.stderr
    return out


def test_theme_floors_write_exactly_the_expected_files(floor_outputs: Path) -> None:
    written = {p.relative_to(floor_outputs).as_posix() for p in (floor_outputs / "themes").rglob("*.tga")}
    want = {f"themes/{theme}/{name}" for theme, names in FLOOR_FILES.items() for name in names}
    assert written == want
    assert not (floor_outputs / "grid.tga").exists(), "--theme all leaves Synthwave's grid.tga alone"


def test_theme_floors_are_power_of_two_32_bit_top_left_tgas(floor_outputs: Path) -> None:
    for path in (floor_outputs / "themes").rglob("*.tga"):
        data = path.read_bytes()
        assert data[2] == 2 and data[16] == 32 and data[17] == 0x28, path.name
        width, height = struct.unpack_from("<HH", data, 12)
        assert (width, height) == (2048, 256), (path, width, height)
        assert _is_power_of_two(width) and _is_power_of_two(height)
        assert len(data) == TGA_HEADER_SIZE + width * height * 4


def test_committed_theme_floors_match_the_generator(floor_outputs: Path) -> None:
    for path in (floor_outputs / "themes").rglob("*.tga"):
        rel = path.relative_to(floor_outputs)
        assert path.read_bytes() == (MEDIA_DIR / rel).read_bytes(), rel.as_posix()


def test_theme_argument_refuses_a_name_it_does_not_know(tmp_path: Path) -> None:
    pytest.importorskip("numpy")
    result = subprocess.run(
        [sys.executable, str(FLOOR_GENERATOR), "--theme", "nonsense"], cwd=tmp_path, capture_output=True, text=True,
        timeout=120, env={**os.environ, "FS_ASSET_OUTPUT_DIR": str(tmp_path)},
    )
    assert result.returncode != 0
    assert not list(tmp_path.rglob("*.tga"))


def test_console_tab_foot_rail_and_halo_add_up_to_the_foot(console_outputs):
    """Fire draws the foot as its rail plus its halo (the halo thinned like the straight runs) plus a solid line for the stub
    of the top edge, so rail + halo must be the foot texel for texel everywhere but the stub's core rows right of the
    diagonal's top, where the rail is empty (the solid line draws it)."""
    foot = _alpha_grid(console_outputs / "console_tab_foot.tga")
    rail = _alpha_grid(console_outputs / "console_tab_foot_rail.tga")
    halo = _alpha_grid(console_outputs / "console_tab_foot_halo.tga")
    size = len(foot)
    top_x = (10.0 + 39.2) / 59.2 * size                     # the diagonal's top end
    stub_rows = range(int(10.0 / 50.2 * size), int(11.5 / 50.2 * size) + 2)   # the stub's centreline at 10.5 of 50.2
    gap = 0
    for y, row in enumerate(foot):
        for x, a in enumerate(row):
            if x >= top_x - 4 and y in stub_rows:
                # where the diagonal meets the stub the two only lose texels; past its end the rail is empty
                assert rail[y][x] + halo[y][x] <= a + 1, (x, y)
                if x >= top_x + 2:
                    assert rail[y][x] == 0, ("rail drew the stub", x, y)
                gap = max(gap, a - rail[y][x] - halo[y][x])
                continue
            assert abs(a - rail[y][x] - halo[y][x]) <= 1, (x, y)
    assert gap > 200, "the stub's core is what rail + halo leave out"
    assert any(any(r) for r in rail) and any(any(h) for h in halo)


# ---------------------------------------------------------------------------
# generate_eta_skull.py: the data bar LVL segment's skull.
#
# The bitmap is the approved mockup's (SK in mockups/databar-level-eta-2026-12-18.html), hardcoded here, never read from the
# generator: X is a lit texel.
# ---------------------------------------------------------------------------

ETA_SKULL_GENERATOR = GENERATOR_DIR / "generate_eta_skull.py"
ETA_SKULL_BITMAP = (".XXXXX.", "XXXXXXX", "X.XXX.X", "X.XXX.X", "XXX.XXX", ".XXXXX.", ".X.X.X.")


@pytest.fixture(scope="module")
def eta_skull_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("eta_skull")
    _run_generator(ETA_SKULL_GENERATOR, work)
    return work


def test_eta_skull_is_the_mockup_bitmap_white_in_the_top_left_and_clear_elsewhere(eta_skull_outputs: Path) -> None:
    grid = _rgba_grid(eta_skull_outputs / "eta_skull.tga")
    assert len(grid) == 8 and all(len(row) == 8 for row in grid)
    for y, row in enumerate(grid):
        for x, (r, g, b, a) in enumerate(row):
            lit = y < 7 and x < 7 and ETA_SKULL_BITMAP[y][x] == "X"
            assert (r, g, b) == (255, 255, 255), ("every texel is white so the tint is exact", x, y)
            assert a == (255 if lit else 0), (x, y, a)


def test_committed_eta_skull_matches_its_generator(eta_skull_outputs: Path) -> None:
    assert (eta_skull_outputs / "eta_skull.tga").read_bytes() == (MEDIA_DIR / "eta_skull.tga").read_bytes()


# ---------------------------------------------------------------------------
# generate_loot_keys.py: the group loot roll keys' die and coin.
#
# The art is the approved 18 x 18 pixel art (tools/assets/loot_keys_art/*.png), kept as it is; the positions are hardcoded here,
# never read from the generator: the top left texel of each sprite in the 64 x 32 atlas, one texel in from a 32 texel cell.
# ---------------------------------------------------------------------------

LOOT_KEYS_GENERATOR = GENERATOR_DIR / "generate_loot_keys.py"
LOOT_KEYS_ART = GENERATOR_DIR / "loot_keys_art"
LOOT_KEYS_SPOTS = {"need_die": (1, 1), "greed_coin": (33, 1)}
LOOT_KEYS_SIZE = 18


@pytest.fixture(scope="module")
def loot_keys_outputs(tmp_path_factory: pytest.TempPathFactory) -> Path:
    work = tmp_path_factory.mktemp("loot_keys")
    _run_generator(LOOT_KEYS_GENERATOR, work)
    return work


@pytest.mark.parametrize("name", sorted(LOOT_KEYS_SPOTS))
def test_loot_keys_atlas_holds_each_approved_sprite_texel_for_texel(loot_keys_outputs: Path, name: str) -> None:
    from PIL import Image

    art = Image.open(LOOT_KEYS_ART / f"{name}.png").convert("RGBA")
    assert art.size == (LOOT_KEYS_SIZE, LOOT_KEYS_SIZE)
    grid = _rgba_grid(loot_keys_outputs / "loot_keys.tga")
    x0, y0 = LOOT_KEYS_SPOTS[name]
    for y in range(LOOT_KEYS_SIZE):
        for x in range(LOOT_KEYS_SIZE):
            assert grid[y0 + y][x0 + x] == art.getpixel((x, y)), (name, x, y)
    # the art is full colour, not a white mask a key would have to tint
    opaque = [grid[y0 + y][x0 + x] for y in range(LOOT_KEYS_SIZE) for x in range(LOOT_KEYS_SIZE) if grid[y0 + y][x0 + x][3] == 255]
    assert len({px[:3] for px in opaque}) >= 6 and any(px[:3] != (255, 255, 255) for px in opaque), name


def test_loot_keys_atlas_is_clear_outside_the_sprites_with_a_one_texel_gutter(loot_keys_outputs: Path) -> None:
    grid = _rgba_grid(loot_keys_outputs / "loot_keys.tga")
    rects = [(x, y, x + LOOT_KEYS_SIZE, y + LOOT_KEYS_SIZE) for x, y in LOOT_KEYS_SPOTS.values()]
    for y, row in enumerate(grid):
        for x, (_, _, _, a) in enumerate(row):
            if not any(x0 <= x < x1 and y0 <= y < y1 for x0, y0, x1, y1 in rects):
                assert a == 0, ("texel outside the sprites is not clear", x, y, a)
    # the gutter: the texels just outside each sprite's box exist (inside the atlas) on all four sides and are clear
    for x0, y0, x1, y1 in rects:
        assert x0 >= 1 and y0 >= 1 and x1 + 1 <= len(grid[0]) and y1 + 1 <= len(grid), (x0, y0)
    first, second = rects
    assert first[2] < second[0], "the sprites keep a clear texel between them"


def test_committed_loot_keys_match_their_generator(loot_keys_outputs: Path) -> None:
    out = loot_keys_outputs / "loot_keys.tga"
    assert out.read_bytes() == (MEDIA_DIR / "loot_keys.tga").read_bytes()
