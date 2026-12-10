# t05_jal_jalr - unconditional jumps, link values, JALR LSB clearing, rd==rs1
.include "../common.inc"
.text
_start:
    # ---------------- JAL link value ----------------
    li   gp, 2
    li   ra, 0
jal1:
    jal  ra, jal1_tgt
    j    fail
jal1_tgt:
    la   t2, jal1
    addi t2, t2, 4
    bne  ra, t2, fail

    # ---------------- JAL with rd = x0 (plain jump) ----------------
    li   gp, 3
    j    jal2_tgt
    j    fail
jal2_tgt:
    bnez x0, fail

    # ---------------- JAL backward ----------------
    li   gp, 4
    li   a4, 0
    j    jal3_fwd
jal3_back:
    addi a4, a4, 1
    j    jal3_done
jal3_fwd:
    j    jal3_back
jal3_done:
    li   t2, 1
    bne  a4, t2, fail

    # ---------------- JALR basic ----------------
    li   gp, 5
    la   t0, jalr1_tgt
jalr1:
    jalr ra, 0(t0)
    j    fail
jalr1_tgt:
    la   t2, jalr1
    addi t2, t2, 4
    bne  ra, t2, fail

    # ---------------- JALR with positive / negative offset ----------------
    li   gp, 6
    la   t0, jalr2_tgt - 16
    jalr ra, 16(t0)
    j    fail
jalr2_tgt:
    li   gp, 7
    la   t0, jalr3_tgt + 8
    jalr x0, -8(t0)
    j    fail
jalr3_tgt:

    # ---------------- JALR clears bit 0 of the target ----------------
    li   gp, 8
    la   t0, jalr4_tgt
    addi t0, t0, 1
    jalr x0, 0(t0)
    j    fail
jalr4_tgt:

    # ---------------- JALR with rd == rs1 (old rs1 used as base) ----------
    li   gp, 9
    la   ra, jalr5_tgt
jalr5:
    jalr ra, 0(ra)
    j    fail
jalr5_tgt:
    la   t2, jalr5
    addi t2, t2, 4
    bne  ra, t2, fail

    # ---------------- call / ret subroutine ----------------
    li   gp, 10
    li   a0, 1234
    li   a1, 4321
    call add_fn
    li   t2, 5555
    bne  a0, t2, fail

    # ---------------- nested calls (link saved in s1) ----------------
    li   gp, 11
    li   a0, 3
    call square_plus_one          # (3*3)+1 = 10
    li   t2, 10
    bne  a0, t2, fail

    j    pass

# a0 = a0 + a1
add_fn:
    add  a0, a0, a1
    ret

# a0 = a0*a0 + 1   (calls add_fn in a loop)
square_plus_one:
    mv   s1, ra
    mv   s2, a0
    mv   a1, a0
    li   a0, 0
sq_loop:
    beqz s2, sq_done
    mv   s3, a1
    call add_fn
    mv   a1, s3
    addi s2, s2, -1
    j    sq_loop
sq_done:
    addi a0, a0, 1
    mv   ra, s1
    ret

    TEST_EPILOGUE
