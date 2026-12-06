# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 Arcane Lantern <https://github.com/ArcaneLantern>
"""A7C II 2.01 (a7c2_201): every address the De-Squeeze Display menu design (dsqmenu_v7, A7 IV 6.02) needs, found and checked (stage M0 of
modding/A7C2_PORT_DSQMENU.md, 2026-11-29). Read-only: it reads the 2.01 and 6.02 files and writes evidence/a7c2/dsqmenu_c2_m0.json.

Each piece is found the same way on both bodies, and the A7 IV's known value checks the method (assert), then the A7C II's value is
asserted and printed:
  vtable      menu::util::util_instance (369 slots on both); the slots the design and its emulator use
  column      vfn156: column table[menu_item - 1]; the A7C II is PRODUCT_MODEL_PP (imager IMX710, the A7 IV's LS one; SP = IMX451, the
              A7CR), menu_item(PP) = 9 from the feature table -> column 9 (A7 IV: LS -> default 19)
  rows        the option index (16-byte {n, 0, pointer}, pointers by RELATIVE relocation); A7C II rows are 0xb8 bytes (vfn92's umaddl)
  leaf        the De-Squeeze leaf: the slot that points at its first row, minus 0x58; the leaf index array around it
  arrays      menu_tables_static_init's arrays by shape and their containers through the GOT slot loaded into x20 before each range insert
  ckey        the custom-key table through the list builder's (vfn252) GOT load; A7C II tab 0x5528 / group 0x68c / item 0x40 (u32 data
              index + 19 columns x 3 key types 0x1b, 0x1c, 0x1d, read by vfn257 at item + 4 + column * 3)
  events      the donor: a hidden leaf whose press/release pair no shown leaf uses and that maps only to its own menu id
  screens     the screen table (0x60-byte records, id at +0x20), the layer words +0x10 / +0x54
  libObj      sys_getInstance (dynamic symbol), the implementation pointer it reads, the text maker (the A7 IV's 32 bytes)
  cpapp       the VDF fit function (byte-identical) and the A7S III-variant ratio function: the stills lines SS, SF, SJ, SK and frame entry 5

  C:\\Python313\\python.exe -B build/find_dsqmenu_c2.py
"""
import json
import struct
import sys
from pathlib import Path

import capstone as C

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common  # noqa: E402
import locate_file  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
A64 = C.Cs(C.CS_ARCH_ARM64, C.CS_MODE_ARM)
THUMB = C.Cs(C.CS_ARCH_ARM, C.CS_MODE_THUMB)


class Elf:
    def __init__(self, build, name="appFw.so"):
        self.b = locate_file.locate(build, name).read_bytes()
        b = self.b
        phoff, = struct.unpack_from("<Q", b, 0x20)
        phentsize, phnum = struct.unpack_from("<HH", b, 0x36)
        self.loads, self.dyn = [], None
        for i in range(phnum):
            t, _f, off, va, _pa, fsz, _msz, _al = struct.unpack_from("<IIQQQQQQ", b, phoff + i * phentsize)
            if t == 1:
                self.loads.append((va, off, fsz))
            if t == 2:
                self.dyn = (off, fsz)
        self.tags = {}
        for k in range(self.dyn[1] // 16):
            tag, val = struct.unpack_from("<qQ", b, self.dyn[0] + 16 * k)
            if tag == 0:
                break
            self.tags.setdefault(tag, val)
        self._rel = None

    def off(self, va):
        for v, o, n in self.loads:
            if v <= va < v + n:
                return o + va - v
        raise ValueError(hex(va))

    def va(self, off):
        for v, o, n in self.loads:
            if o <= off < o + n:
                return v + off - o
        raise ValueError(hex(off))

    def at(self, va, n):
        o = self.off(va)
        return self.b[o:o + n]

    def u16(self, va):
        return struct.unpack_from("<H", self.at(va, 2))[0]

    def u32(self, va):
        return struct.unpack_from("<I", self.at(va, 4))[0]

    @property
    def rel(self):
        """{slot: addend} of R_AARCH64_RELATIVE."""
        if self._rel is None:
            rela, sz = self.off(self.tags[7]), self.tags[8]
            self._rel = {}
            for k in range(sz // 24):
                o, info, add = struct.unpack_from("<QQq", self.b, rela + 24 * k)
                if info & 0xFFFFFFFF == 1027:
                    self._rel[o] = add
        return self._rel

    def dis(self, va, n):
        return list(A64.disasm(self.at(va, 4 * n), va))[:n]

    def dynsym(self, name):
        b = self.b
        symtab, strtab, syment = self.off(self.tags[6]), self.off(self.tags[5]), self.tags.get(11, 24)
        for k in range((strtab - symtab) // syment):
            nm, info, other, shndx, value, size = struct.unpack_from("<IBBHQQ", b, symtab + syment * k)
            if b[strtab + nm:b.index(0, strtab + nm)].decode("latin-1") == name:
                return value
        return None


def english_text(build):
    text = {}
    for p in sorted(q for q in (ROOT / "work" / "extracted" / build).rglob("string_english*.uxc") if q.parent.name == "app"):
        x = p.read_bytes()
        assert x[:4] == b"uxc\x07", p.name
        n = struct.unpack_from("<I", x, 12)[0] >> 12                 # the A7C II's count word: high bits = slots
        base = (16 + 2 * n + 3) & ~3
        idb = 0x1E000000 + (struct.unpack_from("<H", x, 10)[0] << 13)
        for i in range(n):
            o = struct.unpack_from("<H", x, 16 + 2 * i)[0]
            q = base + 4 * o
            if o != 0xFFFF and q + 4 <= len(x) and struct.unpack_from("<I", x, q)[0] == idb + i:
                text.setdefault(idb + i - 0x1C000000, x[q + 4:x.index(0, q + 4)].decode("utf8", "replace"))
    return text


def index_array(e, min_len=1000):
    """The option index: {k, 0, ptr} with k = 0, 1, ... and a RELATIVE relocation at each pointer; the longest run."""
    best = None
    for v0, o0, n0 in e.loads:
        pos = o0 + (-o0 % 8)
        while pos + 16 <= o0 + n0:
            if struct.unpack_from("<iI", e.b, pos) == (0, 0) and (e.va(pos) + 8) in e.rel:
                k = 0
                while pos + 16 * (k + 1) <= o0 + n0 and struct.unpack_from("<iI", e.b, pos + 16 * k) == (k, 0) and (e.va(pos) + 16 * k + 8) in e.rel:
                    k += 1
                if k >= min_len and (best is None or k > best[1]):
                    best = (e.va(pos), k)
                pos += 16 * max(k, 1)
                continue
            pos += 8
    return best


def kv_arrays(e, min_len=1000):
    out = []
    v0, o0, n0 = e.loads[0]
    pos = 0
    while pos + 8 <= o0 + n0:
        if struct.unpack_from("<i", e.b, pos)[0] == 0 and struct.unpack_from("<i", e.b, pos + 8)[0] == 1:
            k = 2
            while pos + 8 * (k + 1) <= o0 + n0 and struct.unpack_from("<i", e.b, pos + 8 * k)[0] == k:
                k += 1
            if k >= min_len:
                out.append((e.va(pos), k))
                pos += 8 * k
                continue
        pos += 4
    return out


def got_container(e, fn, array_va, n=6000):
    """The container: the GOT slot loaded into x20 (adrp + ldr) last before `add xN, xN, #lo` makes array_va in menu_tables_static_init."""
    regs, last = {}, None
    for x in e.dis(fn, n):
        op = x.op_str
        if x.mnemonic == "adrp":
            r, imm = op.split(", #")
            regs[r] = int(imm, 16)
        elif x.mnemonic == "ldr" and op.startswith("x20, [x20, #"):
            last = e.rel.get(regs.get("x20", 0) + int(op.split("#")[1].rstrip("]"), 16))
        elif x.mnemonic == "add" and op.count(", ") == 2 and op.split(", ")[2].startswith("#"):
            d, s, imm = op.split(", ")
            if s in regs and regs[s] + int(imm[1:], 16) == array_va:
                return last
    return None


def find(build, known=None):
    e = Elf(build)
    text = english_text(build)
    r = {"build": build}
    # util_instance vtable: the map's code index (its class table, from RTTI), as query.py class shows it
    db = common.connect(common.code_db_path(build), readonly=True)
    aid = db.execute("SELECT id FROM artifact_ref WHERE name='appFw.so' AND path NOT LIKE '0400%'").fetchone()[0]
    vt = [row[0] for row in db.execute("SELECT vtable_addr FROM class WHERE artifact=? AND name='menu::util::util_instance'", (aid,))]
    assert len(vt) == 1 and (vt[0] + 8 * 368) in e.rel, vt
    vt = vt[0]
    slot = lambda k: e.rel[vt + 8 * k]
    r["util_instance_vtable"] = vt
    r["slots"] = {k: slot(k) for k in (2, 8, 12, 34, 53, 59, 73, 74, 92, 136, 140, 156, 222, 224, 250, 252, 254, 257, 354, 355)}
    # column: vfn156 = bl feature getter; sub w2, w0, #1; cmp w2, #N; mov w0, #default; b.hi; adrp/add table; ldrb
    ins = e.dis(slot(156), 9)
    getter = int(ins[2].op_str.lstrip("#"), 16)
    default = int(ins[5].op_str.split("#")[1], 16)
    table = int(ins[7].op_str.split("#")[1], 16) + int(ins[8].op_str.split("#")[1], 16)
    r["column_getter"], r["column_table"], r["column_default"] = getter, table, default
    gi = e.dis(getter, 5)
    gidx = int(gi[0].op_str.split("#")[1], 16) + int(gi[1].op_str.split("#")[1].rstrip("]"), 16)
    ftab = int(gi[2].op_str.split("#")[1], 16) + int(gi[3].op_str.split("#")[1], 16)
    r["product_index_global"], r["menu_item_feature_table"] = gidx, ftab
    # rows
    oi = index_array(e)
    r["option_index"], r["options"] = oi
    rows = [e.rel[oi[0] + 16 * k + 8] for k in range(oi[1])]
    vfn92 = e.dis(slot(92), 30)
    r["row_bytes"] = 0x80 if any(x.op_str.endswith("lsl #7") for x in vfn92) else next(int(x.op_str.split("#")[1], 16) for x in vfn92
                                                                                       if x.mnemonic == "mov" and x.op_str.startswith("w0, #"))
    # the De-Squeeze rows: their texts (Off/1.3x/2.0x = 0x21c6e1a/1c/1b) and the leaf whose +0x58 points at the first
    dsq_rows = [k for k, p in enumerate(rows) if e.u32(p + 8) in (0x21C6E1A, 0x21C6E1C, 0x21C6E1B)]
    leaf = [s - 0x58 for s, v in e.rel.items() if v == rows[dsq_rows[0]] and e.u32(s - 0x58) == 0x21C6E17]
    assert len(leaf) == 1, leaf
    r["dsq_rows"], r["dsq_leaf"] = dsq_rows, leaf[0]
    L = leaf[0]
    r["dsq_leaf_fields"] = {"title": e.u32(L), "count": e.u32(L + 0x54), "setting": e.u32(L + 0x64), "events": [e.u32(L + 0x18), e.u32(L + 0x1C)],
                            "screens": [e.u32(L + 0x20), e.u32(L + 0x24)],
                            "callbacks": {hex(k): e.rel.get(L + k, 0) for k in (0x58, 0x70, 0x78, 0x80, 0x88, 0xA8)}}
    # leaf index: {n, 0, ptr} entries around the slot that points at the leaf, up to the option index; leaf numbers rise through it, so
    # walk back while they fall (the array before it has the same shape)
    s = [a for a, v in e.rel.items() if v == L and e.u32(a - 4) == 0 and a < oi[0]][0] - 8
    while True:
        n0, pad = struct.unpack_from("<iI", e.at(s - 16, 8))
        if pad != 0 or (s - 8) not in e.rel or not (0 <= n0 < struct.unpack_from("<i", e.at(s, 4))[0]):
            break
        s -= 16
    r["leaf_index"], r["leaves"] = s, (oi[0] - s) // 16
    leaves = {struct.unpack_from("<i", e.at(s + 16 * k, 4))[0]: e.rel[s + 16 * k + 8] for k in range(r["leaves"])}
    r["dsq_leaf_number"] = next(n for n, a in leaves.items() if a == L)
    # static init and arrays
    arrs = kv_arrays(e)
    group = next(a for a, n in arrs if n == oi[1] and e.u32(a + 4) == 5)                       # {option, group}, first group 5 on both
    r["group_array"] = group
    # menu_tables_static_init: the function (the map's code index) that holds the reference to the group array
    db = common.connect(common.code_db_path(build), readonly=True)
    aid = db.execute("SELECT id FROM artifact_ref WHERE name='appFw.so' AND path NOT LIKE '0400%'").fetchone()[0]
    funcs = {row[0] for row in db.execute("SELECT src_func FROM xref WHERE artifact=? AND dst=?", (aid, group)) if row[0]}
    assert len(funcs) == 1, funcs
    static = funcs.pop()
    r["static_init"] = static
    r["group_container"] = got_container(e, static, group)
    ev = group + 8 * oi[1]
    nxt = next(a for a, n in arrs if a == ev)                                                   # the {k, v} array after the group array
    evarr = nxt + 8 * next(n for a, n in arrs if a == nxt)
    r["event_array"] = evarr
    r["event_container"] = got_container(e, static, evarr)
    pairs = []
    a = evarr
    while True:
        k, v = struct.unpack_from("<II", e.at(a, 8))
        if not (0x2000000 <= k < 0x2300000 and v < 0x2000):
            break
        pairs.append((k, v))
        a += 8
    r["event_pairs"] = len(pairs)
    gmap = dict(struct.unpack_from("<ii", e.at(group + 8 * k, 8)) for k in range(oi[1]))
    r["dsq_group"] = gmap[dsq_rows[0]]
    return e, text, r, rows, leaves, gmap, pairs


def _has_xref(db):
    try:
        db.execute("SELECT site FROM xref LIMIT 1")
        return True
    except Exception:
        return False


def _ref_sites(e, va, lo_=0x1600000, n=0x200000):
    """Code sites that make `va` with adrp + add (first segment window)."""
    page, lo = va & ~0xFFF, va & 0xFFF
    prev, out = {}, []
    for x in A64.disasm(e.b[lo_:lo_ + n], lo_):
        if x.mnemonic == "adrp":
            rr, imm = x.op_str.split(", #")
            prev[rr] = int(imm, 16)
        elif x.mnemonic == "add" and x.op_str.endswith("#%#x" % lo):
            d, s_, _ = x.op_str.split(", ")
            if prev.get(s_) == page:
                out.append(x.address)
    return out


def main():
    out = {}
    K4 = dict(vtable=0x58F7A68, column=19, leaf=0x5913FB8, rows=[3273, 3274, 3275], group=1066, group_array=0x3EB07A0, group_cont=0x7614208,
              event_array=0x3EBE800, event_cont=0x76142C8, static_init=0x1731F40, option_index=0x50DCB90, leaf_index=0x50D6F80)
    e4, t4, r4, rows4, leaves4, g4, ev4 = find("a7iv_602", K4)
    assert r4["util_instance_vtable"] == K4["vtable"] and r4["dsq_leaf"] == K4["leaf"] and r4["dsq_rows"] == K4["rows"]
    assert (r4["group_array"], r4["group_container"], r4["event_array"], r4["event_container"]) == (0x3EB07A0, 0x7614208, 0x3EBE800, 0x76142C8), r4
    assert r4["option_index"] == K4["option_index"] and r4["leaf_index"] == K4["leaf_index"] and r4["row_bytes"] == 0x80 and r4["dsq_group"] == 1066
    assert r4["static_init"] == K4["static_init"], hex(r4["static_init"] or 0)
    e2, t2, r2, rows2, leaves2, g2, ev2 = find("a7c2_201", dict(static_init=0x16790DC))
    # the A7C II's values found today (asserted, so a different file fails)
    want = {"util_instance_vtable": 0x597D578, "option_index": 0x51C7168, "options": 5424, "row_bytes": 0xB8, "dsq_rows": [3163, 3164, 3165],
            "dsq_leaf": 0x5A10C08, "dsq_leaf_number": 1057, "leaf_index": 0x51C1858, "leaves": 1425, "group_array": 0x3DD2960,
            "group_container": 0x7602F70, "event_array": 0x3DE02E8, "event_container": 0x7603030, "dsq_group": 1044, "static_init": 0x16790DC,
            "column_table": 0x3DCF200, "column_default": 18}
    for k, v in want.items():
        assert r2[k] == v, (k, r2[k], v)
    # column of the A7C II: PP's menu_item value in the feature table (the global's index for PP comes from the decoded feature matrix:
    # PRODUCT_MODEL_PP = 9, feature index 16); column = table[value - 1]
    pp_value = e2.u32(r2["menu_item_feature_table"] + 4 * 16)
    col2 = e2.at(r2["column_table"], 25)[pp_value - 1]
    ls_value = e4.u32(r4["menu_item_feature_table"] + 4 * 26)
    assert ls_value == 0 and r4["column_default"] == 19 and pp_value == 9 and col2 == 9
    r2["column"], r4["column"] = col2, 19
    # rows: field offsets (from vfn53, the column gate, vfn355) and the De-Squeeze rows' values
    gate2 = e2.dis(0x1B76980, 8)
    assert gate2[6].op_str == "w1, [x0, #0x20]" and e2.dis(0x1B76520, 9)[8].op_str == "w0, [x0, #0x2c]"
    assert e2.dis(r2["slots"][355], 10)[9].op_str == "x21, x20, [x0, #0x98]"
    ROWF = {"text": 0x08, "help": 0x10, "flags": 0x20, "condition_fn": 0x58, "value": 0x60, "setting": 0x64, "inhibit_fn": 0x98, "inhibit2_fn": 0xA0}
    r2["row_fields"] = ROWF
    for k in r2["dsq_rows"]:
        p = rows2[k]
        assert e2.u32(p + 0x64) == 0x7E8 and e2.u16(p + 0x20 + 2 * col2) == 0 and e2.rel[p + 0x58] == 0x1BF20E0
    assert [(x.mnemonic + " " + x.op_str).strip() for x in e2.dis(0x1BF20E0, 2)] == ["mov w0, #1", "ret"]
    L = r2["dsq_leaf"]
    assert e2.u16(L + 0x2C + 2 * col2) == 0 and e2.u32(L + 0x54) == 3 and e2.u32(L + 0x64) == 0x7E8
    # donor rows: the hidden Angle item (title 0x2008e35), its last six rows (the A7 IV uses 1646..1641 of 1618..1646)
    ang = [n for n, a in leaves2.items() if e2.u32(a) == 0x2008E35]
    assert len(ang) == 1
    A = leaves2[ang[0]]
    first = e2.u32(e2.rel[A + 0x58])
    arows = list(range(first, first + e2.u32(A + 0x54)))
    donors = arows[-6:][::-1]
    assert len(arows) == 29 and donors == [1551, 1550, 1549, 1548, 1547, 1546]
    for k in donors:
        p = rows2[k]
        assert e2.u16(p + 0x20 + 2 * col2) == 0 and e2.u32(p + 0x64) == 0x638 and g2[k] == 417 and e2.rel.get(p + 0x98)
    inh = {}
    for p in rows2:
        inh[e2.rel.get(p + 0x98)] = inh.get(e2.rel.get(p + 0x98), 0) + 1
    assert all(inh[e2.rel[rows2[k] + 0x98]] == 1 for k in donors + r2["dsq_rows"])
    r2["angle_leaf"], r2["donor_rows"] = (ang[0], A), {k: rows2[k] for k in donors}
    # util_instance slots 201..300 are the A7 IV's minus 2 on the A7C II (matched by code, M1): the custom-key list builder (A7 IV 252) is
    # A7C II slot 250, its item check (A7 IV 256) slot 254 (is_valid_custom_key_setting_select_function_item); the A7C II's slot 252 builds the
    # Fn-menu list and 257 is is_valid_fn_menu_setting_select_function_item.
    def got_tables(fn, n=260):
        regs, out = {}, []
        for x in e2.dis(fn, n):
            if x.mnemonic == "adrp":
                rr, imm = x.op_str.split(", #")
                regs[rr] = int(imm, 16)
            elif x.mnemonic == "ldr" and "[" in x.op_str and "#" in x.op_str:
                s_ = x.op_str.split("[")[1].split(",")[0]
                a = regs.get(s_, -1) + int(x.op_str.split("#")[-1].rstrip("]!"), 16)
                if a in e2.rel and e2.rel[a] < 0x51A6CFF and e2.u32(e2.rel[a]) == 6:
                    out.append(e2.rel[a])
        return out

    def find_group(ck, TAB, GRP):
        for t in range(6):
            T = ck + 4 + t * TAB
            for g in range(e2.u32(T + 8)):
                G = T + 0xC + g * GRP
                if t2.get(e2.u32(G + 4)) == "Display Option":
                    return t, g, G, e2.u32(G), e2.u32(G + 8)
    ck = got_tables(e2.rel[r2["util_instance_vtable"] + 8 * 250])[0]
    fn_tab = got_tables(r2["slots"][252])[0]
    assert ck == 0x3E3A0B8 and fn_tab == 0x3E1A1C0
    TAB, GRP, ITEM = 0x1A134, 0x1DCC, 0x110                         # 0xc + 14 groups x (0xc + 28 items x (4 + 19 columns x 14 key types, padded))
    t, g, G, mg, cnt = find_group(ck, TAB, GRP)
    assert (t, g, mg, cnt) == (4, 6, 56, 4)
    like = G + 0xC + 2 * ITEM                                       # Gamma Disp. Assist Typ.: data index 0x41f, the key types De-Squeeze copies
    assert e2.u32(like) == 0x41F and e2.at(like + 4 + 14 * col2, 14) == bytes.fromhex("0101000000010101000000010000")
    assert e2.at(G + 0xC + cnt * ITEM, ITEM) == bytes(ITEM)
    chk = [x.mnemonic + " " + x.op_str for x in e2.dis(e2.rel[r2["util_instance_vtable"] + 8 * 254], 40)]
    assert "mov x2, #0xe" in chk and "sub w1, w22, #8" in chk
    imap_arr = next(a for a, n in kv_arrays(e2) if n == 1537 and e2.u32(a + 4) == 0 and e2.u32(a + 8 * 1057 + 4) == 1044)
    r2["ckey"] = {"table": ck, "tab_bytes": TAB, "group_bytes": GRP, "item_bytes": ITEM, "list_builder_slot": 250, "item_check_slot": 254,
                  "display_option": {"tab": 4, "group": 6, "at": G, "menu_group": 56, "count_at": G + 8, "count": cnt, "free_slot": G + 0xC + cnt * ITEM,
                                     "copy_key_types_of": like},
                  "key_types": {"stills": [8, 9, 0xD], "movie": [0xE, 0xF, 0x13]}, "item_map_array": imap_arr, "dsq_data_index": 1057}
    tf, gf, Gf, mgf, cntf = find_group(fn_tab, 0x5528, 0x68C)
    assert (tf, gf, mgf, cntf) == (4, 4, 56, 7)
    r2["fn_menu"] = {"table": fn_tab, "tab_bytes": 0x5528, "group_bytes": 0x68C, "item_bytes": 0x40, "list_builder_slot": 252, "item_check_slot": 257,
                     "item": "u32 data index + 19 columns x 3 types (0x1b, 0x1c, 0x1d)", "display_option": {"tab": 4, "group": 4, "at": Gf, "count": cntf}}
    v257 = [x.mnemonic + " " + x.op_str for x in e2.dis(r2["slots"][257], 90)]
    assert "cmp w21, #0x1b" in v257 and "ldrb w0, [x20, #4]" in v257 and "ldrb w0, [x20, #5]" in v257 and "ldrb w0, [x20, #6]" in v257
    # donor events: hidden leaves, pair unused by shown leaves, mapped only to their own menu id; Viewfinder Magnifi. (as the A7 IV)
    vfm = [n for n, a in leaves2.items() if t2.get(e2.u32(a)) == "Viewfinder Magnifi."]
    assert len(vfm) == 1
    V = leaves2[vfm[0]]
    evs = (e2.u32(V + 0x18), e2.u32(V + 0x1C))
    vmid = g2[e2.u32(e2.rel[V + 0x58])]
    shown_ev = set()
    for n, a in leaves2.items():
        if e2.u16(a + 0x2C + 2 * col2):
            shown_ev.update((e2.u32(a + 0x18), e2.u32(a + 0x1C)))
    assert evs == (0x21600A4, 0x21600A5) and not (set(evs) & shown_ev) and e2.u16(V + 0x2C + 2 * col2) == 0
    assert sorted(v for k, v in ev2 if k in evs) == [vmid, vmid] and vmid == 1031
    r2["donor_events"] = {"leaf": vfm[0], "at": V, "events": list(evs), "menu_id": vmid}
    # screens
    st = None
    v1, o1, n1 = e2.loads[1]
    for s_ in range(o1, o1 + n1 - 0x60 * 0x400, 4):
        if all(struct.unpack_from("<I", e2.b, s_ + 0x60 * i + 0x20)[0] == i for i in (0xD4, 0x2E1)):
            st = e2.va(s_)
            break
    lay = lambda i: (e2.u32(st + 0x60 * i + 0x10), e2.u32(st + 0x60 * i + 0x54))
    assert st == 0x51F7810 and lay(0xD4) == (0, 0) and lay(0x2E1) == (1, 1)
    r2["screens"] = {"table": st, "key_selector": 0xD4, "menu_page": 0x2E1, "dsq_leaf_key_screen": e2.u32(L + 0x24)}
    # labels
    assert all(t2.get(k) == v for k, v in ((0x200A094, "3:2"), (0x21C6193, "2:1"), (0x21C6195, "2.39:1")))
    # libObj
    l4, l2 = Elf("a7iv_602", "libObj.so"), Elf("a7c2_201", "libObj.so")
    gi4, gi2 = (x.dynsym("_ZN2ux6resmgr15ResourceManager15sys_getInstanceEv") for x in (l4, l2))
    assert gi4 == 0x170A5C
    ins = list(A64.disasm(l2.at(gi2, 8), gi2))
    impl = int(ins[0].op_str.split("#")[1], 16) + int(ins[1].op_str.split("#")[1].rstrip("]"), 16)
    mk = l2.b.find(l4.at(0x11FFEC, 32))
    assert gi2 == 0x174F78 and impl == 0x2EC9B8 and mk == 0x12459C and l2.b.find(l4.at(0x11FFEC, 32), mk + 1) < 0
    r2["libobj"] = {"sys_getInstance": gi2, "impl_pointer": impl, "text_maker": l2.va(mk)}
    # cpapp: the stills lines
    cp4 = locate_file.locate("a7iv_602", "cpapp-b.bin").read_bytes()
    cp2 = locate_file.locate("a7c2_201", "cpapp-b.bin").read_bytes()
    B = 0x108000
    fit4, fit2 = 0x1E4B78, cp2.find(cp4[0x1E4B78 - B:0x1E4B78 - B + 0x94]) + B
    assert fit2 == 0x1F8EF8 and cp2.find(cp4[0x1E4B78 - B:0x1E4B78 - B + 0x94], fit2 - B + 1) < 0
    ratio2 = 0x1F9120
    t = [(x.address, x.mnemonic, x.op_str) for x in THUMB.disasm(cp2[ratio2 - B:ratio2 - B + 0x50], ratio2)]
    assert (0x1F9132, "tbb", "[pc, r3]") in t and (0x1F913C, "mov.w", "lr, #2") in t and (0x1F9140, "movs", "r0, #3") in t
    assert (0x1F9166, "mov.w", "lr, #0x87") in t and (0x1F916A, "mov.w", "r0, #0x100") in t and (0x1F9154, "moveq.w", "lr, #9") in t
    tb = cp2[0x1F9136 - B:0x1F913C - B]
    assert [0x1F9136 + 2 * x for x in tb][1] == 0x1F913C and [0x1F9136 + 2 * x for x in tb][5] == 0x1F9166
    r2["cpapp"] = {"fit_fn": fit2, "SS_shortcut": fit2 + 4, "SF_t1": fit2 + 0x68, "line_A": fit2 + 0x54, "ratio_fn": ratio2,
                   "SJ_word": 0x1F9134, "SJ_byte": 0x1F9137, "SJ_on_byte": (0x1F9166 - 0x1F9136) // 2, "SK_words": [0x1F9164, 0x1F9168, 0x1F916C],
                   "SK_instructions": [0x1F9166, 0x1F916A], "line_B": [0x1F9154, 0x1F9158],
                   "frame_tables": [0xEC4310, 0xEC4388, 0xEC4400], "frame_entry5": [0xEC4338, 0xEC43B0, 0xEC4428],
                   "frame_entry8": [0xEC4350, 0xEC43C8, 0xEC4440]}
    assert struct.unpack_from("<I", cp2, fit2 + 4 - B)[0] == 0x2000D101
    assert [struct.unpack_from("<I", cp2, fit2 + 0x68 - B + 4 * k)[0] for k in range(6)] == [3, 0, 2, 0, 0, 2]
    for a in r2["cpapp"]["frame_entry5"]:
        assert struct.unpack_from("<4H", cp2, a - B) == (0, 0, 640, 480)
    for a in r2["cpapp"]["frame_entry8"]:
        assert struct.unpack_from("<4H", cp2, a - B) == (0, 38, 640, 404)
    m2_a7c2(e2, r2, rows2, g2, cp2, col2)
    hx = lambda v: hex(v) if isinstance(v, int) else v
    clean = lambda d: {str(k): (clean(v) if isinstance(v, dict) else [hx(x) for x in v] if isinstance(v, (list, tuple)) else hx(v)) for k, v in d.items()}
    out = {"generated_by": "build/find_dsqmenu_c2.py", "a7iv_602_checks": clean({k: r4[k] for k in ("util_instance_vtable", "dsq_leaf", "dsq_rows",
                                                                                                    "group_array", "group_container", "event_array",
                                                                                                    "event_container", "static_init", "option_index",
                                                                                                    "leaf_index", "row_bytes", "column")}),
           "a7c2_201": clean({k: v for k, v in r2.items() if k not in ("build",)})}
    (ROOT / "evidence" / "a7c2").mkdir(parents=True, exist_ok=True)
    (ROOT / "evidence/a7c2/dsqmenu_c2_m0.json").write_text(json.dumps(out, indent=1) + "\n", encoding="utf8", newline="\n")
    for k, v in out["a7c2_201"].items():
        print("%-22s %s" % (k, v))
    print("all checks passed; evidence/a7c2/dsqmenu_c2_m0.json written")
    # the FX2 (2026-11-29): its own table, its own evidence file
    ef, tf, rf = find_fx2()
    outf = {"generated_by": "build/find_dsqmenu_c2.py (find_fx2)", "fx2_101": clean({k: v for k, v in rf.items() if k not in ("build",)})}
    (ROOT / "evidence" / "fx2").mkdir(parents=True, exist_ok=True)
    (ROOT / "evidence/fx2/dsqmenu_fx2_m0.json").write_text(json.dumps(outf, indent=1) + "\n", encoding="utf8", newline="\n")
    print("FX2: all checks passed; evidence/fx2/dsqmenu_fx2_m0.json written")


def m2_a7c2(e2, r2, rows2, g2, cp2, col2):
    """M2 (2026-11-29): what the design block of the A7C II calls and what build/build_dsqmenu_pp.py checks, found the way find_fx2() finds
    the FX2's: Sony's De-Squeeze getter and commit (the leaf's own callbacks) and what they call, the system mode, the vdf layout wrapper,
    the dlsym stub; cpapp's layout and its De-Squeeze switch. Added to r2 (the M0 evidence)."""
    B = 0x108000
    tgt = lambda s: int(s.lstrip("#"), 16)
    L = r2["dsq_leaf"]
    for i, k in enumerate(r2["dsq_rows"]):
        assert e2.u32(rows2[k] + 0x60) == i and e2.u32(rows2[k] + 0x64) == 0x7E8
    r2["dsq_setting"], r2["dsq_shown_in_stock"] = 0x7E8, False
    assert all(g2[k] == 417 and e2.u32(rows2[k] + 0x64) == 0x638 for k in r2["donor_rows"])
    r2["donor_group"], r2["donor_setting"], r2["product_index"] = 417, 0x638, 16
    get_, com_ = e2.rel[L + 0x78], e2.rel[L + 0x88]
    g = [(x.mnemonic, x.op_str) for x in e2.dis(get_, 14)]
    assert g[5][0] == g[6][0] == g[9][0] == "bl" and g[7] == ("ldr", "w20, [x0]") and g[10] == ("mov", "w0, w20") and g[13] == ("ret", ""), g
    lock_ctor, dsq_word, lock_dtor = tgt(g[5][1]), tgt(g[6][1]), tgt(g[9][1])
    assert (get_, lock_ctor, lock_dtor, dsq_word) == (0x1BA4670, 0x2E06CC0, 0x2E068CC, 0x286CB68)
    w = [(x.mnemonic, x.op_str) for x in e2.dis(dsq_word, 5)]          # adrp / add / add lsl 12 / add / ret: the model's De-Squeeze word
    assert w[0][0] == "adrp" and w[2][1].endswith("lsl #12") and w[4] == ("ret", ""), w
    word = tgt(w[0][1].split(", ")[1]) + tgt(w[1][1].split(", ")[2]) + (tgt(w[2][1].split(", ")[2]) << 12) + tgt(w[3][1].split(", ")[2])
    assert word == 0x7E504D8 + 0x22E88
    c = [(x.mnemonic, x.op_str) for x in e2.dis(com_, 16)]
    assert [c[k][0] for k in (4, 7, 10, 12)] == ["bl"] * 4 and c[5] == ("mov", "w20, w0") and c[8] == ("mov", "w1, w20") and c[15] == ("ret", ""), c
    value_of, apply_ = tgt(c[4][1]), tgt(c[10][1])
    assert (com_, value_of, apply_) == (0x1C2732C, 0x1B6EB2C, 0x266FFAC)
    sm = [(x.mnemonic, x.op_str) for x in e2.dis(0x285F040, 5)]
    assert sm[1] == ("mov", "x1, #0xcf50") and sm[3] == ("add", "x0, x0, x1") and sm[4] == ("ret", ""), sm
    vd = [(x.mnemonic, x.op_str) for x in e2.dis(0x34C5F18, 16)]
    assert vd[6] == ("mov", "w1, #0x21") and vd[10] == ("bl", "#0x34f132c") and vd[15][0] == "b", vd
    from elftools.elf.elffile import ELFFile
    import io
    ef = ELFFile(io.BytesIO(e2.b))
    plt, rp = ef.get_section_by_name(".plt"), ef.get_section_by_name(".rela.plt")
    syms = ef.get_section(rp["sh_link"])
    pnames = {plt["sh_addr"] + 0x20 + 0x10 * k: syms.get_symbol(x["r_info_sym"]).name for k, x in enumerate(rp.iter_relocations())}
    assert pnames[0x165E810] == "dlsym"
    assert [(x.mnemonic, x.op_str) for x in e2.dis(0x1B70AD0, 2)] == [("mov", "w2, #0x250e"), ("cmp", "w1, w2")]
    r2["functions"] = {"lock_ctor": lock_ctor, "lock_dtor": lock_dtor, "notify": 0x2507894, "system_mode": 0x285F040, "group_of": 0x1B70AD0,
                       "dsq_record": dsq_word + 0x14, "angle_record": 0x2868E68, "vdf_layout_wrapper": 0x34C5F18, "dlsym_plt": 0x165E810,
                       "sony_get": get_, "sony_commit": com_, "dsq_word_fn": dsq_word, "value_of": value_of, "sony_apply": apply_,
                       "dsq_model_word": word, "vdf_detail": 0x34F132C}
    r2["vfn"] = {"leaf_of_group": 2, "pick": 8, "enter": 12, "key_screen": 34, "row_shown": 53, "key_disabled": 73, "grey": 74, "page_list": 92,
                 "press_event": 136, "event_menu_id": 140, "column": 156, "alias_check": 222, "ckey_list": 250, "ckey_check": 254, "fn_list": 252,
                 "fn_check": 257, "availability": 354}
    # cpapp: the layout (the ratio function + 0x104, as on the FX2) calls the fit function, the De-Squeeze check, then the calculator or the
    # ratio function; the check: the picture record's tag 0x17 byte set -> 0; else object slot 0x778's record, byte 0 nonzero and byte 1 == 1
    md = THUMB
    lay = r2["cpapp"]["ratio_fn"] + 0x104
    assert [(x.mnemonic, x.op_str) for x in md.disasm(cp2[lay - B:lay - B + 4], lay)][:1] == [("push", "{r4, r5, r6, r7, lr}")]
    ins = [(x.address, x.mnemonic, x.op_str) for x in md.disasm(cp2[lay + 0x29E - B:lay + 0x2E6 - B], lay + 0x29E)]
    bls = [(a, int(o.lstrip("#"), 16)) for a, m, o in ins if m == "bl"]
    assert [t for a, t in bls] == [r2["cpapp"]["fit_fn"], 0x6CE22A, 0x6E3134, 0x6CE33E, r2["cpapp"]["ratio_fn"]], [(hex(a), hex(t)) for a, t in bls]
    oc = [(x.mnemonic, x.op_str) for x in md.disasm(cp2[0x6E3134 - B:0x6E3134 + 0x80 - B], 0x6E3134)]
    assert oc.count(("ldr.w", "r1, [r0, #0x778]")) == 2 and ("ldrb", "r0, [r0, #1]") in oc and ("cmp", "r4, #0x17") in oc
    r2["cpapp"]["native_desqueeze"] = {"calculator": 0x6CE33E, "on_check": 0x6E3134, "layout": lay, "layout_window": [0x29E, 0x2E6],
                                       "note": "with Sony's De-Squeeze record (object slot 0x778) on (byte 0 nonzero, byte 1 == 1) the layout takes "
                                               "the calculator instead of the ratio function, in movie and on stills alike (no other condition on this "
                                               "body); Sony's item is hidden here and normally Off: the block keeps Sony's setting 0x7e8 at 0 (Off)"}


# ---------------------------------------------------------------------------------------------------------------------------------------
# FX2 1.01 (fx2_101), 2026-11-29 (the owner: "port our new a7iv desqueeze menu with all its options to the FX2"): the FX2's appFw.so is the
# A7C II's menu branch (find() above runs on it unchanged). Every value below is derived the way the A7C II's is, then asserted, so a
# different file stops the run. Where the FX2 differs from the A7C II:
#   - column 0 (product index 0 -> menu_item 25 -> column table[24] = 0); the leaves shown only there are FX2 items (FPS Select, Reel Number)
#   - De-Squeeze Display is SHOWN in column 0 (leaf and its three rows), Sony's own item with Off / 1.3x / 2.0x
#   - util_instance slots 201..300 are the A7C II's PLUS 2 = the A7 IV's numbers (custom-key list builder 252, its check 256; the Fn-menu
#     builder 254, its check 259); slots up to 200 and from 324 are the A7 IV's as on the A7C II
#   - the Angle donor rows are flagged in column 0 already (their leaf is hidden), each with its own condition and inhibit function
#   - the custom-key table's tabs are 0x1a128 + 0x1dd8 bytes apart in turn (the A7C II's group and item sizes); its Display Option group has
#     5 items and slot 5 free; Gamma Disp. Assist Typ. (data index 0x41f) has the A7 IV's column key types (stills 8, 9, 0xd; movie 0xe, 0xf, 0x13)
#   - the functions the menu machine stands in for, found by masked code against the A7C II's (unique hits) or by call-site votes
FX2_WANT = {"util_instance_vtable": 0x594C7B8, "option_index": 0x4F7AC58, "options": 5433, "row_bytes": 0xB8, "dsq_rows": [3169, 3170, 3171],
            "dsq_leaf": 0x59E1960, "dsq_leaf_number": 1057, "leaf_index": 0x4F75328, "leaves": 1427, "group_array": 0x3FDE560,
            "group_container": 0x7CB77B0, "event_array": 0x3FEBF38, "event_container": 0x7CB7870, "dsq_group": 1045, "static_init": 0x19ADAC0,
            "column_table": 0x3FDA6A0, "column_default": 18, "product_index_global": 0x5B926B0, "menu_item_feature_table": 0x3A5C228}
FX2_FUNCS = {"lock_ctor": 0x31A6C80, "lock_dtor": 0x31A688C, "notify": 0x2875E30, "system_mode": 0x2BE6B60, "group_of": 0x1EAF17C,
             "dsq_record": 0x2BF477C, "angle_record": 0x2BF0A70, "vdf_layout_wrapper": 0x385B90C, "dlsym_plt": 0x1991230}


def find_fx2(e2=None, r2=None):
    """The FX2's table (the same pieces as the A7C II's in main()). Returns (elf, text, table)."""
    e, text, r, rows, leaves, gmap, pairs = find("fx2_101", dict(static_init=0x19ADAC0))
    for k, v in FX2_WANT.items():
        assert r[k] == v, (k, r[k], v)
    COL = 0
    vals = [e.u32(r["menu_item_feature_table"] + 4 * k) for k in range(26)]
    assert vals[0] == 25 and e.at(r["column_table"], 25)[vals[0] - 1] == COL
    only0 = {text.get(e.u32(a)) for n, a in leaves.items() if e.u16(a + 0x2C) and not any(e.u16(a + 0x2C + 2 * c) for c in range(1, 20))}
    assert {"FPS Select", "Reel Number"} <= only0, only0
    r["column"], r["product_index"] = COL, 0
    # rows: the A7C II's field offsets (vfn53 / vfn355 are the A7C II's code on the FX2: masked match in M0); the De-Squeeze rows SHOWN here
    ROWF = {"text": 0x08, "help": 0x10, "flags": 0x20, "condition_fn": 0x58, "value": 0x60, "setting": 0x64, "inhibit_fn": 0x98, "inhibit2_fn": 0xA0}
    r["row_fields"] = ROWF
    L = r["dsq_leaf"]
    cond = e.rel[rows[r["dsq_rows"][0]] + 0x58]
    assert [(x.mnemonic + " " + x.op_str).strip() for x in e.dis(cond, 2)] == ["mov w0, #1", "ret"]
    for i, k in enumerate(r["dsq_rows"]):
        p = rows[k]
        assert e.u32(p + 0x60) == i and e.u32(p + 0x64) == 0x7EF and e.u16(p + 0x20) == 1 and e.rel[p + 0x58] == cond
    assert e.u16(L + 0x2C) == 1 and e.u32(L + 0x54) == 3 and e.u32(L + 0x64) == 0x7EF and e.u32(L + 0x24) == 0x4BB
    r["dsq_setting"], r["dsq_shown_in_stock"] = 0x7EF, True
    r["dsq_row_inhibit_bytes"] = {}
    inh = {}
    for p in rows:
        inh[e.rel.get(p + 0x98)] = inh.get(e.rel.get(p + 0x98), 0) + 1
    # the per-value inhibit functions: lock, the record getter, ldrb wN, [x0, #off], unlock (the A7C II's shape); each used by its row only
    def inhibit_byte(fn, getter):
        x = e.dis(fn, 9)
        assert x[5].mnemonic == "bl" and int(x[5].op_str.lstrip("#"), 16) == FX2_FUNCS["lock_ctor"], [(i.mnemonic, i.op_str) for i in x]
        assert int(x[6].op_str.lstrip("#"), 16) == getter and x[7].mnemonic == "ldrb", [(i.mnemonic, i.op_str) for i in x]
        return int(x[7].op_str.split("#")[1].rstrip("]"), 16)
    for k in r["dsq_rows"]:
        fn = e.rel[rows[k] + 0x98]
        assert inh[fn] == 1
        r["dsq_row_inhibit_bytes"][k] = inhibit_byte(fn, FX2_FUNCS["dsq_record"])
    # donors: the hidden Angle item's last six rows (A7 IV 1646..1641, A7C II 1551..1546)
    ang = [n for n, a in leaves.items() if e.u32(a) == 0x2008E35]
    assert len(ang) == 1 and ang[0] == 429 and e.u16(leaves[429] + 0x2C) == 0
    A = leaves[429]
    first = e.u32(e.rel[A + 0x58])
    arows = list(range(first, first + e.u32(A + 0x54)))
    donors = arows[-6:][::-1]
    assert len(arows) == 29 and donors == [1556, 1555, 1554, 1553, 1552, 1551]
    r["donor_inhibit_bytes"] = {}
    for k in donors:
        p = rows[k]
        assert e.u16(p + 0x20) == 1 and e.u32(p + 0x64) == 0x63F and gmap[k] == 418 and inh[e.rel[p + 0x98]] == 1
        r["donor_inhibit_bytes"][k] = inhibit_byte(e.rel[p + 0x98], FX2_FUNCS["angle_record"])
    assert list(r["donor_inhibit_bytes"].values()) == [0x31, 0x30, 0x2F, 0x2E, 0x2D, 0x2C]
    r["angle_leaf"], r["donor_rows"], r["donor_group"], r["donor_setting"] = (429, A), {k: rows[k] for k in donors}, 418, 0x63F
    # donor events: Viewfinder Magnifi. (leaf 1043): hidden in column 0, its pair used by no shown leaf, mapped only to its own menu id 1032
    vfm = [n for n, a in leaves.items() if text.get(e.u32(a)) == "Viewfinder Magnifi."]
    assert vfm == [1043]
    V = leaves[1043]
    evs = (e.u32(V + 0x18), e.u32(V + 0x1C))
    vmid = gmap[e.u32(e.rel[V + 0x58])]
    shown_ev = set()
    for n, a in leaves.items():
        if e.u16(a + 0x2C):
            shown_ev.update((e.u32(a + 0x18), e.u32(a + 0x1C)))
    assert evs == (0x21600A6, 0x21600A7) and not (set(evs) & shown_ev) and e.u16(V + 0x2C) == 0
    assert sorted(v for k, v in pairs if k in evs) == [vmid, vmid] and vmid == 1032
    r["donor_events"] = {"leaf": 1043, "at": V, "events": list(evs), "menu_id": vmid}
    # util_instance slots by masked code against the A7C II's (slots 201..300: the A7C II's + 2)
    VT = r["util_instance_vtable"]
    slot = lambda k: e.rel[VT + 8 * k]
    r["vfn"] = {"leaf_of_group": 2, "pick": 8, "enter": 12, "key_screen": 34, "row_shown": 53, "key_disabled": 73, "grey": 74, "page_list": 92,
                "press_event": 136, "event_menu_id": 140, "column": 156, "alias_check": 224, "ckey_list": 252, "ckey_check": 256, "fn_list": 254,
                "fn_check": 259, "availability": 354}
    chk = [x.mnemonic + " " + x.op_str for x in e.dis(slot(256), 60)]
    assert "mov x2, #0xe" in chk, "the custom-key check reads 14 key types per column"
    # custom keys: the table the list builder (slot 252) loads; Display Option group, its free slot; Gamma Disp. Assist Typ.'s key types
    regs, ck = {}, None
    for x in e.dis(slot(252), 300):
        if x.mnemonic == "adrp":
            rr, imm = x.op_str.split(", #")
            regs[rr] = int(imm, 16)
        elif x.mnemonic == "ldr" and "[" in x.op_str and "#" in x.op_str and ck is None:
            s_ = x.op_str.split("[")[1].split(",")[0]
            a = regs.get(s_, -1) + int(x.op_str.split("#")[-1].rstrip("]!"), 16)
            if a in e.rel and e.u32(e.rel[a]) == 6:
                ck = e.rel[a]
    assert ck == 0x4048738
    G = 0x40C3610
    assert e.u32(G) == 57 and text.get(e.u32(G + 4)) == "Display Option" and e.u32(G + 8) == 5
    like = G + 0xC + 3 * 0x110
    free = G + 0xC + 5 * 0x110
    assert e.u32(like) == 0x41F and e.at(like + 4, 14) == bytes.fromhex("0101000000010101000000010000") and e.at(free, 0x110) == bytes(0x110)
    items = [e.u32(G + 0xC + i * 0x110) for i in range(5)]
    assert 0x421 not in items, "De-Squeeze is already in the FX2's custom keys"
    imap = next(a for a, n in kv_arrays(e) if n == 1538 and e.u32(a + 8 * 0x421) == 0x421 and e.u32(a + 8 * 0x421 + 4) == 1045)
    r["ckey"] = {"table": ck, "item_bytes": 0x110, "group_bytes": 0x1DCC, "list_builder_slot": 252, "item_check_slot": 256,
                 "display_option": {"at": G, "menu_group": 57, "count_at": G + 8, "count": 5, "free_slot": free, "copy_key_types_of": like,
                                    "items": items},
                 "key_types": {"stills": [8, 9, 0xD], "movie": [0xE, 0xF, 0x13]}, "item_map_array": imap, "dsq_data_index": 0x421}
    # screens (0x60-byte records, id at +0x20): the key selector 0xd4 on the shooting layer; the leaf's own key screen 0x4bb
    st = None
    v1, o1, n1 = e.loads[1]
    for s_ in range(o1, o1 + n1 - 0x60 * 0x500, 4):
        if all(struct.unpack_from("<I", e.b, s_ + 0x60 * i + 0x20)[0] == i for i in (0xD4, 0x2E1, 0x100)):
            st = e.va(s_)
            break
    lay = lambda i: (e.u32(st + 0x60 * i + 0x10), e.u32(st + 0x60 * i + 0x54))
    assert st == 0x4FACDE0 and lay(0xD4) == (0, 0) and lay(0x2E1) == (1, 1)
    r["screens"] = {"table": st, "key_selector": 0xD4, "menu_page": 0x2E1, "dsq_leaf_key_screen": 0x4BB}
    assert all(text.get(k) == v for k, v in ((0x200A094, "3:2"), (0x21C6193, "2:1"), (0x21C6195, "2.39:1")))
    # libObj
    l4, lf = Elf("a7iv_602", "libObj.so"), Elf("fx2_101", "libObj.so")
    gi = lf.dynsym("_ZN2ux6resmgr15ResourceManager15sys_getInstanceEv")
    ins = list(A64.disasm(lf.at(gi, 8), gi))
    impl = int(ins[0].op_str.split("#")[1], 16) + int(ins[1].op_str.split("#")[1].rstrip("]"), 16)
    mk = lf.b.find(l4.at(0x11FFEC, 32))
    assert gi == 0x174F7C and impl == 0x2EC9A8 and lf.va(mk) == 0x1245A0 and lf.b.find(l4.at(0x11FFEC, 32), mk + 1) < 0
    r["libobj"] = {"sys_getInstance": gi, "impl_pointer": impl, "text_maker": lf.va(mk)}
    # the functions the machine and the block call (M0 probes: masked code against the A7C II's / call-site votes); spot checks of their shape
    sm = [(x.mnemonic, x.op_str) for x in e.dis(FX2_FUNCS["system_mode"], 5)]
    assert sm[1] == ("mov", "x1, #0xcf70") and sm[4][0] == "ret"
    go = [(x.mnemonic, x.op_str) for x in e.dis(FX2_FUNCS["group_of"], 2)]
    assert go == [("mov", "w2, #0x258d"), ("cmp", "w1, w2")]
    r["functions"] = dict(FX2_FUNCS)
    # cpapp: the A7 IV fit function byte for byte, the ratio function the A7C II's (0x1f9120) instruction for instruction 0x1208 on
    cp4 = locate_file.locate("a7iv_602", "cpapp-b.bin").read_bytes()
    cp2 = locate_file.locate("a7c2_201", "cpapp-b.bin").read_bytes()
    cpf = locate_file.locate("fx2_101", "cpapp-b.bin").read_bytes()
    B = 0x108000
    fit = cpf.find(cp4[0x1E4B78 - B:0x1E4B78 - B + 0x94]) + B
    assert fit == 0x1F9E98 and cpf.find(cp4[0x1E4B78 - B:0x1E4B78 - B + 0x94], fit - B + 1) < 0
    ratio = 0x1FA328
    tf_ = [(x.mnemonic, x.op_str) for x in THUMB.disasm(cpf[ratio - B:ratio - B + 0x50], ratio)]
    t2_ = [(x.mnemonic, x.op_str) for x in THUMB.disasm(cp2[0x1F9120 - B:0x1F9120 - B + 0x50], 0x1F9120)]
    norm = lambda s: [(m, o) for m, o in s if m[0] not in "bc" or m in ("cmp",)]
    assert [m for m, o in tf_] == [m for m, o in t2_] and norm(tf_)[:14] == norm(t2_)[:14]
    sh = ratio - 0x1F9120
    r["cpapp"] = {"fit_fn": fit, "SS_shortcut": fit + 4, "SF_t1": fit + 0x68, "line_A": fit + 0x54, "ratio_fn": ratio,
                  "SJ_word": 0x1F9134 + sh, "SJ_byte": 0x1F9137 + sh, "SJ_on_byte": (0x1F9166 - 0x1F9136) // 2, "SK_words": [0x1F9164 + sh, 0x1F9168 + sh, 0x1F916C + sh],
                  "SK_instructions": [0x1F9166 + sh, 0x1F916A + sh], "line_B": [0x1F9154 + sh, 0x1F9158 + sh],
                  "frame_tables": [0xF796D4, 0xF7974C, 0xF797C4], "frame_entry5": [0xF796FC, 0xF79774, 0xF797EC],
                  "frame_entry8": [0xF79714, 0xF7978C, 0xF79804],
                  "native_desqueeze": {"calculator": 0x1FA0C0, "on_check": 0x73518C, "layout": 0x1FA42C,
                                       "note": "with De-Squeeze Display on (code != 0) the layout takes the calculator instead of the ratio "
                                               "function: the block keeps Sony's own setting 0x7ef at 0 (Off)"}}
    assert struct.unpack_from("<I", cpf, fit + 4 - B)[0] == 0x2000D101
    assert [struct.unpack_from("<I", cpf, fit + 0x68 - B + 4 * k)[0] for k in range(6)] == [3, 0, 2, 0, 0, 2]
    for a in r["cpapp"]["frame_entry5"]:
        assert struct.unpack_from("<4H", cpf, a - B) == (0, 0, 640, 480)
    for a in r["cpapp"]["frame_entry8"]:
        assert struct.unpack_from("<4H", cpf, a - B) == (0, 38, 640, 404)
    lb = r["cpapp"]["line_B"]                       # line B: the A7C II's two words (moveq.w lr, #9 / it eq; moveq r0, #0x10), byte for byte
    assert cpf[lb[0] - B:lb[0] - B + 4] == cp2[0x1F9154 - B:0x1F9158 - B] and cpf[lb[1] - B:lb[1] - B + 4] == cp2[0x1F9158 - B:0x1F915C - B]
    return e, text, r


if __name__ == "__main__":
    main()
