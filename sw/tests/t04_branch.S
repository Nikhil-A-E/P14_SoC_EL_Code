# t04_branch - all 6 conditional branches: taken / not-taken, signed vs
# unsigned boundaries, forward and backward targets, no fall-through on taken
.include "../common.inc"
.text
_start:
    # ---------------- BEQ ----------------
    TEST_BR_TAKEN     2, beq,  0, 0
    TEST_BR_TAKEN     3, beq,  1, 1
    TEST_BR_TAKEN     4, beq, -1, -1
    TEST_BR_NOTTAKEN  5, beq,  0, 1
    TEST_BR_NOTTAKEN  6, beq,  1, 0
    TEST_BR_NOTTAKEN  7, beq, -1, 1
    # ---------------- BNE ----------------
    TEST_BR_TAKEN     8, bne,  0, 1
    TEST_BR_TAKEN     9, bne,  1, 0
    TEST_BR_TAKEN    10, bne, -1, 1
    TEST_BR_NOTTAKEN 11, bne,  0, 0
    TEST_BR_NOTTAKEN 12, bne,  1, 1
    TEST_BR_NOTTAKEN 13, bne, -1, -1
    # ---------------- BLT (signed) ----------------
    TEST_BR_TAKEN    14, blt,  0, 1
    TEST_BR_TAKEN    15, blt, -1, 1
    TEST_BR_TAKEN    16, blt, -2, -1
    TEST_BR_TAKEN    17, blt, 0x80000000, 0x7FFFFFFF
    TEST_BR_NOTTAKEN 18, blt,  1, 0
    TEST_BR_NOTTAKEN 19, blt,  1, -1
    TEST_BR_NOTTAKEN 20, blt, -1, -2
    TEST_BR_NOTTAKEN 21, blt,  1, 1
    TEST_BR_NOTTAKEN 22, blt, 0x7FFFFFFF, 0x80000000
    # ---------------- BGE (signed) ----------------
    TEST_BR_TAKEN    23, bge,  0, 0
    TEST_BR_TAKEN    24, bge,  1, 1
    TEST_BR_TAKEN    25, bge, -1, -1
    TEST_BR_TAKEN    26, bge,  1, 0
    TEST_BR_TAKEN    27, bge,  1, -2
    TEST_BR_TAKEN    28, bge, -1, -2
    TEST_BR_TAKEN    29, bge, 0x7FFFFFFF, 0x80000000
    TEST_BR_NOTTAKEN 30, bge,  0, 1
    TEST_BR_NOTTAKEN 31, bge, -1, 1
    TEST_BR_NOTTAKEN 32, bge, -2, -1
    TEST_BR_NOTTAKEN 33, bge, 0x80000000, 0x7FFFFFFF
    # ---------------- BLTU (unsigned) ----------------
    TEST_BR_TAKEN    34, bltu, 0x00000000, 0x00000001
    TEST_BR_TAKEN    35, bltu, 0xFFFFFFFE, 0xFFFFFFFF
    TEST_BR_TAKEN    36, bltu, 0x00000000, 0xFFFFFFFF
    TEST_BR_TAKEN    37, bltu, 0x7FFFFFFF, 0x80000000
    TEST_BR_NOTTAKEN 38, bltu, 0x00000001, 0x00000000
    TEST_BR_NOTTAKEN 39, bltu, 0xFFFFFFFF, 0xFFFFFFFE
    TEST_BR_NOTTAKEN 40, bltu, 0xFFFFFFFF, 0x00000000
    TEST_BR_NOTTAKEN 41, bltu, 0x80000000, 0x7FFFFFFF
    TEST_BR_NOTTAKEN 42, bltu, 5, 5
    # ---------------- BGEU (unsigned) ----------------
    TEST_BR_TAKEN    43, bgeu, 0x00000000, 0x00000000
    TEST_BR_TAKEN    44, bgeu, 0x00000001, 0x00000001
    TEST_BR_TAKEN    45, bgeu, 0xFFFFFFFF, 0xFFFFFFFF
    TEST_BR_TAKEN    46, bgeu, 0x00000001, 0x00000000
    TEST_BR_TAKEN    47, bgeu, 0xFFFFFFFF, 0xFFFFFFFE
    TEST_BR_TAKEN    48, bgeu, 0xFFFFFFFF, 0x00000000
    TEST_BR_TAKEN    49, bgeu, 0x80000000, 0x7FFFFFFF
    TEST_BR_NOTTAKEN 50, bgeu, 0x00000000, 0x00000001
    TEST_BR_NOTTAKEN 51, bgeu, 0xFFFFFFFE, 0xFFFFFFFF
    TEST_BR_NOTTAKEN 52, bgeu, 0x00000000, 0xFFFFFFFF
    TEST_BR_NOTTAKEN 53, bgeu, 0x7FFFFFFF, 0x80000000

    # ---------------- taken branch must skip the following instructions ----
    li   gp, 54
    li   a4, 0
    beq  x0, x0, skip1
    addi a4, a4, 1
    addi a4, a4, 2
skip1:
    addi a4, a4, 4
    li   t2, 4
    bne  a4, t2, fail

    # ---------------- backward branch loop: sum 1..10 = 55 ----------------
    li   gp, 55
    li   a1, 10
    li   a4, 0
loop1:
    add  a4, a4, a1
    addi a1, a1, -1
    bnez a1, loop1
    li   t2, 55
    bne  a4, t2, fail

    # ---------------- unsigned loop counter crossing zero ----------------
    li   gp, 56
    li   a1, -3              # 0xFFFFFFFD
    li   a2, 0
    li   a4, 0
loop2:
    addi a4, a4, 1
    addi a1, a1, 1
    bltu a2, a1, loop2       # 0 <u a1  -> loop until a1 wraps to 0
    li   t2, 3
    bne  a4, t2, fail

    # ---------------- long forward branch (> 1 KB) ----------------
    li   gp, 57
    beq  x0, x0, far_target
    j    fail
    .space 1200
far_target:
    j    pass

    TEST_EPILOGUE
