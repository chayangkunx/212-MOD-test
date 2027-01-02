# -*- coding: utf-8 -*-
"""
make_vtxt.py - build an encrypted V.txt that the 212 LINE LRG app accepts.

V.txt is multi-line (all optional except line 1):
  line 1: game/lib version the mod supports   e.g. 12.4.6
  line 2: required APK version                e.g. 2.0.26   (older app -> "มีเวอร์ชันใหม่ / โหลดที่ Discord")
  line 3: download URL (Discord invite)       e.g. https://discord.gg/xxxx  (adds an "OPEN DISCORD" button)

Encryption expected by RemoteConfig.decrypt("V.txt", base64):
  raw   = base64( iv[12] || AES-GCM ciphertext || tag[16] )
  key   = SHA256( SHA256^4096(S1) || "|V.txt" )
  plain = b"212XC2" + payload

Usage:
  python make_vtxt.py 12.4.6 V.txt
  python make_vtxt.py 12.4.6 2.0.26 V.txt
  python make_vtxt.py 12.4.6 2.0.27 https://discord.gg/xxxx V_test_app.txt
"""
import base64, hashlib, os, sys
from Crypto.Cipher import AES

F15A = "495c49856f5688bd383193ef376d18b8bf5c055f9c22bb135d481b0b5dd1b740"
S1 = ("d817d903209004ba942430722737e135a1b23da5|" + F15A +
      "|com.totcheat.linerangers|f66a6fc31ccb16e18636d6e38fc533791bcb9130|"
      "29ce731f8d6025d572ca24c394e80f117df600fe")
MAGIC_GCM = b"212XC2"


def sha(b):
    return hashlib.sha256(b).digest()


def key_for(name):
    kc = sha(S1.encode())
    for _ in range(4096):
        kc = sha(kc)
    return sha(kc + ("|" + name).encode())


def encrypt(name, payload):
    pt = MAGIC_GCM + payload.encode("utf-8")
    iv = os.urandom(12)
    c = AES.new(key_for(name), AES.MODE_GCM, nonce=iv)
    ct, tag = c.encrypt_and_digest(pt)
    return base64.b64encode(iv + ct + tag).decode("ascii")


def decrypt(name, b64):
    raw = base64.b64decode("".join(b64.split()))
    iv, ct = raw[:12], raw[12:]
    c = AES.new(key_for(name), AES.MODE_GCM, nonce=iv)
    pt = c.decrypt_and_verify(ct[:-16], ct[-16:])
    if pt[:6] != MAGIC_GCM:
        raise ValueError("bad magic")
    return pt[6:].decode("utf-8")


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        sys.exit(1)
    out = "V.txt"
    if args[-1].lower().endswith(".txt"):
        out = args.pop()
    payload = "\n".join(a.strip() for a in args) + "\n"
    txt = encrypt("V.txt", payload)
    open(out, "w", encoding="ascii", newline="\n").write(txt + "\n")
    back = decrypt("V.txt", txt)
    print("wrote", out, "len", len(txt), "roundtrip:", repr(back))
