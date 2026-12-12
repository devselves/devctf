#!/bin/bash
# usage: kcc.sh bot.s   (run on ipanlinux inside ~/konig/bot)
C=~/konig/clang/root/usr/lib/llvm-19/bin
export LD_LIBRARY_PATH=~/konig/clang/root/usr/lib/x86_64-linux-gnu:~/konig/clang/root/usr/lib/llvm-19/lib
set -e
"$C/clang" --target=riscv32 -march=rv32im -mabi=ilp32 -c -I . "$1" -o "${1%.s}.o"
"$C/llvm-objdump" -d -r --no-show-raw-insn "${1%.s}.o" | sed -n '1,60p'
"$C/llvm-objdump" -h "${1%.s}.o" | grep -E 'text|data|bss'
