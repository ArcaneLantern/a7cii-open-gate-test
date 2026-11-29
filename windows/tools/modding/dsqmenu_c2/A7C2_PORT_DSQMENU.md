# A7C II 2.01: porting the De-Squeeze Display menu (`dsqmenu_v7`): survey and plan

**Status (2026-11-30): WORKS ON AN A7C II (F1264): a user reports the menu working (kit 0.8, relayed by the owner on 2026-11-29: "A7cii
desqueeze menu - user says it is working"). It worked the first time on a camera. M0, M1, M2 and M3 are DONE (findings F1257, F1258,
F1261, F1262).**

- The design `dsqmenu_c2_v1` and its three CT6 libraries are built and emulated: the block (245 cases), Sony's own A7C II menu code with
  the real sites and block (18 checks), the helper levels on a model of the A7C II's process (89 checks).
- Since kit 0.8 they are in the A7C II kit: `open_gate_apply_c2.py --dsq-menu`, two launchers, a box in the window and in the app.
- Since kit 0.9 the kit's texts say it works.
- Not reported yet: which choices, stills or movie, a custom key, PC or phone, `--cycle`.

The owner: "Can you port the new desqueeze menu options to the A7cii repo? and make the C2 button a toggable option (its currently not
working for the A7cii, hence user can remap the desqueeze menu to any button)"; then "Yes, start M0", "Yes, start M1", "Yes, start M2",
"Yes, start M3". M1 corrected two M0 rows (the custom-key table and its Display Option slot; see the M1 section). The survey after the
M0 section is kept as written.

## M3 result: the kit, 0.8 (F1262)

- **`open_gate_apply_c2.py --dsq-menu`:**
  - one more step, level 37 `dsqmenu_c2_v1`, last: after step 5 (`lcdfill_c2_v2`) and the C2 cycle if `--cycle`;
  - refused with `--no-lcd32`;
  - works with 4K, 5.7K, `--rate100`, `--no-meta`, NTSC and PAL.
- **Put back:** `--putback --dsq-menu` puts the menu back first (level 38), as the FX2 kit does. Choose 3:2 in the menu before, because
  step 5's put back needs the 3:2 lines.
- **If the menu step stops:** the steps before it stay applied, and the script says to record as usual.
- **The texts** say where the item is and what it offers, that it goes on any custom key, and how it works with the cycle. They also say
  the one setting it can change: Sony's own hidden De-Squeeze setting, turned Off if it is on.
- **Launchers:** `open_gate_4k_dsq_menu` and `open_gate_putback_4k_dsq_menu`, for Windows, macOS and Linux, each showing kit 0.8. The
  window has a *De-Squeeze Display menu* box on every action; the two launchers stay out of the window.
- **App 0.8:** the *De-Squeeze Display menu* box (needs *Rear screen 3:2*) on Apply, Put back and Dry run. The Self-test button adds the 4K
  apply with the menu as one simulated session.
- **Review source:** the published `helper/readcheck.c` is now the FX2 kit's public copy (`publish_fx2.public_readcheck`: the map's minus
  the research-only levels 39 and 40). All 31 A7C II libraries rebuild from it byte for byte, and the verify does that on every publish.
  Also published for review: the menu's `helper_pp` files, its block source, builder, finder, menu machine, evidence and this page
  (`windows/tools/modding/dsqmenu_c2/`).
- **Verified (published tree):**
  - every launcher's `--selftest` and `--dry-run` on NTSC and PAL (the applies also as one simulated session);
  - the menu plans for every state and with `--cycle` (the menu step last), and its put backs (the menu first);
  - the refusal without the rear screen;
  - the 31 libraries rebuilt from the published sources;
  - the window's commands;
  - the live text on the simulated camera;
  - the app's PC check (`android_app_c2/check_on_pc.py`).

## M2 result: `dsqmenu_c2_v1` built and emulated (F1261)

Built on the FX2's shared tooling (`build/build_dsqmenu_pp.py`, `build/dsqmenu_pp/menu.c`, `helper_pp/*`), with an A7C II entry in its
`BUILDS`. Every FX2 output is unchanged byte for byte. That covers `pool.h`, `menu.c`, `dsqmenu_fx2_v1.json`, the FX2 block, menu and helper
evidence, `expected_pb_dsqmenu_fx2_v1.h`, and U36/U37/U38, which `build_pp.sh` rebuilds to the pinned hashes.

| Piece | A7C II | How it was checked |
|---|---|---|
| Block | `menu.c` unchanged, with its own pool file `build/dsqmenu_pp/pool_a7c2.h` (compiled as `pool.h` beside a temporary copy of `menu.c`); 6,136 bytes (code 4,480), magic `DSQC`, 13 descriptors, 230 pool words | 245 emulated cases (`evidence/a7c2/dsqmenu_c2_v1_block_emu.json`), the FX2's set with this build's aliases |
| Geometry | the A7 IV's fit function byte for byte at `0x1f8ef8`; the FX2's ratio function at `0x1f9120`; every state's rectangles equal `dsqmenu_v7`'s (movie and stills, EVF / rear / HDMI) | the build's own fit and ratio code run in Unicorn |
| Menu sites | 3 custom-key sites (slot 4 = 0x421, column 9's key types, count 4 -> 5 last); 19 row sites (text, value + setting, and **the nine rows' column-9 flags +0x32**); 4 leaf sites (events, key screen 0xd4, **the leaf's column-9 flag +0x3e**, count 3 -> 9 last); 12 label slots; 20 pointers; 8 tree values | `emu_dsq_menu_c2.py design:dsqmenu_c2_v1`: 18 checks in Sony's own menu code (`evidence/a7c2/dsqmenu_c2_v1_menu_emu.json`) |
| Sony's own De-Squeeze | hidden on this body and normally Off. The block keeps `native_off()`: getter `0x1ba4670`, commit `0x1c2732c` with Off row 3163; the commit calls value_of `0x1b6eb2c` then Sony's apply `0x266ffac`; the model word is `0x7e73360` | the menu machine runs Enter with the model word set to 1: the block's commit calls Sony's real getter, then its real commit(3163), and the getter again reads 0 |
| cpapp switch | layout `0x1f9224` (the ratio function + 0x104, as on the FX2) -> on-check `0x6e3134`. That reads object slot `0x778`: byte 0 nonzero and byte 1 == 1 mean on, and on means calculator `0x6ce33e` instead of the ratio function. No second condition as on the FX2, so if it were on it would take over in movie and on stills alike | `check_layout_call` (window +0x29e..+0x2e6), M0 `m2_a7c2()` |
| C2 key cycle | `lcdcycle_c2_v1` writes lines A, B and T0-T2 with words that are the block's own candidates: its 3:2 / 2:1 / 2.4:1 are block states 0 / 1 / 3. None of its guards is a word the block writes, and none of the block's guards a word it writes. After any other menu choice a press does nothing (no known state) | `check_cycle()` against `build_lcdcycle_c2.LINES` and the cycle design; recorded as `with_cycle` in the design |
| Helper | `helper_c2/libJit_c2_level36_dsqmenu_c2_v1.so` `45efddcd…` (31,680 B), `level37` `b4ba9b21…` (35,856 B), `level38` `28b68dbb…` (34,248 B); pinned in `c2_level_run.py` | `check_built_pp.py` on each; `emu_pb_pp.py dsqmenu_c2_v1`: 89 checks on appFw.so at `0x7f424e9000`, the mapping every A7C II tester session showed (`evidence/a7c2/dsqmenu_c2_v1_helper_emu.json`); `c2_level_run.py --selftest` levels 36/37/38 |

How the A7C II differs from the FX2 in the lines (guards chosen per line, each checked to lie in its 64-byte line):

- The first frame table's entry 5 (`0xec4338..3f`) lies in ONE line. It is kept as the FX2's two one-word descriptors ST0 / ST0b, with
  guards in that line.
- T2 starts its line, so its guards come after it (as the cycle's do). SS ends its line, so its guards come before it.
- SK's line starts 10 words before SK.
- Line A's line also holds SF, and B's line holds SK. Each pair is written without undoing the other (emulated).

Shared-tool changes (none changes an FX2 output):

- **`build_dsqmenu_pp.py`:**
  - per-build fields: `dsq_shown`, `calls`, `pool_h`, `layout_window`, `on_check_reads`, `menu_evidence`, `cycle`;
  - `NOTES` holds the texts that differ (the FX2's moved verbatim);
  - `check_cycle()` and `straddles()`.
- **`find_dsqmenu_c2.py`:** `m2_a7c2()` adds to the A7C II's M0 evidence the getter and commit targets, the model word, the system mode, the
  vdf wrapper, the dlsym stub, the layout and its De-Squeeze check.
- **`gen_pb_pp.py`:** also accepts a row's 2-byte column-flag site.
- **`build_pp.sh`:** an optional third argument, a file-name suffix.
- **`emu_pb_pp.py`:** per-build mappings (`MAPS`), libraries and evidence folder.
- **`emu_dsq_menu_c2.py`:** the A7C II's model word and Sony's apply; its evidence folder.

Before M3, note:

- `publish_a7cii.py` copies every pinned library, so the next A7C II publish carries these three. The app payload would then no longer
  match the tools tree, and the publish's stale-APK check refuses until M3 rebuilds the app.
- To run `c2_level_run.py --selftest` in the map, the runner needs pycryptodome (`Crypto`); the published kit uses pycryptodomex. The
  self-tests here ran with pycryptodomex standing in, through a scratch import alias.
- Still open: tester question 5 below (does `lcdfill_c2_v2` show the whole 3:2 picture?).

M3 (on the owner's go-ahead): `--dsq-menu` in `open_gate_apply_c2.py` (one level 37 step, last, needing `lcdfill_c2_v2`), its put back,
the window and app boxes, the README, and the publish (kit 0.8, app 0.8: 0.7 is the read-only camera-info kit, `c2_collect.py`).

## M1 result: Sony's menu code with M2's sites (`build/emu_dsq_menu_c2.py`, `evidence/a7c2/dsqmenu_c2_m1_menu_emu.json`)

The A7 IV's menu machine for the A7C II's appFw: both segments mapped, every RELATIVE relocation applied (the A7C II file holds its pointers
only in `.rela.dyn`), `menu_tables_static_init` 0x16790dc run, library calls stood in for by `.plt` name, the model lock (0x2e06cc0 /
0x2e068cc) and the parameter-list notify 0x2507894 stubbed, the product index 0x5bc35b0 = 16 (PP). "planned" writes M2's 56 sites into
emulated memory, with stand-ins (availability 0, condition 1, traced get / set / commit) in a page where the block will be.

**19 checks pass, movie and stills:**
- stock: De-Squeeze hidden (no row shown), greyed, in no custom-key list, its key screen the menu page 0x2e1; the column is 9;
- planned: the page lists the nine (3163..3165, 1551..1546), none greyed with the camera's inhibit bytes set (the De-Squeeze record via
  0x286cb7c +0x14..+0x17, Angle's via 0x2868e68 +0x2c..+0x31), the alias check passes for all nine, the donors in group 1044, the item
  available;
- Enter commits each alias; pick sets 0..8 in order;
- De-Squeeze in the stills (8, 9, 0xd) and movie (0xe, 0xf, 0x13) custom-key lists; the Fn menu unchanged;
- the key's press event 0x21600a4, both events map back to 1044, not disabled, the key opens screen 0xd4.

**The open questions, answered:**
1. **Key types**: the A7 IV's (stills 8, 9, 0xd; movie 0xe, 0xf, 0x13). M0's "custom-key table" `0x3e1a1c0` is the **Fn menu** table (types
   0x1b/0x1c/0x1d; its check, slot 257, is `is_valid_fn_menu_setting_select_function_item`). The custom-key table is **`0x3e3a0b8`**: tab
   0x1a134, group 0x1dcc (28 items), item 0x110 = data index + 19 columns x 14 key types. Display Option is **tab 4 group 6** (as the A7 IV):
   `0x3ead860`, count 4 at `0x3ead868`, **slot 4 free at `0x3eadcac`**; De-Squeeze gets Gamma Disp. Assist Typ.'s column-9 key types
   (`0101000000010101000000010000`, slot 2 `0x3eada8c`).
2. **Modal bytes**: none needed. The alias check is A7C II **slot 222**, and it gives 1 for the nine as for Sony's shown choices.
3. **Live check**: the custom-key list builder is **slot 250** and its item check slot 254 (the x14 one).
4. **The ratio function's arguments**: r1 = panel size (h << 16 | w), r3 = picture code, stack: fit, then a flag word (bit 0: the
   100/235 constants, read for picture code 2 only), then the output pointer (layout function `0x1f9224`, call at `0x1f9506`).

**The vtable is not numbered the same throughout.** util_instance slots 201..300 are the A7 IV's **minus 2** on the A7C II (matched by
code, 0.9 and more; slots up to 200 and from 324 on keep the A7 IV's numbers). The emulator names the slots it uses (`VFN`).

**New for M2:** just before the ratio function, the A7C II's layout asks `0x6e3134`. When it answers 1, another function (`0x6ce33e`)
computes the rectangle instead. The C2 cycle and the 3:2 step (`lcdcycle_c2_v1`, `lcdfill_c2_v2`) also assume the ratio function, so for
the rear panel the answer is presumably 0. M2 must establish it.
- **Lead from the FX2 port (2026-11-29, not yet confirmed for the A7C II):**
  - on the FX2 the same check is Sony's own de-squeeze switch (FX2_PORT_SCREEN.md): layout `0x1fa42c` goes to the de-squeeze calculator
    `0x1fa0c0` when De-Squeeze Display is on (`0x73518c`), else to the ratio function `0x1fa328`. That function is the A7C II's `0x1f9120`
    instruction for instruction;
  - so `0x6e3134` / `0x6ce33e` are very likely the same switch and calculator on the A7C II. The block must keep Sony's native
    De-Squeeze value at 0, which it does by never writing setting 0x7e8, or else drive the calculator itself;
  - the FX2 session will confirm on its body.
- **Shared tooling:** the FX2's menu is the same code branch.
  - The FX2 session added the FX2 to `build/find_dsqmenu_c2.py` and `build/emu_dsq_menu_c2.py` and handed both back on 2026-11-29. The
    emulator is now `BUILDS` (`a7c2_201`, `fx2_101`) + `use(build)` with a `design:<name>` state; no argument still runs the A7C II. Rechecked
    here afterwards: 19/19, the finder passes, both A7C II evidence files byte for byte the same.
  - The FX2's M2 (F1259) built the shared pieces for this branch: `build/dsqmenu_pp/menu.c` + `pool.h`, `build/build_dsqmenu_pp.py`,
    `camera_tests/CT6_memory_read_check/helper_pp/` (`gen_pb_pp.py`, `build_pp.sh`, `check_built_pp.py`, `emu_pb_pp.py`), design
    `dsqmenu_fx2_v1` (`modding/FX2_PORT_DSQMENU.md`).
  - **The A7C II's M2 is therefore:** a `BUILDS["a7c2_201"]` entry in `build_dsqmenu_pp.py` (values from `evidence/a7c2/dsqmenu_c2_m0.json`
    and `emu_dsq_menu_c2.BUILDS["a7c2_201"]`), its design (`dsqmenu_c2_v1`), the three libraries and their pins, and the geometry check of the
    stills lines on the A7C II's ratio function.
- **Two lessons from the FX2's M2 for the A7C II:**
  - the label slots are in the data segment, so the level 36 check reports PARTLY APPLIED until the menu has called the block once;
  - Sony's own De-Squeeze (setting on) makes the layout use the native calculator, so the FX2 block turns it Off through Sony's own commit
    with the Off row's alias. The A7C II's `0x6e3134` / `0x6ce33e` branch is very likely the same switch: M2 must check it.

## M0 result: the A7C II address table (`build/find_dsqmenu_c2.py`, `evidence/a7c2/dsqmenu_c2_m0.json`)

The finder derives each piece the same way on both bodies. The A7 IV's known values check the method (asserted), then the A7C II's values
are asserted, so a different file stops it. Run: `C:\Python313\python.exe -B build/find_dsqmenu_c2.py`.

**The body.** The A7C II runs as `PRODUCT_MODEL_PP`: its imager parameter is IMX710, the A7 IV's (LS) one, while SP (IMX451) is the
A7CR. PP's `menu_item` feature value is 9 (feature table `0x370ce60`, the matrix decoded with the public decoder into a scratch file), and
the menu column is `table[9 - 1]` of `0x3dcf200` = **column 9** (vfn156 `0x1b61718`; A7 IV: LS -> the default 19).

| Piece | A7 IV 6.02 | A7C II 2.01 |
|---|---|---|
| `menu::util::util_instance` vtable | `0x58f7a68` (369 slots) | **`0x597d578`** (369 slots; the used slots in the evidence file) |
| Menu column | 19 | **9** |
| Option index / rows | `0x50dcb90`, 5,591 rows of 0x80 | **`0x51c7168`, 5,424 rows of 0xb8** |
| Row: flags / condition / value / setting / inhibit | +0x44+2c / u16 +0x30 / +0x34 / +0x38 / u16 index +0x74 into tbl1 | **+0x20+2c (+0x32) / function pointer +0x58 / +0x60 / +0x64 / function pointer +0x98 (and +0xa0)** |
| Rows are in | the first segment (R-X) | **the data segment (RELRO)**: every row change is a data-segment or pointer site |
| De-Squeeze rows | 3273..3275, setting 0x815, group 1066 | **3163..3165**, setting **0x7e8**, group **1044** (menu id 0x414) |
| De-Squeeze leaf | 1085 at `0x5913fb8` | **1057 at `0x5a10c08`**: the same 192-byte layout and callbacks (get `0x1ba4670`, set `0x1c13210`, commit `0x1c2732c`, availability `0x1ba4590`) |
| Leaf column flag | +0x52 (u16 at +0x2c+2c) | **+0x3e** (not next to the count at +0x54) |
| Leaf index | `0x50d6f80`, 1,473 | `0x51c1858`, 1,425 |
| `menu_tables_static_init` | `0x1731f40` | **`0x16790dc`** |
| Option->group array / container | `0x3eb07a0` / `0x7614208` | **`0x3dd2960` / `0x7602f70`** |
| Event->menu-id array / container | `0x3ebe800` (604) / `0x76142c8` | **`0x3de02e8` (576) / `0x7603030`** |
| Custom-key table (corrected in M1) | `0x3f1dbc8`: item 0x11c = data index + 20 columns x 14 key types (8..0x15) | **`0x3e3a0b8`: tab 0x1a134, group 0x1dcc, item 0x110 = data index + 19 columns x 14 key types (8..0x15)**; list builder slot 250, check slot 254. (`0x3e1a1c0` is the Fn menu: item 0x40, 3 types 0x1b/0x1c/0x1d) |
| Display Option group (corrected in M1) | tab 4 group 6, slot 5 free, count 5 | **tab 4 group 6 (`0x3ead860`, menu group 56), count 4 at `0x3ead868`, slot 4 free at `0x3eadcac`** |
| De-Squeeze data index | 0x43d | **0x421** (the item map `0x3df5d38` already sends it to 0x414) |
| Donor events (hidden, unused, mapped only to their own id) | Viewfinder Magnifi. 1069: `0x21600ac/ad` -> 1051 | **Viewfinder Magnifi. 1044: `0x21600a4/a5` -> 1031** (the same donor; on the A7C II `0x21600ac` belongs to the shown Select LUT) |
| Donor rows | Angle 443, rows 1618..1646, used 1646..1641 | **Angle 426, rows 1523..1551, used 1551..1546**: each hidden, its own condition and inhibit function, group 417, setting 0x638 |
| Screens | table `0x5118520`; key selector 0xd4 (shooting layer), page 0x2ed | **`0x51f7810`; 0xd4 (shooting layer), page 0x2e1**; the leaf's +0x24 is 0x4b7 -> 0xd4 |
| Label texts | "3:2" 0x200a094, "2:1" 0x21c6193, "2.39:1" 0x21c6195 | **the same ids** |
| libObj | sys_getInstance `0x170a5c`, impl `0x2d1158`, text maker `0x11ffec` | **`0x174f78`, `0x2ec9b8`, `0x12459c`** (the maker's 32 bytes identical) |
| Block's appFw calls | dlsym `0x17166a0`, system mode `0x28ecdf8`, layout `0x35994dc` | `0x165e810`, `0x285f040`, `0x34c5f18` (from the C2 cycle port) |
| cpapp fit function | `0x1e4b78` | **`0x1f8ef8`** (byte-identical): SS `0x1f8efc`, T1 `0x1f8f60`, line A `0x1f8f4c` |
| cpapp ratio function | `0x1e4da0` | **`0x1f9120`** (the A7S III variant): line B `0x1f9154/58` (moveq), SJ byte `0x1f9137` (word `0x1f9134`, 3 -> 0x18), SK `0x1f9166/6a` (17:9's constants; 2-byte aligned: words `0x1f9164`..`0x1f916c`) |
| Frame tables | entry 5 `0xd7b588/600/678`, entry 8 `0xd7b5a0/618/690` | **entry 5 `0xec4338/3b0/428`, entry 8 `0xec4350/3c8/440`** |

## How the design's sites map (for M2)

| A7 IV (`dsqmenu_v7`) | A7C II |
|---|---|
| Rows 3273..3275 text to "3:2" / "2:1", row 3275's label slot (first segment) | rows 3163..3165 +0x08 / +0x10 (data segment) |
| Donor rows 1646..1641: condition +0x30 -> 0, value +0x34 -> k, setting 0x65d -> 0x815, column-19 flag, label slots | rows 1551..1546: condition pointer +0x58 -> the block's new `dsq_cond` (returns 1; the helper's pointers can only point into our block), value +0x60 -> k, setting 0x638 -> 0x7e8, flag +0x32, label slots +0x08 / +0x10 |
| The nine rows' column flag | +0x32 |
| Nine inhibit slots in tbl1 -> the block's availability | the nine rows' own +0x98 pointers -> availability (each used by its row only, checked) |
| Leaf +0x52 flag and +0x54 count (one site) | leaf +0x3e flag, +0x54 count (two sites, the count last) |
| Leaf +0x58 / +0x78 / +0x80 / +0x88 / +0xa8 pointers | the same offsets |
| Leaf events +0x18 / +0x1c, key screen +0x24 -> 0xd4 | events `0x21600a4/a5`, +0x24 0x4b7 -> 0xd4 |
| Trees: option->group 1646..1641 431 -> 1066; events 0x21600ac/ad 0x41b -> 0x42a | options 1551..1546 417 -> 1044 in `0x7602f70`; events `0x21600a4/a5` 1031 -> 1044 in `0x7603030` |
| Custom key: slot 5 = 0x43d, movie and stills key types of column 19, count 5 -> 6 | slot 4 (`0x3eadcac`) = 0x421, column 9's 14 key-type bytes at `0x3eadd2e` = Gamma Disp. Assist Typ.'s (stills 8, 9, 0xd; movie 0xe, 0xf, 0x13), count 4 -> 5 (last) |
| Block: menu.c's appFw and libObj constants, line B's encoding, the stills lines | the A7C II's (table above); line B in the moveq form of `lcdcycle_c2_v1` |

## Open for M1 (the menu emulator) — answered in the M1 section above (1 to 4); 5 is still open

1. Which custom-key types are stills and movie keys: 0x1b / 0x1c / 0x1d. The Display Option items next to the free slot have 0x1b and
   0x1c on in column 9, which suggests stills and movie.
2. The rows' "modal validity" bytes (A7 IV: +0x1c/+0x1d, read in vfn224): the A7C II's vfn224 `0x1b633c4` is a different function.
3. That vfn257 is the live custom-key check (the x14 check `0x1b6e1c4` looks unused).
4. The ratio function's arguments (it takes one more than the A7 IV's), for the geometry in Unicorn (M2).
5. Before M2, if a tester can: does `lcdfill_c2_v2` (step 5) show the whole 3:2 picture on the rear screen?

The second half is done: since kit 0.6 the C2 preview cycle is an option (`--cycle`, a window box, the app's box), off by default
(BUILD_LOG, 2026-11-29, "session OS1 (continued): A7C II C2 cycle optional").

The first half is not a copy of the A7 IV design. The A7C II's appFw menu framework is a newer code branch (`ipsx_sp_pp_branch`, as
the A7C2_PORT_LCDCYCLE.md layout function), and its records, numbers and counts differ.

## What the survey found (offline, 2026-11-29; scratch probes, nothing written)

| What | A7 IV 6.02 | A7C II 2.01 |
|---|---|---|
| Option rows | 5,591 rows of **128** bytes; index array `0x50dcb90` (file pointers) | 5,424 rows of **184** (`0xb8`) bytes; index array VA `0x51c7168`, pointers only in `.rela.dyn` (RELATIVE) |
| Row fields | own number +0/+4, text +0x08, help +0x10, value +0x34, setting +0x38, product flags from +0x44 (u16 per class column) | own number +0/+4, text +0x08, help +0x10, a word at +0x18, flags from +0x1c, a relocated pointer at +0x58 and at +0x98, value **+0x60**, setting **+0x64** |
| De-Squeeze Display rows | options 3273 / 3274 / 3275 (Off / 1.3x / 2.0x), setting 0x815 | options **3163 / 3164 / 3165** (the same text ids 0x21c6e1a / 1c / 1b), setting **0x7e8** |
| De-Squeeze title text | 0x21c6e17 | 0x21c6e17 (with an icon prefix in the bank) |
| Setting numbers | 0x815 = De-Squeeze, 0x65d = Angle | 0x815 is an On/Off item, 0x65d Auto/On/Off: setting numbers are not shared |
| Rows the A7 IV design borrows | 29 hidden Angle rows (1618..1646), six of them used | the item with these texts has **3** rows only: other donor rows (same shape, hidden, own inhibit slot) must be found |
| String banks | `uxc\x07`, count word = n x 0x1001 | the same header; the count word holds two slightly different counts (high bits = slots) |
| Strings the labels need | "3:2" 0x200a094, "2:1" 0x21c6193, "2.39:1" 0x21c6195, "Viewfinder Magnifi." 0x200a8a8 | to be looked up the same way |

Known from the C2 cycle port (A7C2_PORT_LCDCYCLE.md), usable as they are:

- dlsym .plt `0x165e810`; the system-mode accessor `0x285f040` (field +0xcf50; it returns the field's address, as the block expects);
- the layout wrapper `0x34c5f18` (its case 0 equals the A7 IV's);
- cpapp: the fit function `0x1f8ef8` (byte-identical, so the stills shortcut is `0x1f8efc`, T1 at `0x1f8f60`); line A `0x1f8f4c`;
- line B `0x1f9154/58`: the A7S III variant, `moveq.w lr,#n` / `it eq; moveq r0,#d`;
- the frame tables `0xec4310/88`, `0xec4400` (byte-identical: the stills entry 5 is `0xec4338`, `0xec43b0`, `0xec4428`).

## What has to be found or built (none of it is a byte search from the A7 IV)

1. **The menu framework, A7C II:**
   - the leaf (item) descriptors and their callbacks (+get/set/commit/availability as on the A7 IV, or not);
   - the product column of the A7C II's class;
   - the per-choice inhibit table and its indexes;
   - the option→group and event→menu-id start-up arrays and their containers;
   - the custom-key table (the A7 IV's tab 4 "Display Option" group 6 and its column-19 key types);
   - the screen table and Sony's key selector screen (A7 IV 0xd4; the menu page 0x2ed crashed when a key opened it, F1223);
   - libObj's text-record maker (the labels, F1217);
   - six donor rows.
2. **The menu emulator for the A7C II** (`emu_dsq_menu_v3.py`'s machinery: Sony's menu code over Sony's start-up containers). On the A7 IV
   it caught what three camera runs found the hard way: greyed choices (F1218), the label bank (F1217), the key screen (F1223), the
   seven-row column flag (v6).
3. **The stills lines on the A7S III-variant ratio function** (`0x1f9120`, with the extra 100/235 case): picture code 1's constants and
   a free pair for the stills n/d, as SJ/SK on the A7 IV.
4. **The block**: `menu.c` with the A7C II addresses and line B's encoding; `pool.h` from the A7C II images.
5. **The helper**: `gen_expected.py --pb` for `--build a7c2_201` (the A7 IV build's `.rela.dyn`, start-up arrays and rows are wired in
   today), the three libraries, pins in `c2_level_run.py`.
6. **The kit**: `--dsq-menu` in `open_gate_apply_c2.py`, needing only the rear-screen step `lcdfill_c2_v2` (the block writes the lines
   itself; it does not need the C2 cycle); the window and app boxes; the publish.

## Plan (each stage ends with the owner's go-ahead)

- **M0** (offline): stages 1 and 3 above, written down as an address table like A7C2_PORT_LCDCYCLE.md's, every row checked against the
  2.01 files.
- **M1** (offline): the A7C II menu emulator (stage 2), with the stock item's result first (hidden, greyed or not, its rules).
- **M2** (offline): `dsqmenu_c2_v1` (stages 4 and 5): block cases, geometry, menu checks, the three libraries, the helper model. DONE
  2026-11-29 (F1261; the M2 section at the top).
- **M3**: the kit (stage 6), published like kit 0.6.
- **Camera**: first run by an A7C II tester (none known to me). The A7 IV needed four menu builds before one worked (v1 to v4).
- **Before M2, worth asking a tester (cheap, nothing new):** does the rear screen show the whole 3:2 picture after `lcdfill_c2_v2`
  (step 5 of the default apply)? The menu changes the same VDF words, so if that step shows nothing, the menu will not either.
