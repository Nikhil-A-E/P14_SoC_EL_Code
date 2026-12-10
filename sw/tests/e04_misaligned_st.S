# e04_misaligned_st - a misaligned SH must stop the core and leave memory untouched
# EXPECT: halt=MISALIGN
.include "../common.inc"
.text
_start:
    li   a1, DMEM_BASE
    li   a2, -1
    sw   a2, 0(a1)
    sh   x0, 1(a1)               # misaligned half-word store -> halt
    j    pass
    TEST_EPILOGUE
