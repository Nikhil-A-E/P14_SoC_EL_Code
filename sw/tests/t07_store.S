# t07_store - SB / SH / SW: byte-lane strobes, partial overwrite, negative
# offsets, store of x0, read-after-write
.include "../common.inc"
.data
sdat:
    .space 64
.text
_start:
    # ---------------- simple store / load-back ----------------
    TEST_ST  2, lbu, sb, 0x000000AA, 0x000000AA, 0, sdat
    TEST_ST  3, lb,  sb, 0xFFFFFFA0, 0xFFFFFFA0, 1, sdat
    TEST_ST  4, lhu, sh, 0x0000BEEF, 0x0000BEEF, 4, sdat
    TEST_ST  5, lh,  sh, 0xFFFFA00A, 0xFFFFA00A, 6, sdat
    TEST_ST  6, lw,  sw, 0x12345678, 0x12345678, 8, sdat
    TEST_ST  7, lw,  sw, 0xCAFEBABE, 0xCAFEBABE, 12, sdat
    TEST_ST  8, lbu, sb, 0x00001234, 0x00000034, 3, sdat     # only low byte stored
    TEST_ST  9, lhu, sh, 0x1234DEAD, 0x0000DEAD, 2, sdat     # only low half stored

    # ---------------- assemble a word from 4 byte stores ----------------
    li   gp, 10
    la   a1, sdat
    li   a2, 0x11
    sb   a2, 16(a1)
    li   a2, 0x22
    sb   a2, 17(a1)
    li   a2, 0x33
    sb   a2, 18(a1)
    li   a2, 0x44
    sb   a2, 19(a1)
    lw   a4, 16(a1)
    li   t2, 0x44332211
    bne  a4, t2, fail

    # ---------------- assemble a word from 2 half-word stores ----------------
    li   gp, 11
    li   a2, 0xBEEF
    sh   a2, 20(a1)
    li   a2, 0xDEAD
    sh   a2, 22(a1)
    lw   a4, 20(a1)
    li   t2, 0xDEADBEEF
    bne  a4, t2, fail

    # ---------------- byte strobes must not disturb neighbours ------------
    li   gp, 12
    li   a2, -1
    sw   a2, 24(a1)
    sb   x0, 25(a1)
    lw   a4, 24(a1)
    li   t2, 0xFFFF00FF
    bne  a4, t2, fail
    li   gp, 13
    sh   x0, 26(a1)
    lw   a4, 24(a1)
    li   t2, 0x000000FF
    bne  a4, t2, fail

    # ---------------- negative offset ----------------
    li   gp, 14
    addi a3, a1, 32
    li   a2, 0x0BADC0DE
    sw   a2, -4(a3)
    lw   a4, 28(a1)
    bne  a4, a2, fail

    # ---------------- store x0 ----------------
    li   gp, 15
    sw   x0, 8(a1)
    lw   a4, 8(a1)
    bnez a4, fail

    # ---------------- store, load, store chain ----------------
    li   gp, 16
    li   a2, 0x00000F0F
    sw   a2, 32(a1)
    lw   a3, 32(a1)
    slli a3, a3, 4
    sw   a3, 36(a1)
    lw   a4, 36(a1)
    li   t2, 0x0000F0F0
    bne  a4, t2, fail

    # ---------------- top of DMEM (last word, 0x0001_0FFC) ----------------
    li   gp, 17
    li   a3, 0x00010FFC
    li   a2, 0x5A5AA5A5
    sw   a2, 0(a3)
    lw   a4, 0(a3)
    bne  a4, a2, fail
    lbu  a4, 3(a3)
    li   t2, 0x5A
    bne  a4, t2, fail

    j    pass
    TEST_EPILOGUE
