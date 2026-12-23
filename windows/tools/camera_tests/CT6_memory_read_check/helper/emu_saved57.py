# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
# The cause of the saved 5.7K setting was found by jeromykovatana (https://github.com/jeromykovatana; fx30-open-gate-test issue 31; see NOTICE).
"""Cases for the scaler unit-count byte that the camera saves (2026-12-23), run by this kit's own write emulator.

The 5.7K-family output-size step of earlier kits set one byte (3, four scaler units) in a block of the coprocessor's memory that the camera core
writes to its own storage at a switch-off and loads again at every start. So the byte outlived a battery pull, and with it the rule that reads
it ends in its FATAL for modes that run on fewer units (S&Q in HD at 240 fps restarted a tester's FX30). The step now changes one instruction
of that rule in its place, and the clear step puts 0 back where a 3 was left.

cases(...) runs the exact library files on the emulator's model of the camera:
  - no word of a step lies in one of the 16 areas the camera saves (the table of them is read from the body's own cpapp-b.bin)
  - the clear step: 3 to 0 and nothing else; nothing to do at 0; any other value, a neighbour that is not zero, or other code: nothing is written
  - a step on a camera with a 3 left behind: the byte is not touched; put back and clear: stock, byte for byte
  - a camera that holds the EARLIER step (its words, the byte at 3, the instruction as in the file): put back and clear: stock, byte for byte
"""
import struct

SAVED_IDS = struct.pack("<8I", 0x30072, 0x30074, 0x300AF, 0x30137, 0x3015A, 0x30019, 0x30089, 0x3008A)


def saved_areas(image):
    """[(start, end)] of the 16 areas: 15 addresses, a 0, one more, a 0, then the numbers of the saved items. The first item is the unit-count byte's."""
    at = image.find(SAVED_IDS)
    words = struct.unpack_from("<18I", image, at - 72) if at >= 72 else ()
    starts = sorted({x for x in words if x})
    if [k for k, x in enumerate(words) if not x] != [15, 17] or len(starts) != 16:
        raise AssertionError("the table of saved areas is not as expected")
    return [(a, min([a + 0x100] + [x for x in starts if x > a])) for a in starts]


def words(design):
    return [(int(s["ram_address"], 16), bytes.fromhex(s["old"]), bytes.fromhex(s["new"])) for s in design["sites"]]


def same(a, b):
    return all(bytes(a.page(p)) == bytes(b.page(p)) for p in set(a.pages) | set(b.pages))


def cases(ok, go, stock, image, byte, clear, steps):
    """stock(): a fresh stock camera; byte: the unit-count byte; clear: (name, design, library); steps: [(name, design, apply library, put-back library)]."""
    areas = saved_areas(image)
    held = [(a, e) for a, e in areas if a <= byte < e]
    ok(len(held) == 1 and byte == held[0][0] + 0x10, "the unit-count byte %#x is byte 0x10 of an area the camera saves (%#x)" % (byte, held[0][0] if held else 0))
    cname, cdesign, clib = clear
    ok(words(cdesign) == [(byte, b"\3\0\0\0", b"\0\0\0\0")], "%s: one word, 3 to the camera's own 0" % cname)
    c_ok = {byte + k: (o, n) for k, (o, n) in enumerate(zip(b"\3\0\0\0", b"\0\0\0\0"))}

    def left():
        m = stock()
        m.write(byte, b"\3")
        return m
    m = left()
    r, t = go(clib, m, c_ok)
    ok(not r.bad and "\nDONE:" in t and r.n_writes == 1 and same(m, stock()), "%s on a camera with the 3 left behind: stock, byte for byte (one line write)" % cname)
    m = stock()
    r, t = go(clib, m, c_ok)
    ok(not r.bad and "NOTHING TO DO" in t and r.n_writes == 0 and same(m, stock()), "%s on a camera at 0: nothing to do" % cname)
    bad = None
    for a, v in [(byte, x) for x in (1, 2, 4, 0x83)] + [(byte + k, 0x40) for k in (-8, -1, 1, 3, 4, 7)]:
        m, was = left(), left()
        for q in (m, was):
            q.write(a, bytes([v]))
        r, t = go(clib, m, c_ok)
        if r.bad or r.n_writes or "nothing is written" not in t or not same(m, was):
            bad = (a, v)
            break
    ok(bad is None, "%s with another value there, or a neighbour that is not zero (10 cases): nothing is written%s" % (cname, "" if bad is None else " FAILED at %#x = %#x" % bad))
    flips = [(int(g["ram_address"], 16) + k) for g in cdesign["guards"] for k in range(0, len(g["bytes"]) // 2, 3)]
    bad = None
    for a in flips:
        m, was = left(), left()
        for q in (m, was):
            q.write(a, bytes([q.read(a, 1)[0] ^ 1]))
        r, t = go(clib, m, c_ok)
        if r.bad or r.n_writes or "nothing is written" not in t or not same(m, was):
            bad = a
            break
    ok(bad is None and sum(len(g["bytes"]) // 2 for g in cdesign["guards"]) == 60, "%s with a byte of its guards changed (the zeros, and 48 bytes of the rule's code: another body or firmware; %d places): nothing is written%s"
       % (cname, len(flips), "" if bad is None else " FAILED at %#x" % bad))
    m = left()
    r, t = go(clib, m, c_ok, lose=1)
    ok(not r.bad and "\nDONE:" not in t and same(m, left()), "%s with its write lost: not done, and it says so" % cname)
    for name, design, la, lb in steps:
        w = words(design)
        ok(not [a for a, _o, _n in w for s, e in areas if a < e and a + 4 > s], "%s: none of its %d words lies in an area the camera saves" % (name, len(w)))
        allowed = {a + k: (x, y) for a, o, n in w for k, (x, y) in enumerate(zip(o, n))}
        code = [(a, o, n) for a, o, n in w if 0x108000 <= a < 0x108000 + len(image) and a < byte - 0x100000]
        ok(len(code) == 1, "%s: one instruction word (%s)" % (name, ", ".join(hex(a) for a, _o, _n in code)))

        def with_words(base, rows):
            m = base()
            for a, _o, n in rows:
                m.write(a, n)
            return m
        m = left()
        r, t = go(la, m, allowed)
        ok(not r.bad and "\nDONE:" in t and same(m, with_words(left, w)), "%s on a camera with the 3 left behind: its own words only, the 3 is not touched" % name)
        r, t = go(lb, m, allowed)
        good = not r.bad and "\nDONE:" in t and same(m, left())
        r, t = go(clib, m, c_ok)
        ok(good and not r.bad and "\nDONE:" in t and same(m, stock()), "%s: put back, then clear: stock, byte for byte" % name)
        earlier = [x for x in w if x not in code]
        m = with_words(left, earlier)
        r, t = go(lb, m, allowed)
        good = not r.bad and "\nDONE:" in t and same(m, left())
        r, t = go(clib, m, c_ok)
        ok(good and not r.bad and "\nDONE:" in t and same(m, stock()), "%s: the EARLIER step's state (its words, the 3, the file's instruction), put back, then clear: stock, byte for byte" % name)
        m = with_words(left, earlier)
        r, t = go(la, m, allowed)
        ok(not r.bad and "\nDONE:" in t and same(m, with_words(left, w)), "%s on top of the earlier step's state: only the instruction changes" % name)
