#!/usr/bin/env python3
"""
rviss.py - golden instruction-set simulator (reference model) for SCRV.

Written from the RISC-V unprivileged spec semantics, NOT from the RTL, so that
it can act as an independent oracle.  It also models SCRV's system-level
conventions bit-exactly:

  * memory map (IMEM wrap-around, DMEM @0x0001_0000, TOHOST @0xFFFF_FFF0)
  * halt-on-illegal / halt-on-misaligned, ECALL/EBREAK = clean halt
  * the self-check monitor (MISR signature, coverage bitmap, instret) and its
    memory-mapped registers at 0xFFFF_FF00

It produces the same commit trace and final-state dump format as tb_soc.sv.
"""
import argparse

MASK = 0xFFFF_FFFF
IMEM_WORDS = 1024
DMEM_BYTES = 4096
DMEM_BASE = 0x0001_0000
MON_BASE = 0xFFFF_FF00
TOHOST = 0xFFFF_FFF0
NUM_INSTR = 40
MON_ID_VALUE = 0x5343_5256

HALT_NONE, HALT_ENV, HALT_ILLEGAL, HALT_MISALIGN = 0, 1, 2, 3
HALT_NAMES = {0: "NONE", 1: "ENV", 2: "ILLEGAL", 3: "MISALIGN"}

NAMES = ["lui", "auipc", "jal", "jalr", "beq", "bne", "blt", "bge", "bltu", "bgeu",
         "lb", "lh", "lw", "lbu", "lhu", "sb", "sh", "sw",
         "addi", "slti", "sltiu", "xori", "ori", "andi", "slli", "srli", "srai",
         "add", "sub", "sll", "slt", "sltu", "xor", "srl", "sra", "or", "and",
         "fence", "ecall", "ebreak"]
ID = {n: i for i, n in enumerate(NAMES)}


def sx(v, bits):
    v &= (1 << bits) - 1
    return v - (1 << bits) if v >> (bits - 1) else v


def signed(v):
    return sx(v, 32)


def rotl(v, n):
    return ((v << n) | (v >> (32 - n))) & MASK


class Commit:
    __slots__ = ("pc", "instr", "rd_we", "rd", "rd_wdata", "mem_re", "mem_we",
                 "mem_addr", "mem_wstrb", "mem_wdata", "next_pc", "id")

    def __init__(self, **kw):
        for k in self.__slots__:
            setattr(self, k, kw.get(k, 0))

    def key(self):
        """Fields that must match between RTL and ISS."""
        return (self.pc, self.instr, self.rd_we, self.rd if self.rd_we else 0,
                self.rd_wdata if self.rd_we else 0, self.mem_re, self.mem_we,
                self.mem_addr, self.mem_wstrb, self.mem_wdata, self.next_pc, self.id)

    def fmt(self):
        return (f"C {self.pc:08x} {self.instr:08x} {self.rd_we:d} {self.rd:02d} "
                f"{self.rd_wdata if self.rd_we else 0:08x} {self.mem_re:d} {self.mem_we:d} "
                f"{self.mem_addr:08x} {self.mem_wstrb:x} {self.mem_wdata:08x} "
                f"{self.next_pc:08x} {self.id:02d}")


class ISS:
    def __init__(self, imem_words, dmem_words=(), mon_en=True):
        self.imem = (list(imem_words) + [0] * IMEM_WORDS)[:IMEM_WORDS]
        self.dmem = bytearray(DMEM_BYTES)
        for i, w in enumerate(list(dmem_words)[:DMEM_BYTES // 4]):
            self.dmem[4 * i:4 * i + 4] = (w & MASK).to_bytes(4, "little")
        self.mon_en = mon_en
        self.x = [0] * 32
        self.pc = 0
        self.halted = False
        self.cause = HALT_NONE
        self.sig = 0
        self.instret = 0
        self.cov = 0
        self.tohost = None

    # ---------------- memory system ----------------
    @staticmethod
    def in_dmem(addr):
        return (addr >> 16) == 0x0001 and ((addr >> 12) & 0xF) == 0

    def in_mon(self, addr):
        return self.mon_en and (addr >> 5) == (MON_BASE >> 5)

    def mon_read(self, sel):
        if sel == 0:
            return self.sig
        if sel == 1:
            return self.instret
        if sel == 2:
            return self.cov & MASK
        if sel == 3:
            return self.cov >> 32
        if sel == 4:
            return (NUM_INSTR << 16) | bin(self.cov).count("1")
        if sel == 5:
            return MON_ID_VALUE
        return 0

    def bus_read_word(self, addr):
        """Word containing `addr` (the bus is word-wide)."""
        if self.in_mon(addr):
            return self.mon_read((addr >> 2) & 7)
        if self.in_dmem(addr):
            o = addr & 0xFFC
            return int.from_bytes(self.dmem[o:o + 4], "little")
        return 0

    # ---------------- one instruction ----------------
    def step(self):
        """Execute one instruction. Returns a Commit, or None on a halting fault."""
        if self.halted:
            return None
        pc = self.pc
        ins = self.imem[(pc >> 2) % IMEM_WORDS]
        op = ins & 0x7F
        rd = (ins >> 7) & 0x1F
        f3 = (ins >> 12) & 0x7
        rs1 = (ins >> 15) & 0x1F
        rs2 = (ins >> 20) & 0x1F
        f7 = ins >> 25
        a = self.x[rs1]
        b = self.x[rs2]
        imm_i = sx(ins >> 20, 12)
        imm_s = sx(((ins >> 25) << 5) | ((ins >> 7) & 0x1F), 12)
        imm_b = sx((((ins >> 31) & 1) << 12) | (((ins >> 7) & 1) << 11) |
                   (((ins >> 25) & 0x3F) << 5) | (((ins >> 8) & 0xF) << 1), 13)
        imm_u = ins & 0xFFFFF000
        imm_j = sx((((ins >> 31) & 1) << 20) | (((ins >> 12) & 0xFF) << 12) |
                   (((ins >> 20) & 1) << 11) | (((ins >> 21) & 0x3FF) << 1), 21)

        name = None
        wb = None          # value written to rd (if any)
        next_pc = (pc + 4) & MASK
        mem_re = mem_we = 0
        mem_addr = mem_wstrb = mem_wdata = 0
        st_val = None
        sig_wr = None

        def fault(cause):
            self.halted = True
            self.cause = cause
            return None

        if op == 0x37:
            name, wb = "lui", imm_u
        elif op == 0x17:
            name, wb = "auipc", (pc + imm_u) & MASK
        elif op == 0x6F:
            name, wb = "jal", (pc + 4) & MASK
            next_pc = (pc + imm_j) & MASK
        elif op == 0x67:
            if f3 != 0:
                return fault(HALT_ILLEGAL)
            name, wb = "jalr", (pc + 4) & MASK
            next_pc = (a + imm_i) & MASK & ~1
        elif op == 0x63:
            bmap = {0: "beq", 1: "bne", 4: "blt", 5: "bge", 6: "bltu", 7: "bgeu"}
            if f3 not in bmap:
                return fault(HALT_ILLEGAL)
            name = bmap[f3]
            taken = {"beq": a == b, "bne": a != b,
                     "blt": signed(a) < signed(b), "bge": signed(a) >= signed(b),
                     "bltu": a < b, "bgeu": a >= b}[name]
            if taken:
                next_pc = (pc + imm_b) & MASK
        elif op == 0x03:
            lmap = {0: "lb", 1: "lh", 2: "lw", 4: "lbu", 5: "lhu"}
            if f3 not in lmap:
                return fault(HALT_ILLEGAL)
            name = lmap[f3]
            addr = (a + imm_i) & MASK
            size = {"lb": 1, "lbu": 1, "lh": 2, "lhu": 2, "lw": 4}[name]
            if addr % size:
                return fault(HALT_MISALIGN)
            word = self.bus_read_word(addr)
            sh = (word >> (8 * (addr & 3))) & ((1 << (8 * size)) - 1)
            wb = sh if name in ("lbu", "lhu", "lw") else sx(sh, 8 * size) & MASK
            mem_re, mem_addr = 1, addr
        elif op == 0x23:
            smap = {0: "sb", 1: "sh", 2: "sw"}
            if f3 not in smap:
                return fault(HALT_ILLEGAL)
            name = smap[f3]
            addr = (a + imm_s) & MASK
            size = {"sb": 1, "sh": 2, "sw": 4}[name]
            if addr % size:
                return fault(HALT_MISALIGN)
            st_val = b & ((1 << (8 * size)) - 1)
            mem_we, mem_addr = 1, addr
            mem_wdata = {1: st_val * 0x01010101, 2: st_val * 0x00010001, 4: st_val}[size] & MASK
            mem_wstrb = (((1 << size) - 1) << (addr & 3)) & 0xF
        elif op == 0x13:
            sh = (ins >> 20) & 0x1F
            if f3 == 0:
                name, wb = "addi", (a + imm_i) & MASK
            elif f3 == 2:
                name, wb = "slti", int(signed(a) < imm_i)
            elif f3 == 3:
                name, wb = "sltiu", int(a < (imm_i & MASK))
            elif f3 == 4:
                name, wb = "xori", (a ^ imm_i) & MASK
            elif f3 == 6:
                name, wb = "ori", (a | imm_i) & MASK
            elif f3 == 7:
                name, wb = "andi", (a & imm_i) & MASK
            elif f3 == 1:
                if f7 != 0:
                    return fault(HALT_ILLEGAL)
                name, wb = "slli", (a << sh) & MASK
            else:  # f3 == 5
                if f7 == 0:
                    name, wb = "srli", a >> sh
                elif f7 == 0x20:
                    name, wb = "srai", (signed(a) >> sh) & MASK
                else:
                    return fault(HALT_ILLEGAL)
        elif op == 0x33:
            s = b & 0x1F
            if f7 == 0:
                name, wb = {
                    0: ("add", (a + b) & MASK), 1: ("sll", (a << s) & MASK),
                    2: ("slt", int(signed(a) < signed(b))), 3: ("sltu", int(a < b)),
                    4: ("xor", a ^ b), 5: ("srl", a >> s), 6: ("or", a | b), 7: ("and", a & b),
                }[f3]
            elif f7 == 0x20 and f3 == 0:
                name, wb = "sub", (a - b) & MASK
            elif f7 == 0x20 and f3 == 5:
                name, wb = "sra", (signed(a) >> s) & MASK
            else:
                return fault(HALT_ILLEGAL)
        elif op == 0x0F:
            if f3 != 0:
                return fault(HALT_ILLEGAL)
            name = "fence"
        elif op == 0x73:
            if ins == 0x00000073:
                name = "ecall"
            elif ins == 0x00100073:
                name = "ebreak"
            else:
                return fault(HALT_ILLEGAL)
        else:
            return fault(HALT_ILLEGAL)

        # misaligned control-flow target (no compressed ISA => must be 4-byte aligned)
        if name in ("jal", "jalr") or (op == 0x63 and next_pc != (pc + 4) & MASK):
            if next_pc & 2:
                return fault(HALT_MISALIGN)

        # ---------------- commit ----------------
        rd_we = int(wb is not None and rd != 0)
        if rd_we:
            self.x[rd] = wb & MASK

        if mem_we:
            if self.in_mon(mem_addr):
                if name == "sw" and ((mem_addr >> 2) & 7) == 0:
                    sig_wr = st_val
            elif self.in_dmem(mem_addr):
                o = mem_addr & 0xFFC
                for k in range(4):
                    if (mem_wstrb >> k) & 1:
                        self.dmem[o + k] = (mem_wdata >> (8 * k)) & 0xFF
            elif mem_addr == TOHOST:
                self.tohost = mem_wdata

        # monitor update (RSU + ICM)
        din = ins ^ rotl(pc, 16)
        if rd_we:
            din ^= wb & MASK
        if mem_we:
            din ^= mem_addr ^ rotl(st_val, 8)
        if self.mon_en:
            if sig_wr is not None:
                self.sig = sig_wr & MASK
            else:
                s = self.sig
                fb = ((s >> 31) ^ (s >> 21) ^ (s >> 1) ^ s) & 1
                self.sig = (((s << 1) & MASK) | fb) ^ din
            self.instret = (self.instret + 1) & MASK
            self.cov |= 1 << ID[name]

        c = Commit(pc=pc, instr=ins, rd_we=rd_we, rd=rd, rd_wdata=(wb or 0) & MASK,
                   mem_re=mem_re, mem_we=mem_we, mem_addr=mem_addr, mem_wstrb=mem_wstrb,
                   mem_wdata=mem_wdata, next_pc=next_pc, id=ID[name])

        if name in ("ecall", "ebreak"):
            self.halted = True
            self.cause = HALT_ENV
        else:
            self.pc = next_pc
        return c

    # ---------------- run to completion ----------------
    def run(self, max_cycles=100000):
        trace = []
        end = "TIMEOUT"
        for _ in range(max_cycles):
            c = self.step()
            if c is None:
                end = "HALT"
                break
            trace.append(c)
            if c.mem_we and c.mem_addr == TOHOST:
                end = "TOHOST"
                break
            if self.halted:
                end = "HALT"
                break
        return trace, end

    def state(self, end):
        """Final state in the same textual format as tb_soc.sv."""
        st = {
            "end": end,
            "tohost": self.tohost if self.tohost is not None else 0,
            "halt_cause": self.cause,
            "sig": self.sig if self.mon_en else 0,
            "instret": self.instret if self.mon_en else 0,
            "cov": self.cov if self.mon_en else 0,
            "regs": list(self.x),
            "mem": {DMEM_BASE + i: int.from_bytes(self.dmem[i:i + 4], "little")
                    for i in range(0, DMEM_BYTES, 4)
                    if int.from_bytes(self.dmem[i:i + 4], "little")},
        }
        return st


def main():
    import rvasm
    ap = argparse.ArgumentParser(description="SCRV golden ISS")
    ap.add_argument("imem")
    ap.add_argument("dmem", nargs="?")
    ap.add_argument("--max", type=int, default=100000)
    ap.add_argument("--no-mon", action="store_true")
    ap.add_argument("--trace", action="store_true")
    a = ap.parse_args()
    iss = ISS(rvasm.read_hex(a.imem), rvasm.read_hex(a.dmem) if a.dmem else (), mon_en=not a.no_mon)
    trace, end = iss.run(a.max)
    if a.trace:
        for c in trace:
            print(c.fmt(), " ", NAMES[c.id])
    st = iss.state(end)
    print(f"end={end} tohost={st['tohost']:08x} halt={HALT_NAMES[st['halt_cause']]} "
          f"instret={len(trace)} sig={st['sig']:08x} cov={bin(st['cov']).count('1')}/{NUM_INSTR}")


if __name__ == "__main__":
    main()
