# LINE Rangers — วิธีสแกนค่าจาก `libgame.so` ใหม่ (update finder)

เมื่อเกม LINE Rangers อัปเดต ตัว patch engine ไม่เปลี่ยน — เปลี่ยนแค่ RVA / ON word / OFF word
(บางที cave หรือ flag page ก็ขยับ) เครื่องมือนี้หาให้ในคำสั่งเดียว แล้วเขียน `config.json` ใหม่ให้เลย

- Baseline: LINE Rangers **12.4.5**, libgame.so md5 `6f4d779269b816464b1acd2d7442000a`
- 28 แถว = 27 patch sites (17 ฟีเจอร์, id 10..47, คู่ even=ON / odd=OFF) + speed divisor
- ต้องใช้ Python 3 (stdlib ล้วน ไม่ต้องลงแพ็กเกจเพิ่ม)
- ค่าที่ได้ไปลง `config.json` ที่ root ของ repo → แอปดึงไปใช้เอง **ไม่ต้อง build APK ใหม่**
  (ยกเว้นกรณี CAVES/FLAGS/รูป stub เปลี่ยน — ดูหัวข้อสุดท้าย)

## 1. Get the new libgame.so

```bash
adb shell "pm path com.linecorp.LGRGS"      # หา split_config.arm64_v8a.apk (หรือ base.apk)
adb pull /data/app/.../split_config.arm64_v8a.apk new.apk
unzip -p new.apk lib/arm64-v8a/libgame.so > libgame_new.so
md5sum libgame_new.so
```

ไม่มีอุปกรณ์ต่อ: ขอ APK/libgame.so จากคนที่ดึงมา หรือโหลด XAPK

## 2. Run the finder (อัปเดต config.json)

```bash
python finder/find_values.py libgame_new.so \
  --config config.json --out-config config_new.json --game 12.5.0
```

(output เต็ม ๆ เก็บได้ด้วย `--json finder_new.json`; ดูตารางแบบ verify_table ด้วย `--emit-table`)

ผลลัพธ์:

```
feature | old_rva | new_rva | delta | OFF(new) | ON(new) | status
FOUND_OK=28/28
CAVES: all 27 trampoline slots are zero-filled (usable)
FLAGS: kFlagsRva 0x01f59d00..0x01f59e20 OK (...)
config -> config_new.json (game 12.5.0, lib_md5 ...)
```

exit code 0 = หาเจอครบ 28/28 + CAVES/FLAGS ผ่าน + เขียน `config_new.json` แล้ว

`--out-config` จะอัปเดตให้ทั้งหมด:
- `features[].pairs[]`: `off` = RVA ใหม่, `on` = ON word ใหม่, `orig` = คำสั่งเดิมใหม่
- `hooks[]`: slot ที่ผูกกับ pair นั้น (onId เดียวกัน + rva เดิม) ขยับ rva/orig/on ตาม
- `speed`: `rva` / `normalWord` / `words[0]` จากแถว `speed x2 (divisor)`
- `game` (ถ้าใส่ `--game`), `lib_md5`, `updated`

### อ่านสถานะ

| status | ความหมาย | ต้องทำอะไร |
|---|---|---|
| `OK` | signature เจอที่เดียว คำนวณ ON/OFF ได้ | ใช้ค่าได้เลย |
| `ORIG-CHANGED` (note) | เจอ site แต่คำสั่งเดิมต่างจาก 12.4.5 | disassemble ดูว่า ON word เดิมยังใช้ได้ไหม (ดู `site-notes.md`) |
| `AMBIG(n)` | signature ไปเจอ n ที่ | ขยาย `sig` ของแถวนั้นใน `SITES` (ดูหัวข้อ "Widening a signature") แล้วรันใหม่ |
| `MISS` | ไม่เจอ | ฟังก์ชันถูก refactor — หาด้วยมือ (ดู `site-notes.md` + หัวข้อ "Manual re-finding") |
| `ON-TGT(n)` | signature ของ target ของ BL (วาป 46/47) ไม่Unique | ขยาย `on_tgt_sig` ของแถวนั้น |
| `CAVES: ... NOT zero` | cave ของ trampoline ถูกเกมใช้แล้ว | ต้องเลือก cave ใหม่ใน `fast.cpp` + build APK ใหม่ (ดูหัวข้อสุดท้าย) |
| `FLAGS: ... NOT usable` | `kFlagsRva` ใช้ไม่ได้แล้ว | ต้องเลือก flag page ใหม่ใน `fast.cpp` + build APK ใหม่ |

## 3. เอา config ขึ้น GitHub

ตรวจ `config_new.json` (โดยเฉพาะถ้ามี `ORIG-CHANGED`) แล้วเอาไปแทน `config.json` ที่ branch `main`:

- เว็บ: repo → **Add file → Upload files** → เลือก `config_new.json` แล้วเปลี่ยนชื่อเป็น `config.json` → **Commit changes**
- หรือ git:

  ```bash
  git add config.json && git commit -m "values: LINE Rangers 12.5.0" && git push
  ```

แอปจะดึง `config.json` ใหม่ตอนเปิดแอปครั้งถัดไป (ต้องมีเน็ต) — **ไม่ต้องลง APK ใหม่**

## Widening a signature (AMBIG / MISS fix)

`SITES` ใน `finder/find_values.py` เป็น dict ธรรมดา:

```python
{'label': '26/27 เลือดบอส1%', 'rva': 0x00b980a8, 'on': 0x52a79400, 'off': 0x1e2e1000,
 'sig': '1e270108:ffffffff,...,a940fbfd:ffffffff', 'kind': 'const'}
```

- `sig` = รายการ `word:mask` ของคำสั่ง 32-bit ติดกัน โดย **คำสั่งที่ patch อยู่ตรงกลาง** (`len//2`)
- mask: `ffffffff` ตรงเป๊ะ, `fc000000` สำหรับ BL/B, `9f000000` ADRP/ADR, `ff00001f` B.cond,
  `7f00001f` CBZ/CBNZ, `fff8001f` TBZ/TBNZ, `bf00001f` LDR-literal
- ตัวค้นจะ anchor ที่คำสั่ง exact ที่พบน้อยสุดในหน้าต่าง แล้วตรวจทั้งหน้าต่าง — ต้องมี exact อย่างน้อย 1 คำ
  และความยาวหน้าต่างเป็นเลขคี่
- ถ้า `AMBIG`: เพิ่มคำสั่งข้าง ๆ ที่ต่างกัน (ก่อน/หลัง site) แบบสมมาตร แล้วรันใหม่ (26/27 ใช้หน้าต่าง 11 คำ
  เพราะมีฟังก์ชันฝาแฝดที่ `0xb98178`)
- `kind`: `const` (ON word เป็น position-independent: mov/movk/fmov/fadd/nop), `bl_on` (ON เป็น BL ไป
  `on_tgt` เข้ารหัสใหม่จาก `on_tgt_sig`), `rodata` (hex bytes; rva = offset ไบต์ที่ 8 ของ pattern)

## Manual re-finding (MISS)

1. disassemble ฟังก์ชันของ site เดิมใน 12.4.5 เพื่อดูว่าทำอะไร ใช้ค่าคงที่/สตริงอะไร
   (`llvm-objdump -d --start-address=0x... --stop-address=0x... libgame.so`)
2. ใน lib ใหม่ ค้นหาค่าคงที่หรือ call target ที่โดดเด่นเดียวกัน (เช่น `verify_table.py scan` หรือค้นสตริง)
   หรือหาฟังก์ชันจาก instruction pattern / vtable slot
3. ยืนยัน OFF instruction แล้วสร้าง ON instruction ที่เปลี่ยน semantics แบบเดียวกัน (ดู `site-notes.md`)
4. อัปเดตแถวใน `SITES` (rva/on/off ใหม่ + `sig` ใหม่จากหน้าต่างคำสั่งรอบ site) เพื่อให้ครั้งหน้าหาเจอ
5. ถ้าต้องเปลี่ยนรูป gate/slot → แก้ `fast.cpp` + build APK (ไม่ใช่แค่ config)

## Rules

- อย่าใช้ค่าที่ยังไม่เคยเห็นใน libgame.so จริง: OFF word ต้องเท่ากับคำสั่งเดิม และ ON word ต้องต่างจากเดิม
- คง even id = ON / odd id = OFF และห้ามเปลี่ยนเลข id
- `hooks[].tramp` ต้องอยู่ใน cave range ที่แอปรองรับ (`0x007d6800..0x007d6c00` หรือ `0x01ad2bb0..0x01ad6990`)
- อย่าแก้ `flags.version` เว้นแต่รูป stub เปลี่ยน
- `speed.words` ต้องมี 5 ค่า

## กรณีที่ต้อง build APK ใหม่ (ไม่ใช่แค่แก้ config)

- `CAVES` ไม่ผ่าน: cave เดิมไม่ว่าง/ไม่พอ → เลือก zero-filled cave ใหม่ใน executable segment
  (ภายใน `p_filesz`, 4-byte aligned, ไม่มี branch ใน .text ชี้เข้า, ยาวพอตาม `StubBytes`) แล้วแก้
  `IsOurTrampRva` (ช่วง cave ที่แอปรองรับ), `hooks[].tramp` และ `SLOTS` ใน finder
- `FLAGS` ไม่ผ่าน: `flags.rva` ต้องอยู่ใน zero memory หลัง `vaddr+memsz` ของ segment สุดท้าย
  แต่ยังอยู่ในหน้า page เดียวกัน (`page_end = (top+0xFFF)&~0xFFF`) และมีที่ว่าง ≥ 0x120 bytes
- เปลี่ยนรูป stub / เพิ่มฟีเจอร์ใหม่ / เปลี่ยน team byte offset → แก้ `fast.cpp` แล้ว build ใหม่
  (ดู `linerangers-patch-values` skill ในเครื่องผู้พัฒนา)

## References

- `site-notes.md` — รายละเอียดทุก 28 site: ON/OFF semantics, gate, cave, layout ของ flag page
- `find_values.py` — ตัวสแกน (stdlib only, ไม่ใช้เน็ต)
