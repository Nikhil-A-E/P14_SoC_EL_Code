# a04_crc32 - bitwise CRC-32 (IEEE 802.3, reflected, poly 0xEDB88320) of the
# ASCII string "123456789"; the standard check value is 0xCBF43926.
# Also copies the string with a byte loop (memcpy) and recomputes the CRC.
.include "../common.inc"
.data
msg:  .byte '1', '2', '3', '4', '5', '6', '7', '8', '9'
      .align 2
copy: .space 12
.text
_start:
    li   gp, 2
    la   a0, msg
    li   a1, 9
    call crc32
    li   t2, 0xCBF43926
    bne  a0, t2, fail

    # memcpy msg -> copy (bytes), then CRC of the copy
    li   gp, 3
    la   a0, msg
    la   a1, copy
    li   a2, 9
cpy:
    lbu  t0, 0(a0)
    sb   t0, 0(a1)
    addi a0, a0, 1
    addi a1, a1, 1
    addi a2, a2, -1
    bnez a2, cpy
    la   a0, copy
    li   a1, 9
    call crc32
    li   t2, 0xCBF43926
    bne  a0, t2, fail

    # CRC of the empty message is 0
    li   gp, 4
    la   a0, msg
    li   a1, 0
    call crc32
    bnez a0, fail

    j    pass

# a0 = crc32(a0 = ptr, a1 = len)
crc32:
    li   t0, -1                  # crc = 0xFFFFFFFF
    li   t3, 0xEDB88320
    beqz a1, crc_end
crc_byte:
    lbu  t1, 0(a0)
    xor  t0, t0, t1
    li   t2, 8
crc_bit:
    andi t4, t0, 1
    srli t0, t0, 1
    beqz t4, crc_nox
    xor  t0, t0, t3
crc_nox:
    addi t2, t2, -1
    bnez t2, crc_bit
    addi a0, a0, 1
    addi a1, a1, -1
    bnez a1, crc_byte
crc_end:
    not  a0, t0
    ret

    TEST_EPILOGUE
