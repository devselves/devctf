# test opponent: random turns, k_is_move_safe guard, payload makes victims spin
.include "shared.inc"
.text
.option norvc
.globl _start
_start:
loop:
    addi a7, zero, K_RANDOM
    ecall
    andi t0, a0, 7
    addi t1, zero, 1
    beq t0, zero, rl
    bne t0, t1, go
    addi a7, zero, K_TURN_RIGHT
    ecall
    jal zero, go
rl:
    addi a7, zero, K_TURN_LEFT
    ecall
go:
    addi a0, zero, REL_AHEAD
    call k_is_move_safe
    beq a0, zero, tr
    addi a7, zero, K_MOVE_FORWARD
    ecall
    jal zero, loop
tr:
    addi a7, zero, K_TURN_RIGHT
    ecall
    jal zero, loop
.globl konig_payload_for_k_find_nearest_tail
konig_payload_for_k_find_nearest_tail:
    addi a0, zero, 1
    jalr zero, 0(ra)
