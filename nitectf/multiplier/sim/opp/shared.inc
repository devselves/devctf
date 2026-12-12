# Public constants and library calls. Direct ECALLs do not need this file.
# a0-a2: arguments; a0: result.
# Output buffers must be word-aligned and on the stack; one word = 4 bytes.
# Cell: flags, territory ID, tail ID, player ID (four 32-bit words).
# Flags: wall=1, territory=2, tail=4, player=8; missing ID=0xffffffff.
# Point: x, y. Directions: up=0, right=1, down=2, left=3.
# K_SCAN: offsets beyond +/-3 return 0 and write [0, 0xffffffff, 0xffffffff, 0xffffffff].
# An off-map cell reads as a wall.
# Relative directions: ahead=0, left=1, right=2.

.equ REL_AHEAD, 0
.equ REL_LEFT, 1
.equ REL_RIGHT, 2
.equ K_MOVE_FORWARD, 1
.equ K_TURN_LEFT, 2
.equ K_TURN_RIGHT, 3
# a0=dx, a1=dy, a2=out (4 words: one cell); returns 1 on-map, else 0.
.equ K_SCAN, 4
.equ K_SELF_ID, 5
# a0=out (3 words: x, y, direction); returns 1.
.equ K_POSE, 6
.equ K_IO_TIME_LEFT, 7
.equ K_RANDOM, 8
# a0=out (2 words: width, height); returns 1.
.equ K_GRID_SIZE, 9

# a0=relative direction -> 1 if safe; 0 for wall, off-map, own tail, or player.
.globl k_is_move_safe
# -> ticks left.
.globl k_time_left
# -> score through the previous tick.
.globl k_score
# a0=out (140 words: 35 cells); returns 35. Rows forward -3..3, columns right -2..2.
.globl k_get_nearby_blocks
# a0=x, a1=y -> tail length at that cell, or 0.
.globl k_tail_length
# a0=x, a1=y, a2=out (6 words: reached x, y, then one cell); returns 1 on hit.
# Off-map target returns 0 and writes x=y=0xffffffff plus a wall cell.
.globl k_raycast
# a0=out (2 words: nearest owned x, y); returns 1 if found, else writes 0xffffffff twice.
.globl k_find_home
# -> unowned cells in the rectangle between you and nearest home.
.globl k_estimate_capture
# a0=out (2 words: nearest enemy tail x, y); returns 1 if found, else writes 0xffffffff twice.
.globl k_find_nearest_tail
# a0=out (2 * capacity words), a1=capacity; writes (ID, territory) pairs, most territory first.
# -> total live players, even if only capacity pairs fit.
.globl k_get_leaderboard
# a0=id, a1=out (4 words: territory, infected 0/1, attacker ID, payload ID).
# -> 1 if alive, else 0; absent attacker/payload uses 0xffffffff.
.globl k_player_info
# -> 1 if healing started, 0 if healthy; freezes for 512 cycles, then cures.
.globl k_heal
