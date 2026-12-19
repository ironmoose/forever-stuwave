# Skins

Restyles of Blizzard windows, one file per window family. Each file's header says what it holds, holds back and leaves out.

## Loot roll keys (`Loot.lua`, `LootRolls.lua`)
- The group loot roll toasts (`GroupLootFrame1` to `4`) wear cut keys over the stock NEED, GREED, TRANSMOG and PASS buttons. NEED and GREED draw a full colour pixel art sprite (a die and a coin), TRANSMOG and PASS keep the bitmap glyphs of `L.Glyph` (`Loot.lua`, tinted rects).
- The sprites are ONE atlas, `Media/Textures/loot_keys.tga` (64 x 32, one texel per physical pixel, nearest sampling), baked by `tools/assets/generate_loot_keys.py` from the approved art in `tools/assets/loot_keys_art/` (`need_die.png`, `greed_coin.png`, 18 x 18, kept as they are). `ART` in `LootRolls.lua` holds the sprite cells (x = 1 and 33, y = 1, a clear gutter round each); change the art by editing the PNG and rerunning the generator, change the cells in both places (`tools/lootskin-harness.py` finds each sprite in the committed atlas by pixel match and checks the skin's texcoords against it). A new `.tga` needs a full client restart.
- A roll the player cannot make is the same sprite desaturated at half alpha. Each hover plays a one shot motion (die rattle, coin flip, pass stamp) from an animation group on the sprite or on a plain child frame that holds the pass cross's rects; the groups are textures and plain frames only, so they run in combat, and no key's own scripts are touched (hooks only). Rotation and Scale origins on a texture at this size are UNVERIFIED in game.
- `tools/lootskin-harness.py` covers the keys, `tools/assets/test_tga_generators.py` the atlas.
