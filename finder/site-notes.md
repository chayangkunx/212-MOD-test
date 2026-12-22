# Site notes — 12.4.5 baseline (v63)

28 rows = 27 patch sites (17 features, even id ON / odd id OFF) + the speed divisor row.
Words are little-endian instruction words; ON/OFF are what `fast.cpp kModCmds` /
`FloatingService.funcFeatures` / `verify_table.py TABLE` store. When the finder reports
`ORIG-CHANGED` for a row, disassemble the new site and re-derive the ON word using the
semantics below.

| Row | Feature (id) | 12.4.5 RVA | OFF (original) | ON | Meaning / notes |
|---|---|---|---|---|---|
| 1 | ออโต้ชนะ (10/11) | 0x0195e1fc | `0x940df6dd` = `bl memmove@plt` | `0x529f4eae` = `mov w14,#0xfa75` | Battle-end/auto-win helper; OFF is a BL (masked in sig), ON is a position-independent mov. Hook slot 0: ON is `mov`, OFF is a BL that `RelocateInsn` re-encodes. |
| 2 | ตายออโต้ (12/13) | 0x00cdc41c | `0x52b85908` = `mov w8,#-0x3d380000` | `0x52a95e88` = `mov w8,#0x4af40000` | Forces the death/HP threshold float. |
| 3 | กันรายงาน PVP (14/15) | 0x007319f8 | `0x006f666e` | `0x6f000000` | **rodata**, not code: 16-byte string pattern `ayerPvPInfo\0opponentPvPI` ("PvPInfo"); patched word = pattern bytes 8..11. Direct pwrite, no hook slot. |
| 4 | ปล่อยตัวเร็ว (16/17) | 0x00c8943c | `0x1e200900` = `fmul s0,s8,s0` | `0xd503201f` = `nop` | Removes the dt multiply (deploy timer runs per frame). |
| 5 | อัพแร่รัวๆ (28/29) | 0x00b93578 | `0x1e200900` = `fmul s0,s8,s0` | `0xd503201f` = `nop` | Same dt-removal trick for ore gain. |
| 6 | โจมตีแรง & ตีป้อม (18/19) | 0x00ced5c4 | `0x1e390118` = `fcvtzu w24,s8` | `0x5284e1f8` = `mov w24,#0x270f` | Damage = 9999. Team-gated stub shape C (gate x20, cave 0x01ad5098, 52 B). |
| 7 | ตีป้อมศัตรู (20/21) | 0x00cc56fc | `0x1e2e1000` = `fmov s0,#1.0` | `0x1e271008` = `fmov s8,#24.0` | Tower attack speed/size factor. |
| 8 | ศัตรูยืนนิ่ง (22/23) | 0x00cdc38c | `0x1e204100` = `fmov s0,s8` | `0x1e204000` = `fmov s0,s0` | Keeps previous s0 (speed 0). |
| 9 | วิ่งเร็ว (24/25) | 0x00b965a8 | `0x1e204100` = `fmov s0,s8` | `0x1e27d000` = `fmov s0,#30.0` | Move speed. |
| 10 | เลือดบอส1% (26/27) | 0x00b980a8 | `0x1e2e1000` = `fmov s0,#1.0` | `0x52a79400` = `mov w0,#0x3ca00000` | Boss HP ratio; ON writes w0 (next insn moves w0 to s). Sig is an **11-word window** (near-identical sibling at 0xb98178). |
| 11 | จรวดไม่มีดาเมจ (32/33) | 0x00c6bf5c | `0x52a85688` = `mov w8,#90.0f` | `0x52b88c28` = `mov w8,#-900.0f` | Missile impact box width (90 → -900 = empty). Shared by both sides, w1/w24 = shooter side. **Side-gated** shape G (slot 9, cave 0x01ad3918, 40 B, `ubfx w8,w24,#0,#1`): ON only for enemy missiles. |
| 12 | ศัตรูไม่ออก (34/35) | 0x00b99014 | `0x1e3e1003` = `fmov s3,#-1.0` | `0xd503201f` = `nop` | Spawn timer nop. |
| 13 | ตีไกล (36/37) | 0x00d08838 | `0x1e204100` = `fmov s0,s8` | `0x1e204000` = `fmov s0,s0` | LongRange virtual fn returns previous s0 (999%). **Scratch-gated** shape E (cave 0x007d6aa8, 56 B) + capture slot at 0x00d087c4 (24 B, cave 0x007d6ae0, ON == OFF == `0xfc1c0fe8`). |
| 14 | คริ 100% (38/39) | 0x00cee080 | `0x36000600` = `tbz w0,#0, ...` | `0xd503201f` = `nop` | **Team-gated** shape D (gate x19, cave 0x007d6900, 64 B). |
| 15 | ตีโดน 100% (40/41) | 0x00cedd54 | `0x37000b20` = `tbnz w0,#0, ...` | `0xd503201f` = `nop` | **Team-gated** shape D (gate x20, cave 0x007d6a68, 64 B). |
| 16 | จอกว้าง (42/43) | 0x00c68590 | `0xbd41f260` = `ldr s0,[x19,#0x1f0]` | `0x1e2c1000` = `fmov s0,#0.5` | Camera zoom. |
| 17 | จรวดไม่มีคูลดาวน์ (44/45) | 0x00b937bc | `0x1e200900` = `fmul s0,s8,s0` | `0xd503201f` = `nop` | Gauge refill dt removal (0.1/frame). Retired site 0x00b953e0 is in `kLegacySites` (orig `0x1e201900`). |
| 18 | วาปหน้าป้อม (46/47) | getters: 0x00b5f510, 0x00b702b8, 0x00bda0c0, 0x00c1d9e0, 0x00c1df70; side: 0x00b5f528, 0x00b70440, 0x00bda244, 0x00c1da08, 0x00c1df8c | getters `bl 0xb9719c` (0x9400df23, 0x94009bb9, 0x97fef437, 0x97fde5ef, 0x97fde48b); side `mov w3,wzr` (0x2a1f03e3) | getters `bl 0xb961dc` (0x9400db33, 0x940097c9, 0x97fef047, 0x97fde1ff, 0x97fde09b); side `mov w3,#1` (0x52800023) | 10 sites: 5 ally spawn callers switch tower array getter (ally→enemy) + 5 side args 0→1. `kind: bl_on` rows re-encode the ON BL from `on_tgt_sig`; the OFF word is read from the new binary. |
| 19 | speed x2 (divisor) | 0x01983bcc | `0x72a7f1e8` = `movk w8,#0x3f8f,lsl#16` | `0x72a7e328` = `movk w8,#0x3f19,lsl#16` | CCDirector drawScene divisor (verify_table row only; 212 X CHEAT uses the field at director+0x170). `verify_table.py speed` re-derives the site. |

## Engine layout the finder checks (fast.cpp)

- `kFlagsRva = 0x01f59d00` (12.4.5): zero-fill tail of the last bss page (bss top 0x01f59c78,
  page end 0x01f5a000). Layout: `+0x00` magic `212X`, `+0x04` version (now 6), `+0x08` 27 u32
  flags (slot i at `+0x08+4*i`), `+0x100` scratch qword for `kGateScratch` (0x01f59e00).
- 27 hook slots (cave RVA, stub bytes) in `fast.cpp kHookSlots`:
  `0x01ad2bb0 40, 0x01ad2bd8 40, 0x01ad38f0 40, 0x01ad3918 40, 0x01ad44a0 40, 0x01ad44c8 40,`
  `0x01ad5070 40, 0x01ad5098 40, 0x01ad6930 40, 0x01ad6958 40, 0x007d6800 40, 0x007d6850 64,`
  `0x007d6878 64, 0x007d68a0 40, 0x007d68c8 40, 0x007d6900 64, 0x007d6940 40, 0x007d6978 40,`
  `0x007d6a68 64, 0x007d6aa8 56, 0x007d6ae0 24, 0x007d6af8 40, 0x007d6b20 40, 0x007d6b48 40,`
  `0x007d6b70 40, 0x007d6b98 40, 0x007d6bc0 40`.
  (Update `SLOTS` in `scripts/find_values.py` whenever slots move or are added.)
- Stub shapes: A 40 B plain; B 56 B tbz/tbnz emulation; C 52 B team-gated; D 64 B team-gated
  tbz; E 56 B scratch-gated; F 24 B capture; G 40 B side-gated (w8 scratch, no stack).
- Team byte `[unit+0x170]`: 0 = ally, 1 = enemy (`kTeamAlly = 0`).
- `kLegacySites[]` restores retired sites on upgrade (v63 holds 0x00b953e0 + 5 old enemy warp
  sites 0x00b51c0c, 0x00b5d074, 0x00b6b13c, 0x00bda5ec, 0x00c1d9a8).
