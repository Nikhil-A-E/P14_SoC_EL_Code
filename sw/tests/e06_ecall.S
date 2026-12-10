# e06_ecall - ECALL retires (counted by the monitor) and then halts cleanly
# EXPECT: halt=ENV
.include "../common.inc"
.text
_start:
    li   a0, 42
    ecall
    li   a0, 0                   # must never execute
    TEST_EPILOGUE
