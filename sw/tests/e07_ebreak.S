# e07_ebreak - EBREAK retires and then halts cleanly
# EXPECT: halt=ENV
.include "../common.inc"
.text
_start:
    li   a0, 43
    fence
    ebreak
    li   a0, 0                   # must never execute
    TEST_EPILOGUE
