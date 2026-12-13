"""Helper for png_test.mjs. prep OUT [PNG]: raw RGB files; check PNG RGB MAXCOLORS: decode, un-filter, compare."""
import sys, struct, zlib, random

def prep(out, src):
    from PIL import Image
    r = random.Random(7)
    w, h = 64, 40
    rows = []
    for y in range(h):  # rows that favour each filter type, plus noise
        k = y % 5
        row = bytearray()
        for x in range(w):
            if k == 0: px = (r.randrange(256), r.randrange(256), r.randrange(256))
            elif k == 1: px = ((x * 4) & 255, (x * 2) & 255, 90)
            elif k == 2: px = (y * 5 & 255, 30, (y * 3) & 255)
            elif k == 3: px = ((x * 3 + y * 3) & 255, (x + y * 2) & 255, (x * 2 + y) & 255)
            else: px = ((x * x + y * y) & 255, (x * y) & 255, (x ^ y) * 4 & 255)
            row += bytes(px)
        rows.append(bytes(row))
    open(out + "/syn_%dx%d.rgb" % (w, h), "wb").write(b"".join(rows))
    if src:
        im = Image.open(src).convert("RGB")
        for (W, H) in [(1024, 480), (800, 480), (768, 884)]:
            im2 = im if im.size == (W, H) else im.resize((W, H), Image.NEAREST)
            open(out + "/img_%dx%d.rgb" % (W, H), "wb").write(im2.tobytes())

def check(png, rgb, maxc):
    d = open(png, "rb").read()
    assert d[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, ihdr = 8, b"", None
    while pos < len(d):
        n, t = struct.unpack(">I4s", d[pos:pos + 8])
        body = d[pos + 8:pos + 8 + n]
        assert struct.unpack(">I", d[pos + 8 + n:pos + 12 + n])[0] == zlib.crc32(t + body), "bad crc " + str(t)
        if t == b"IHDR": ihdr = struct.unpack(">IIBBBBB", body)
        if t == b"IDAT": idat += body
        pos += 12 + n
    w, h, bd, ct, cm, fm, il = ihdr
    assert (bd, ct, cm, fm, il) == (8, 2, 0, 0, 0), ihdr
    raw = zlib.decompress(idat)
    stride = w * 3
    assert len(raw) == h * (stride + 1)
    out = bytearray(); prev = bytearray(stride); used = [0] * 5
    for y in range(h):
        t = raw[y * (stride + 1)]; used[t] += 1
        row = bytearray(raw[y * (stride + 1) + 1:(y + 1) * (stride + 1)])
        for i in range(stride):
            a = row[i - 3] if i >= 3 else 0
            b = prev[i]
            c = prev[i - 3] if i >= 3 else 0
            if t == 1: row[i] = (row[i] + a) & 255
            elif t == 2: row[i] = (row[i] + b) & 255
            elif t == 3: row[i] = (row[i] + ((a + b) >> 1)) & 255
            elif t == 4:
                p = a + b - c; pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                row[i] = (row[i] + (a if pa <= pb and pa <= pc else (b if pb <= pc else c))) & 255
            else: assert t == 0
        out += row; prev = row
    exp = open(rgb, "rb").read()
    assert bytes(out) == exp, "pixels differ"
    ncol = len({exp[i:i + 3] for i in range(0, len(exp), 3)})
    assert ncol <= maxc, "colours %d > %d" % (ncol, maxc)
    print("%d %d %s" % (len(d), ncol, ",".join(map(str, used))))

if sys.argv[1] == "prep": prep(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else None)
else: check(sys.argv[2], sys.argv[3], int(sys.argv[4]))
