# t09_monitor - NOVEL FACTOR: software-visible self-check monitor
#   * ID register, read-only behaviour
#   * retired-instruction counter (exact deltas)
#   * coverage bitmap bits switch on exactly when an instruction first retires
#   * hardware popcount register
#   * signature re-seeding and determinism: the same code at the same PC with
#     the same data produces the same signature; different data -> different
.include "../common.inc"
.text
_start:
    li   s0, MON_BASE

    # ---------------- ID ----------------
    li   gp, 2
    lw   a4, MON_ID(s0)
    li   t2, 0x53435256          # "SCRV"
    bne  a4, t2, fail
    li   gp, 3
    lbu  a4, MON_ID(s0)          # byte access to the monitor
    li   t2, 0x56                # 'V'
    bne  a4, t2, fail

    # ---------------- INSTRET deltas ----------------
    li   gp, 4
    lw   a1, MON_INSTRET(s0)
    lw   a2, MON_INSTRET(s0)
    sub  a4, a2, a1
    li   t2, 1
    bne  a4, t2, fail
    li   gp, 5
    lw   a1, MON_INSTRET(s0)
    nop
    nop
    nop
    lw   a2, MON_INSTRET(s0)
    sub  a4, a2, a1
    li   t2, 4
    bne  a4, t2, fail
    li   gp, 6                   # INSTRET is read-only: a store is ignored
    sw   x0, MON_INSTRET(s0)
    lw   a1, MON_INSTRET(s0)
    li   t2, 10
    bltu a1, t2, fail

    # ---------------- coverage bitmap: SRA (id 34 -> COV_HI bit 2) --------
    li   gp, 7
    lw   a1, MON_COV_HI(s0)
    andi a4, a1, 4
    bnez a4, fail                # SRA has not retired yet
    lw   s1, MON_COV_CNT(s0)     # popcount before
    sra  a5, a1, a1              # first SRA ever
    lw   s2, MON_COV_CNT(s0)     # popcount after (LW already counted)
    lw   a1, MON_COV_HI(s0)
    andi a4, a1, 4
    beqz a4, fail                # now the SRA bit must be set
    li   gp, 8
    sub  a4, s2, s1
    li   t2, 1                   # exactly one new instruction class
    bne  a4, t2, fail

    # ---------------- COV_CNT upper half = number of supported instructions -
    li   gp, 9
    lw   a1, MON_COV_CNT(s0)
    srli a4, a1, 16
    li   t2, 40
    bne  a4, t2, fail

    # ---------------- COV_LO bit 12 (LW) must already be set ---------------
    li   gp, 10
    lw   a1, MON_COV_LO(s0)
    srli a4, a1, 12
    andi a4, a4, 1
    beqz a4, fail
    li   gp, 11                  # bit 16 (SH) must still be clear
    srli a4, a1, 16
    andi a4, a4, 1
    bnez a4, fail

    # ---------------- signature re-seed + read-back ----------------
    li   gp, 12
    li   a2, 0x1234ABCD
    sw   a2, MON_SIG(s0)
    lw   a4, MON_SIG(s0)
    bne  a4, a2, fail

    # ---------------- determinism / sensitivity ----------------
    li   gp, 13
    li   a0, 77
    call sig_block
    mv   s3, a0
    li   a0, 77
    call sig_block
    bne  a0, s3, fail            # identical execution -> identical signature
    li   gp, 14
    li   a0, 78
    call sig_block
    beq  a0, s3, fail            # one input bit different -> different signature

    j    pass

# Re-seeds the signature, runs a small fixed workload on a0, returns the
# resulting signature in a0.  Same PC + same data => same signature.
sig_block:
    li   t0, 0xC0FFEE00
    sw   t0, MON_SIG(s0)
    slli t1, a0, 3
    xor  t1, t1, a0
    addi t1, t1, 123
    li   t2, DMEM_BASE
    sw   t1, 0(t2)               # a store is folded in as well
    lw   a0, MON_SIG(s0)
    ret

    TEST_EPILOGUE
