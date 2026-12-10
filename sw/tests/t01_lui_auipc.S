# t01_lui_auipc - U-type instructions
.include "../common.inc"
.text
_start:
    # ---------------- LUI ----------------
    li   gp, 2
    lui  a4, 0x00000
    bnez a4, fail

    li   gp, 3
    lui  a4, 0xFFFFF
    li   t2, 0xFFFFF000
    bne  a4, t2, fail

    li   gp, 4
    lui  a4, 0x7FFFF
    li   t2, 0x7FFFF000
    bne  a4, t2, fail

    li   gp, 5
    lui  a4, 0x80000
    srai a4, a4, 12
    li   t2, 0xFFF80000
    bne  a4, t2, fail

    li   gp, 6
    lui  a4, 0x12345
    addi a4, a4, 0x678
    li   t2, 0x12345678
    bne  a4, t2, fail

    li   gp, 7
    lui  x0, 0x80000          # write to x0 must be discarded
    bnez x0, fail

    # ---------------- AUIPC ----------------
    li   gp, 8
au1:
    auipc a4, 0
    la   t2, au1
    bne  a4, t2, fail

    li   gp, 9
au2:
    auipc a4, 1               # pc + 0x1000
    la   t2, au2
    li   t1, 0x1000
    add  t2, t2, t1
    bne  a4, t2, fail

    li   gp, 10
au3:
    auipc a4, 0xFFFFF         # pc - 0x1000 (wraps)
    la   t2, au3
    li   t1, -4096
    add  t2, t2, t1
    bne  a4, t2, fail

    li   gp, 11
au4:
    auipc a4, 0x80000         # pc + 0x8000_0000
    la   t2, au4
    li   t1, 0x80000000
    add  t2, t2, t1
    bne  a4, t2, fail

    j    pass
    TEST_EPILOGUE
