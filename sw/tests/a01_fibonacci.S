# a01_fibonacci - fills fib[0..24] in DMEM with a loop, then checks
# fib[24] = 46368 and sum(fib[0..24]) = fib[26] - 1 = 121392
.include "../common.inc"
.data
fib: .space 100
.text
_start:
    la   s0, fib
    li   t0, 0
    li   t1, 1
    sw   t0, 0(s0)
    sw   t1, 4(s0)
    li   s1, 2                   # i
    li   s2, 25                  # n
    addi a1, s0, 8
fib_loop:
    lw   t0, -8(a1)
    lw   t1, -4(a1)
    add  t2, t0, t1
    sw   t2, 0(a1)
    addi a1, a1, 4
    addi s1, s1, 1
    blt  s1, s2, fib_loop

    li   gp, 2
    lw   a4, 96(s0)              # fib[24]
    li   t2, 46368
    bne  a4, t2, fail

    li   gp, 3                   # sum of the table
    li   a4, 0
    mv   a1, s0
    li   s1, 25
sum_loop:
    lw   t0, 0(a1)
    add  a4, a4, t0
    addi a1, a1, 4
    addi s1, s1, -1
    bnez s1, sum_loop
    li   t2, 121392
    bne  a4, t2, fail

    j    pass
    TEST_EPILOGUE
