# t06_load - LB / LH / LW / LBU / LHU: every byte lane, sign/zero extension,
# positive and negative offsets, load into x0, load-use dependency
.include "../common.inc"
.data
tdat:
    .word 0x00FF00FF      # bytes: FF 00 FF 00
    .word 0xFF00FF00      # bytes: 00 FF 00 FF
    .word 0x0FF00FF0      # bytes: F0 0F F0 0F
    .word 0xF00FF00F      # bytes: 0F F0 0F F0
.text
_start:
    # ---------------- LB ----------------
    TEST_LD  2, lb, 0xFFFFFFFF,  0, tdat
    TEST_LD  3, lb, 0x00000000,  1, tdat
    TEST_LD  4, lb, 0xFFFFFFFF,  2, tdat
    TEST_LD  5, lb, 0x00000000,  3, tdat
    TEST_LD  6, lb, 0xFFFFFFFF,  5, tdat
    TEST_LD  7, lb, 0xFFFFFFF0,  8, tdat
    TEST_LD  8, lb, 0x0000000F,  9, tdat
    TEST_LD  9, lb, 0xFFFFFFF0, 15, tdat
    # ---------------- LBU ----------------
    TEST_LD 10, lbu, 0x000000FF,  0, tdat
    TEST_LD 11, lbu, 0x00000000,  1, tdat
    TEST_LD 12, lbu, 0x000000F0,  8, tdat
    TEST_LD 13, lbu, 0x0000000F, 12, tdat
    TEST_LD 14, lbu, 0x000000F0, 13, tdat
    # ---------------- LH ----------------
    TEST_LD 15, lh, 0x000000FF,  0, tdat
    TEST_LD 16, lh, 0x000000FF,  2, tdat
    TEST_LD 17, lh, 0xFFFFFF00,  4, tdat
    TEST_LD 18, lh, 0xFFFFFF00,  6, tdat
    TEST_LD 19, lh, 0x00000FF0,  8, tdat
    TEST_LD 20, lh, 0x00000FF0, 10, tdat
    TEST_LD 21, lh, 0xFFFFF00F, 12, tdat
    TEST_LD 22, lh, 0xFFFFF00F, 14, tdat
    # ---------------- LHU ----------------
    TEST_LD 23, lhu, 0x000000FF,  0, tdat
    TEST_LD 24, lhu, 0x0000FF00,  4, tdat
    TEST_LD 25, lhu, 0x0000F00F, 12, tdat
    TEST_LD 26, lhu, 0x0000F00F, 14, tdat
    # ---------------- LW ----------------
    TEST_LD 27, lw, 0x00FF00FF,  0, tdat
    TEST_LD 28, lw, 0xFF00FF00,  4, tdat
    TEST_LD 29, lw, 0x0FF00FF0,  8, tdat
    TEST_LD 30, lw, 0xF00FF00F, 12, tdat
    # ---------------- negative offsets ----------------
    TEST_LD 31, lw,  0x00FF00FF, -12, tdat+12
    TEST_LD 32, lw,  0x0FF00FF0,  -4, tdat+12
    TEST_LD 33, lb,  0x0000000F,  -1, tdat+12
    TEST_LD 34, lhu, 0x00000FF0,  -2, tdat+12
    # ---------------- load into x0 is discarded ----------------
    li   gp, 35
    la   a1, tdat
    lw   x0, 4(a1)
    bnez x0, fail
    # ---------------- load-use back-to-back ----------------
    li   gp, 36
    la   a1, tdat
    lw   a2, 0(a1)
    add  a4, a2, a2
    li   t2, 0x01FE01FE
    bne  a4, t2, fail
    # ---------------- pointer chasing (load result used as base) --------
    li   gp, 37
    la   a1, ptr0
    lw   a1, 0(a1)
    lw   a1, 0(a1)
    lw   a4, 0(a1)
    li   t2, 0x600DF00D
    bne  a4, t2, fail

    j    pass
    TEST_EPILOGUE

.data
ptr0: .word ptr1
ptr1: .word ptr2
ptr2: .word 0x600DF00D
