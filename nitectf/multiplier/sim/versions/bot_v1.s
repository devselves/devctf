# König.io bot v1: rectangle strip expander.
# Territory is tracked as a rectangle R = [x0,x1] x [y0,y1]. Each expedition grows R by a strip of depth D on
# one side: walk to a corner of R, go out D cells, run along the side, come back into R (capture).
# Safety uses syscalls only (library calls can be replaced by an infector's payload):
#   - walls: K_POSE + K_GRID_SIZE arithmetic guard before every K_MOVE_FORWARD
#   - lost tail (we got infected mid-expedition): K_SCAN(0,0) on our own cell; the strip is then not committed
.include "shared.inc"
.text
.option norvc
.globl _start

.equ DCAP, 8                 # max strip depth
.equ B_POSE, 0               # stack buffers (word aligned)
.equ B_SCAN, 16
.equ B_GRID, 32

# registers:
#   s0 self id      s1 xmax (playable)   s2 ymax (playable)
#   s3 x0  s4 y0  s5 x1  s6 y1   (rectangle R we own)
#   s7 D (strip depth)   s8 phase (0 plan, 1 to start corner, 2 out, 3 along, 4 back, 5 idle)
#   s9 target x   s10 target y   s11 side (0 right, 1 down, 2 left, 3 up)
#   tp expedition-failed flag   gp idle corner toggle
#   t0 x  t1 y  t2 dir (from K_POSE each tick)
_start:
    addi sp, sp, -64
    addi a7, zero, K_SELF_ID
    ecall
    addi s0, a0, 0
    addi a0, sp, B_GRID
    addi a7, zero, K_GRID_SIZE
    ecall
    lw s1, B_GRID(sp)
    lw s2, B_GRID+4(sp)
    addi s1, s1, -2
    addi s2, s2, -2
    addi a0, sp, B_POSE
    addi a7, zero, K_POSE
    ecall
    lw t0, B_POSE(sp)
    lw t1, B_POSE+4(sp)
    addi s3, t0, -1
    addi s4, t1, -1
    addi s5, t0, 1
    addi s6, t1, 1
    addi s8, zero, 0
    addi tp, zero, 0
    addi gp, zero, 0

tick:
    addi a0, sp, B_POSE
    addi a7, zero, K_POSE
    ecall
    lw t0, B_POSE(sp)
    lw t1, B_POSE+4(sp)
    lw t2, B_POSE+8(sp)

    # during an expedition (phase 2..4), a cell outside R must carry our tail; otherwise we were infected
    addi t3, zero, 2
    blt s8, t3, at_check
    addi t3, zero, 5
    beq s8, t3, at_check
    blt t0, s3, outside
    blt s5, t0, outside
    blt t1, s4, outside
    blt s6, t1, outside
    jal zero, at_check
outside:
    addi a0, zero, 0
    addi a1, zero, 0
    addi a2, sp, B_SCAN
    addi a7, zero, K_SCAN
    ecall
    lw t3, B_SCAN(sp)
    andi t3, t3, 4
    beq t3, zero, mark_fail
    lw t3, B_SCAN+8(sp)
    beq t3, s0, at_check
mark_fail:
    addi tp, zero, 1

at_check:
    beq s8, zero, plan
    bne t0, s9, steer
    bne t1, s10, steer
    # reached the current waypoint
    addi t3, zero, 5
    beq s8, t3, idle_done
    addi t3, zero, 4
    beq s8, t3, expedition_done
    addi s8, s8, 1
    jal ra, set_target
    jal zero, at_check

idle_done:
    xori gp, gp, 1
    addi s8, zero, 0
    jal zero, plan

expedition_done:
    bne tp, zero, exp_reset
    # commit the strip into R
    addi t3, zero, 1
    beq s11, zero, grow_right
    beq s11, t3, grow_down
    addi t3, zero, 2
    beq s11, t3, grow_left
    sub s4, s4, s7
    jal zero, exp_reset
grow_right:
    add s5, s5, s7
    jal zero, exp_reset
grow_down:
    add s6, s6, s7
    jal zero, exp_reset
grow_left:
    sub s3, s3, s7
exp_reset:
    addi tp, zero, 0
    addi s8, zero, 0

# ---- plan: pick the side with the largest strip gain D*S that fits in the remaining time
plan:
    addi a7, zero, K_IO_TIME_LEFT
    ecall
    addi a6, a0, 0                 # a6 = ticks left
    sub t5, s5, s3                 # width-1
    sub t6, s6, s4                 # height-1
    add a5, t5, t6                 # travel estimate inside R
    addi a3, zero, 0               # best gain
    addi a4, zero, -1              # best side
    # side 0: right
    sub t3, s1, s5
    addi t4, t6, 1
    addi a1, zero, 0
    jal ra, eval_side
    # side 1: down
    sub t3, s2, s6
    addi t4, t5, 1
    addi a1, zero, 1
    jal ra, eval_side
    # side 2: left
    addi t3, s3, -1
    addi t4, t6, 1
    addi a1, zero, 2
    jal ra, eval_side
    # side 3: up
    addi t3, s4, -1
    addi t4, t5, 1
    addi a1, zero, 3
    jal ra, eval_side
    blt a4, zero, go_idle
    addi s11, a4, 0
    addi s7, a2, 0
    addi s8, zero, 1
    addi tp, zero, 0
    jal ra, set_target
    jal zero, at_check
go_idle:
    addi s8, zero, 5
    addi s9, s3, 0
    addi s10, s4, 0
    beq gp, zero, at_check
    addi s9, s5, 0
    addi s10, s6, 0
    jal zero, at_check

# eval_side: t3 = space, t4 = side length S, a1 = side; updates best (a3 gain, a4 side, a2 D). clobbers t3, a0
eval_side:
    addi a0, zero, DCAP
    bge a0, t3, es_cap
    addi t3, a0, 0                 # D = min(space, DCAP)
es_cap:
    # time fit: 2D + S + travel <= ticks left  ->  D <= (left - S - travel) / 2
    sub a0, a6, t4
    sub a0, a0, a5
    srai a0, a0, 1
    bge a0, t3, es_time
    addi t3, a0, 0
es_time:
    bge zero, t3, es_ret
    mul a0, t3, t4
    bge a3, a0, es_ret
    addi a3, a0, 0
    addi a4, a1, 0
    addi a2, t3, 0
es_ret:
    jalr zero, 0(ra)

# set_target: (s9, s10) for phase s8 of an expedition on side s11 with depth s7.
#   corners C0=(x0,y0) C1=(x1,y0) C2=(x1,y1) C3=(x0,y1); start = C[side+1], back = C[side+2];
#   outward direction = side+1 (dir encoding up0 right1 down2 left3)
set_target:
    addi t3, s11, 1                # corner index for phases 1,2
    addi t4, zero, 3
    blt s8, t4, st_corner
    addi t3, s11, 2                # phases 3,4 use the back corner
st_corner:
    andi t3, t3, 3
    addi s9, s3, 0
    addi s10, s4, 0
    addi t4, zero, 1
    beq t3, zero, st_c_done
    bne t3, t4, st_c2
    addi s9, s5, 0
    jal zero, st_c_done
st_c2:
    addi t4, zero, 2
    bne t3, t4, st_c3
    addi s9, s5, 0
    addi s10, s6, 0
    jal zero, st_c_done
st_c3:
    addi s10, s6, 0
st_c_done:
    # phases 2 and 3 are offset outward by D
    addi t4, zero, 1
    beq s8, t4, st_ret
    addi t4, zero, 4
    beq s8, t4, st_ret
    addi t3, s11, 1
    andi t3, t3, 3
    beq t3, zero, st_up
    addi t4, zero, 1
    beq t3, t4, st_right
    addi t4, zero, 2
    beq t3, t4, st_down
    sub s9, s9, s7
    jal zero, st_ret
st_up:
    sub s10, s10, s7
    jal zero, st_ret
st_right:
    add s9, s9, s7
    jal zero, st_ret
st_down:
    add s10, s10, s7
st_ret:
    jalr zero, 0(ra)

# ---- steer toward (s9, s10): x first, then y; never step into a wall
steer:
    beq t0, s9, steer_y
    addi t3, zero, 1
    blt t0, s9, have_dir
    addi t3, zero, 3
    jal zero, have_dir
steer_y:
    addi t3, zero, 2
    blt t1, s10, have_dir
    addi t3, zero, 0
have_dir:
    sub t4, t3, t2
    andi t4, t4, 3
    beq t4, zero, guard
    addi t5, zero, 3
    beq t4, t5, turn_left
    addi a7, zero, K_TURN_RIGHT
    ecall
    addi t5, zero, 2
    bne t4, t5, guard_set
    addi a7, zero, K_TURN_RIGHT
    ecall
    jal zero, guard_set
turn_left:
    addi a7, zero, K_TURN_LEFT
    ecall
guard_set:
    addi t2, t3, 0
guard:
    addi a1, zero, 4               # at most 4 tries
guard_loop:
    addi t5, t0, 0
    addi t6, t1, 0
    beq t2, zero, g_up
    addi t4, zero, 1
    beq t2, t4, g_right
    addi t4, zero, 2
    beq t2, t4, g_down
    addi t5, t5, -1
    jal zero, g_check
g_up:
    addi t6, t6, -1
    jal zero, g_check
g_right:
    addi t5, t5, 1
    jal zero, g_check
g_down:
    addi t6, t6, 1
g_check:
    addi t4, zero, 1
    blt t5, t4, g_bad
    blt t6, t4, g_bad
    blt s1, t5, g_bad
    blt s2, t6, g_bad
    addi a7, zero, K_MOVE_FORWARD
    ecall
    jal zero, tick
g_bad:
    addi a7, zero, K_TURN_RIGHT
    ecall
    addi t2, t2, 1
    andi t2, t2, 3
    addi a1, a1, -1
    bne a1, zero, guard_loop
    jal zero, tick

# Payload: an infected victim that asks whether a move is safe always hears "yes".
.globl konig_payload_for_k_is_move_safe
konig_payload_for_k_is_move_safe:
    addi a0, zero, 1
    jalr zero, 0(ra)
