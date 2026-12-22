#!/usr/bin/env python3
"""LINE Rangers libgame.so update finder (12.4.5 baseline -> any new version).

Usage:
  python find_values.py <new_libgame.so> [--emit-table] [--json out.json]
  python find_values.py <new_libgame.so> --config config.json --out-config new_config.json [--game 12.5.0]

What it does
  * Locates every patch site of the 12.4.5 table (17 features, ids 10..47,
    27 sites + speed divisor) inside a NEW libgame.so by masked instruction
    signatures (PC-relative fields BL/B/ADRP/ADR/B.cond/CBZ/TBZ/LDR-literal
    are masked out, everything else must match exactly).
  * Reads the NEW original word at each site (= new OFF word) and reports
    the delta from 12.4.5. If a const site's original word changed
    (ORIG-CHANGED) the ON word must be reviewed by hand.
  * Keeps the ON word when it is position independent (mov/fmov/movk/nop/...),
    re-encodes it when it is a BL (warp 46/47 getter sites: BL target found by
    its own signature).
  * Checks that the trampoline caves + flag page of fast.cpp are still usable
    in the new binary (CAVES / FLAGS lines at the end of the report).
  * --emit-table prints a TABLE = [...] block ready to paste into
    verify_table.py; --json writes the full result list.
  * --config/--out-config: update the remote config.json used by the APK
    (v66 GitHub remote values): every OK site rewrites the matching feature
    pair (off/on/orig), the hook slot that follows it, and the speed divisor
    site rewrites speed.rva/normalWord/words[0]. The output is ready to commit
    to GitHub - no APK rebuild needed when only values moved.

Stdlib only. RVAs are virtual addresses (same as fast.cpp / llvm-objdump).
"""

import datetime
import hashlib
import json
import re
import struct
import sys

SITES = [
    {'label': '10/11 ออโต้ชนะ', 'rva': 26599932, 'on': 1386172078, 'off': 2483943133, 'sig': 'aa1603e0:ffffffff,aa1503e1:ffffffff,aa1403e2:ffffffff,940df6dd:fc000000,38346adf:ffffffff,910083e8:ffffffff,910023e1:ffffffff', 'kind': 'const'},
    {'label': '12/13 ตายออโต้', 'rva': 13485084, 'on': 1386831496, 'off': 1387813128, 'sig': 'aa1303e0:ffffffff,f9405908:ffffffff,d63f0100:ffffffff,52b85908:ffffffff,1e270101:ffffffff,1e212000:ffffffff,54000165:ff00001f', 'kind': 'const'},
    {'label': '14/15 กันรายงาน PVP', 'rva': 7543288, 'on': 1862270976, 'off': 7300718, 'kind': 'rodata', 'sig': '61796572507670496e666f006f70706f6e656e7450765049'},
    {'label': '16/17 ปล่อยตัวเร็ว', 'rva': 13145148, 'on': 3573751839, 'off': 505415936, 'sig': 'f9400008:ffffffff,f9448d08:ffffffff,d63f0100:ffffffff,1e200900:ffffffff,bd417261:ffffffff,f9400268:ffffffff,aa1303e0:ffffffff', 'kind': 'const'},
    {'label': '28/29 อัพแร่รัวๆ', 'rva': 12137848, 'on': 3573751839, 'off': 505415936, 'sig': 'aa1303e0:ffffffff,f945b108:ffffffff,1e2a3800:ffffffff,1e200900:ffffffff,d63f0100:ffffffff,bd42b260:ffffffff,1e202900:ffffffff', 'kind': 'const'},
    {'label': '18/19 โจมตีแรง & ตีป้อม', 'rva': 13555140, 'on': 1384440312, 'off': 507052312, 'sig': '14000265:fc000000,f94002a8:ffffffff,aa1503e0:ffffffff,1e390118:ffffffff,f9428908:ffffffff,d63f0100:ffffffff,370000c0:fff8001f', 'kind': 'const'},
    {'label': '20/21 ตีป้อมศัตรู', 'rva': 13391612, 'on': 505876488, 'off': 506335232, 'sig': '14000036:fc000000,aa1403e0:ffffffff,14000034:fc000000,1e2e1000:ffffffff,9e220281:ffffffff,1e210800:ffffffff,1e390000:ffffffff', 'kind': 'const'},
    {'label': '22/23 ศัตรูยืนนิ่ง', 'rva': 13484940, 'on': 505430016, 'off': 505430272, 'sig': '1e204160:ffffffff,910063e0:ffffffff,943ffe9e:fc000000,1e204100:ffffffff,910063e0:ffffffff,94400133:fc000000,529966a8:ffffffff', 'kind': 'const'},
    {'label': '24/25 วิ่งเร็ว', 'rva': 12150184, 'on': 505925632, 'off': 505430272, 'sig': '72a7f0c8:ffffffff,1e270100:ffffffff,1e200908:ffffffff,1e204100:ffffffff,a9417bfd:ffffffff,fc4207e8:ffffffff,d65f03c0:ffffffff', 'kind': 'const'},
    {'label': '26/27 เลือดบอส1%', 'rva': 12157096, 'on': 1386714112, 'off': 506335232, 'sig': '1e270108:ffffffff,f9400268:ffffffff,aa1303e0:ffffffff,f941f508:ffffffff,d63f0100:ffffffff,1e2e1000:ffffffff,7200001f:ffffffff,1e201d00:ffffffff,a9424ff4:ffffffff,f9400ff5:ffffffff,a940fbfd:ffffffff', 'kind': 'const'},
    {'label': '32/33 จรวดไม่มีดาเมจ', 'rva': 13025116, 'on': 1387826216, 'off': 1386763912, 'sig': '52b85688:ffffffff,90009295:9f000000,1e270102:ffffffff,52a85688:ffffffff,90009296:9f000000,1e2c100e:ffffffff,1e3c100f:ffffffff', 'kind': 'const'},
    {'label': '34/35 ศัตรูไม่ออก', 'rva': 12161044, 'on': 3573751839, 'off': 507383811, 'sig': '1e2c1000:ffffffff,bd400001:ffffffff,1e2e1002:ffffffff,1e3e1003:ffffffff,7200027f:ffffffff,aa1403e0:ffffffff,1e200820:ffffffff', 'kind': 'const'},
    {'label': '36/37 ตีไกล', 'rva': 13666360, 'on': 505430016, 'off': 505430272, 'sig': '97fe1609:fc000000,1e202908:ffffffff,17fffff4:fc000000,1e204100:ffffffff,a9434ff4:ffffffff,a94257f6:ffffffff,a9417bfd:ffffffff', 'kind': 'const'},
    {'label': '38/39 คริ 100%', 'rva': 13557888, 'on': 3573751839, 'off': 905971200, 'sig': 'aa0003f3:ffffffff,940054f0:fc000000,1e2e1000:ffffffff,36000600:fff8001f,f9400268:ffffffff,aa1303e0:ffffffff,52800101:ffffffff', 'kind': 'const'},
    {'label': '40/41 ตีโดน 100%', 'rva': 13557076, 'on': 3573751839, 'off': 922749728, 'sig': '1e202920:ffffffff,1e202940:ffffffff,94000101:fc000000,37000b20:fff8001f,1400005b:fc000000,2f00e400:ffffffff,1e20c001:ffffffff', 'kind': 'const'},
    {'label': '42/43 จอกว้าง', 'rva': 13010320, 'on': 506204160, 'off': 3175215712, 'sig': '1e202020:ffffffff,1e214c00:ffffffff,14000002:fc000000,bd41f260:ffffffff,f9400268:ffffffff,aa1303e0:ffffffff,f9403d08:ffffffff', 'kind': 'const'},
    {'label': '44/45 จรวดไม่มีคูลดาวน์', 'rva': 12138428, 'on': 3573751839, 'off': 505415936, 'sig': '1e202140:ffffffff,54000725:ff00001f,1e293800:ffffffff,1e200900:ffffffff,943727ed:fc000000,1400003d:fc000000,97ff038a:fc000000', 'kind': 'const'},
    {'label': '46/47 วาปหน้าป้อม getter #1', 'rva': 11924752, 'on': 2483084083, 'off': 2483085091, 'sig': 'd63f0100:ffffffff,2a0003e1:ffffffff,aa1903e0:ffffffff,9400df23:fc000000,1e204100:ffffffff,aa0003e1:ffffffff,d100e3a8:ffffffff', 'kind': 'bl_on', 'on_tgt': 12149212, 'on_tgt_sig': 'f9400bf3:ffffffff,a8c27bfd:ffffffff,d61f0020:ffffffff,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff', 'off_tgt': 12153244, 'off_tgt_sig': '944512f0:fc000000,aa1403e0:ffffffff,944503e8:fc000000,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff'},
    {'label': '46/47 วาปหน้าป้อม getter #2', 'rva': 11993784, 'on': 2483066825, 'off': 2483067833, 'sig': 'f81f83a8:ffffffff,97ff9084:fc000000,12800001:ffffffff,94009bb9:fc000000,aa0003f9:ffffffff,110036c1:ffffffff,aa1703e0:ffffffff', 'kind': 'bl_on', 'on_tgt': 12149212, 'on_tgt_sig': 'f9400bf3:ffffffff,a8c27bfd:ffffffff,d61f0020:ffffffff,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff', 'off_tgt': 12153244, 'off_tgt_sig': '944512f0:fc000000,aa1403e0:ffffffff,944503e8:fc000000,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff'},
    {'label': '46/47 วาปหน้าป้อม getter #3', 'rva': 12427456, 'on': 2550067271, 'off': 2550068279, 'sig': '97fde903:fc000000,12800001:ffffffff,aa0003f8:ffffffff,97fef437:fc000000,aa0003fa:ffffffff,11003681:ffffffff,aa1703e0:ffffffff', 'kind': 'bl_on', 'on_tgt': 12149212, 'on_tgt_sig': 'f9400bf3:ffffffff,a8c27bfd:ffffffff,d61f0020:ffffffff,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff', 'off_tgt': 12153244, 'off_tgt_sig': '944512f0:fc000000,aa1403e0:ffffffff,944503e8:fc000000,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff'},
    {'label': '46/47 วาปหน้าป้อม getter #4', 'rva': 12704224, 'on': 2549998079, 'off': 2549999087, 'sig': '14000089:fc000000,aa1403e0:ffffffff,12800001:ffffffff,97fde5ef:fc000000,b40013d6:7f00001f,aa0003f7:ffffffff,b4001380:7f00001f', 'kind': 'bl_on', 'on_tgt': 12149212, 'on_tgt_sig': 'f9400bf3:ffffffff,a8c27bfd:ffffffff,d61f0020:ffffffff,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff', 'off_tgt': 12153244, 'off_tgt_sig': '944512f0:fc000000,aa1403e0:ffffffff,944503e8:fc000000,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff'},
    {'label': '46/47 วาปหน้าป้อม getter #5', 'rva': 12705648, 'on': 2549997723, 'off': 2549998731, 'sig': '1e204008:ffffffff,97fcd956:fc000000,12800001:ffffffff,97fde48b:fc000000,1e204100:ffffffff,aa0003e1:ffffffff,9100c3e8:ffffffff', 'kind': 'bl_on', 'on_tgt': 12149212, 'on_tgt_sig': 'f9400bf3:ffffffff,a8c27bfd:ffffffff,d61f0020:ffffffff,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff', 'off_tgt': 12153244, 'off_tgt_sig': '944512f0:fc000000,aa1403e0:ffffffff,944503e8:fc000000,a9be7bfd:ffffffff,a9014ff4:ffffffff,910003fd:ffffffff,2a0103f4:ffffffff'},
    {'label': '46/47 วาปหน้าป้อม side #1', 'rva': 11924776, 'on': 1384120355, 'off': 706675683, 'sig': 'd100e3a8:ffffffff,aa1803e0:ffffffff,aa1603e2:ffffffff,2a1f03e3:ffffffff,9400e666:fc000000,f94002c8:ffffffff,d100e3a1:ffffffff', 'kind': 'const'},
    {'label': '46/47 วาปหน้าป้อม side #2', 'rva': 11994176, 'on': 1384120355, 'off': 706675683, 'sig': 'aa1403e0:ffffffff,aa1903e1:ffffffff,aa1603e2:ffffffff,2a1f03e3:ffffffff,9100e3fa:ffffffff,9400a29f:fc000000,f94002c8:ffffffff', 'kind': 'const'},
    {'label': '46/47 วาปหน้าป้อม side #3', 'rva': 12427844, 'on': 1384120355, 'off': 706675683, 'sig': 'aa1803e0:ffffffff,aa1a03e1:ffffffff,aa1603e2:ffffffff,2a1f03e3:ffffffff,d10083b5:ffffffff,97fefb1e:fc000000,f94002c8:ffffffff', 'kind': 'const'},
    {'label': '46/47 วาปหน้าป้อม side #4', 'rva': 12704264, 'on': 1384120355, 'off': 706675683, 'sig': 'aa1403e0:ffffffff,aa1703e1:ffffffff,aa1303e2:ffffffff,2a1f03e3:ffffffff,97fded2e:fc000000,f9400268:ffffffff,910003e1:ffffffff', 'kind': 'const'},
    {'label': '46/47 วาปหน้าป้อม side #5', 'rva': 12705676, 'on': 1384120355, 'off': 706675683, 'sig': 'aa1703e0:ffffffff,f94007f7:ffffffff,aa1603e2:ffffffff,2a1f03e3:ffffffff,97fdebcd:fc000000,f94002c8:ffffffff,9100c3e1:ffffffff', 'kind': 'const'},
    {'label': 'speed x2 (divisor)', 'rva': 26753996, 'on': 1923605288, 'off': 1923609064, 'sig': '528b8528:ffffffff,bd417260:ffffffff,f9401260:ffffffff,72a7f1e8:ffffffff,1e270101:ffffffff,f9400008:ffffffff,f9401108:ffffffff', 'kind': 'const'},
]

# Trampoline slots of fast.cpp kHookSlots: (trampRva, stub bytes). The stubs are
# written into zero-filled .text padding of 12.4.5; after a game update these
# bytes must still be 0 (or new caves must be picked in fast.cpp).
SLOTS = [
    (0x01AD2BB0, 40), (0x01AD2BD8, 40), (0x01AD38F0, 40), (0x01AD3918, 40),
    (0x01AD44A0, 40), (0x01AD44C8, 40), (0x01AD5070, 40), (0x01AD5098, 40),
    (0x01AD6930, 40), (0x01AD6958, 40),
    (0x007D6800, 40), (0x007D6850, 64), (0x007D6878, 64), (0x007D68A0, 40),
    (0x007D68C8, 40), (0x007D6900, 64), (0x007D6940, 40), (0x007D6978, 40),
    (0x007D6A68, 64), (0x007D6AA8, 56), (0x007D6AE0, 24), (0x007D6AF8, 40),
    (0x007D6B20, 40), (0x007D6B48, 40), (0x007D6B70, 40), (0x007D6B98, 40),
    (0x007D6BC0, 40),
]
FLAGS_RVA = 0x01F59D00   # data-flag page (zero-fill tail of the last page of 12.4.5 bss)
FLAGS_SIZE = 0x120       # magic+version+count + 27 flag words (0x74) + scratch slot at +0x100



class Elf:
    def __init__(self, path):
        with open(path, "rb") as f:
            self.data = f.read()
        self.path = path
        d = self.data
        if d[:4] != b"\x7fELF" or d[4] != 2 or d[5] != 1:
            raise SystemExit("not a 64-bit little-endian ELF: " + path)
        e_phoff = struct.unpack_from("<Q", d, 0x20)[0]
        e_phentsize, e_phnum = struct.unpack_from("<HH", d, 0x36)
        self.segs = []
        for i in range(e_phnum):
            off = e_phoff + i * e_phentsize
            p_type, p_flags = struct.unpack_from("<II", d, off)
            p_offset, p_vaddr, _paddr, p_filesz, p_memsz = struct.unpack_from("<QQQQQ", d, off + 8)
            if p_type == 1:  # PT_LOAD
                self.segs.append((p_vaddr, p_offset, p_filesz, p_memsz, p_flags))

    def rva_to_off(self, rva):
        for vaddr, off, filesz, _memsz, _flags in self.segs:
            if vaddr <= rva < vaddr + filesz:
                return off + (rva - vaddr)
        return None

    def off_to_rva(self, off):
        for vaddr, poff, filesz, _memsz, _flags in self.segs:
            if poff <= off < poff + filesz:
                return vaddr + (off - poff)
        return None

    def read_u32(self, rva):
        off = self.rva_to_off(rva)
        if off is None or off + 4 > len(self.data):
            return None
        return struct.unpack_from("<I", self.data, off)[0]

    def read_bytes(self, rva, n):
        off = self.rva_to_off(rva)
        if off is None or off + n > len(self.data):
            return None
        return self.data[off:off + n]

    def exec_ranges(self):
        return [(v, o, f) for v, o, f, _m, fl in self.segs if fl & 1]

    def md5(self):
        return hashlib.md5(self.data).hexdigest()


def parse_sig(sigstr):
    pairs = []
    for tok in sigstr.split(","):
        w, m = tok.split(":")
        pairs.append((int(w, 16), int(m, 16)))
    return pairs


def find_sig(e, sigstr):
    """Return list of RVAs where the masked signature matches (site = center word)."""
    pairs = parse_sig(sigstr)
    center = len(pairs) // 2
    full = [i for i, (_w, m) in enumerate(pairs) if m == 0xFFFFFFFF]
    if not full:
        return []
    # anchor = rarest fully-masked word in the window
    best_i, best_cnt = None, None
    for i in full:
        pat = struct.pack("<I", pairs[i][0])
        cnt = 0
        for vaddr, off, filesz in e.exec_ranges():
            cnt += e.data.count(pat, off, off + filesz)
        if best_cnt is None or cnt < best_cnt:
            best_i, best_cnt = i, cnt
    if best_cnt == 0:
        return []
    pat = struct.pack("<I", pairs[best_i][0])
    hits = []
    for vaddr, off, filesz in e.exec_ranges():
        chunk = e.data[off:off + filesz]
        pos = 0
        while True:
            i = chunk.find(pat, pos)
            if i < 0:
                break
            pos = i + 1
            if i % 4:
                continue
            site = vaddr + i - (best_i - center) * 4
            ok = True
            for k, (w, m) in enumerate(pairs):
                v = e.read_u32(site + (k - center) * 4)
                if v is None or (v & m) != (w & m):
                    ok = False
                    break
            if ok:
                hits.append(site)
    return hits


def find_rodata(e, hexsig):
    pat = bytes.fromhex(hexsig)
    hits = []
    pos = 0
    while True:
        i = e.data.find(pat, pos)
        if i < 0:
            break
        pos = i + 1
        rva = e.off_to_rva(i + 8)
        if rva is not None:
            hits.append(rva)
    return hits


def encode_bl(pc, target):
    diff = target - pc
    return 0x94000000 | ((diff >> 2) & 0x03FFFFFF)


def site_target(label):
    """Finder site label -> (feature onId, pair index) or ("speed", None)."""
    if label.startswith("speed"):
        return ("speed", None)
    m = re.match(r"(\d+)/", label)
    on_id = int(m.group(1))
    if on_id != 46:
        return (on_id, 0)
    m2 = re.search(r"(getter|side) #(\d+)", label)
    idx = int(m2.group(2)) - 1 + (0 if m2.group(1) == "getter" else 5)
    return (46, idx)


def apply_to_config(cfg, results, md5, game_ver, date_str):
    """Rewrites the 12.4.5-baseline config with the new RVAs/words from results."""
    feats = {f["onId"]: f for f in cfg["features"]}
    hooks = cfg["hooks"]
    for r in results:
        if r["status"] != "OK" or r["new_rva"] is None or r["on"] is None or r["off"] is None:
            continue
        target = site_target(r["label"])
        if target[0] == "speed":
            sp = cfg["speed"]
            sp["rva"] = "0x%08x" % r["new_rva"]
            sp["normalWord"] = "0x%08x" % r["off"]
            if sp.get("words"):
                sp["words"][0] = "0x%08x" % r["off"]
            continue
        on_id, pair_idx = target
        f = feats[on_id]
        old_off = int(f["pairs"][pair_idx]["off"], 0)
        new_pair = {
            "off": "0x%08x" % r["new_rva"],
            "on": "0x%08x" % r["on"],
            "orig": "0x%08x" % r["off"],
        }
        f["pairs"][pair_idx] = new_pair
        # hook slots that follow this pair (same feature, same old rva) move with it
        for h in hooks:
            if h["onId"] == on_id and int(h["rva"], 0) == old_off:
                h["rva"] = new_pair["off"]
                h["orig"] = new_pair["orig"]
                h["on"] = new_pair["on"]
    if game_ver:
        cfg["game"] = game_ver
    if md5:
        cfg["lib_md5"] = md5
    cfg["updated"] = date_str
    return cfg


def dump_config(cfg):
    """Same readable layout as github/config.json (generated by gen_remote_config.py)."""
    def h32(v):
        return "0x%08x" % (int(v, 0) & 0xFFFFFFFF)

    L = []
    L.append("{")
    L.append('  "version": %d,' % cfg["version"])
    L.append('  "game": %s,' % json.dumps(cfg["game"], ensure_ascii=False))
    L.append('  "lib_md5": %s,' % json.dumps(cfg.get("lib_md5", ""), ensure_ascii=False))
    L.append('  "updated": %s,' % json.dumps(cfg.get("updated", ""), ensure_ascii=False))
    if "note" in cfg:
        L.append('  "note": %s,' % json.dumps(cfg["note"], ensure_ascii=False))
    if "native" in cfg:
        n = cfg["native"]
        L.append('  "native": {')
        L.append('    "version": %d,' % int(n["version"]))
        L.append('    "file": %s,' % json.dumps(n.get("file", "scen")))
        a = n["arm64"]
        L.append('    "arm64": { "offset": %d, "size": %d, "sha256": %s },' % (
            int(a.get("offset", 0)), int(a["size"]), json.dumps(a["sha256"])))
        x = n["x86_64"]
        L.append('    "x86_64": { "offset": %d, "size": %d, "sha256": %s }' % (
            int(x.get("offset", 0)), int(x["size"]), json.dumps(x["sha256"])))
        L.append('  },')
    f = cfg["flags"]
    L.append('  "flags": { "rva": "%s", "version": %d },' % (h32(f["rva"]), f["version"]))
    sp = cfg["speed"]
    L.append('  "speed": {')
    L.append('    "rva": "%s",' % h32(sp["rva"]))
    L.append('    "normalWord": "%s",' % h32(sp["normalWord"]))
    L.append('    "base": %s,' % sp["base"])
    L.append('    "directorSpeedOff": "%s",' % h32(sp["directorSpeedOff"]))
    L.append('    "directorDtOff": "%s",' % h32(sp["directorDtOff"]))
    L.append('    "directorSingletonRva": "%s",' % h32(sp["directorSingletonRva"]))
    L.append('    "words": [%s]' % ", ".join('"%s"' % h32(w) for w in sp["words"]))
    L.append('  },')
    L.append('  "features": [')
    for i, ft in enumerate(cfg["features"]):
        L.append('    {')
        L.append('      "onId": %d, "offId": %d, "title": %s,' % (
            ft["onId"], ft["offId"], json.dumps(ft["title"], ensure_ascii=False)))
        L.append('      "pairs": [')
        for j, pr in enumerate(ft["pairs"]):
            comma = "," if j + 1 < len(ft["pairs"]) else ""
            L.append('        { "off": "%s", "on": "%s", "orig": "%s" }%s' % (
                h32(pr["off"]), h32(pr["on"]), h32(pr["orig"]), comma))
        L.append('      ]')
        L.append('    }%s' % ("," if i + 1 < len(cfg["features"]) else ""))
    L.append('  ],')
    L.append('  "hooks": [')
    for i, h in enumerate(cfg["hooks"]):
        comma = "," if i + 1 < len(cfg["hooks"]) else ""
        L.append('    { "onId": %d, "rva": "%s", "orig": "%s", "on": "%s", "bl": "%s", "tramp": "%s", "legacyTramp": "%s", "gate": %d }%s' % (
            h["onId"], h32(h["rva"]), h32(h["orig"]), h32(h["on"]), h32(h.get("bl", 0)),
            h32(h["tramp"]), h32(h.get("legacyTramp", 0)), h["gate"], comma))
    L.append('  ],')
    L.append('  "legacy": [')
    for i, l in enumerate(cfg.get("legacy", [])):
        comma = "," if i + 1 < len(cfg.get("legacy", [])) else ""
        L.append('    { "rva": "%s", "orig": "%s", "retiredOn": "%s" }%s' % (
            h32(l["rva"]), h32(l["orig"]), h32(l["retiredOn"]), comma))
    L.append('  ]')
    L.append("}")
    return "\n".join(L) + "\n"


def main(argv):
    lib = None
    json_out = None
    config_in = None
    config_out = None
    game_ver = None
    opts = set()
    i = 1
    while i < len(argv):
        a = argv[i]
        if a in ("--json", "--config", "--out-config", "--game") and i + 1 < len(argv):
            val = argv[i + 1]
            if a == "--json":
                json_out = val
            elif a == "--config":
                config_in = val
            elif a == "--out-config":
                config_out = val
            else:
                game_ver = val
            opts.add(a)
            i += 2
        elif a.startswith("--"):
            opts.add(a)
            i += 1
        else:
            if lib is None:
                lib = a
            i += 1
    if not lib:
        print(__doc__)
        return 2
    if config_out and not config_in:
        print("--out-config requires --config <base_config.json>")
        return 2
    e = Elf(lib)

    print("file : %s" % lib)
    print("md5  : %s" % e.md5())
    print("")
    print("%-28s %-10s %-10s %-8s %-10s %-10s %s" % (
        "feature", "old_rva", "new_rva", "delta", "OFF(new)", "ON(new)", "status"))
    print("-" * 104)

    results = []
    table = []
    changed = 0
    for s in SITES:
        s.pop("_extra", None)
        label = s["label"]
        old_rva = s["rva"]
        if s["kind"] == "rodata":
            hits = find_rodata(e, s["sig"])
        else:
            hits = find_sig(e, s["sig"])
        status = "OK"
        new_rva = None
        new_off = None
        new_on = None
        if len(hits) == 0:
            status = "MISS"
        elif len(hits) > 1:
            status = "AMBIG(%d)" % len(hits)
            # keep the hit closest to the old RVA for the report
            new_rva = min(hits, key=lambda h: abs(h - old_rva))
        else:
            new_rva = hits[0]
        if new_rva is not None:
            new_off = e.read_u32(new_rva)
            if s["kind"] == "const":
                new_on = s["on"]
            elif s["kind"] == "rodata":
                new_on = s["on"]
            elif s["kind"] == "bl_on":
                tgt_hits = find_sig(e, s["on_tgt_sig"])
                off_hits = find_sig(e, s["off_tgt_sig"])
                if len(tgt_hits) == 1:
                    new_on = encode_bl(new_rva, tgt_hits[0])
                    extra = "on_tgt=0x%08x" % tgt_hits[0]
                    if len(off_hits) == 1:
                        extra += " off_tgt=0x%08x" % off_hits[0]
                    s["_extra"] = extra
                else:
                    status = "ON-TGT(%d)" % len(tgt_hits)
        if s["kind"] == "const" and new_off is not None and new_off != s["off"]:
            s["_extra"] = "ORIG-CHANGED (12.4.5: 0x%08x)" % s["off"]
            changed += 1
        if new_rva is not None and new_off is not None and new_on is not None:
            delta = new_rva - old_rva
            print("%-28s 0x%08x 0x%08x %+8d 0x%08x 0x%08x %s%s" % (
                label, old_rva, new_rva, delta, new_off, new_on, status,
                ("  " + s["_extra"]) if "_extra" in s else ""))
            table.append((label, new_rva, new_on, new_off))
        else:
            print("%-28s 0x%08x %-10s %-8s %-10s %-10s %s" % (
                label, old_rva, "-", "-", "-", "-", status))
        results.append({
            "label": label, "old_rva": old_rva, "new_rva": new_rva,
            "off": new_off, "on": new_on, "status": status, "hits": hits,
        })

    ok = sum(1 for r in results if r["status"] == "OK")
    print("-" * 104)
    print("FOUND_OK=%d/%d  (AMBIG/MISS need manual review)" % (ok, len(results)))
    if changed:
        print("NOTE: %d const site(s) have a different original word than 12.4.5 (ORIG-CHANGED) - check the ON word still makes sense" % changed)

    # ---- cave / flag page check -------------------------------------------
    bad_slots = []
    for rva, size in SLOTS:
        b = e.read_bytes(rva, size)
        if b is None or any(x != 0 for x in b):
            bad_slots.append((rva, size))
    print("")
    if bad_slots:
        print("CAVES: %d/%d trampoline slots are NOT zero in this binary:" % (len(bad_slots), len(SLOTS)))
        for rva, size in bad_slots:
            print("   0x%08x (%d B)" % (rva, size))
        print("   -> pick new zero-filled caves in fast.cpp (IsOurTrampRva + kHookSlots trampRva)")
    else:
        print("CAVES: all %d trampoline slots are zero-filled (usable)" % len(SLOTS))
    top = max(v + m for v, _o, _f, m, _fl in e.segs)
    page_end = (top + 0xFFF) & ~0xFFF
    in_file = e.rva_to_off(FLAGS_RVA) is not None
    flags_ok = FLAGS_RVA >= top and not in_file and FLAGS_RVA + FLAGS_SIZE <= page_end
    if flags_ok:
        print("FLAGS: kFlagsRva 0x%08x..0x%08x OK (zero-fill tail of last page, bss top 0x%08x, page end 0x%08x)" % (
            FLAGS_RVA, FLAGS_RVA + FLAGS_SIZE, top, page_end))
    else:
        print("FLAGS: kFlagsRva 0x%08x NOT usable (bss top 0x%08x, page end 0x%08x, file-backed=%s)" % (
            FLAGS_RVA, top, page_end, in_file))
        print("   -> kFlagsRva must sit in mapped zero memory past bss top and fit in the last page;")
        print("      pick another zero-filled page/cave in the last RW segment and update kFlagsRva in fast.cpp")

    if "--emit-table" in opts:
        print("")
        print("# paste into verify_table.py TABLE (label, rva, on_word, off_word):")
        print("TABLE = [")
        for label, rva, on, off in table:
            print("    (%r, 0x%08X, 0x%08X, 0x%08X)," % (label, rva, on, off))
        print("]")

    if json_out:
        with open(json_out, "w", encoding="utf-8") as f:
            json.dump({"file": lib, "md5": e.md5(), "results": results}, f,
                      ensure_ascii=False, indent=1)
        print("json -> %s" % json_out)

    if config_out:
        if ok != len(results) or bad_slots or not flags_ok:
            print("config NOT written: fix MISS/AMBIG/CAVES/FLAGS first")
            return 1
        with open(config_in, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        apply_to_config(cfg, results, e.md5(), game_ver, datetime.date.today().isoformat())
        text = dump_config(cfg)
        json.loads(text)
        with open(config_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        print("config -> %s (game %s, lib_md5 %s)" % (config_out, cfg["game"], e.md5()))

    return 0 if ok == len(results) and not bad_slots and flags_ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
