#!/bin/sh
for v in $(seq 41 81); do
  while ! grep -q "^$v " /home/claude/k7img/dl8.log; do sleep 30; done
  python3 /home/claude/ocr/fix.py $v $v >> /home/claude/k7img/fix8.log 2>&1
  python3 /home/claude/ocr/ocrvol.py /home/claude/k7img/v$v > /home/claude/k7img/ocr_v$v.log 2>&1
  echo "v$v done" >> /home/claude/k7img/ocr.log
done
