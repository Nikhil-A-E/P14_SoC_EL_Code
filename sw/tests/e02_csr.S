# e02_csr - CSR access (Zicsr) is not part of the subset -> ILLEGAL halt
# EXPECT: halt=ILLEGAL
.include "../common.inc"
.text
_start:
    li   a0, 5
    .word 0xC0002573             # rdcycle a0  (csrrs a0, cycle, x0)
    li   a0, 6
    j    pass
    TEST_EPILOGUE
