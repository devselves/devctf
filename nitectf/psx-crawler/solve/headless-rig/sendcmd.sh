#!/bin/bash
# usage: sendcmd.sh <id> "<commands>"
ID="$1"; shift; CMDS="$*"
S=/private/tmp/claude-502/s/438900243291/scratchpad
ssh ipanlinux "printf '%s\n%s\n' '$ID' '$CMDS' > ~/pcsxdl/cmd.txt; for i in \$(seq 1 60); do grep -aq 'DONE id=$ID' ~/pcsxdl/pcsx.log && break; sleep 0.5; done; echo REMOTE_DONE; grep -aE 'CANDIDATE FLAG' ~/pcsxdl/pcsx.log | tail -3"
scp -q ipanlinux:/home/ipanlinux/pcsxdl/nav_cur.bin "$S/nav_cur.bin"
python3 -I "$S/conv1.py"
