# t08_misc - x0 hard-wiring, FENCE as NOP, all 31 GPRs, RAW chains,
# li/la pseudo-instruction extremes
.include "../common.inc"
.text
_start:
    # ---------------- x0 can never be written ----------------
    li   gp, 2
    addi x0, x0, 5
    lui  x0, 0xABCDE
    add  x0, gp, gp
    jal  x0, x0_ok
x0_ok:
    bnez x0, fail
    add  a4, x0, x0
    bnez a4, fail

    # ---------------- FENCE behaves as a NOP ----------------
    li   gp, 3
    li   a4, 7
    fence
    fence
    addi a4, a4, 1
    li   t2, 8
    bne  a4, t2, fail

    # ---------------- every GPR holds its own value ----------------
    li   gp, 4
    li   x1, 0x01010101
    li   x2, 0x02020202
    li   x4, 0x04040404
    li   x5, 0x05050505
    li   x6, 0x06060606
    li   x7, 0x07070707
    li   x8, 0x08080808
    li   x9, 0x09090909
    li   x10, 0x0A0A0A0A
    li   x11, 0x0B0B0B0B
    li   x12, 0x0C0C0C0C
    li   x13, 0x0D0D0D0D
    li   x14, 0x0E0E0E0E
    li   x15, 0x0F0F0F0F
    li   x16, 0x10101010
    li   x17, 0x11111111
    li   x18, 0x12121212
    li   x19, 0x13131313
    li   x20, 0x14141414
    li   x21, 0x15151515
    li   x22, 0x16161616
    li   x23, 0x17171717
    li   x24, 0x18181818
    li   x25, 0x19191919
    li   x26, 0x1A1A1A1A
    li   x27, 0x1B1B1B1B
    li   x28, 0x1C1C1C1C
    li   x29, 0x1D1D1D1D
    li   x30, 0x1E1E1E1E
    li   x31, 0x1F1F1F1F
    # sum all of them: expected sum of k*0x01010101 for k in {1,2,4..31} = (496-3) * 0x01010101
    add  x3, x1, x2
    add  x3, x3, x4
    add  x3, x3, x5
    add  x3, x3, x6
    add  x3, x3, x7
    add  x3, x3, x8
    add  x3, x3, x9
    add  x3, x3, x10
    add  x3, x3, x11
    add  x3, x3, x12
    add  x3, x3, x13
    add  x3, x3, x14
    add  x3, x3, x15
    add  x3, x3, x16
    add  x3, x3, x17
    add  x3, x3, x18
    add  x3, x3, x19
    add  x3, x3, x20
    add  x3, x3, x21
    add  x3, x3, x22
    add  x3, x3, x23
    add  x3, x3, x24
    add  x3, x3, x25
    add  x3, x3, x26
    add  x3, x3, x27
    add  x3, x3, x28
    add  x3, x3, x29
    add  x3, x3, x30
    add  x3, x3, x31
    li   t2, 0xEEEEEEED          # 493 * 0x01010101 mod 2^32
    mv   a4, x3
    li   gp, 4
    bne  a4, t2, fail

    # ---------------- long RAW dependency chain: 1 << 10 by doubling ------
    li   gp, 5
    li   a4, 1
    add  a4, a4, a4
    add  a4, a4, a4
    add  a4, a4, a4
    add  a4, a4, a4
    add  a4, a4, a4
    add  a4, a4, a4
    add  a4, a4, a4
    add  a4, a4, a4
    add  a4, a4, a4
    add  a4, a4, a4
    li   t2, 1024
    bne  a4, t2, fail

    # ---------------- li extremes (checked by independent construction) ---
    li   gp, 6
    li   a4, 0x80000000
    li   a1, 1
    slli a1, a1, 31
    bne  a4, a1, fail
    li   gp, 7
    li   a4, 0x7FFFFFFF
    addi a1, a1, -1
    bne  a4, a1, fail
    li   gp, 8
    li   a4, 2048                # needs lui+addi (just above the 12-bit range)
    li   a1, 1
    slli a1, a1, 11
    bne  a4, a1, fail
    li   gp, 9
    li   a4, -2049
    li   a1, -2048
    addi a1, a1, -1
    bne  a4, a1, fail
    li   gp, 10
    li   a4, 0x12345FFF          # lo12 = -1 -> hi20 rounds up
    li   a1, 0x12346000
    addi a1, a1, -1
    bne  a4, a1, fail

    j    pass
    TEST_EPILOGUE
