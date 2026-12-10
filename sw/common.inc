# ============================================================================
# common.inc - shared definitions and self-checking macros for SCRV tests
# ----------------------------------------------------------------------------
# Convention (same as riscv-tests):
#   gp (x3)  holds the current sub-test number
#   on success the program stores 1 to TOHOST
#   on failure it stores (gp << 1) | 1 to TOHOST
# t5/t6 (x30/x31) are reserved for the pass/fail epilogue.
# ============================================================================
.equ TOHOST,    0xFFFFFFF0
.equ MON_BASE,  0xFFFFFF00
.equ DMEM_BASE, 0x00010000

# monitor register offsets
.equ MON_SIG,     0
.equ MON_INSTRET, 4
.equ MON_COV_LO,  8
.equ MON_COV_HI,  12
.equ MON_COV_CNT, 16
.equ MON_ID,      20

# ---------------------------------------------------------------- epilogue
.macro TEST_EPILOGUE
pass:
    li   t5, TOHOST
    li   t6, 1
    sw   t6, 0(t5)
pass_hang:
    j    pass_hang
fail:
    slli gp, gp, 1
    ori  gp, gp, 1
    li   t5, TOHOST
    sw   gp, 0(t5)
fail_hang:
    j    fail_hang
.endm

# ---------------------------------------------------------------- R-type
.macro TEST_RR_OP n, inst, result, val1, val2
    li   gp, \n
    li   a1, \val1
    li   a2, \val2
    \inst a4, a1, a2
    li   t2, \result
    bne  a4, t2, fail
.endm

.macro TEST_RR_SRC1_EQ_DEST n, inst, result, val1, val2
    li   gp, \n
    li   a1, \val1
    li   a2, \val2
    \inst a1, a1, a2
    li   t2, \result
    bne  a1, t2, fail
.endm

.macro TEST_RR_SRC2_EQ_DEST n, inst, result, val1, val2
    li   gp, \n
    li   a1, \val1
    li   a2, \val2
    \inst a2, a1, a2
    li   t2, \result
    bne  a2, t2, fail
.endm

.macro TEST_RR_SRC12_EQ_DEST n, inst, result, val1
    li   gp, \n
    li   a1, \val1
    \inst a1, a1, a1
    li   t2, \result
    bne  a1, t2, fail
.endm

.macro TEST_RR_ZERODEST n, inst, val1, val2
    li   gp, \n
    li   a1, \val1
    li   a2, \val2
    \inst x0, a1, a2
    add  a4, x0, x0
    bne  a4, x0, fail
.endm

.macro TEST_RR_ZEROSRC1 n, inst, result, val
    li   gp, \n
    li   a2, \val
    \inst a4, x0, a2
    li   t2, \result
    bne  a4, t2, fail
.endm

# ---------------------------------------------------------------- I-type
.macro TEST_IMM_OP n, inst, result, val1, imm
    li   gp, \n
    li   a1, \val1
    \inst a4, a1, \imm
    li   t2, \result
    bne  a4, t2, fail
.endm

.macro TEST_IMM_SRC1_EQ_DEST n, inst, result, val1, imm
    li   gp, \n
    li   a1, \val1
    \inst a1, a1, \imm
    li   t2, \result
    bne  a1, t2, fail
.endm

.macro TEST_IMM_ZERODEST n, inst, val1, imm
    li   gp, \n
    li   a1, \val1
    \inst x0, a1, \imm
    bne  x0, zero, fail
.endm

# ---------------------------------------------------------------- branches
.macro TEST_BR_TAKEN n, inst, val1, val2
    li   gp, \n
    li   a1, \val1
    li   a2, \val2
    \inst a1, a2, br_ok_\@
    j    fail
br_ok_\@:
.endm

.macro TEST_BR_NOTTAKEN n, inst, val1, val2
    li   gp, \n
    li   a1, \val1
    li   a2, \val2
    \inst a1, a2, fail
.endm

# ---------------------------------------------------------------- loads/stores
.macro TEST_LD n, inst, result, offset, base
    li   gp, \n
    la   a1, \base
    \inst a4, \offset(a1)
    li   t2, \result
    bne  a4, t2, fail
.endm

.macro TEST_ST n, ldinst, stinst, value, result, offset, base
    li   gp, \n
    la   a1, \base
    li   a2, \value
    \stinst a2, \offset(a1)
    \ldinst a4, \offset(a1)
    li   t2, \result
    bne  a4, t2, fail
.endm
