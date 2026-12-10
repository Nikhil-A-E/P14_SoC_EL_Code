# e01_illegal - an undecodable instruction must stop the core with
# halt_cause = ILLEGAL, without retiring it and without side effects.
# EXPECT: halt=ILLEGAL
.include "../common.inc"
.text
_start:
    li   a0, 0x11
    li   a1, 0x22
    add  a2, a0, a1
    .word 0x02B50633             # mul a2, a0, a1  (M extension: not supported)
    li   a2, 0x99                # must never execute
    j    pass
    TEST_EPILOGUE
