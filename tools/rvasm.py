#!/usr/bin/env python3
"""
rvasm.py - a small two-pass RV32I assembler for the SCRV project.

No RISC-V GCC toolchain is needed: test programs are written in plain
assembly and turned into $readmemh-compatible hex files for the IMEM/DMEM.

Supported
  * all 40 SCRV instructions (RV32I minus CSR/FENCE.I, plus FENCE/ECALL/EBREAK)
  * pseudo-instructions: nop li la mv not neg seqz snez sltz sgtz
                         beqz bnez blez bgez bltz bgtz bgt ble bgtu bleu
                         j jal(1-op) jr jalr(1-op) ret call
  * directives: .text .data .word .half .byte .space/.zero .align .equ/.set
                .include .macro/.endm (\\arg substitution, \\@ unique id)
                .globl/.global/.section (ignored)
  * expressions: + - * << >> & | ^ ~ ( ), %hi(x), %lo(x), symbols, 'c'

Usage
  python rvasm.py prog.S -o build/prog         ->  prog.imem.hex  prog.dmem.hex  prog.lst
"""
import argparse
import ast
import os
import re
import sys

TEXT_BASE = 0x0000_0000
DATA_BASE = 0x0001_0000
IMEM_BYTES = 4096
DMEM_BYTES = 4096

ABI = ("zero ra sp gp tp t0 t1 t2 s0 s1 a0 a1 a2 a3 a4 a5 a6 a7 "
       "s2 s3 s4 s5 s6 s7 s8 s9 s10 s11 t3 t4 t5 t6").split()
REGS = {f"x{i}": i for i in range(32)}
REGS.update({n: i for i, n in enumerate(ABI)})
REGS["fp"] = 8

R_OPS = {  # name: (funct7, funct3)
    "add": (0x00, 0), "sub": (0x20, 0), "sll": (0x00, 1), "slt": (0x00, 2),
    "sltu": (0x00, 3), "xor": (0x00, 4), "srl": (0x00, 5), "sra": (0x20, 5),
    "or": (0x00, 6), "and": (0x00, 7),
}
I_OPS = {"addi": 0, "slti": 2, "sltiu": 3, "xori": 4, "ori": 6, "andi": 7}
SH_OPS = {"slli": (0x00, 1), "srli": (0x00, 5), "srai": (0x20, 5)}
LD_OPS = {"lb": 0, "lh": 1, "lw": 2, "lbu": 4, "lhu": 5}
ST_OPS = {"sb": 0, "sh": 1, "sw": 2}
BR_OPS = {"beq": 0, "bne": 1, "blt": 4, "bge": 5, "bltu": 6, "bgeu": 7}


class AsmError(Exception):
    pass


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def u32(v):
    return v & 0xFFFF_FFFF


def s32(v):
    v &= 0xFFFF_FFFF
    return v - (1 << 32) if v & 0x8000_0000 else v


def hi20(v):
    return ((u32(v) + 0x800) >> 12) & 0xFFFFF


def lo12(v):
    return ((u32(v) & 0xFFF) ^ 0x800) - 0x800


def split_operands(s):
    """Split on top-level commas (not inside parentheses or quotes)."""
    out, depth, cur, q = [], 0, "", None
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "'\"":
            q = ch
            cur += ch
        elif ch == "(":
            depth += 1
            cur += ch
        elif ch == ")":
            depth -= 1
            cur += ch
        elif ch == "," and depth == 0:
            out.append(cur.strip())
            cur = ""
        else:
            cur += ch
    if cur.strip():
        out.append(cur.strip())
    return out


def strip_comment(line):
    out, q = "", None
    i = 0
    while i < len(line):
        ch = line[i]
        if q:
            out += ch
            if ch == q:
                q = None
        elif ch in "'\"":
            q = ch
            out += ch
        elif ch == "#" or line.startswith("//", i) or ch == ";":
            break
        else:
            out += ch
        i += 1
    return out.rstrip()


# --------------------------------------------------------------------------
# safe expression evaluator
# --------------------------------------------------------------------------
class Unresolved(Exception):
    pass


_ALLOWED_BIN = {
    ast.Add: lambda a, b: a + b, ast.Sub: lambda a, b: a - b,
    ast.Mult: lambda a, b: a * b, ast.FloorDiv: lambda a, b: a // b,
    ast.Div: lambda a, b: a // b, ast.Mod: lambda a, b: a % b,
    ast.LShift: lambda a, b: a << b, ast.RShift: lambda a, b: a >> b,
    ast.BitAnd: lambda a, b: a & b, ast.BitOr: lambda a, b: a | b,
    ast.BitXor: lambda a, b: a ^ b,
}


def evaluate(expr, symbols):
    src = expr.strip()
    src = re.sub(r"%hi\s*\(", "__hi(", src)
    src = re.sub(r"%lo\s*\(", "__lo(", src)
    src = re.sub(r"'(\\?.)'", lambda m: str(ord(bytes(m.group(1), "utf-8").decode("unicode_escape"))), src)
    # prefix every symbol so that names such as 'pass' or 'and' are not Python keywords
    src = re.sub(r"(?<![\w])([A-Za-z_]\w*)",
                 lambda m: m.group(1) if m.group(1) in ("__hi", "__lo") else "_s_" + m.group(1), src)
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as e:
        raise AsmError(f"bad expression '{expr}'") from e

    def ev(n):
        if isinstance(n, ast.Expression):
            return ev(n.body)
        if isinstance(n, ast.Constant) and isinstance(n.value, int):
            return n.value
        if isinstance(n, ast.BinOp) and type(n.op) in _ALLOWED_BIN:
            return _ALLOWED_BIN[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp):
            v = ev(n.operand)
            if isinstance(n.op, ast.USub):
                return -v
            if isinstance(n.op, ast.UAdd):
                return v
            if isinstance(n.op, ast.Invert):
                return ~v
        if isinstance(n, ast.Name):
            name = n.id[3:] if n.id.startswith("_s_") else n.id
            if name in symbols:
                return symbols[name]
            raise Unresolved(name)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and len(n.args) == 1:
            v = ev(n.args[0])
            if n.func.id == "__hi":
                return hi20(v)
            if n.func.id == "__lo":
                return lo12(v)
        raise AsmError(f"unsupported expression '{expr}'")

    return ev(tree)


# --------------------------------------------------------------------------
# encoders
# --------------------------------------------------------------------------
def chk(cond, msg):
    if not cond:
        raise AsmError(msg)


def enc_r(f7, rs2, rs1, f3, rd, op):
    return (f7 << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def enc_i(imm, rs1, f3, rd, op):
    chk(-2048 <= imm <= 2047, f"I-immediate {imm} out of range")
    return ((imm & 0xFFF) << 20) | (rs1 << 15) | (f3 << 12) | (rd << 7) | op


def enc_s(imm, rs2, rs1, f3, op):
    chk(-2048 <= imm <= 2047, f"S-immediate {imm} out of range")
    imm &= 0xFFF
    return ((imm >> 5) << 25) | (rs2 << 20) | (rs1 << 15) | (f3 << 12) | ((imm & 0x1F) << 7) | op


def enc_b(off, rs2, rs1, f3, op=0x63):
    chk(off % 2 == 0, f"branch offset {off} not even")
    chk(-4096 <= off <= 4094, f"branch offset {off} out of range")
    o = off & 0x1FFF
    return (((o >> 12) & 1) << 31) | (((o >> 5) & 0x3F) << 25) | (rs2 << 20) | (rs1 << 15) | \
           (f3 << 12) | (((o >> 1) & 0xF) << 8) | (((o >> 11) & 1) << 7) | op


def enc_u(imm20, rd, op):
    chk(-(1 << 19) <= imm20 <= 0xFFFFF, f"U-immediate {imm20} out of range")
    return ((imm20 & 0xFFFFF) << 12) | (rd << 7) | op


def enc_j(off, rd, op=0x6F):
    chk(off % 2 == 0, f"jump offset {off} not even")
    chk(-(1 << 20) <= off < (1 << 20), f"jump offset {off} out of range")
    o = off & 0x1FFFFF
    return (((o >> 20) & 1) << 31) | (((o >> 1) & 0x3FF) << 21) | (((o >> 11) & 1) << 20) | \
           (((o >> 12) & 0xFF) << 12) | (rd << 7) | op


# --------------------------------------------------------------------------
# assembler
# --------------------------------------------------------------------------
class Assembler:
    def __init__(self):
        self.symbols = {}
        self.macros = {}
        self.macro_uid = 0

    # ---------------- source loading: includes + macros ----------------
    def load(self, path, depth=0):
        if depth > 16:
            raise AsmError("include nesting too deep")
        lines = []
        with open(path, "r", encoding="utf-8") as f:
            raw = f.read().splitlines()
        i = 0
        while i < len(raw):
            text = strip_comment(raw[i]).strip()
            loc = (path, i + 1)
            m = re.match(r"\.include\s+\"([^\"]+)\"", text)
            if m:
                inc = os.path.join(os.path.dirname(path), m.group(1))
                lines.extend(self.load(inc, depth + 1))
                i += 1
                continue
            m = re.match(r"\.macro\s+(\w+)\s*(.*)$", text)
            if m:
                name = m.group(1)
                params = [p.strip() for p in re.split(r"[,\s]+", m.group(2).strip()) if p.strip()]
                body = []
                i += 1
                while i < len(raw) and not strip_comment(raw[i]).strip().startswith(".endm"):
                    body.append(strip_comment(raw[i]))
                    i += 1
                self.macros[name] = (params, body)
                i += 1
                continue
            lines.append((loc, text))
            i += 1
        return lines

    def expand(self, lines, depth=0):
        if depth > 32:
            raise AsmError("macro recursion too deep")
        out = []
        for loc, text in lines:
            body = text
            m = re.match(r"^((?:\s*\w+:)*)\s*(\w+)\b(.*)$", body)
            if m and m.group(2) in self.macros:
                labels, name, rest = m.group(1), m.group(2), m.group(3)
                if labels.strip():
                    out.append((loc, labels.strip()))
                params, mbody = self.macros[name]
                args = split_operands(rest.strip()) if rest.strip() else []
                if len(args) != len(params):
                    raise AsmError(f"{loc[0]}:{loc[1]}: macro {name} expects {len(params)} args, got {len(args)}")
                self.macro_uid += 1
                sub = []
                for bl in mbody:
                    s = bl
                    for p, a in sorted(zip(params, args), key=lambda t: -len(t[0])):
                        s = s.replace("\\" + p, a)
                    s = s.replace("\\@", str(self.macro_uid))
                    sub.append((loc, s.strip()))
                out.extend(self.expand(sub, depth + 1))
            else:
                out.append((loc, text))
        return out

    # ---------------- statement parsing ----------------
    @staticmethod
    def split_labels(text):
        labels = []
        while True:
            m = re.match(r"^\s*([A-Za-z_][\w]*)\s*:(.*)$", text)
            if not m:
                break
            labels.append(m.group(1))
            text = m.group(2)
        return labels, text.strip()

    def reg(self, tok):
        t = tok.strip().lower()
        if t not in REGS:
            raise AsmError(f"unknown register '{tok}'")
        return REGS[t]

    def mem_operand(self, tok):
        m = re.match(r"^(.*)\(\s*([\w]+)\s*\)$", tok.strip())
        if not m:
            raise AsmError(f"bad memory operand '{tok}'")
        off = m.group(1).strip() or "0"
        return off, self.reg(m.group(2))

    def val(self, expr, final):
        try:
            return evaluate(expr, self.symbols)
        except Unresolved as e:
            if final:
                raise AsmError(f"undefined symbol '{e}'")
            return None

    # size (in bytes) of a statement in pass 1
    def stmt_size(self, mn, ops, sec_off):
        if mn in (".word",):
            return 4 * len(ops)
        if mn in (".half", ".short"):
            return 2 * len(ops)
        if mn == ".byte":
            return len(ops)
        if mn in (".space", ".zero", ".skip"):
            return self.val(ops[0], True)
        if mn == ".align":
            a = 1 << self.val(ops[0], True)
            return (-sec_off) % a
        if mn == "li":
            v = self.val(ops[1], False)
            if v is None:
                return 8
            return 4 if -2048 <= s32(v) <= 2047 or lo12(v) == 0 else 8
        if mn in ("la", "call"):
            return 8 if mn == "la" else 4
        return 4

    # ---------------- encode one instruction / pseudo ----------------
    def encode(self, mn, ops, pc, size):
        V = lambda e: self.val(e, True)
        R = self.reg
        n = len(ops)

        def need(k):
            if n != k:
                raise AsmError(f"'{mn}' expects {k} operands, got {n}")

        if mn in R_OPS:
            need(3)
            f7, f3 = R_OPS[mn]
            return [enc_r(f7, R(ops[2]), R(ops[1]), f3, R(ops[0]), 0x33)]
        if mn in I_OPS:
            need(3)
            return [enc_i(V(ops[2]), R(ops[1]), I_OPS[mn], R(ops[0]), 0x13)]
        if mn in SH_OPS:
            need(3)
            f7, f3 = SH_OPS[mn]
            sh = V(ops[2])
            chk(0 <= sh <= 31, f"shift amount {sh} out of range")
            return [enc_r(f7, sh, R(ops[1]), f3, R(ops[0]), 0x13)]
        if mn in LD_OPS:
            need(2)
            off, rs1 = self.mem_operand(ops[1])
            return [enc_i(V(off), rs1, LD_OPS[mn], R(ops[0]), 0x03)]
        if mn in ST_OPS:
            need(2)
            off, rs1 = self.mem_operand(ops[1])
            return [enc_s(V(off), R(ops[0]), rs1, ST_OPS[mn], 0x23)]
        if mn in BR_OPS:
            need(3)
            return [enc_b(V(ops[2]) - pc, R(ops[1]), R(ops[0]), BR_OPS[mn])]
        if mn == "lui":
            need(2)
            return [enc_u(V(ops[1]), R(ops[0]), 0x37)]
        if mn == "auipc":
            need(2)
            return [enc_u(V(ops[1]), R(ops[0]), 0x17)]
        if mn == "jal":
            if n == 1:
                return [enc_j(V(ops[0]) - pc, 1)]
            need(2)
            return [enc_j(V(ops[1]) - pc, R(ops[0]))]
        if mn == "jalr":
            if n == 1:
                return [enc_i(0, R(ops[0]), 0, 1, 0x67)]
            if n == 2:
                off, rs1 = self.mem_operand(ops[1])
                return [enc_i(V(off), rs1, 0, R(ops[0]), 0x67)]
            need(3)
            return [enc_i(V(ops[2]), R(ops[1]), 0, R(ops[0]), 0x67)]
        if mn == "fence":
            return [0x0FF0000F]
        if mn == "ecall":
            return [0x00000073]
        if mn == "ebreak":
            return [0x00100073]

        # ---------------- pseudo-instructions ----------------
        if mn == "nop":
            return [enc_i(0, 0, 0, 0, 0x13)]
        if mn == "li":
            need(2)
            rd, v = R(ops[0]), s32(V(ops[1]))
            if size == 4:
                if -2048 <= v <= 2047:
                    return [enc_i(v, 0, 0, rd, 0x13)]
                return [enc_u(hi20(v), rd, 0x37)]
            return [enc_u(hi20(v), rd, 0x37), enc_i(lo12(v), rd, 0, rd, 0x13)]
        if mn == "la":
            need(2)
            rd, v = R(ops[0]), V(ops[1])
            return [enc_u(hi20(v), rd, 0x37), enc_i(lo12(v), rd, 0, rd, 0x13)]
        if mn == "mv":
            need(2)
            return [enc_i(0, R(ops[1]), 0, R(ops[0]), 0x13)]
        if mn == "not":
            need(2)
            return [enc_i(-1, R(ops[1]), 4, R(ops[0]), 0x13)]
        if mn == "neg":
            need(2)
            return [enc_r(0x20, R(ops[1]), 0, 0, R(ops[0]), 0x33)]
        if mn == "seqz":
            need(2)
            return [enc_i(1, R(ops[1]), 3, R(ops[0]), 0x13)]
        if mn == "snez":
            need(2)
            return [enc_r(0, R(ops[1]), 0, 3, R(ops[0]), 0x33)]
        if mn == "sltz":
            need(2)
            return [enc_r(0, 0, R(ops[1]), 2, R(ops[0]), 0x33)]
        if mn == "sgtz":
            need(2)
            return [enc_r(0, R(ops[1]), 0, 2, R(ops[0]), 0x33)]
        z = {"beqz": ("beq", False), "bnez": ("bne", False), "bgez": ("bge", False),
             "bltz": ("blt", False), "blez": ("bge", True), "bgtz": ("blt", True)}
        if mn in z:
            need(2)
            base, swap = z[mn]
            rs = R(ops[0])
            a, b = (0, rs) if swap else (rs, 0)
            return [enc_b(V(ops[1]) - pc, b, a, BR_OPS[base])]
        sw = {"bgt": "blt", "ble": "bge", "bgtu": "bltu", "bleu": "bgeu"}
        if mn in sw:
            need(3)
            return [enc_b(V(ops[2]) - pc, R(ops[0]), R(ops[1]), BR_OPS[sw[mn]])]
        if mn == "j":
            need(1)
            return [enc_j(V(ops[0]) - pc, 0)]
        if mn == "jr":
            need(1)
            return [enc_i(0, R(ops[0]), 0, 0, 0x67)]
        if mn == "ret":
            return [enc_i(0, 1, 0, 0, 0x67)]
        if mn == "call":
            need(1)
            return [enc_j(V(ops[0]) - pc, 1)]
        raise AsmError(f"unknown mnemonic '{mn}'")

    # ---------------- driver ----------------
    def assemble(self, path):
        stmts = self.expand(self.load(path))

        # pass 1: symbols + sizes
        sec = "text"
        lc = {"text": TEXT_BASE, "data": DATA_BASE}
        plan = []  # (loc, sec, addr, mnemonic, ops, size, src)
        for loc, text in stmts:
            labels, rest = self.split_labels(text)
            for lb in labels:
                if lb in self.symbols:
                    raise AsmError(f"{loc[0]}:{loc[1]}: duplicate label '{lb}'")
                self.symbols[lb] = lc[sec]
            if not rest:
                continue
            parts = rest.split(None, 1)
            mn = parts[0].lower()
            ops = split_operands(parts[1]) if len(parts) > 1 else []
            try:
                if mn in (".text",):
                    sec = "text"
                    continue
                if mn in (".data", ".rodata", ".bss"):
                    sec = "data"
                    continue
                if mn == ".section":
                    sec = "data" if any(k in ops[0] for k in ("data", "bss")) else "text"
                    continue
                if mn in (".globl", ".global", ".type", ".size", ".option", ".file"):
                    continue
                if mn in (".equ", ".set"):
                    self.symbols[ops[0]] = self.val(ops[1], True)
                    continue
                off = lc[sec] - (TEXT_BASE if sec == "text" else DATA_BASE)
                size = self.stmt_size(mn, ops, off)
            except AsmError as e:
                raise AsmError(f"{loc[0]}:{loc[1]}: {e}") from None
            plan.append((loc, sec, lc[sec], mn, ops, size, text))
            lc[sec] += size

        # pass 2: encode
        text_img = bytearray(IMEM_BYTES)
        data_img = bytearray(DMEM_BYTES)
        listing = []
        text_end, data_end = 0, 0
        for loc, sec, addr, mn, ops, size, src in plan:
            try:
                if mn.startswith("."):
                    blob = bytearray()
                    if mn == ".word":
                        for o in ops:
                            blob += u32(self.val(o, True)).to_bytes(4, "little")
                    elif mn in (".half", ".short"):
                        for o in ops:
                            blob += (self.val(o, True) & 0xFFFF).to_bytes(2, "little")
                    elif mn == ".byte":
                        for o in ops:
                            blob += bytes([self.val(o, True) & 0xFF])
                    elif mn in (".space", ".zero", ".skip", ".align"):
                        blob += bytes(size)
                    else:
                        raise AsmError(f"unknown directive '{mn}'")
                    words = None
                else:
                    words = self.encode(mn, ops, addr, size)
                    if 4 * len(words) != size:
                        raise AsmError("internal size mismatch")
                    blob = b"".join(w.to_bytes(4, "little") for w in words)
            except AsmError as e:
                raise AsmError(f"{loc[0]}:{loc[1]}: {e}  [{src}]") from None

            img, base, cap = (text_img, TEXT_BASE, IMEM_BYTES) if sec == "text" else (data_img, DATA_BASE, DMEM_BYTES)
            off = addr - base
            if off + len(blob) > cap:
                raise AsmError(f"{loc[0]}:{loc[1]}: {sec} section overflow")
            img[off:off + len(blob)] = blob
            if sec == "text":
                text_end = max(text_end, off + len(blob))
            else:
                data_end = max(data_end, off + len(blob))
            if words is not None:
                for k, w in enumerate(words):
                    listing.append(f"{addr + 4 * k:08x}: {w:08x}    {src if k == 0 else '  (cont.)'}")
            elif blob:
                listing.append(f"{addr:08x}: <{len(blob)} data bytes>    {src}")

        return text_img[:max(4, (text_end + 3) & ~3)], data_img[:(data_end + 3) & ~3], listing


def write_hex(path, img):
    with open(path, "w") as f:
        for i in range(0, len(img), 4):
            f.write(f"{int.from_bytes(img[i:i + 4], 'little'):08x}\n")


def read_hex(path):
    words = []
    with open(path) as f:
        for line in f:
            line = line.split("//")[0].strip()
            if line:
                words.append(int(line, 16))
    return words


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("src")
    ap.add_argument("-o", "--out", required=True, help="output prefix (e.g. build/sw/t01)")
    a = ap.parse_args()
    asm = Assembler()
    try:
        text, data, listing = asm.assemble(a.src)
    except AsmError as e:
        print(f"rvasm: error: {e}", file=sys.stderr)
        sys.exit(1)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    write_hex(a.out + ".imem.hex", text)
    write_hex(a.out + ".dmem.hex", data if data else bytes(4))
    with open(a.out + ".lst", "w") as f:
        f.write("\n".join(listing) + "\n\n; symbols\n")
        for k, v in sorted(asm.symbols.items(), key=lambda t: t[1]):
            f.write(f"; {v:08x} {k}\n")
    print(f"rvasm: {a.src} -> {len(text) // 4} text words, {len(data) // 4} data words")


if __name__ == "__main__":
    main()
