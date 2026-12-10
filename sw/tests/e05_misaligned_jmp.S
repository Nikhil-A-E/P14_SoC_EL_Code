# e05_misaligned_jmp - JALR to a 2-byte-aligned target (no C extension)
# must stop the core (MISALIGN) without writing the link register
# EXPECT: halt=MISALIGN
.include "../common.inc"
.text
_start:
    li   ra, 0x55
    la   t0, target
    addi t0, t0, 2
    jalr ra, 0(t0)
target:
    nop
    j    pass
    TEST_EPILOGUE
