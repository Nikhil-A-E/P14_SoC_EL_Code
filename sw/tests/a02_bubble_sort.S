# a02_bubble_sort - sorts 16 signed words in DMEM (bubble sort), then checks
# ascending order, the sum (invariant), the minimum and the maximum
.include "../common.inc"
.data
arr:
    .word 17, -5, 1000, 0, -2147483648, 42, 7, -1
    .word 2147483647, 3, -300, 99, 12, -12, 5, 8
.equ N, 16
.text
_start:
    la   s0, arr
    li   s1, N - 1               # outer counter
outer:
    li   s2, 0                   # swapped flag
    mv   a1, s0
    mv   s3, s1
inner:
    lw   t0, 0(a1)
    lw   t1, 4(a1)
    bge  t1, t0, no_swap         # already in order
    sw   t1, 0(a1)
    sw   t0, 4(a1)
    li   s2, 1
no_swap:
    addi a1, a1, 4
    addi s3, s3, -1
    bnez s3, inner
    beqz s2, sorted              # early exit when no swaps
    addi s1, s1, -1
    bnez s1, outer
sorted:
    # ---- check ascending order ----
    li   gp, 2
    mv   a1, s0
    li   s3, N - 1
chk:
    lw   t0, 0(a1)
    lw   t1, 4(a1)
    blt  t1, t0, fail
    addi a1, a1, 4
    addi s3, s3, -1
    bnez s3, chk
    # ---- sum invariant (mod 2^32) ----
    li   gp, 3
    mv   a1, s0
    li   s3, N
    li   a4, 0
sum:
    lw   t0, 0(a1)
    add  a4, a4, t0
    addi a1, a1, 4
    addi s3, s3, -1
    bnez s3, sum
    li   t2, 874                 # 17-5+1000+0-2^31+42+7-1+(2^31-1)+3-300+99+12-12+5+8
    bne  a4, t2, fail
    # ---- min / max ----
    li   gp, 4
    lw   a4, 0(s0)
    li   t2, 0x80000000
    bne  a4, t2, fail
    li   gp, 5
    lw   a4, 60(s0)
    li   t2, 0x7FFFFFFF
    bne  a4, t2, fail
    li   gp, 6                   # median elements of the sorted array
    lw   a4, 28(s0)              # arr[7]
    li   t2, 5
    bne  a4, t2, fail
    li   gp, 7
    lw   a4, 32(s0)              # arr[8]
    li   t2, 7
    bne  a4, t2, fail

    j    pass
    TEST_EPILOGUE
