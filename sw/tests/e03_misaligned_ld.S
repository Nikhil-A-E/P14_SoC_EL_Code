# e03_misaligned_ld - a misaligned LW must stop the core (MISALIGN) and must
# not write its destination register
# EXPECT: halt=MISALIGN
.include "../common.inc"
.text
_start:
    li   a1, DMEM_BASE
    li   a4, 0x77
    lh   a3, 2(a1)               # aligned half: fine
    lw   a4, 2(a1)               # misaligned word -> halt, a4 keeps 0x77
    j    pass
    TEST_EPILOGUE
