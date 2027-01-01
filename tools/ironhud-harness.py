#!/usr/bin/env python3
"""Checks for the iron themes' (Viking, Runestone) HUD and skin surfaces: the game menu, the console keys, the class tabs, the tracker,
the cast bars, the popups, the loot windows, the alerts, the banner and the tooltip.

Runs the real Theme.lua, ThemeTokens.lua, ThemeChromeData.lua, ThemeMaterials.lua, the core helpers and the real module files
headless against a RECORDING stub of the client (tools/ironhud_support.py over tools/themeiron_support.py: every texture keeps its
file, anchors, size, tint and slice margins; NOT the client), and composites the recorded regions with the real baked TGAs (one
texel a pixel). Pins:

  * EVERY OTHER THEME IS UNTOUCHED: each scene of Synthwave, Shades, Ice, Fire and Minimalist (cut and square) hashes to what it drew
    before the iron work (every texture, anchor, size, tint, margin, text)
  * NO NEON UNDER IRON: no glow region (an ADD blend, which the iron plates do not have) is drawn or left to be animated up, no
    pink, cyan or amber neon accent stays on a surface, every ring wears the iron line colour or the rune glow hue
  * ONE STROKE: a plate wears the iron stroke (or the old cut outline), never both
  * the cast bars, the loss of control alert, the class tabs and the game menu wear the small iron plate under Viking and Runestone
  * a picked theme that draws glows (Shades, Ice, Fire) keeps them at its own strength; Minimalist, Viking and Runestone draw none
  * a preview PNG per scene and theme (debug/iron-hud-2026-11-28/<scene>-<theme>.png)

    python3 tools/ironhud-harness.py

Exit 0 = every check passed.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
ADDON = ROOT / "forever-stuwave"
THEMES_DIR = ADDON / "Media/Textures/themes"
PREVIEW_DIR = ROOT / "debug" / "iron-hud-2026-11-28"


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, HERE / file)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


H = _load("ironhud_support", "ironhud_support.py")
S = H.S
TT = H.TT

CHECKS: list = []


def check(fn):
    CHECKS.append(fn)
    return fn


IRON = ("viking", "runestone", "classic", "keep", "tome")
STAIR_IRON = ("viking", "runestone")   # the two that step their corners in a stair; Classic has its own (themeclassic-harness.py)
EPS = 1e-6
# every picked theme (the iron two first): Synthwave alone stays byte identical, the others follow their tokens
PICKED = {"viking": ("viking", None), "runestone": ("runestone", None), "classic": ("classic", None), "keep": ("keep", None), "tome": ("tome", None), "shades": ("shades", None), "ice": ("ice", None),
          "fire": ("fire", None), "mini": ("mini", None), "minisq": ("mini", {"square": True})}

# Every scene is a function (pick, toggles) -> (lua, entries, ...): the module file built over the Blizzard frames it restyles.
SCENES = {
    "menu": lambda p, t: H.menu_scene(p, t),
    "menu_hover": lambda p, t: H.menu_scene(p, t, None, "hover"),
    "menu_pressed": lambda p, t: H.menu_scene(p, t, None, "pressed"),
    "keys": lambda p, t: H.keys_scene(p, t),
    "keys_hover": lambda p, t: H.keys_scene(p, t, hover="f"),
    "popups": lambda p, t: H.popups_scene(p, t),
    "ctab_framed": lambda p, t: H.classtab_scene(p, "framed", t),
    "ctab_mini": lambda p, t: H.classtab_scene(p, "mini", t),
    "clap_ready": lambda p, t: H.clap_scene(p, "ready", t),
    "clap_cool": lambda p, t: H.clap_scene(p, "cool", t),
    "clap_rage": lambda p, t: H.clap_scene(p, "rage", t),
    "clap_stance": lambda p, t: H.clap_scene(p, "stance", t),
    "loc_stun": lambda p, t: H.loc_scene(p, "STUN", t),
    "loc_silence": lambda p, t: H.loc_scene(p, "SILENCE", t),
    "loc_root": lambda p, t: H.loc_scene(p, "ROOT", t),
    "buff_warn": lambda p, t: H.buff_scene(p, "warn", t),
    "five_idle": lambda p, t: H.five_scene(p, "idle", t),
    "five_susp": lambda p, t: H.five_scene(p, "suspended", t),
    "loot": lambda p, t: H.loot_scene(p, t),
    "hud": lambda p, t: H.hud_scene(p, t),
    "banner": lambda p, t: H.banner_scene(p, t),
    "cast": lambda p, t: H.cast_scene(p, t),
    "petcast": lambda p, t: H.petcast_scene(p, t),
}

# What each other theme drew before the iron work (ironhud_support.sha of the recorded scene: every shown region in draw order,
# with its file, colour, tint, anchors, size, margins and text).
# PINS-BEGIN
PINS = {
    "menu": {
        "synth": "b94355d4f1516f424c11c56a450e83b8680d96e4a317f749897a092c16248797",
        "shades": "d85e4c16001a8096d6584853e060180bf2a808d8c961dccacc8498350ef2cc66",
        "ice": "04765ca1e2d6753c1d7aff3d9cc4d503001d0b0890e8472abeab1a807d447a88",
        "fire": "958b70162d2cb21c43877c351fb5f5062523155e8a8113af1a4eb87b08c00e2a",
        "mini": "a417bce19e5cc6ae0b39803f36aa22e0cb7bdf641c5930f3e903dba672aa0240",
        "minisq": "60c0919f2a5f3e013e3b590b90ea89f787adb07b624ae4425f215203a5666321",
    },
    "menu_hover": {
        "synth": "eb5b1ec2e7ca257712f50f4ecaea28a4d639ed83cde36c5a39a85da75e9ad61a",
        "shades": "8b3c04e533043718b5f1ed2c37fb008e16f662360511b9fa0ffc69a1d67a5c5a",
        "ice": "044e5d2a1189df87e575f85e5dc6590ecd9689d5a58accc61afdc2d13e9d45e5",
        "fire": "6d635e617c4e9710a9836d677aa44b562552eace3caa3f04d897ba447ee573f4",
        "mini": "7cda129d4370da0322a86f3dda0e9bfd822c8d4544486a7689e6a8547e7a9420",
        "minisq": "046daa5d695d7e5da152214592ed10c1d587a5b34a3d8fdfe677aaa23a59fdf0",
    },
    "menu_pressed": {
        "synth": "e76e225c386a0bfdf14fd8cf7d13d54f2c0261132d31bcd43f2a749acc74302f",
        "shades": "d8e4d233c90dffe668353df2b0153f645ac5934e89e7aeee149e077bcc6f531c",
        "ice": "4c4892979cd188cbb45a108d8d998a04d1a886b5b012189dbefee18b1d43cb2e",
        "fire": "5743eb9edcea0409afadaa1dd437e9929a379d8f6af86122ab7cda6cd1cae8f0",
        "mini": "26c3c69d88cc1b216110f4aa4709b0cdc604732f7f38fa10e737a405fa967e08",
        "minisq": "873a8d265ac92b2215b08a81ba27f073cc0df08d493a4ac94078f8d6be66ed57",
    },
    "keys": {
        "synth": "d3cac0fc7b66c79f265f65e3fa5522196604a419f0dc917fa64b88b934a8d9b4",
        "shades": "220edf0f2182148bc41371fec4475109fcafab80e362d80b7b678dad019677b5",
        "ice": "903065b66a468922ed1fa1e5add7a9fa2b3aa12d8cb370544f145efa2bb91956",
        "fire": "0fabe60765682a29e19f52093f5b6b3828218ee3fe8d37eb6d84dce8f4408153",
        "mini": "10c0b7f9fe5cfe85117889972e1f63f4c45c39187c5ef765bba3f9ce2e0513f8",
        "minisq": "0b99157b6f549c4f635213e00895f3a3c500cf3b9ea3f0082dd9a41c343926b2",
    },
    "keys_hover": {
        "synth": "d16de382881a4087d0a5e543c124fdab24dfcaa3f494b923bc181be6c8b2bccd",
        "shades": "e34f351118337008cde17ae4ab61c92c72145c053e3e8b810810caffb4363d72",
        "ice": "2d10da42ffec07db455016c9dc564008dd0f06f66fdcd220fe02c2f5c518b49d",
        "fire": "6171a1caacb772ca17018138e00c54595adb596542c94a4cd18ef69223fdff6a",
        "mini": "aa093bde4ea29e4615aa799b92f5f472cbdb1a49c624193be52356b1f097bded",
        "minisq": "2aa5aac360195a1fc1de977b7c35a34fd141a32e933f47edf1d79bb7b4ef773e",
    },
    "popups": {
        "synth": "1886425c058413c1734333d5464dcd74115495b7996a6c3c3aed746ddbb416a4",
        "shades": "a2f399f1793ce4454afdc1472df75d9e6e8204981e7f156b6c8c8ce741245155",
        "ice": "c885c2c9dc7fca7c36107f1717b7df9407a2b9eb44fb68297b82307731b16da7",
        "fire": "c20204f71a9f7bbd3e4397e51af301f20e66503026147198f03626828b7ed2ad",
        "mini": "a5c58d337641fdbc05e546d7d587bbd2381857b239b6d1560fe59613c8048f6c",
        "minisq": "93eb6bcb86bf08482d7bef9dfdb6979fc53d5c68c9b50e48ada55580c69e8ff0",
    },
    "ctab_framed": {
        "synth": "a7e1b2bb644a722d4e1a705a7fdd099d9ade1411fa92bf2596c62f05f990865f",
        "shades": "ddbb0f00b91841132afabdb9f3767a9da290345d4c0140c00e52a9761b8b023d",
        "ice": "19d18fce649ae3245497dcb1bb526b1b3a6d04b482c8ca2f179e45e168ee1599",
        "fire": "0f1f0d0b3ae01139f87bfac5a3e15d3cba3a56ebc6be07459143712f6a49293f",
        "mini": "4ad312592320b6bbec0d40d3ab4c21b819287593828b8f250ed2521feb657a9e",
        "minisq": "685b848259e0b4f732464f8ba9098eaa2360bf00647dc4370595e3c79daa11c1",
    },
    "ctab_mini": {
        "synth": "97e32dc15f4c4a5f1439c4926068e94c300a1c8f169a28d74ece6de053b31f95",
        "shades": "7d859cc2a031fedb63f0c9dd33e6cc6b9eb6dd087c730003a5193d0c70c5846e",
        "ice": "145caec5feece6d7e6ea530d74afc5d1c9f25f902723ccdb5f5339785c54b820",
        "fire": "170f26569a2d9b246ad9d47a5a3c3a7b3c9f4d1fb1c2e0c1f05c9ce040ac5b59",
        "mini": "7fef707ff43ab54799314f76848fa382f315a024f02ca52797a7c6c401e4ae27",
        "minisq": "7fef707ff43ab54799314f76848fa382f315a024f02ca52797a7c6c401e4ae27",
    },
    "clap_ready": {
        "synth": "3c50443df27527a97b566e282f49c0c5190ff9e0b939075f50c1ead0a42034c6",
        "shades": "9c3eb0f4cbf283c76343e76ca0c5c36a23287c60b14d359ad8978c021a08aa5c",
        "ice": "a26a256b8a11d37108efc733c365b441c1e069ed53be3da66e085ce2fc3fb665",
        "fire": "84d8834632b9609a53727a9067c82ff437f45a724b9909d1454e0be543ff4ef9",
        "mini": "24537f1be42470e0a2168a899d778bc86a85e36938e1f43e5cc963ea7e27c341",
        "minisq": "83ca5aa35bc2347b9076e98f818c79089902ccfbd93b5cef210b1b7fedf457ff",
    },
    "clap_cool": {
        "synth": "992fe41959772d9c2e9283f60b2d3b16bdd0ce69860f3b9bea018b8c9a7f77fb",
        "shades": "4845c24b4acd9301b4f2bdafd2fa17dde4d6bc00aa680938eb8bbe17f6ea4f8b",
        "ice": "e0402a07c4da3a96f45172de319064395635d537f135afde143830e783cf5526",
        "fire": "5e18e43ca2479eff966db15098e5700d8314e65f3ac43aa3229495da34c566b5",
        "mini": "8453cea87563f57de39cb8ad8314e2313258c0e8b374a76d409da19846520bba",
        "minisq": "ec2c76fa5e28e80b32fb8aab343097694c200192946b254a32ec7f6d75a70ae4",
    },
    "clap_rage": {
        "synth": "0368f61701320bf87438721d2336b74c6e5f6e961d9254ff45f918d88efa3ebb",
        "shades": "4999a73129566530a938746ef73d2b19b393a8bb285637bff56cfe3fe8c3add0",
        "ice": "3a8857c566b79e717cf6c864aa76d3dac71beca69add1491abcea243e877f615",
        "fire": "a4b00a978ec89f79818fc3fa2669c4164728d3f93cda33f1cf936db2748f9ee6",
        "mini": "7611155661a55d97c4b753d8a9cfb77b6fc71ab292526616792f637053a22a4c",
        "minisq": "6d557803e4422a2ef9a1c8b4159d79140b8f6742105283554092d0b81a13379e",
    },
    "clap_stance": {
        "synth": "0ec020641e7e97b50196ce5b452427f457ac5d32b5be532d33cc5b5261572bb1",
        "shades": "3b9d967efe1ac7bb4db3031394e15f6de63247ff14e670185ac41dd85f3dab86",
        "ice": "3177604162d1d86ebdc6a510d59d042839cafff44c3b83de12814650c0c0e240",
        "fire": "9fd1287b3c393cdec1ea2fa989029d54b8cc884f99ec53bf4dd76735052a4625",
        "mini": "17559cc513aa63499d149311f9b8c3f131ad9fa076f3d7dbbb12eb7ffe02e277",
        "minisq": "7138380f20c24c0cf7464626513194fbe2a26f5f85aa439f5f3e5a3983ed658b",
    },
    "loc_stun": {
        "synth": "0a1d5bf6490a190d6d57b110e7d9ded7e617fd5e913ac8a2a70b622428a2c35c",
        "shades": "288ba36e81cd54a3662ad9cfecebaa15c17930a1bf7d402fe5fa6bbe060afdfc",
        "ice": "8bc5776fe1984321c0d84b75752ca25a9e78586d135716a2eacb1733ed033dde",
        "fire": "43ef7a22b4a464bd2bcd69019875f1ea554d7ed57971420ca7abdf94b8464615",
        "mini": "97ee9d6d00dab6c0f265ce0514c29be9287d897b8c12346b652454d10c735a65",
        "minisq": "e91c5873c274f9e242c0ce650f479904bd7606da3284490de91b50ced21975ce",
    },
    "loc_silence": {
        "synth": "26880911edce853e865f22c1d2f78a1f0db539149de4671705d8e38ad7de2870",
        "shades": "b2a88b73356cbaf1ab3e0d75fe3e2ff9a24f53a820f0481be2204004f1088152",
        "ice": "3a600ae2ec5b312ee5a78d756e694f048bced92858b848cbf7e14d6c7346216e",
        "fire": "cc7f12aea446c3e6c25c3ba66351c69ff3125832f2aece3e1a3a764ef87dec53",
        "mini": "bec7cd8ccf7b59733b90374bd27be9a29e298f1c428abf9e11643b3e0c48dadc",
        "minisq": "7cd92502110f487d29acfee6fa61ecd8a03c3a4a0d445fea8cd1770c99b41a14",
    },
    "loc_root": {
        "synth": "3c0002b132c290bf3edc096f4e514eaa4693b169d5e4d4d6c2a497a87b9cf72f",
        "shades": "6d8750f524949bb7476f13b43883f5937fc9adf33b951c41ee57cb4996cbc7c9",
        "ice": "24d9db713f70317dbb0d78a4d7c1c35e7ff781b9ba58f3f4a3a65764accd9198",
        "fire": "2558839bdf6716a7b3df36301c70f88504eb6badc9e6b033a4df535ae8075251",
        "mini": "6ebe5eda3e53662849c32a2a1cf06292a5549dda27931427cf97d5afa3ed67c9",
        "minisq": "58cd7b9ba83745972c07a721151986669ecfddd38d5ee3f2d0006d3b80b91f36",
    },
    "buff_warn": {
        "synth": "a943b8dadc8b51e817893f874399bd5c22f29ba2745446f9e2099820782f94bd",
        "shades": "790e4da4f6f246ed53ad38a23c2d3c414b0c7d448c19914e0d8f12d518c23bc8",
        "ice": "650bb290e9ebbf16f3307c2a2389b0176e945a52f9d95bb887de58db4d34e78e",
        "fire": "74ce0e792bf63b571a8b15022051388a0dbac8c81fb173e838be6cc6b8926e90",
        "mini": "afe6a77ec11942479a64b1e823fac1ebb9143b376a273c3fa56590f472d448a4",
        "minisq": "22c9cf0b6adf3bffe4841d9ea36fdb1f27b9b898e638be0ea84e32589a119990",
    },
    "five_idle": {
        "synth": "89952fc16b820a5538380ce6a21038e910a8c58ab1ac4a7d4ef11799c4700c22",
        "shades": "e048eb989505fe510d0973f501643605a185d6c4e8a3fe5875bb52e2c1e65936",
        "ice": "42e0b5c43c52d6c09f973662768abea36fff854484c9f9c446be6689d26d7ad1",
        "fire": "77f5e5e7af6e14bf267819fa9b2b723d5dd1c4a1befc6442d668fbfdeebe8729",
        "mini": "605147a1ad20180c7655e2ffcc24d9e909c7a7b6e401d946dd2d98e3dbb459a6",
        "minisq": "7c8f68d5a0762fb4f59aa20fafe471f8d9031d91df366b5dade27b0bd835b1d1",
    },
    "five_susp": {
        "synth": "ecf47eedb2e52cb3f46470e71110400968a6ff28f2da9d61fff5919935f0e0e2",
        "shades": "cb8d845b4e887c1f663ba91c04d531125a1af48ffa3a6795d633a6b1ea767dd1",
        "ice": "58003c1b4ed7cb7fe2276ca0042c2b4849318198c4a315aac54a2d1d94e3bdb6",
        "fire": "4a350ad9625e0f0e615c9f0baf5058c7809409636dee43305233ad6c6a1ce886",
        "mini": "a403782333f11bb790442223290bfb2518f1e70c042f0eb27c8dbdef85c1d9ea",
        "minisq": "6cab3d371079eff96cbc351c1c1f519d6fa71839eff26ea0cf2556fe5682a3a6",
    },
    "loot": {
        "synth": "98318eee9cc02b5daab05dca35bc32053dd779428295a693819c39092131ea9b",
        "shades": "98318eee9cc02b5daab05dca35bc32053dd779428295a693819c39092131ea9b",
        "ice": "98318eee9cc02b5daab05dca35bc32053dd779428295a693819c39092131ea9b",
        "fire": "98318eee9cc02b5daab05dca35bc32053dd779428295a693819c39092131ea9b",
        "mini": "98318eee9cc02b5daab05dca35bc32053dd779428295a693819c39092131ea9b",
        "minisq": "98318eee9cc02b5daab05dca35bc32053dd779428295a693819c39092131ea9b",
    },
    "hud": {
        "synth": "84da4b60f88b30e296217985ff88f709fbcaa71fea2ff82d68cb4ab5a20e5d95",
        "shades": "3935c58a460531bea26b413949349a84ea01290a156c10f64e240bf3bb4530d2",
        "ice": "0722844e6a85ae79c0d8eba6d4ff2626e26cdc368659efc93ad2ab6c3c683739",
        "fire": "6d1f8adde0c5ee709097aefa8db7fc742ad7dfab1859069eafa5eec4ee40065b",
        "mini": "934f98480ca5e878449f2f26d841527b2ba5bf154dd14b34c065a514bb3b67ba",
        "minisq": "bea8383747df564a884c7e4a45858160d2936dfd2a0cabfde60c508e048a48d1",
    },
    "banner": {
        "synth": "e0943701e20c92f871d8f1aef5afc1931ec7cc9abd72744a8075b057bfbc4389",
        "shades": "d53c424cf3b344122f6b47cdcdc521f966eb19ac91464ece0a2144dbf0f03adc",
        "ice": "cf84a67610b2fc3d92475f968b37239e0903366e08b47127910bc1c2e7331a12",
        "fire": "e4fee09ff7c1e84a8ee84c2ee11f1a0dfa27b93a7ef6ad97a44683afdda0abe0",
        "mini": "91bdf7c5403d0de20aca4dd64a2066e967707e8a216a5f7fd52ae87d8f01fa42",
        "minisq": "b24f200dcb50f7527f71c2c1f6c44445bf898255c90d2396c453b1c5c3ed2aac",
    },
    "cast": {
        "synth": "ca976d61d5fda2e205afac17f2b4406729b0d09ba8a3f4ac58a2e2421ec66291",
        "shades": "cda79e64ef7e176519aaca14a56e6d68df6002b14eb0dbde8e8a8641b2b901e0",
        "ice": "d8c508f5f4bcde97bc910778c3cca68e25023dce7f4ed64fffaa0114dcc07917",
        "fire": "21a57e047fdc5591df32721e56e0a2f9d5c174707f0e67cf42da7c9e17b10392",
        "mini": "69461aa6c79c7218e06270ef26a5cc1466b17dabfbc2537d88600bd0d7d52eba",
        "minisq": "eee893d5b02b9e06edc0e4b0afb568726ed00a6771954b5e94a92af1f48deadc",
    },
    "petcast": {
        "synth": "cb62aeac083d4b4f96538506915a337e6f9d185110275120b0f3de280e51f8d4",
        "shades": "c4cf649a3e0594f23f4534c69e801473fadea45412b781496030039a141d97bd",
        "ice": "63015660025c0479d8a28da40126954e29a8cbe4245fbcd45d5eae8f01072163",
        "fire": "73be26504dddac8475e69bd4d3caa486fdaebaaf83e8abbe30e185954e01b643",
        "mini": "2222686ae0a2d007f4b09542796972a4589a3385dbaa5ab221da92a82792a349",
        "minisq": "21d84b13e2c1d0de07d48f009712693fbe2e5f40699dc0d903ccfc9f4e93ec77",
    },
}
# PINS-END


# ---- helpers ------------------------------------------------------------------------------------------------------------------

def name_of(entry) -> str:
    f = entry.get("file")
    return Path(f.replace("\\", "/")).name if isinstance(f, str) else ""


def scene(name: str, pick: str, toggles: dict | None = None):
    return SCENES[name](pick, toggles)


def shown(entries) -> list:
    return [e for e in entries if e["shown"]]


def tint(entry):
    """The colour a region is drawn in: its colour times its vertex colour."""
    c = entry["color"] or [1, 1, 1, 1]
    v = entry["vc"] or [1, 1, 1, 1]
    return [c[0] * v[0], c[1] * v[1], c[2] * v[2], c[3] * v[3]]


def token(lua, name: str) -> list:
    return [float(lua.eval(f"Theme.{name}[{i}]")) for i in (1, 2, 3)]


def rune(lua) -> list:
    return [float(lua.eval(f"Mats.RUNES[Theme.materialsId].glow[{i}]")) for i in (1, 2, 3)]


def rgb_eq(a, b, tol: float = 1e-4) -> bool:
    return a is not None and all(abs(x - y) <= tol for x, y in zip(a[:3], b[:3]))


def glows(entries) -> list:
    """Every glow region still on a surface: an additive blend, shown, with a tint that is not clear. A region whose own alpha is 0
    counts (an animation fades it up); the empty glow a plate carries (its tint alpha 0) does not."""
    return [e for e in shown(entries) if e.get("blend") == "ADD" and tint(e)[3] > EPS]


# ---- checks: every other theme is untouched ---------------------------------------------------------------------------------


@check
def synthwave_draws_every_scene_it_drew_before():
    for name, pins in PINS.items():
        got = H.sha(scene(name, "synth")[1])
        assert got == pins["synth"], f"synth: the {name} scene moved ({got})"


# What a picked theme must not keep from Synthwave: a colour a surface draws in a picked theme that is the very number it draws in
# Synthwave is a literal that ignores the theme's tokens (the indigo button ink, a violet rail, a pink or cyan accent). Colours that
# are the same in every theme on purpose (the danger red, whites and greys, the item and class colours) are not.
CONSTANT = {
    (1.0, 0.231, 0.306), (1.0, 0.42, 0.42),   # Theme.COLOR_RED and the raging icon's tint (a red wash, in every theme)
}


def saturated(c) -> bool:
    top, low = max(c[:3]), min(c[:3])
    return top > 0.03 and (top - low) / top > 0.2


def colours_of(entries) -> set:
    """The distinct saturated colours a scene draws (flat and tinted regions, text), rounded to the thousandth."""
    out = set()
    for e in shown(entries):
        for c in ((tint(e) if (e["color"] or e["vc"]) else None), e.get("tcolor")):
            if c and len(c) >= 3 and (len(c) < 4 or c[3] > 0.02) and saturated(c):
                out.add(tuple(round(v, 3) for v in c[:3]))
    return out


LIFTS = (0, 0.12, 0.4)     # the label and glyph lifts toward white the skins apply (a token lifted is still the token)
_OWN: dict = {}


def own_colours(pick: str, toggles=None) -> set:
    """What the picked theme's tokens make: each colour token and the lifts of it toward white, rounded to the thousandth."""
    key = (pick, repr(toggles))
    if key not in _OWN:
        out = set()
        for c in H.theme_colours(pick, toggles):
            for k in LIFTS:
                for white in ((1, 1, 1), (0xf3 / 255, 0xfb / 255, 1)):   # pure white, and the keys' cool white
                    out.add(tuple(round(v + (w - v) * k, 3) for v, w in zip(c, white)))
        _OWN[key] = out
    return _OWN[key]


def kept_from_synth(name: str, pick: str, toggles=None) -> list:
    keep = colours_of(scene(name, "synth")[1]) & colours_of(scene(name, pick, toggles)[1])
    return sorted(keep - CONSTANT - own_colours(pick, toggles))


@check
def every_picked_theme_follows_its_tokens_on_every_scene():
    bad = []
    for pick_name, (pick, toggles) in PICKED.items():
        for name in SCENES:
            kept = kept_from_synth(name, pick, toggles)
            if kept:
                bad.append(f"{pick_name}/{name}: {kept}")
    assert not bad, "a colour of Synthwave left in a picked theme: " + "; ".join(bad[:12]) + f" ({len(bad)} scenes)"


@check
def the_scenes_are_deterministic():
    for name in ("keys", "clap_ready", "ctab_framed"):
        a = H.sha(scene(name, "viking")[1])
        assert a == H.sha(scene(name, "viking")[1]), name


# ---- checks: the game menu ------------------------------------------------------------------------------------------------------


def mix(a, b, t) -> list:
    return [a[i] + (b[i] - a[i]) * t for i in range(3)]


def button_parts(entries, i):
    """The ring, the face and the label of the game menu's i'th button."""
    mine = [e for e in entries if e.get("owner") == f"GameMenuButton{i}"]
    ring = next(e for e in mine if name_of(e) == "slice_cut2_outline.tga" and e["shown"])
    face = next(e for e in mine if name_of(e) == "slice_cut2_fill.tga" and e["shown"])
    label = next(e for e in mine if e["kind"] == "FontString")
    return mine, ring, face, label


@check
def every_game_menu_button_is_an_iron_plate_with_its_own_text_colour():
    # Support, Store, Options, Keybindings, Macros, AddOns, Edit Mode, Log Out, Exit Game, Return to Game
    danger, primary = (8, 9), (10,)
    for pick in STAIR_IRON:
        lua, entries = H.menu_scene(pick)
        border, track = token(lua, "COLOR_BORDER"), token(lua, "COLOR_BAR_TRACK")
        assert not glows(entries), (pick, "no halo on any button")
        for i in range(1, 11):
            mine, ring, face, label = button_parts(entries, i)
            assert rgb_eq(tint(ring), border), (pick, i, "every ring wears the iron line colour, danger and primary too", tint(ring))
            assert rgb_eq(tint(face), track), (pick, i, "the face is the iron ground, not the Synthwave ink", tint(face))
            assert ring["slice"] == [7, 7, 7, 7], (pick, i, "the ring is sliced one texel past the step: no stair riser smeared", ring["slice"])
            want = token(lua, "COLOR_HEALTH") if i in danger else token(lua, "COLOR_GOLD") if i in primary else token(lua, "COLOR_MENU_TEXT")
            assert rgb_eq(label["tcolor"], want), (pick, i, "the text tells the button apart", label["tcolor"])


@check
def a_game_menu_button_lights_in_iron_tones_when_hovered_and_pressed():
    for pick in STAIR_IRON:
        lua0, normal = H.menu_scene(pick)
        lua, entries = H.menu_scene(pick, None, None, "hover")
        border, track = token(lua, "COLOR_BORDER"), token(lua, "COLOR_BAR_TRACK")
        _, ring, face, label = button_parts(entries, 3)
        assert abs(tint(ring)[3] - 1.0) < EPS, (pick, "a hovered ring is full strength", tint(ring))
        assert rgb_eq(tint(face), mix(track, border, 0.16)), (pick, "the face washes toward the iron line", tint(face))
        lua, entries = H.menu_scene(pick, None, None, "pressed")
        _, ring, face, label = button_parts(entries, 3)
        assert rgb_eq(tint(face), mix(track, border, 0.32)), (pick, "pressed washes further", tint(face))
        assert not glows(entries), pick


# ---- checks: the class tabs -------------------------------------------------------------------------------------------------


@check
def a_detached_tab_wears_the_iron_plate_with_one_stroke_and_no_glow():
    for pick in IRON:
        lua, entries = H.classtab_scene(pick, "framed")
        names = [name_of(e) for e in shown(entries)]
        assert "slice_cut2_border_c6.tga" in names, (pick, sorted(set(names)))
        assert "slice_cut2_outline.tga" not in names, (pick, "the old cut outline would be a second stair line")
        assert {"m_frame2.tga", "m_corner.tga"} <= set(names), (pick, "the frame line and its corners")
        assert not glows(entries), (pick, "no glow strip round the plate")
        stroke = next(e for e in shown(entries) if name_of(e) == "slice_cut2_border_c6.tga")
        assert rgb_eq(tint(stroke), token(lua, "COLOR_BORDER")), (pick, tint(stroke))


@check
def the_mini_strip_is_one_thin_line_under_iron():
    for pick in IRON:
        lua, entries = H.classtab_scene(pick, "mini")
        flat = [e for e in shown(entries) if not e["file"]]
        assert len(flat) == 1, (pick, "one line, no soft copy under it", len(flat))
        assert rgb_eq(tint(flat[0]), token(lua, "COLOR_BORDER")), (pick, tint(flat[0]))
        assert not glows(entries), pick


@check
def the_thunder_clap_tab_has_no_glow_ring_or_neon_under_iron():
    for pick in IRON:
        for state in ("ready", "cool", "rage", "stance"):
            lua, entries = H.clap_scene(pick, state)
            assert not glows(entries), (pick, state, "the shockwaves and the ping are glows: none is drawn")
        lua, entries = H.clap_scene(pick, "ready")
        ring = next(e for e in shown(entries) if name_of(e) == "slice_cut2_outline.tga" and e["layer"] == "OVERLAY" and e["sub"] == 1)
        assert rgb_eq(tint(ring), rune(lua)), (pick, "a ready key rings in the rune glow hue", tint(ring))
        lua, entries = H.clap_scene(pick, "rage")
        ring = next(e for e in shown(entries) if name_of(e) == "slice_cut2_outline.tga" and e["layer"] == "OVERLAY" and e["sub"] == 1)
        assert rgb_eq(tint(ring), token(lua, "COLOR_BORDER")), (pick, "a raging key keeps the iron line, the word says it", tint(ring))


# ---- checks: no glow on a surface of a theme that draws none ---------------------------------------------------------------------

GLOWLESS = ("viking", "runestone", "classic", "keep", "tome", "mini")
SOFT_FILES = ("glow", "loc_tick.tga", "soft", "halo", "bloom", "flash")     # baked blurs: a file with one of these in its name is a glow


def soft_regions(entries) -> list:
    """Shown regions sampled from a baked blur (a glow texture, the loss of control tick's halo) with a tint that is not clear."""
    out = []
    for e in shown(entries):
        n = name_of(e).lower()
        if n and any(word in n for word in SOFT_FILES) and tint(e)[3] * e.get("alpha", 1) > EPS:
            out.append(e)
    return out


def washed_not_glowing(entries) -> list:
    """The additive regions that are glows: not a flat hover wash (a fill file) nor a crisp ring (an outline file) lit by additive blend."""
    return [e for e in glows(entries) if not any(word in name_of(e) for word in ("fill", "outline"))]


@check
def no_surface_draws_a_glow_under_a_theme_that_has_none():
    bad = []
    for pick_name in GLOWLESS:
        pick, toggles = PICKED[pick_name]
        for name in SCENES:
            entries = scene(name, pick, toggles)[1]
            found = washed_not_glowing(entries) + soft_regions(entries)
            if found:
                bad.append(f"{pick_name}/{name}: " + ", ".join(sorted({name_of(e) or e["kind"] for e in found})))
    assert not bad, "a glow still drawn: " + "; ".join(bad[:14]) + f" ({len(bad)} scenes)"


# ---- checks: the loss of control alert ----------------------------------------------------------------------------------------------


@check
def the_loss_of_control_plate_and_well_are_iron_plates_with_flat_ticks():
    for pick in IRON:
        lua, entries = H.loc_scene(pick, "STUN")[:2]
        names =[name_of(e) for e in shown(entries)]
        assert "loc_tick.tga" not in names and "loc_tick_flat.tga" in names, (pick, "flat ticks, no halo", sorted(set(names)))
        assert "slice_cut2_outline.tga" not in names, (pick, "no cut outline beside the iron stroke")
        strokes = [e for e in shown(entries) if name_of(e) == "slice_cut2_border_c2.tga"]
        assert len(strokes) == 2, (pick, "the word plate and the icon well, one stroke each", len(strokes))
        for stroke in strokes:
            assert rgb_eq(tint(stroke), token(lua, "COLOR_BORDER")), (pick, tint(stroke))
        fills = [e for e in shown(entries) if name_of(e) == "slice_cut2_fill_c2.tga"]
        assert len(fills) == 2 and all(rgb_eq(tint(f), token(lua, "COLOR_BAR_TRACK")) for f in fills), (pick, [tint(f) for f in fills])


# ---- checks: the cast bars, the quest timer, the popups' flashes --------------------------------------------------------------------


@check
def the_cast_bars_wear_the_small_iron_plate_with_one_stroke_and_no_cut_plate():
    for pick in IRON:
        for name in ("cast", "petcast"):
            lua, entries = scene(name, pick)[:2]
            names = [name_of(e) for e in shown(entries)]
            assert "slice_cut2_outline.tga" not in names and "slice_cut2_fill.tga" not in names, (pick, name, "the cut plate stays off")
            # one stroke and one fill on the bar, and the same pair again on the CAST tab (a small iron plate of its own under the iron
            # themes, a slanted wedge elsewhere), which the pet's bar has none of
            plates = 2 if name == "cast" else 1
            strokes = [e for e in shown(entries) if name_of(e) == "slice_cut2_border_c2.tga"]
            assert len(strokes) == plates, (pick, name, "one stroke on the bar and one on the tab", len(strokes))
            for stroke in strokes:
                assert rgb_eq(tint(stroke), token(lua, "COLOR_BORDER")), (pick, name, tint(stroke))
                assert stroke["slice"] == [3, 3, 3, 3], (pick, name, "the small plate's margin", stroke["slice"])
            fills = [e for e in shown(entries) if name_of(e) == "slice_cut2_fill_c2.tga"]
            assert len(fills) == plates and all(rgb_eq(tint(f), token(lua, "COLOR_BAR_TRACK")) for f in fills), (pick, name, [tint(f) for f in fills])
    for name in ("cast", "petcast"):
        names = [name_of(e) for e in shown(scene(name, "synth")[1])]
        assert "slice_cut2_outline.tga" in names and not any(n.endswith("_c2.tga") for n in names), (name, "Synthwave keeps its cut plate")


@check
def the_quest_timer_amber_is_the_picked_themes_gold():
    for label, (pick, toggles) in {"synth": ("synth", None), **PICKED}.items():
        w = H.World(pick, toggles)
        assert not w.load(["Modules/Tracker/QuestTimer"]), label
        w.swap()
        want = "COLOR_AMBER" if label == "synth" else "COLOR_GOLD"
        assert w.lua.eval(f"FS.QuestTimer.Color(40) == Theme.{want}"), (label, want)
        assert w.lua.eval("FS.QuestTimer.Color(10) == Theme.COLOR_HEALTH") and w.lua.eval("FS.QuestTimer.Color(90) == Theme.COLOR_POWER"), label


@check
def the_popup_flashes_follow_the_glow_a_theme_draws():
    """The toast's and the notice's flash and the tip arrow's glow are tinted clear under a theme with no glow, at the theme's glow
    strength under one with (Shades draws about a third of it), and stay as they always were under Synthwave."""
    for label, (pick, toggles) in {"synth": ("synth", None), **PICKED}.items():
        lua, entries = scene("popups", pick, toggles)[:2]
        scale = float(lua.eval("(Theme.fx and Theme.fx.glowScale) or 1"))
        glowless = not bool(lua.eval('Theme.FxOn("glow")'))
        flashes = [e for e in shown(entries) if name_of(e) in ("glow", "Glow")]
        assert len(flashes) == 3, (label, "the toast flash, the notice flash and the arrow glow", len(flashes))
        for e in flashes:
            a = (e["vc"] or [1, 1, 1, 1])[3]
            want = 0 if glowless else (0.5 if e["w"] < 100 else 1) * scale     # (the arrow's glow is the small one)
            assert abs(a - want) < 1e-6, (label, e.get("file"), a, want)


# ---- checks: the previews --------------------------------------------------------------------------------------------------------


@check
def a_preview_png_is_written_for_every_scene_and_theme():
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for name in SCENES:
        for label, (pick, toggles) in {"synth": ("synth", None), **PICKED}.items():
            res = scene(name, pick, toggles)
            entries = res[1]
            rect = res[2] if len(res) > 2 else None
            if rect is None:
                sh = shown(entries)
                x0, y0 = min(e["l"] for e in sh), min(e["t"] for e in sh)
                rect = (x0 - 10, y0 - 10, max(e["l"] + e["w"] for e in sh) - x0 + 20, max(e["t"] + e["h"] for e in sh) - y0 + 20)
            image = H.render(entries, tuple(int(v) for v in rect), 2).convert("RGB")
            assert image.width > 0 and image.height > 0, (name, label)
            image.save(PREVIEW_DIR / f"{name}-{label}.png")


# ---- checks: source rules ---------------------------------------------------------------------------------------------------------

CHANGED_LUA = [
    "Modules/ActionBars/BuffTab", "Modules/ActionBars/ClassTabs", "Modules/ActionBars/ConsoleKeys", "Modules/ActionBars/FiveSecondTab",
    "Modules/ActionBars/ThunderClapTab", "Modules/CastBars/CastBars", "Modules/Minimap/InstanceBanner", "Modules/Pet/PetCastBar",
    "Modules/Skins/HudAlerts", "Modules/Skins/Loot", "Modules/Skins/LootRolls", "Modules/Skins/LossOfControl", "Modules/Skins/Popups",
    "Modules/Tracker/QuestTimer", "Modules/Tracker/Tracker",
]


@check
def no_dash_and_no_personal_name_in_the_changed_files():
    banned = [chr(0x2014), chr(0x2013)]
    files = [HERE / "ironhud-harness.py", HERE / "ironhud_support.py", HERE / "assets" / "generate_loc_tick.py"]
    files += [ADDON / (name + ".lua") for name in CHANGED_LUA]
    names = re.compile(r"\b(" + "Par" + "ker|Pa" + "ul)\\b")     # (written in pieces so this file does not match itself)
    for path in files:
        text = path.read_text(encoding="utf-8")
        for b in banned:
            assert b not in text, f"a dash in {path.name}"
        assert not names.search(text), f"a personal name in {path.name}"


@check
def the_toc_stays_crlf():
    raw = TT.TOC.read_bytes()
    assert raw.count(b"\r\n") == raw.count(b"\n"), "the toc stays CRLF"


def main() -> int:
    failed = 0
    for fn in CHECKS:
        try:
            fn()
            print(f"ok    {fn.__name__}")
        except (AssertionError, S.LuaError, FileNotFoundError, KeyError, IndexError, ValueError, StopIteration, TypeError) as err:
            import traceback

            text = str(err)[:700] if isinstance(err, AssertionError) else traceback.format_exc()[-1100:]
            print(f"FAIL  {fn.__name__}: {text}")
            failed += 1
    print(f"{len(CHECKS) - failed}/{len(CHECKS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
