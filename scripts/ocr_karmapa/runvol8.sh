#!/bin/sh
v=$1; fv=$((v-40)); mode=${2:-auto}
while ! grep -q "v$v done" /home/claude/k7img/ocr.log; do sleep 20; done
cd /home/claude
if [ "$mode" = stream ]; then python3 /home/claude/ocr/build5.py /home/claude/k7img/v$v /home/claude/bdrc/out$v.json | tail -2
else out=$(python3 /home/claude/ocr/build4.py /home/claude/k7img/v$v /home/claude/bdrc/out$v.json | tail -3); echo "$out"
  if echo "$out" | grep -q WHOLE; then cp /home/claude/k7img/v$v/works.json /home/claude/k7img/v$v/works_whole.json
    r=$(python3 /home/claude/ocr/build5.py /home/claude/k7img/v$v /home/claude/bdrc/out$v.json); echo "$r"
    python3 -c "import re,sys;m=re.search(r'(\d+) leaves -> (\d+) works; merged (\d+)','$r');sys.exit(0 if m and int(m[3])<0.3*int(m[1]) else 1)" || cp /home/claude/k7img/v$v/works_whole.json /home/claude/k7img/v$v/works.json
  fi
fi
cd /home/claude/norbu-treasury && git pull -q --rebase && rm -rf texts/gsung-bum/mikyo-dorje-sungbum/v$(printf %02d $fv) && python3 /home/claude/ocr/imp8.py $v $fv /home/claude/k7img/v$v/works.json $( [ -f /home/claude/ocr/t$v.json ] && echo /home/claude/ocr/t$v.json ) && grep -h "^title:" texts/gsung-bum/mikyo-dorje-sungbum/v$(printf %02d $fv)/*.md | head -60
git add -A texts/gsung-bum/mikyo-dorje-sungbum gsung-bum/mikyo-dorje-sungbum && git commit -qm "米觉多杰全集第${fv}函（《历代噶玛巴文集汇编》第${v}函 OCR）" && (git -c push.negotiate=true push -q origin HEAD || (git pull -q --rebase && git -c push.negotiate=true push -q origin HEAD)); git status -sb | head -1
