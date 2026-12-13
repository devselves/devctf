#!/bin/bash
cd ~/pcsxdl || exit 1
pkill -9 -f PCSX-Redux 2>/dev/null; pkill -9 -f bridge.py 2>/dev/null
sleep 2
rm -f pcsx.log bridge.log nav_cur.bin cmd.txt
echo "0" > cmd.txt
setsid ./PCSX-Redux-HEAD-x86_64.AppImage -cli -interpreter -softgpu -fastboot \
    -exe=crawler.exe -run -sio1-server -sio1-port 6699 \
    -dofile=crawler_session.lua > pcsx.log 2>&1 < /dev/null &
sleep 9
setsid python3 bridge.py --link tcp://127.0.0.1:6699 \
    --server psxcrawler.challsa.nitectf.com:1337 > bridge.log 2>&1 < /dev/null &
sleep 5
echo "=== 6699 ==="; (ss -ltn 2>/dev/null||netstat -ltn 2>/dev/null) | grep 6699 && echo LISTENING || echo NOLISTEN
echo "=== logs ==="; grep -aE "SESSION-READY|bridge up|error|unable" pcsx.log bridge.log | head
echo "=== procs ==="; pgrep -af "PCSX-Redux|bridge.py" | wc -l
