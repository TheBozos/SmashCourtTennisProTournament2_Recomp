"""SCTPT2's VU0 microprograms as C++ on BozoEngine's VU0 operations, from the microcode the game uploads (the MPG codes
of the VIF0 chain at 0x1A3F10 in SLUS_209.33). Each pair of instructions does what VU0 does with it: both halves read
the registers as they were, a branch's next pair runs before it is taken, an E bit stops after the next pair. VU0's
timing is followed while the program runs, as the microcode relies on it: a pair issues when the registers it reads are
written (4 cycles after the instruction writing them), the MAC, status and clip flags of an instruction are seen from 4
cycles after it, Q from 7 (13 for RSQRT) after its DIV, and WAITQ waits for it.

    python tools/sct2_vu0_lift.py <SLUS_209.33> <out.cpp> [--unit 1]

--unit 1 lifts VU1's microcode instead (the VIF1 chain at 0x1A4D40), with its 16 KB of memory, XGKICK handing a GIF
packet to the caller and XTOP / XITOP reading VIF1's TOP and ITOP.
"""
import re
import struct
import sys
from pathlib import Path

UNITS = {0: (0x001A3F10, 225, 0x1000), 1: (0x001A4D40, 765, 0x4000)}
TEXT_VA = 0x00100000
BC = 'xyzw'


def microcode(elf, unit):
    chain, qwc, size = UNITS[unit]
    shoff, = struct.unpack_from('<I', elf, 0x20)
    base = None
    for k in range(struct.unpack_from('<H', elf, 0x30)[0]):
        sh = struct.unpack_from('<10I', elf, shoff + k * 40)
        if sh[3] == TEXT_VA:
            base = sh[4]
    at = base + chain - TEXT_VA
    stream = elf[at + 8:at + 16] + elf[at + 16:at + 16 + qwc * 16]
    code = bytearray(size)
    o = 0
    while o + 4 <= len(stream):
        w, = struct.unpack_from('<I', stream, o)
        cmd, imm, num = (w >> 24) & 0x7F, w & 0xFFFF, (w >> 16) & 0xFF
        o += 4
        if cmd == 0x4A:
            n = num or 256
            code[imm * 8:imm * 8 + n * 8] = stream[o:o + n * 8]
            o += n * 8
        elif cmd & 0x60 == 0x60:
            n = num or 256
            vn, vl = (cmd >> 2) & 3, cmd & 3
            o += ((32 >> vl) * (vn + 1) * n + 31) // 32 * 4
        elif cmd == 0x20:
            o += 4
        elif cmd in (0x30, 0x31):
            o += 16
        elif cmd in (0x50, 0x51):
            o = (o + 15) & ~15
            o += (imm or 65536) * 16
    return bytes(code)


def dest(w): return (w >> 21) & 0xF


def s11(w):
    v = w & 0x7FF
    return v - 0x800 if v & 0x400 else v


class Pair:
    def __init__(self, pc, lo, up):
        self.pc, self.lo, self.up = pc, lo, up
        self.e = bool((up >> 30) & 1)
        self.loi = bool((up >> 31) & 1)

    def branch(self):
        if self.loi:
            return None
        op7 = (self.lo >> 25) & 0x7F
        if op7 in (0x20, 0x21, 0x28, 0x29, 0x2C, 0x2D, 0x2E, 0x2F):
            return ('cond' if op7 >= 0x28 else 'jump', self.pc + 8 + s11(self.lo) * 8)
        if op7 in (0x24, 0x25):
            return ('reg', None)
        return None


def vf(n): return f'vf[{n}]'


def upper(p):
    """C++ for the upper half: returns (code, reads, writes, fmac, clip)."""
    w = p.up
    op, d, ft, fs, fd = w & 0x3F, dest(w), (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31
    reads, writes = {fs}, set()
    names3 = {0: 'add', 1: 'sub', 6: 'mul'}

    def tgt(n): return 'junk' if n == 0 else vf(n)
    if op < 0x1C and (op >> 2) in (0, 1, 6):
        reads.add(ft)
        writes.add(fd)
        return f'{names3[op >> 2]}(ctx, {tgt(fd)}, {vf(fs)}, bc({vf(ft)}, {op & 3}), {d});', reads, writes, True, False
    if op < 0x1C and (op >> 2) in (2, 3):
        reads.add(ft)
        writes.add(fd)
        f = 'madd' if (op >> 2) == 2 else 'msub'
        return f'{f}(ctx, {tgt(fd)}, acc, {vf(fs)}, bc({vf(ft)}, {op & 3}), {d});', reads, writes, True, False
    if op < 0x1C and (op >> 2) in (4, 5):
        reads.add(ft)
        writes.add(fd)
        f = 'max' if (op >> 2) == 4 else 'mini'
        return f'{f}({tgt(fd)}, {vf(fs)}, bc({vf(ft)}, {op & 3}), {d});', reads, writes, False, False
    simple = {0x28: 'add', 0x2C: 'sub', 0x2A: 'mul'}
    if op in simple:
        reads.add(ft)
        writes.add(fd)
        return f'{simple[op]}(ctx, {tgt(fd)}, {vf(fs)}, {vf(ft)}, {d});', reads, writes, True, False
    if op in (0x29, 0x2D):
        reads.add(ft)
        writes.add(fd)
        f = 'madd' if op == 0x29 else 'msub'
        return f'{f}(ctx, {tgt(fd)}, acc, {vf(fs)}, {vf(ft)}, {d});', reads, writes, True, False
    if op in (0x2B, 0x2F):
        reads.add(ft)
        writes.add(fd)
        return f'{"max" if op == 0x2B else "mini"}({tgt(fd)}, {vf(fs)}, {vf(ft)}, {d});', reads, writes, False, False
    if op == 0x2E:
        reads.add(ft)
        writes.add(fd)
        return f'opmsub(ctx, {tgt(fd)}, acc, {vf(fs)}, {vf(ft)});', reads, writes, True, False
    if op in (0x1D, 0x1F):
        writes.add(fd)
        return f'{"max" if op == 0x1D else "mini"}({tgt(fd)}, {vf(fs)}, broadcast(ibits), {d});', reads, writes, False, False
    qi = {0x1C: ('mul', 'q'), 0x20: ('add', 'q'), 0x24: ('sub', 'q'), 0x1E: ('mul', 'i'), 0x22: ('add', 'i'), 0x26: ('sub', 'i'),
          0x21: ('madd', 'q'), 0x23: ('madd', 'i'), 0x25: ('msub', 'q'), 0x27: ('msub', 'i')}
    if op in qi:
        f, r = qi[op]
        writes.add(fd)
        src = 'broadcast(q)' if r == 'q' else 'broadcast(ibits)'
        if f in ('madd', 'msub'):
            return f'{f}(ctx, {tgt(fd)}, acc, {vf(fs)}, {src}, {d});', reads, writes, True, False
        return f'{f}(ctx, {tgt(fd)}, {vf(fs)}, {src}, {d});', reads, writes, True, False
    if op >= 0x3C:
        sp = ((w >> 4) & 0x7C) | (w & 3)
        if sp < 0x10 or 0x18 <= sp <= 0x1B:
            reads.add(ft)
            kind = sp >> 2
            src = f'bc({vf(ft)}, {sp & 3})'
            if kind in (0, 1, 6):
                f = {0: 'add', 1: 'sub', 6: 'mul'}[kind]
                return f'{f}(ctx, acc, {vf(fs)}, {src}, {d});', reads, writes, True, False
            f = 'madd' if kind == 2 else 'msub'
            return f'{f}(ctx, acc, acc, {vf(fs)}, {src}, {d});', reads, writes, True, False
        if sp == 0x2F:
            return '', set(), set(), False, False
        if 0x10 <= sp <= 0x17:
            writes.add(ft)
            f = 'itof' if sp < 0x14 else 'ftoi'
            bits = (0, 4, 12, 15)[sp & 3]
            return f'{f}({tgt(ft)}, {vf(fs)}, {d}, {bits});', reads, writes, False, False
        if sp == 0x1D:
            writes.add(ft)
            return f'abs({tgt(ft)}, {vf(fs)}, {d});', reads, writes, False, False
        if sp == 0x1F:
            reads.add(ft)
            return f'pendClip(clipFlags({vf(fs)}, {vf(ft)}));', reads, writes, False, True
        accq = {0x1C: ('mul', 'q'), 0x1E: ('mul', 'i'), 0x20: ('add', 'q'), 0x22: ('add', 'i'), 0x24: ('sub', 'q'),
                0x26: ('sub', 'i'), 0x21: ('madd', 'q'), 0x23: ('madd', 'i'), 0x25: ('msub', 'q'), 0x27: ('msub', 'i')}
        if sp in accq:
            f, r = accq[sp]
            src = 'broadcast(q)' if r == 'q' else 'broadcast(ibits)'
            if f in ('madd', 'msub'):
                return f'{f}(ctx, acc, acc, {vf(fs)}, {src}, {d});', reads, writes, True, False
            return f'{f}(ctx, acc, {vf(fs)}, {src}, {d});', reads, writes, True, False
        accv = {0x28: 'add', 0x2A: 'mul', 0x2C: 'sub'}
        if sp in accv:
            reads.add(ft)
            return f'{accv[sp]}(ctx, acc, {vf(fs)}, {vf(ft)}, {d});', reads, writes, True, False
        if sp in (0x29, 0x2D):
            reads.add(ft)
            return f'{"madd" if sp == 0x29 else "msub"}(ctx, acc, acc, {vf(fs)}, {vf(ft)}, {d});', reads, writes, True, False
        if sp == 0x2E:
            reads.add(ft)
            return f'opmula(ctx, acc, {vf(fs)}, {vf(ft)});', reads, writes, True, False
    raise ValueError(f'upper {w:#010x} at {p.pc:#x} is not lifted')


def lower(p):
    """C++ for the lower half: returns (code, reads, writes, q, branch)."""
    w = p.lo
    if p.loi:
        return f'ibits = {w:#010x}u;', set(), set(), None, None
    if w == 0x8000033C:
        return '', set(), set(), None, None
    op7 = (w >> 25) & 0x7F
    d, it, is_, id_ = dest(w), (w >> 16) & 31, (w >> 11) & 31, (w >> 6) & 31
    imm = s11(w)

    def vi(n): return f'vi[{n}]'

    def tgt(n): return 'junk' if n == 0 else vf(n)

    def viw(n, expr): return '' if n == 0 else f'vi[{n}] = static_cast<uint16_t>({expr});'
    fsf, ftf = (w >> 21) & 3, (w >> 23) & 3
    if op7 == 0x40:
        op = w & 0x3F
        alu = {0x30: '+', 0x31: '-', 0x34: '&', 0x35: '|'}
        if op in alu:
            return viw(id_, f'vi[{is_}] {alu[op]} vi[{it}]'), set(), set(), None, None
        if op == 0x32:
            i5 = id_ - 32 if id_ & 16 else id_
            return viw(it, f'vi[{is_}] + {i5}'), set(), set(), None, None
        sp = ((w >> 4) & 0x7C) | (w & 3)
        if sp == 0x30:
            return f'move({tgt(it)}, {vf(is_)}, {d});', {is_}, {it}, None, None
        if sp == 0x31:
            return f'mr32({tgt(it)}, {vf(is_)}, {d});', {is_}, {it}, None, None
        if sp == 0x34:
            return f'lqm({tgt(it)}, vi[{is_}], {d}); ' + viw(is_, f'vi[{is_}] + 1'), set(), {it}, None, None
        if sp == 0x35:
            return f'sqm({vf(is_)}, vi[{it}], {d}); ' + viw(it, f'vi[{it}] + 1'), {is_}, set(), None, None
        if sp == 0x36:
            return viw(is_, f'vi[{is_}] - 1') + f' lqm({tgt(it)}, vi[{is_}], {d});', set(), {it}, None, None
        if sp == 0x37:
            return viw(it, f'vi[{it}] - 1') + f' sqm({vf(is_)}, vi[{it}], {d});', {is_}, set(), None, None
        if sp == 0x38:
            return f'pendQ(7, div(ctx, {vf(is_)}.u[{fsf}], {vf(it)}.u[{ftf}]));', {is_, it}, set(), 'div', None
        if sp == 0x39:
            return f'pendQ(7, sqrt(ctx, {vf(it)}.u[{ftf}]));', {it}, set(), 'div', None
        if sp == 0x3A:
            return f'pendQ(13, rsqrt(ctx, {vf(is_)}.u[{fsf}], {vf(it)}.u[{ftf}]));', {is_, it}, set(), 'div', None
        if sp == 0x3B:
            return 'waitQ();', set(), set(), 'wait', None
        if sp == 0x3C:
            return viw(it, f'{vf(is_)}.u[{fsf}]'), {is_}, set(), None, None
        if sp == 0x3D:
            return f'mfir({tgt(it)}, vi[{is_}], {d});', set(), {it}, None, None
        if sp == 0x3E:
            return viw(it, f'ilwm(vi[{is_}], {d})'), set(), set(), None, None
        if sp == 0x3F:
            return f'iswm(vi[{it}], vi[{is_}], {d});', set(), set(), None, None
        if sp == 0x69:
            return viw(it, 'itop'), set(), set(), None, None
        if sp == 0x68:
            return viw(it, 'top'), set(), set(), None, None
        if sp == 0x6C:
            return f'kick(user, vi[{is_}]);', set(), set(), None, None
        raise ValueError(f'lower {w:#010x} at {p.pc:#x} is not lifted')
    if op7 == 0x00:
        return f'lqm({tgt(it)}, vi[{is_}] + ({imm}), {d});', set(), {it}, None, None
    if op7 == 0x01:
        return f'sqm({vf(is_)}, vi[{it}] + ({imm}), {d});', {is_}, set(), None, None
    if op7 == 0x04:
        return viw(it, f'ilwm(vi[{is_}] + ({imm}), {d})'), set(), set(), None, None
    if op7 == 0x05:
        return f'iswm(vi[{it}], vi[{is_}] + ({imm}), {d});', set(), set(), None, None
    if op7 in (0x08, 0x09):
        imm15 = ((w >> 10) & 0x7800) | (w & 0x7FF)
        return viw(it, f'vi[{is_}] {"+" if op7 == 8 else "-"} {imm15}'), set(), set(), None, None
    if op7 == 0x11:
        return f'clipNow(); clip = {w & 0xFFFFFF:#x}u;', set(), set(), None, None
    if op7 in (0x10, 0x12, 0x13):
        m = w & 0xFFFFFF
        expr = {0x10: f'(clip & 0xFFFFFFu) == {m:#x}u ? 1 : 0', 0x12: f'(clip & {m:#x}u) ? 1 : 0',
                0x13: f'((clip | {m:#x}u) & 0xFFFFFFu) == 0xFFFFFFu ? 1 : 0'}[op7]
        return 'clipNow(); vi[1] = ' + expr + ';', set(), set(), None, None
    if op7 == 0x1C:
        return 'clipNow(); ' + viw(it, 'clip & 0xFFF'), set(), set(), None, None
    if op7 == 0x15:
        return 'flagsNow(); for (unsigned k = 0; k < flagCount; ++k) flags[(flagHead + k) & 7u].sticky = false; ctx->vu0_status = (ctx->vu0_status & 0x3Fu) | (' + f'{((w >> 10) & 0x800) | (w & 0x7FF):#x}u & 0xFC0u);', set(), set(), None, None
    if op7 in (0x14, 0x16, 0x17):
        m = ((w >> 10) & 0x800) | (w & 0x7FF)
        expr = {0x14: f'(ctx->vu0_status & 0xFFFu) == {m:#x}u ? 1 : 0', 0x16: f'ctx->vu0_status & {m:#x}u',
                0x17: f'(ctx->vu0_status | {m:#x}u) & 0xFFFu'}[op7]
        return 'flagsNow(); ' + viw(it, expr), set(), set(), None, None
    if op7 in (0x18, 0x1A, 0x1B):
        expr = {0x18: f'(ctx->vu0_mac & 0xFFFFu) == vi[{is_}] ? 1 : 0', 0x1A: f'ctx->vu0_mac & vi[{is_}]',
                0x1B: f'(ctx->vu0_mac | vi[{is_}]) & 0xFFFFu'}[op7]
        return 'flagsNow(); ' + viw(it, expr), set(), set(), None, None
    target = p.pc + 8 + imm * 8
    conds = {0x28: f'vi[{it}] == vi[{is_}]', 0x29: f'vi[{it}] != vi[{is_}]', 0x2C: f'static_cast<int16_t>(vi[{is_}]) < 0',
             0x2D: f'static_cast<int16_t>(vi[{is_}]) > 0', 0x2E: f'static_cast<int16_t>(vi[{is_}]) <= 0',
             0x2F: f'static_cast<int16_t>(vi[{is_}]) >= 0'}
    if op7 in conds:
        return '', set(), set(), None, ('cond', conds[op7], target)
    if op7 == 0x20:
        return '', set(), set(), None, ('jump', 'true', target)
    if op7 == 0x21:
        return viw(it, f'{(p.pc + 16) // 8}'), set(), set(), None, ('jump', 'true', target)
    if op7 == 0x24:
        return '', set(), set(), None, ('reg', f'vi[{is_}] * 8u', None)
    if op7 == 0x25:
        return f'const uint32_t jr = vi[{is_}] * 8u; ' + viw(it, f'{(p.pc + 16) // 8}'), set(), set(), None, ('reg', 'jr', None)
    raise ValueError(f'lower {w:#010x} at {p.pc:#x} is not lifted')


def pair_code(p, flags=True, armed=True):
    ucode, ureads, uwrites, fm, cl = upper(p)
    lcode, lreads, lwrites, q, br = lower(p)
    reads = sorted(r for r in (ureads | lreads) if r)
    out = [f'    L_{p.pc:04x}:', '    issue();' + ''.join(f' ready({r});' for r in reads)]
    if q == 'wait':
        out.append('    waitQ();')
    lsnap, usnap = lreads & uwrites, ureads & lwrites
    out.append('    {')
    if lsnap or usnap:
        for n in sorted(lsnap | usnap):
            out.append(f'      const Vec before{n} = {vf(n)};')
        for n in sorted(lsnap, reverse=True):
            lcode = lcode.replace(vf(n), f'before{n}')
        for n in sorted(usnap, reverse=True):
            ucode = ucode.replace(vf(n), f'before{n}')
    if br:
        kind, cond, target = br
        to = cond if kind == 'reg' else f'{target:#x}u'
        taken = 'true' if kind == 'reg' else cond
        out.append(f'      newTaken = {taken}; newTo = {to};')
    if ucode:
        if fm and not flags:
            ucode = re.sub(r'^(add|sub|mul|madd|msub)\(ctx, ', r'\1Bare(&fmac, ', ucode)
        if fm and flags == 'zs' and re.match(r'^(add|sub|mul|madd|msub)\(ctx, ', ucode):
            out.append(f'      fmacZs({re.sub(r"^(add|sub|mul|madd|msub)[(]ctx, ", r"[1]Zs(&fmac, ".replace("[1]", chr(92) + "1"), ucode)[:-1]});')
        else:
            out.append(f'      {ucode.replace("(ctx, ", "(&fmac, ", 1)}{" fmacEnd();" if flags else ""}' if fm else f'      {ucode}')
    if lcode and q != 'wait':
        out.append(f'      {lcode}')
    for n in (uwrites | lwrites):
        if n:
            out.append(f'      written({n});')
    out.append('    }')
    if not armed:
        return out
    out.append('    if (armed) { armed = false; if (armedTaken) { if (armedEnd) { tpc = armedTo; finish(); return; } '
               'pc = armedTo; goto dispatch; } if (armedEnd) { tpc = ' + f'{p.pc + 8:#x}u' + '; finish(); return; } }')
    if br or p.e:
        out.append(f'    armed = true; armedTaken = {"newTaken" if br else "false"}; armedTo = newTo; armedEnd = {"true" if p.e else "false"};')
    return out


def lift(code):
    pairs = {}
    for pc in range(0, len(code), 8):
        lo, up = struct.unpack_from('<II', code, pc)
        pairs[pc] = Pair(pc, lo, up)
    last = max(pc for pc, p in pairs.items() if p.lo or p.up) + 8
    lines = ['    switch (pc)', '    {']
    for pc in range(0, last + 8, 8):
        lines.append(f'    case {pc:#x}u: goto L_{pc:04x};')
    lines += ['    default: return;', '    }']
    for pc in range(0, last + 8, 8):
        lines += pair_code(pairs[pc])
    lines.append('    tpc = 0; finish(); return;')
    return lines


def status_reads(p):
    """What the lower half reads of the flags: (current, sticky), or None for an FSSET."""
    if p.loi:
        return False, False
    op7 = (p.lo >> 25) & 0x7F
    if op7 == 0x15:
        return None
    if op7 in (0x14, 0x17):
        return True, True
    if op7 == 0x16:
        m = ((p.lo >> 10) & 0x800) | (p.lo & 0x7FF)
        return bool(m & 0x3F), bool(m & 0xFC0)
    if op7 in (0x18, 0x1A, 0x1B):
        return True, False
    return False, False


def flow(pairs, last, jumps):
    """Successors of each pair as VU1 runs them (a branch goes after its next pair, an E bit stops after it); a
    register jump goes to one of `jumps` or to the return address of a BAL or JALR."""
    links = succ_of_reg(pairs, last, jumps)
    succ = {}
    for pc in range(0, last + 8, 8):
        succ.setdefault(pc, {pc + 8})
    for pc in range(0, last + 8, 8):
        p = pairs[pc]
        br = p.branch()
        if br or p.e:
            nxt = pairs.get(pc + 8)
            if nxt is None or nxt.branch() or nxt.e:
                return None
            succ[pc] = {pc + 8}
            if p.e:
                succ[pc + 8] = set()
            elif br[0] == 'reg':
                succ[pc + 8] = links
            elif br[0] == 'jump':
                succ[pc + 8] = {br[1]}
            else:
                succ[pc + 8] = {br[1], pc + 16}
    return succ


def succ_of_reg(pairs, last, jumps):
    return {pc + 16 for pc, p in pairs.items() if pc <= last and not p.loi and (p.lo >> 25) & 0x7F in (0x21, 0x25)} | set(jumps)


def live_flags(pairs, last, entries, jumps):
    """The FMAC instructions whose flags some flag read can see, starting from `entries`; None when a read may see
    flags from before an entry (the analysis does not hold)."""
    succ = flow(pairs, last, jumps)
    if succ is None:
        return None
    preds = {pc: set() for pc in succ}
    for pc, to in succ.items():
        for t in to:
            preds.setdefault(t, set()).add(pc)
    fmac = {pc for pc, p in pairs.items() if pc <= last and upper(p)[3]}
    starts = set(entries)
    for pc, to in succ.items():
        if not to and pc + 8 <= last:
            starts.add(pc + 8)
    needed = set()
    for r in range(0, last + 8, 8):
        reads = status_reads(pairs[r])
        if not reads or not any(reads):
            continue
        cur, sticky = reads
        if r in starts:
            return None
        if cur:
            seen, todo = set(), [(q, 1) for q in preds.get(r, ())]
            while todo:
                pc, dist = todo.pop()
                if (pc, dist) in seen:
                    continue
                seen.add((pc, dist))
                if pc in fmac:
                    needed.add(pc)
                    if dist >= 4:
                        continue
                if pc in starts or not preds.get(pc):
                    return None
                todo += [(q, min(dist + 1, 4)) for q in preds[pc]]
        if sticky:
            seen, todo = set(), list(preds.get(r, ()))
            while todo:
                pc = todo.pop()
                if pc in seen:
                    continue
                seen.add(pc)
                if status_reads(pairs[pc]) is None:
                    continue
                if pc in fmac:
                    needed.add(pc)
                if pc in starts or not preds.get(pc):
                    return None
                todo += list(preds[pc])
    return needed


def lift_fast(code, entries, jumps):
    """lift()'s program for runs started at `entries`, the flags kept only where a flag read sees them and each
    branch taken after its next pair without the run-time check; None when the analysis does not hold."""
    pairs = {}
    for pc in range(0, len(code), 8):
        lo, up = struct.unpack_from('<II', code, pc)
        pairs[pc] = Pair(pc, lo, up)
    last = max(pc for pc, p in pairs.items() if p.lo or p.up) + 8
    needed = live_flags(pairs, last, entries, jumps)
    targets = sorted(set(succ_of_reg(pairs, last, jumps)))
    if needed is None:
        return None
    zs = True
    for p in pairs.values():
        reads = status_reads(p)
        if reads and any(reads):
            op7 = (p.lo >> 25) & 0x7F
            if op7 != 0x16 or (((p.lo >> 10) & 0x800) | (p.lo & 0x7FF)) & ~0xC3:
                zs = False
    kind = 'zs' if zs else True
    lines = ['    switch (pc)', '    {']
    for pc in range(0, last + 8, 8):
        lines.append(f'    case {pc:#x}u: goto L_{pc:04x};')
    lines += ['    default: return;', '    }']
    for pc in range(0, last + 8, 8):
        p = pairs[pc]
        lines += pair_code(p, kind if pc in needed else False, False)
        br = p.branch()
        if not (br or p.e):
            continue
        lines += pair_code(pairs[pc + 8], kind if pc + 8 in needed else False, False)[1:]
        if p.e and br:
            to = 'newTo' if br[0] == 'reg' else 'newTaken ? newTo : ' + f'{pc + 16:#x}u'
            lines.append(f'    tpc = {to}; finish(); return;')
        elif p.e:
            lines.append(f'    tpc = {pc + 16:#x}u; finish(); return;')
        elif br[0] == 'reg':
            lines.append('    switch (newTo)')
            lines.append('    {')
            lines += [f'    case {t:#x}u: goto L_{t:04x};' for t in targets]
            lines.append('    default: unknownJump(newTo); pc = newTo; goto dispatch;')
            lines.append('    }')
        elif br[0] == 'jump':
            lines.append(f'    goto L_{br[1]:04x};')
        else:
            lines.append(f'    if (newTaken) goto L_{br[1]:04x};')
            lines.append(f'    goto L_{pc + 16:04x};')
    lines.append('    tpc = 0; finish(); return;')
    return lines


HEADER = '''// Generated by tools/sct2_vu0_lift.py from SLUS_209.33's VU0 microcode. Do not edit.
#include "sct2_vu0.h"

#include "bozo/ops_vu0.h"

#include <cstdint>
#include <cstdio>
#include <cstring>

namespace sct2::@NS@
{
    using namespace bozo::vu0;

    namespace
    {
        uint32_t clipFlags(const Vec &s, const Vec &t)
        {
            const uint32_t w = t.u[3] & 0x7FFFFFFFu;
            uint32_t flags = 0;
            for (int k = 0; k < 3; ++k)
            {
                const uint32_t a = s.u[k] & 0x7FFFFFFFu;
                const bool negative = s.u[k] >> 31;
                if (a > w)
                    flags |= negative ? 2u << (2 * k) : 1u << (2 * k);
            }
            return flags;
        }

        [[maybe_unused]] bool g_exactOnly = false;

        [[maybe_unused]] void unknownJump(uint32_t to)
        {
            if (!g_exactOnly)
                std::fprintf(stderr, "[vu] jump to %#x outside the known tables, the fast program is off\\n", to);
            g_exactOnly = true;
        }

        // FMAC operations whose flags nothing reads: the result without them (the four-fields shortcut of
        // ops_vu0.h, or the whole operation where it does not hold).
#ifdef BOZO_VU0_SIMD
        // ops_vu0.h's simd::mul and simd::add for a run under MXCSR's DAZ and FTZ (lift_fast()'s programs): a zero or
        // denormal operand is then the signed zero the PS2 makes of it, so the host's result is the PS2's wherever the
        // shortcut holds, and the tests stay off the result's path. Zero or denormal below 0x00800000, exponent 255
        // above 0x7F7FFFFF, exponent 1 below 0x01000000.
        BOZO_INLINE __m128i magnitude(__m128i x) { return _mm_and_si128(x, _mm_set1_epi32(0x7FFFFFFF)); }
        BOZO_INLINE __m128i small(__m128i m) { return _mm_cmplt_epi32(m, _mm_set1_epi32(0x00800000)); }
        BOZO_INLINE __m128i huge(__m128i m) { return _mm_cmpgt_epi32(m, _mm_set1_epi32(0x7F7FFFFF)); }
        BOZO_INLINE __m128i bareMul(__m128i s, __m128i t, __m128i &bad)
        {
            const __m128i ms = magnitude(s), mt = magnitude(t);
            const __m128i z = _mm_or_si128(small(ms), small(mt));
            const __m128i p = _mm_castps_si128(_mm_mul_ps(_mm_castsi128_ps(s), _mm_castsi128_ps(t)));
            const __m128i mp = magnitude(p);
            bad = _mm_or_si128(bad, _mm_or_si128(_mm_or_si128(huge(ms), huge(mt)),
                                                 _mm_or_si128(huge(mp), _mm_andnot_si128(z, _mm_cmplt_epi32(mp, _mm_set1_epi32(0x01000000))))));
            return p;
        }
        BOZO_INLINE __m128i bareAdd(__m128i a, __m128i b, __m128i &bad)
        {
            const __m128i ma = magnitude(a), mb = magnitude(b);
            const __m128i either = _mm_or_si128(small(ma), small(mb));
            const __m128i sum = _mm_castps_si128(_mm_add_ps(_mm_castsi128_ps(a), _mm_castsi128_ps(b)));
            const __m128i ms = magnitude(sum);
            bad = _mm_or_si128(bad, _mm_or_si128(_mm_andnot_si128(either, _mm_or_si128(_mm_or_si128(huge(ma), huge(mb)), small(ms))),
                                                 huge(ms)));
            return sum;
        }
        template <simd::Op op>
        BOZO_INLINE bool bare(Vec &d, const Vec &acc, const Vec &s, const Vec &t, uint32_t dest)
        {
            const __m128i S = simd::load(s), T = simd::load(t), on = simd::lanes(dest);
            __m128i bad = _mm_setzero_si128(), r;
            if constexpr (op == simd::Op::Add)
                r = bareAdd(S, T, bad);
            else if constexpr (op == simd::Op::Sub)
                r = bareAdd(S, _mm_xor_si128(T, simd::signBits()), bad);
            else if constexpr (op == simd::Op::Mul)
                r = bareMul(S, T, bad);
            else
            {
                const __m128i p = bareMul(S, T, bad);
                r = bareAdd(simd::load(acc), op == simd::Op::Madd ? p : _mm_xor_si128(p, simd::signBits()), bad);
            }
            if (_mm_movemask_epi8(_mm_and_si128(bad, on)) != 0)
                return false;
            _mm_storeu_si128(reinterpret_cast<__m128i *>(d.u), simd::select(on, r, simd::load(d)));
            return true;
        }
        // As bare(), with the Z and S status bits of the result in `zs` (the only flags lift_fast()'s callers read then).
        template <simd::Op op>
        BOZO_INLINE bool zsOnly(Vec &d, const Vec &acc, const Vec &s, const Vec &t, uint32_t dest, uint32_t &zs)
        {
            const __m128i S = simd::load(s), T = simd::load(t), on = simd::lanes(dest);
            __m128i bad = _mm_setzero_si128(), r;
            if constexpr (op == simd::Op::Add)
                r = bareAdd(S, T, bad);
            else if constexpr (op == simd::Op::Sub)
                r = bareAdd(S, _mm_xor_si128(T, simd::signBits()), bad);
            else if constexpr (op == simd::Op::Mul)
                r = bareMul(S, T, bad);
            else
            {
                const __m128i p = bareMul(S, T, bad);
                r = bareAdd(simd::load(acc), op == simd::Op::Madd ? p : _mm_xor_si128(p, simd::signBits()), bad);
            }
            if (_mm_movemask_epi8(_mm_and_si128(bad, on)) != 0)
                return false;
            _mm_storeu_si128(reinterpret_cast<__m128i *>(d.u), simd::select(on, r, simd::load(d)));
            const __m128i ro = _mm_and_si128(on, r);
            const int z = _mm_movemask_ps(_mm_castsi128_ps(_mm_and_si128(on, _mm_cmpeq_epi32(magnitude(ro), _mm_setzero_si128()))));
            const int sg = _mm_movemask_ps(_mm_castsi128_ps(ro));
            zs = (z ? 1u : 0u) | (sg ? 2u : 0u);
            return true;
        }
#define SCT2_ZS(op, acc) { uint32_t zs; if (zsOnly<simd::Op::op>(d, acc, s, t, dest, zs)) return zs; }
#define SCT2_BARE(op, acc) if (bare<simd::Op::op>(d, acc, s, t, dest)) return;
#else
#define SCT2_ZS(op, acc)
#define SCT2_BARE(op, acc)
#endif
        BOZO_INLINE uint32_t addZs(R5900Context *ctx, Vec &d, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_ZS(Add, s)
            addExact(ctx, d, s, t, dest);
            return ctx->vu0_status & 3u;
        }
        BOZO_INLINE uint32_t subZs(R5900Context *ctx, Vec &d, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_ZS(Sub, s)
            subExact(ctx, d, s, t, dest);
            return ctx->vu0_status & 3u;
        }
        BOZO_INLINE uint32_t mulZs(R5900Context *ctx, Vec &d, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_ZS(Mul, s)
            mulExact(ctx, d, s, t, dest);
            return ctx->vu0_status & 3u;
        }
        BOZO_INLINE uint32_t maddZs(R5900Context *ctx, Vec &d, const Vec &acc, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_ZS(Madd, acc)
            maddExact(ctx, d, acc, s, t, dest);
            return ctx->vu0_status & 3u;
        }
        BOZO_INLINE uint32_t msubZs(R5900Context *ctx, Vec &d, const Vec &acc, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_ZS(Msub, acc)
            msubExact(ctx, d, acc, s, t, dest);
            return ctx->vu0_status & 3u;
        }
        BOZO_INLINE void addBare(R5900Context *ctx, Vec &d, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_BARE(Add, s)
            addExact(ctx, d, s, t, dest);
        }
        BOZO_INLINE void subBare(R5900Context *ctx, Vec &d, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_BARE(Sub, s)
            subExact(ctx, d, s, t, dest);
        }
        BOZO_INLINE void mulBare(R5900Context *ctx, Vec &d, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_BARE(Mul, s)
            mulExact(ctx, d, s, t, dest);
        }
        BOZO_INLINE void maddBare(R5900Context *ctx, Vec &d, const Vec &acc, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_BARE(Madd, acc)
            maddExact(ctx, d, acc, s, t, dest);
        }
        BOZO_INLINE void msubBare(R5900Context *ctx, Vec &d, const Vec &acc, const Vec &s, const Vec &t, uint32_t dest)
        {
            SCT2_BARE(Msub, acc)
            msubExact(ctx, d, acc, s, t, dest);
        }

        inline void mfir(Vec &d, uint32_t v, uint32_t dest)
        {
            const uint32_t x = static_cast<uint32_t>(static_cast<int32_t>(static_cast<int16_t>(v)));
            for (int i = 0; i < 4; ++i)
                if (fieldOn(dest, i))
                    d.u[i] = x;
        }

    }

'''

FUNC = '''    // The microcode from `pc` until it stops, on `ctx`'s VU registers and the unit's memory (`mask` + 1 quadwords).
    void runUnit(uint32_t pc, R5900Context *ctx, uint8_t *mem, uint32_t mask, uint32_t itop, uint32_t top, uint32_t &tpc,
                 void (*kick)(void *, uint32_t), void *user)
    {
        auto quadAt = [&](uint32_t index) { return mem + ((index & mask) << 4); };
        auto lqm = [&](Vec &d, uint32_t index, uint32_t dest) {
            const uint8_t *q = quadAt(index);
            for (int i = 0; i < 4; ++i)
                if (fieldOn(dest, i))
                    std::memcpy(&d.u[i], q + 4 * i, 4);
        };
        auto sqm = [&](const Vec &s, uint32_t index, uint32_t dest) {
            uint8_t *q = quadAt(index);
            for (int i = 0; i < 4; ++i)
                if (fieldOn(dest, i))
                    std::memcpy(q + 4 * i, &s.u[i], 4);
        };
        auto ilwm = [&](uint32_t index, uint32_t dest) -> uint16_t {
            const uint8_t *q = quadAt(index);
            for (int i = 0; i < 4; ++i)
                if (fieldOn(dest, i))
                    return static_cast<uint16_t>(q[i * 4] | q[i * 4 + 1] << 8);
            return 0;
        };
        auto iswm = [&](uint32_t v, uint32_t index, uint32_t dest) {
            uint8_t *q = quadAt(index);
            for (int i = 0; i < 4; ++i)
                if (fieldOn(dest, i))
                {
                    q[i * 4] = static_cast<uint8_t>(v);
                    q[i * 4 + 1] = static_cast<uint8_t>(v >> 8);
                    q[i * 4 + 2] = 0;
                    q[i * 4 + 3] = 0;
                }
        };
        (void)kick;
        (void)user;
        (void)top;
        Vec *vf = ctx->vu0_vf;
        Vec &acc = ctx->vu0_acc;
        Vec junk;
        uint32_t &ibits = ctx->vu0_i_bits;
        uint32_t &qbits = ctx->vu0_q_bits;
        uint32_t &clip = ctx->vu0_clip_flags;
        uint16_t vi[16];
        for (int r = 0; r < 16; ++r)
            vi[r] = static_cast<uint16_t>(ctx->vi[r]);
        vi[0] = 0;
        uint64_t cycle = 0, readyAt[32] = {};
        struct Pending { uint64_t at; uint32_t mac, status; bool sticky; };
        Pending flags[8];
        unsigned flagHead = 0, flagCount = 0;
        struct PendingClip { uint64_t at; uint32_t flags; };
        PendingClip clips[8];
        unsigned clipCount = 0;
        uint64_t qAt = 0;
        uint32_t qNext = qbits;
        bool qPending = false;
        R5900Context fmac;
        auto issue = [&] { ++cycle; };
        auto ready = [&](int r) { if (readyAt[r] > cycle) cycle = readyAt[r]; };
        auto written = [&](int r) { readyAt[r] = cycle + 4; };
        auto flagsNow = [&] {
            while (flagCount != 0 && flags[flagHead].at <= cycle)
            {
                const Pending &f = flags[flagHead];
                ctx->vu0_mac = f.mac;
                ctx->vu0_status = (ctx->vu0_status & ~0xFu) | f.status | (f.sticky ? (f.status & 0xFu) << 6 : 0u);
                flagHead = (flagHead + 1) & 7u;
                --flagCount;
            }
        };
        auto fmacEnd = [&] {
            const Pending next = {cycle + 4, fmac.vu0_mac, fmac.vu0_status & 0xFu, true};
            if (flagCount == 8)
                flagsNow();
            if (flagCount < 8)
                flags[(flagHead + flagCount++) & 7u] = next;
        };
        auto fmacZs = [&](uint32_t zs) {
            const Pending next = {cycle + 4, 0, zs, true};
            if (flagCount == 8)
                flagsNow();
            if (flagCount < 8)
                flags[(flagHead + flagCount++) & 7u] = next;
        };
        auto clipNow = [&] {
            unsigned done = 0;
            while (done < clipCount && clips[done].at <= cycle)
                clip = ((clip << 6) | clips[done++].flags) & 0xFFFFFFu;
            for (unsigned k = done; k < clipCount; ++k)
                clips[k - done] = clips[k];
            clipCount -= done;
        };
        auto pendClip = [&](uint32_t f) {
            clipNow();
            if (clipCount == 8)
                clip = ((clip << 6) | clips[0].flags) & 0xFFFFFFu, std::memmove(clips, clips + 1, sizeof clips[0] * 7), --clipCount;
            clips[clipCount++] = {cycle + 4, f};
        };
        auto qNow = [&] { if (qPending && qAt <= cycle) qbits = qNext, qPending = false; };
        auto pendQ = [&](unsigned latency, uint32_t v) { qNow(); qNext = v; qAt = cycle + latency; qPending = true; };
        auto waitQ = [&] { if (qPending && qAt > cycle) cycle = qAt; qNow(); };
        auto finish = [&] {
            cycle += 16;
            flagsNow();
            clipNow();
            qNow();
            for (int r = 1; r < 16; ++r)
                ctx->vi[r] = vi[r];
        };
        bool armed = false, armedTaken = false, armedEnd = false, newTaken = false;
        uint32_t armedTo = 0, newTo = 0;
    dispatch:
'''

# lift_fast()'s programs run with MXCSR's DAZ and FTZ on (the bare operations rely on them), the caller's MXCSR back for
# XGKICK's callback and on return.
FTZ = '''        struct Csr
        {
            unsigned saved = _mm_getcsr();
            Csr() { _mm_setcsr(saved | 0x8040u); }
            ~Csr() { _mm_setcsr(saved); }
        } csr;
        auto hostKick = [&](uint32_t qw) {
            _mm_setcsr(csr.saved);
            kick(user, qw);
            _mm_setcsr(csr.saved | 0x8040u);
        };
'''

FOOTER = '''
@WRAPPER@
}
'''

# Where the game starts VU1 (MSCAL) or continues it (MSCNT), as its runs show: runs from them take lift_fast()'s
# program, others the whole model.
ENTRIES = {1: (0x0, 0x148, 0x1A0, 0x1B80, 0x1B98, 0x1CD8, 0x1D50, 0x1D88, 0x2150, 0x2CF0, 0x2D18, 0x2D70, 0x2DB8)}

# The tables of addresses the microcode loads into a register to jump through (the quads at 24 onwards), as its runs
# show; a jump anywhere else turns lift_fast()'s program off.
JUMPS = {1: (0x540, 0x230, 0x6B0, 0x3D8, 0x810, 0x8B8, 0x950, 0xA38,
             0x2638, 0x21E8, 0x2838, 0x2418, 0x2A28, 0x2B20, 0x2BB8, 0x2CE0)}

WRAPPERS = {
    0: '''    void run(uint32_t pc, R5900Context *ctx, Runtime *rt, uint32_t itop, uint32_t &tpc)
    {
        runUnit(pc, ctx, bozo_vu0_memory(rt), 0xFFu, itop, 0, tpc, nullptr, nullptr);
    }''',
    1: '''    void run(uint32_t pc, R5900Context *ctx, uint8_t *mem, uint32_t itop, uint32_t top, uint32_t &tpc,
             void (*kick)(void *, uint32_t), void *user)
    {
@FAST@        runUnit(pc, ctx, mem, 0x3FFu, itop, top, tpc, kick, user);
    }''',
}


def main():
    elf = Path(sys.argv[1]).read_bytes()
    unit = 1 if '--unit' in sys.argv and sys.argv[sys.argv.index('--unit') + 1] == '1' else 0
    code = microcode(elf, unit)

    def program(name, lines, ftz=False):
        body = '\n'.join(lines).replace('broadcast(q)', '(qNow(), broadcast(qbits))')
        head = FUNC.replace('runUnit', name)
        if ftz:
            body = body.replace('kick(user, ', 'hostKick(')
            head = head.replace('    dispatch:\n', FTZ + '    dispatch:\n')
        return head + body + '\n    }\n'

    text = HEADER + program('runUnit', lift(code))
    fast = lift_fast(code, ENTRIES[unit], JUMPS[unit]) if unit in ENTRIES else None
    if fast is not None:
        text += '\n' + program('runFast', fast, True)
    cases = ''
    if fast is not None:
        cases = ('        if (!g_exactOnly)\n        switch (pc)\n        {\n' + ''.join(f'        case {pc:#x}u:\n' for pc in ENTRIES[unit]) +
                 '            return runFast(pc, ctx, mem, 0x3FFu, itop, top, tpc, kick, user);\n        }\n')
    text = (text + FOOTER).replace('@NS@', 'vu1' if unit else 'vu0').replace('#include "sct2_vu0.h"', '#include "sct2_vu1.h"' if unit else '#include "sct2_vu0.h"').replace('@WRAPPER@', WRAPPERS[unit]).replace('@FAST@', cases)
    out = Path(sys.argv[2])
    if not out.exists() or out.read_text() != text:
        out.write_text(text)


if __name__ == '__main__':
    main()
