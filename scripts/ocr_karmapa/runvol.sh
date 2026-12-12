#!/bin/sh
# usage: runvol.sh VOL  -- waits for OCR, builds, imports, commits, pushes
v=$1; fv=$((v-28))
while ! grep -q "v$v done" /home/claude/k7img/ocr.log; do sleep 20; done
cd /home/claude && python3 /home/claude/ocr/build4.py /home/claude/k7img/v$v /home/claude/bdrc/out$v.json | tail -4
cd /home/claude/norbu-treasury && git pull -q --rebase && python3 /home/claude/ocr/imp7.py $v $fv /home/claude/k7img/v$v/works.json $( [ -f /home/claude/ocr/t$v.json ] && echo /home/claude/ocr/t$v.json ) && grep -h "^title:" texts/gsung-bum/chodrak-gyatso/v$(printf %02d $fv)/*.md | head -40
git add texts/gsung-bum/chodrak-gyatso gsung-bum/chodrak-gyatso && git commit -qm "却扎嘉措文集第${fv}函（《历代噶玛巴文集汇编》第${v}函 OCR）" && (git -c push.negotiate=true push -q origin HEAD || (git pull -q --rebase && git -c push.negotiate=true push -q origin HEAD)); git status -sb | head -1
