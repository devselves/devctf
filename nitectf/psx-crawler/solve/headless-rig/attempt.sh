#!/bin/bash
# usage: attempt.sh "<full command sequence from fresh boot>"
CMDS="$*"
S=/private/tmp/claude-502/s/438900243291/scratchpad
ssh ipanlinux "bash ~/pcsxdl/start_session.sh >/dev/null 2>&1; rm -f ~/pcsxdl/nav_s*.bin ~/pcsxdl/nav_cur.bin" 2>&1 | tail -0
rm -f "$S"/nav_s*.bin "$S"/nav_s*.png "$S"/nav_cur.bin "$S"/nav_cur.png
ssh ipanlinux "printf '1\n%s\n' '$CMDS' > ~/pcsxdl/cmd.txt; for i in \$(seq 1 80); do grep -aq 'DONE id=1' ~/pcsxdl/pcsx.log && break; sleep 0.5; done; echo REMOTE_DONE; echo '--- flag grep (RAM dump) ---'; if [ -f ~/pcsxdl/ram_dump.bin ]; then strings ~/pcsxdl/ram_dump.bin | grep -aoE 'nite\{[^}]*\}|flag\{[^}]*\}' | sort -u | head; fi"
scp -q 'ipanlinux:/home/ipanlinux/pcsxdl/nav_s*.bin' "$S/" 2>/dev/null
scp -q ipanlinux:/home/ipanlinux/pcsxdl/nav_cur.bin "$S/nav_cur.bin" 2>/dev/null
cd "$S" && python3 -I conv_multi.py
