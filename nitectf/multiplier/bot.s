# König.io bot v4: rectangle strip expander + delayed wall anchor + enemy-tail hunting (self-calibrating tail check).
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
.ifndef ANCHOR
.equ ANCHOR, 1               # 1: fill the narrowest wall gap before greedy expansion
.endif
.ifndef ANCHOR_T
.equ ANCHOR_T, 240           # anchor only once ticks-left <= ANCHOR_T (40 ticks in; best in sim)
.endif
.equ B_POSE, 0               # stack buffers (word aligned)
.equ B_SCAN, 16
.equ B_GRID, 32
.equ B_TAIL, 40              # k_find_nearest_tail out (2 words)
.equ S_CAPS, 48              # per-side max depth, one byte per side
.equ S_A, 52                 # expedition lateral start
.equ S_B, 56                 # expedition lateral end
.equ S_TCHK, 60              # tail check: 0 unknown, 1 on (own tail seen under us), 2 off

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
    li t3, 0x08080808              # caps = DCAP in every byte
    sw t3, S_CAPS(sp)
    sw zero, S_TCHK(sp)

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
    lw t4, S_TCHK(sp)
    addi t3, zero, 2
    beq t4, t3, at_check           # check disabled: the server does not show our tail under us
    addi a0, zero, 0
    addi a1, zero, 0
    addi a2, sp, B_SCAN
    addi a7, zero, K_SCAN
    ecall
    lw t3, B_SCAN(sp)
    andi t5, t3, 2                 # our own land (e.g. a hunt sliver outside R) is fine
    beq t5, zero, chk_tail
    lw t5, B_SCAN+4(sp)
    beq t5, s0, at_check
chk_tail:
    andi t3, t3, 4
    beq t3, zero, no_tail
    lw t3, B_SCAN+8(sp)
    bne t3, s0, no_tail
    addi t3, zero, 1
    sw t3, S_TCHK(sp)              # learned: our tail is visible under us
    jal zero, at_check
no_tail:
    bne t4, zero, mark_fail        # check known on -> we lost the tail
    addi t3, zero, 2               # first outside step shows no tail: disable the check for the match
    sw t3, S_TCHK(sp)
    jal zero, at_check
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
    jal ra, full_side              # t3 = 1 if (a,b) covers the whole side
    bne tp, zero, exp_failed
    beq t3, zero, exp_reset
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
    jal zero, exp_reset
exp_failed:
    beq t3, zero, exp_reset        # failed hunt: nothing to learn
    add t4, sp, s11
    lbu t5, S_CAPS(t4)
    srli t5, t5, 1
    sb t5, S_CAPS(t4)
exp_reset:
    addi tp, zero, 0
    addi s8, zero, 0

# ---- plan: pick the side with the largest strip gain D*S that fits in the remaining time
plan:
    # -- hunt: an enemy tail just outside one side of R gets cut by a 2-wide mini strip.
    # Library call first: it may clobber caller-saved registers, so pose/time are (re)loaded after it.
    addi t3, zero, -1
    sw t3, B_TAIL(sp)
    sw t3, B_TAIL+4(sp)
    addi a0, sp, B_TAIL
    call k_find_nearest_tail
    addi a1, a0, 0
    lw t0, B_POSE(sp)
    lw t1, B_POSE+4(sp)
    lw t2, B_POSE+8(sp)
    addi a7, zero, K_IO_TIME_LEFT
    ecall
    addi a6, a0, 0                 # a6 = ticks left
    sub t5, s5, s3                 # width-1
    sub t6, s6, s4                 # height-1
    add a5, t5, t6                 # travel estimate inside R
    beq a1, zero, greedy
    lw t3, B_TAIL(sp)              # hx
    lw t4, B_TAIL+4(sp)            # hy
    addi t5, zero, 1
    blt t3, t5, greedy
    blt t4, t5, greedy
    blt s1, t3, greedy
    blt s2, t4, greedy
    # which side? lateral must be inside R's span
    blt s5, t3, h_right
    blt t3, s3, h_left
    blt s6, t4, h_down
    blt t4, s4, h_up
    jal zero, greedy               # inside R (cannot happen) -> ignore
h_right:
    blt t4, s4, greedy
    blt s6, t4, greedy
    sub a2, t3, s5                 # D
    addi a4, zero, 0
    addi t5, t4, 0                 # lateral
    addi t6, s6, 0                 # lateral max
    jal zero, h_go
h_left:
    blt t4, s4, greedy
    blt s6, t4, greedy
    sub a2, s3, t3
    addi a4, zero, 2
    addi t5, t4, 0
    addi t6, s6, 0
    jal zero, h_go
h_down:
    sub a2, t4, s6
    addi a4, zero, 1
    addi t5, t3, 0
    addi t6, s5, 0
    jal zero, h_go
h_up:
    sub a2, s4, t4
    addi a4, zero, 3
    addi t5, t3, 0
    addi t6, s5, 0
h_go:
    addi t3, zero, DCAP
    blt t3, a2, greedy
    slli t3, a2, 1                 # time: 2D + 2 + travel
    addi t3, t3, 2
    add t3, t3, a5
    blt a6, t3, greedy
    sw t5, S_A(sp)
    addi t5, t5, 1
    bge t6, t5, h_b
    addi t5, t5, -2
h_b:
    sw t5, S_B(sp)
    jal zero, go_exp
greedy:
.if ANCHOR == 0
    jal zero, normal
.endif
    # -- anchor: until R touches a wall, fill the narrowest wall gap first.
    # Walls do not close an enclosure, so wall-touching territory can never be fully enclosed.
    addi t3, zero, ANCHOR_T
    blt t3, a6, normal
    addi t3, zero, 1
    beq s3, t3, normal
    beq s4, t3, normal
    beq s5, s1, normal
    beq s6, s2, normal
    sub a2, s1, s5                 # right gap
    addi a4, zero, 0
    sub t3, s2, s6                 # down gap
    bge t3, a2, an_l
    addi a2, t3, 0
    addi a4, zero, 1
an_l:
    addi t3, s3, -1                # left gap
    bge t3, a2, an_u
    addi a2, t3, 0
    addi a4, zero, 2
an_u:
    addi t3, s4, -1                # up gap
    bge t3, a2, an_t
    addi a2, t3, 0
    addi a4, zero, 3
an_t:
    # time: 2D + S + travel <= ticks left (S <= 26)
    slli t3, a2, 1
    addi t3, t3, 26
    add t3, t3, a5
    blt a6, t3, normal
    jal zero, chose_side
normal:
    sub t5, s5, s3
    sub t6, s6, s4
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
chose_side:
    # full-side lateral range for the chosen side (start corner C[side+1] -> back corner C[side+2])
    addi t3, zero, 1
    beq a4, zero, f_right
    beq a4, t3, f_down
    addi t3, zero, 2
    beq a4, t3, f_left
    sw s3, S_A(sp)                 # up: x0 -> x1
    sw s5, S_B(sp)
    jal zero, go_exp
f_right:
    sw s4, S_A(sp)                 # right: y0 -> y1
    sw s6, S_B(sp)
    jal zero, go_exp
f_down:
    sw s5, S_A(sp)                 # down: x1 -> x0
    sw s3, S_B(sp)
    jal zero, go_exp
f_left:
    sw s6, S_A(sp)                 # left: y1 -> y0
    sw s4, S_B(sp)
go_exp:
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
    add a0, sp, a1
    lbu a0, S_CAPS(a0)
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

# set_target: (s9, s10) for phase s8 of an expedition on side s11 with depth s7 and lateral range S_A -> S_B.
#   right: (x1+d, lat)  down: (lat, y1+d)  left: (x0-d, lat)  up: (lat, y0-d);  d = D in phases 2,3 else 0
set_target:
    lw t3, S_A(sp)
    addi t4, zero, 3
    blt s8, t4, st_lat
    lw t3, S_B(sp)
st_lat:
    addi t4, zero, 0
    addi t5, zero, 2
    blt s8, t5, st_depth
    addi t5, zero, 4
    beq s8, t5, st_depth
    addi t4, s7, 0
st_depth:
    addi t5, zero, 1
    beq s11, zero, st_r
    beq s11, t5, st_d
    addi t5, zero, 2
    beq s11, t5, st_l
    sub s10, s4, t4                # up
    addi s9, t3, 0
    jalr zero, 0(ra)
st_r:
    add s9, s5, t4
    addi s10, t3, 0
    jalr zero, 0(ra)
st_d:
    add s10, s6, t4
    addi s9, t3, 0
    jalr zero, 0(ra)
st_l:
    sub s9, s3, t4
    addi s10, t3, 0
    jalr zero, 0(ra)

# full_side: t3 = 1 if the expedition's lateral range spans the whole side of R. clobbers t4, t5
full_side:
    lw t4, S_A(sp)
    lw t5, S_B(sp)
    addi t3, zero, 0
    andi a0, s11, 1
    bne a0, zero, fs_x
    # right/left: range must be {y0, y1}
    beq t4, s4, fs_y1
    beq t4, s6, fs_y0
    jalr zero, 0(ra)
fs_y1:
    bne t5, s6, fs_ret
    addi t3, zero, 1
    jalr zero, 0(ra)
fs_y0:
    bne t5, s4, fs_ret
    addi t3, zero, 1
    jalr zero, 0(ra)
fs_x:
    beq t4, s3, fs_x1
    beq t4, s5, fs_x0
    jalr zero, 0(ra)
fs_x1:
    bne t5, s5, fs_ret
    addi t3, zero, 1
    jalr zero, 0(ra)
fs_x0:
    bne t5, s3, fs_ret
    addi t3, zero, 1
fs_ret:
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
