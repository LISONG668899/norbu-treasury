#!/bin/sh
cd /home/claude
for v in 31 32 33 34 35 36 37 38 40; do python3 /home/claude/ocr/build4.py /home/claude/k7img/v$v /home/claude/bdrc/out$v.json > /dev/null; done
for v in $(seq 41 81); do python3 /home/claude/ocr/build4.py /home/claude/k7img/v$v /home/claude/bdrc/out$v.json > /dev/null; done
cd /home/claude/norbu-treasury
for v in 31 32 33 34 35 36 37 38 40; do fv=$(printf %02d $((v-28))); rm -rf texts/gsung-bum/chodrak-gyatso/v$fv; python3 /home/claude/ocr/imp7.py $v $((v-28)) /home/claude/k7img/v$v/works.json $( [ -f /home/claude/ocr/t$v.json ] && echo /home/claude/ocr/t$v.json ) > /dev/null; done
for v in $(seq 41 81); do fv=$(printf %02d $((v-40))); rm -rf texts/gsung-bum/mikyo-dorje-sungbum/v$fv; python3 /home/claude/ocr/imp8.py $v $((v-40)) /home/claude/k7img/v$v/works.json > /dev/null; done
echo rebuilt
