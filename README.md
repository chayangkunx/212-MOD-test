# 212 X CHEAT — remote config + patcher (ค่าโปร + ตัว patcher บน GitHub)

repo นี้เก็บไฟล์ที่แอป **212 X CHEAT** (LINE Rangers) ดึงไปใช้ตอนเปิดแอป — **ตัว APK เป็นแค่ UI**
(ไม่มีค่าโปร ไม่มีตัว patcher อยู่ใน APK แล้ว) ทุกอย่างที่ต้องอัปเดตอยู่ที่นี่:

| ไฟล์ | ใช้ทำอะไร |
|---|---|
| `offset` | **ค่าโปรทั้งหมด** (เนื้อหาเป็น JSON — เดิมชื่อ `config.json`, เปลี่ยนชื่อเป็น `offset` ใน v69) (RVA / ON word / OFF word / hook slots / speed) + offset/size/sha256 ของตัว patcher — แก้ไฟล์นี้แล้วอัปเดตเกม **ไม่ต้อง build APK ใหม่** |
| `scen` | ตัว patcher **ทั้ง 2 สถาปัตยกรรมรวมในไฟล์เดียว**: `fast_arm64` (มือถือ ARM64) อยู่ offset `0` ขนาด 397,968 B แล้วต่อด้วย `fast_x86_64` (Emulator x86_64: MuMu / LDPlayer) ที่ offset `397968` ขนาด 382,048 B (รวม 780,016 B) — แอปดาวน์โหลดครั้งเดียวแล้วตัด slice ตาม `offset` |
| `finder/` | วิธีสแกนค่าจาก `libgame.so` ใหม่ (`find_values.py` + คู่มือ + site notes) |
| `libs.7z` | libgame.so ตัวเดิมสำหรับปุ่ม "ลง LIB" (ของเดิม) |
| `V.txt` | เวอร์ชัน (ของเดิม) |

## แอปทำงานยังไง

1. ตอนเปิดแอป (`MainActivity`) จะดาวน์โหลด `offset` จาก repo นี้ (มี mirror 5 ตัว: raw.githubusercontent,
   github/raw, jsdelivr, raw.gitmirror, ghfast) แล้วตรวจสอบความถูกต้อง + แคชไว้ในเครื่อง (`pon_config.json`)
2. ต่อจากนั้นดาวน์โหลดไฟล์ `scen` (ครั้งเดียวได้ทั้ง 2 สถาปัตยกรรม), ตัด slice ของเครื่องตัวเองตาม
   `offset` + `size` ในหัวข้อ `native` ของไฟล์ `offset`, ตรวจ ELF magic + `sha256` แล้วแคชไว้ในเครื่อง
   (`pon_fast_arm64` / `pon_fast_x86_64`); เก็บ `scen` ที่ตรวจแล้วไว้ที่ `pon_scen`
3. ตอน START HACK แอปเขียนค่าที่โหลดไว้เป็นไฟล์ directive (`pon_cfg.txt`) แล้วส่งให้ตัว patcher
   (`/data/local/tmp/pon_fast`) ผ่าน `-c /data/local/tmp/pon_cfg.txt`
4. ตัว patcher ใช้ตารางจาก `offset` (ตาราง built-in 12.4.5 ในตัว patcher เป็นแค่ fallback)
5. หน้าแรกของแอปจะโชว์ `ค่าโปร <game> (GitHub)` เมื่อโหลด config สำเร็จ

> ต้องมีอินเทอร์เน็ตตอนเปิดแอปครั้งแรก (หรือเมื่อมี config/patcher เวอร์ชันใหม่บน GitHub) — หลังจากนั้นแคชในเครื่องใช้ได้แบบออฟไลน์

## อัปเดตตอนเกมอัปเดต (ไม่ต้อง build APK)

1. ดึง `libgame.so` ใหม่จาก APK ของเกม (ดู `finder/README.md` หัวข้อ "Get the new libgame.so")
2. รัน finder โดยใช้ `offset` ปัจจุบันเป็นฐาน:

   ```bash
   python finder/find_values.py libgame_new.so --config offset --out-config offset_new.json --game 12.5.0
   ```

   ต้องได้ `FOUND_OK=28/28`, `CAVES: ... usable`, `FLAGS: ... OK` (exit code 0)
   แล้วจะได้ไฟล์ `offset_new.json` ที่อัปเดต RVA / ON / OFF / hook / speed ให้อัตโนมัติ
   (หัวข้อ `native` จะถูกคัดลอกมาครบเหมือนเดิม — ไม่ต้องแก้)
3. ตรวจไฟล์ (ถ้ามี `ORIG-CHANGED` ให้ดู `finder/site-notes.md` ว่า ON word ยังใช้ได้ไหม)
4. เอา `offset_new.json` ไปแทน `offset` ใน repo นี้ (branch `main`) — ผ่านเว็บ GitHub:
   **Add file → Upload files → เลือกไฟล์ → Commit changes**
5. ผู้ใช้แอปแค่ปิด-เปิดแอปใหม่ (ต้องมีเน็ต) แอปจะดึง `offset` ใหม่เอง — **ไม่ต้องลง APK ใหม่**

> ถ้า finder ฟ้อง `CAVES` / `FLAGS` ไม่ผ่าน, มี `MISS`/`AMBIG` ที่แก้ไม่ได้, หรือต้องเปลี่ยนรูป stub/ฟีเจอร์ใหม่
> → ต้องแก้ตัว patcher (`fast.cpp`) แล้ว build ใหม่ + อัปเดต `scen`/`native` (ดูหัวข้อถัดไป)

## อัปเดตตัว patcher (แก้ `fast.cpp` / เปลี่ยนฟีเจอร์)

ไม่ต้อง build APK ใหม่เหมือนกัน — อัปเดตแค่ `scen` + `offset`:

1. แก้ `app/src/main/cpp/fast.cpp` แล้ว build `fast_arm64` / `fast_x86_64` (NDK r27c, ดู `.tmp_re` / skill `linerangers-patch-values`)
2. รันบนเครื่องคอม (ที่ repo):

   ```bash
   python .tmp_re/gen_remote_config.py
   ```

   สคริปต์จะรวม `app/native_bin/fast_arm64` + `fast_x86_64` เป็นไฟล์ `github/scen` ใหม่,
   คำนวณ `offset` + `size` + `sha256` ใหม่, อัปเดต `native.version` ตาม `versionCode` ใน
   `app/build.gradle` แล้วเขียน `github/offset`
3. อัปโหลด `scen` และ `offset` ขึ้น repo (branch `main`)
4. ผู้ใช้แอปปิด-เปิดแอปใหม่ → แอปดาวน์โหลด config ใหม่ + เห็น `native.version` เปลี่ยน → ดาวน์โหลด binary ใหม่
   (ตรวจ sha256) แล้ว push ไป `/data/local/tmp/pon_fast` เอง

> ถ้าต้องแก้โค้ด Java/UI (เช่น เพิ่มปุ่ม, เปลี่ยนหน้า, KeyAuth) ถึงจะต้อง build APK ใหม่

## โครงสร้างไฟล์ `offset` (JSON)

```jsonc
{
  "version": 1,                 // schema ของไฟล์ (ห้ามเปลี่ยน)
  "game": "12.4.5",             // เวอร์ชันเกมที่ค่านี้ใช้ (โชว์ในแอป)
  "lib_md5": "6f4d...",         // md5 ของ libgame.so ที่ตรวจแล้ว (ข้อมูลอ้างอิง)
  "updated": "2026-12-22",
  "native": {                   // ตัว patcher ที่แอปดาวน์โหลด (v68: รวมในไฟล์ scen)
    "version": 68,              // เปลี่ยนเมื่อตัว patcher เปลี่ยน (แอปจะดึง scen ใหม่)
    "file": "scen",             // ไฟล์เดียวที่มีทั้ง 2 สถาปัตยกรรม
    "arm64":  { "offset": 0,      "size": 397968, "sha256": "5bed3d..." },  // fast_arm64
    "x86_64": { "offset": 397968, "size": 382048, "sha256": "c71d68..." }   // fast_x86_64
  },
  "flags": { "rva": "0x01f59d00", "version": 6 },   // หน้าตัวแปรธง (data-flag page) ของ trampoline
  "speed": {
    "rva": "0x01983bcc",          // ตัวหารความเร็ว CCDirector::drawScene
    "normalWord": "0x72a7f1e8",   // ค่าปกติ (1.12f)
    "base": 1.12,
    "directorSpeedOff": "0x170",  // offset ของช่องความเร็วใน CCDirector
    "directorDtOff": "0x48",      // offset ของ dt ใน CCDirector
    "directorSingletonRva": "0x01f50770",
    "words": ["0x72a7f1e8", "0x72a7e068", "0x72a7d3e8", "0x72a7c9e8", "0x72a7c9e8"]  // 5 ระดับ (ต้องมี 5 ค่า)
  },
  "features": [
    {
      "onId": 10, "offId": 11,            // id เปิด/ปิด (onId ต้องเป็นเลขคู่, offId = onId + 1)
      "title": "ออโต้ชนะ",                 // ชื่อที่โชว์ในเมนูลอย
      "pairs": [
        { "off": "0x0195e1fc", "on": "0x529f4eae", "orig": "0x940df6dd" }
        // off = RVA, on = คำสั่งตอนเปิด (ON word), orig = คำสั่งเดิม (OFF word)
      ]
    }
  ],
  "hooks": [
    // slot ของ trampoline (ใช้กับ emulator ที่แปล ARM): ต้องตรงกับ pairs ของ onId เดียวกัน (rva + on)
    { "onId": 10, "rva": "0x0195e1fc", "orig": "0x940df6dd", "on": "0x529f4eae",
      "bl": "0x01cdbd70",          // 0 ถ้าไม่ใช่ BL; ถ้า orig เป็น BL ให้ใส่ target RVA เดิม
      "tramp": "0x01ad44a0",       // cave ใน .text (ต้องอยู่ในช่วง 0x007d6800-0x007d6c00 หรือ 0x01ad2bb0-0x01ad6990)
      "legacyTramp": "0x00000000", // cave เก่าที่ต้องย้ายจาก (0 = ไม่มี)
      "gate": -2 }                 // -2 ปกติ, 0..30 = team gate ที่ register xN, 99 = scratch gate, -1 = capture, -3 = side gate
  ],
  "legacy": [
    // site เก่าที่เลิกใช้แล้ว ให้ตัว patcher คืนค่าเดิมตอนอัปเกรด
    { "rva": "0x00b51c0c", "orig": "0x94011174", "retiredOn": "0x00000000" }
  ]
}
```

### กติกาการแก้มือ

- ตัวเลขใส่เป็น string hex `"0x..."` (หรือ number ก็ได้) — word 32-bit ต้องมี 8 หลัก
- `onId` ห้ามซ้ำ, เป็นเลขคู่, `offId = onId + 1`
- `hooks` ทุกตัวต้องมี `pairs` ของ `onId` นั้นที่มี `off == rva` และ `on == on` ตรงกัน ไม่งั้น config จะถูกปฏิเสธทั้งไฟล์
- `tramp` / `legacyTramp` ต้องอยู่ในช่วง cave ที่แอปรองรับ (ดูด้านบน) และ `hooks` มีได้ไม่เกิน 56 slot
- `speed.words` ต้องมี 5 ค่า (ตรงกับสไลเดอร์ 1-5 ในเมนู)
- อย่าแก้ `features` ให้หายไปถ้ายังมี `hooks` ของ id นั้นอยู่
- `native` ห้ามลบ และ `offset`/`size`/`sha256` ต้องตรงกับ slice ในไฟล์ `scen` เป๊ะ ๆ (ถ้าไม่ตรงแอปจะไม่ยอมรันตัว patcher) — ถ้าเปลี่ยน binary ต้องรัน `gen_remote_config.py` ใหม่เสมอ

## ตรวจสอบ / แก้ปัญหา

- แอปไม่เปลี่ยนค่าใหม่: ต้องมีอินเทอร์เน็ตตอนเปิดแอป, ลองปิด-เปิดแอปใหม่ (แอปจะลอง mirror ทั้ง 5 ตัว)
- ขึ้น "โหลดตัว patcher จาก GitHub ไม่สำเร็จ": เช็คว่าไฟล์ `scen` มีอยู่จริงใน repo และยาวพอ,
  `native.arm64/x86_64` (`offset`/`size`/`sha256`) ตรงกับ slice ใน `scen`, และ `native.version` ถูกแก้ขึ้น
- ดู logcat: `adb logcat -s PonCfg` (จะเห็น `config ok game=... native=68`, `scen ok scen ...`, `native ok scen@...`
  หรือ `config failed ... -> reason`, `scen failed ... -> reason`, `native extract failed: ...`)
- ทดสอบไฟล์ config แบบไม่ต้องเปิดเกม (บนคอม):
  `python .tmp_re/remote_cfg_model.py` (สร้างไฟล์ directive) แล้วรัน `test_cfgparse.exe` — หรือดู `finder/README.md`
- ถ้า config ผิดรูปแบบ แอปจะไม่ใช้ไฟล์นั้น (ใช้แคชเดิมถ้ามี) — แก้ไฟล์แล้วเปิดแอปใหม่
