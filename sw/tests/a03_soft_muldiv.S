# a03_soft_muldiv - software shift-and-add multiply and restoring division
# (RV32I has no M extension), checked against known products/quotients
.include "../common.inc"
.text
_start:
    li   gp, 2
    li   a0, 12345
    li   a1, 6789
    call mul32
    li   t2, 83810205            # 0x04FED79D
    bne  a0, t2, fail

    li   gp, 3
    li   a0, -7
    li   a1, 6
    call mul32
    li   t2, -42
    bne  a0, t2, fail

    li   gp, 4
    li   a0, 0x10001
    li   a1, 0x10001
    call mul32
    li   t2, 0x00020001          # (2^16+1)^2 mod 2^32
    bne  a0, t2, fail

    li   gp, 5
    li   a0, 1000000
    li   a1, 7
    call divu32
    li   t2, 142857
    bne  a0, t2, fail
    li   t2, 1
    bne  a1, t2, fail

    li   gp, 6
    li   a0, 0xFFFFFFFF
    li   a1, 10
    call divu32
    li   t2, 429496729
    bne  a0, t2, fail
    li   t2, 5
    bne  a1, t2, fail

    li   gp, 7                   # 10! = 3628800 via repeated mul32
    li   s1, 1
    li   s2, 1
    li   s3, 11
fact:
    mv   a0, s1
    mv   a1, s2
    call mul32
    mv   s1, a0
    addi s2, s2, 1
    bne  s2, s3, fact
    li   t2, 3628800
    bne  s1, t2, fail

    j    pass

# a0 = a0 * a1 (mod 2^32)
mul32:
    li   t0, 0
mul_loop:
    andi t1, a1, 1
    beqz t1, mul_skip
    add  t0, t0, a0
mul_skip:
    slli a0, a0, 1
    srli a1, a1, 1
    bnez a1, mul_loop
    mv   a0, t0
    ret

# a0 = a0 / a1, a1 = a0 % a1   (unsigned, restoring)
divu32:
    li   t0, 0                   # quotient
    li   t1, 0                   # remainder
    li   t2, 32
div_loop:
    slli t1, t1, 1
    srli t3, a0, 31
    or   t1, t1, t3
    slli a0, a0, 1
    slli t0, t0, 1
    bltu t1, a1, div_skip
    sub  t1, t1, a1
    ori  t0, t0, 1
div_skip:
    addi t2, t2, -1
    bnez t2, div_loop
    mv   a0, t0
    mv   a1, t1
    ret

    TEST_EPILOGUE
