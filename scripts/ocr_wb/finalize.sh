#!/bin/sh
# usage: finalize.sh VOL  -- swap in Woodblock2b text, rebuild works, re-import (no commit)
v=$1; d=/home/claude/k7img/v$v
[ -f $d/txt_wb/.done ] || { echo "v$v not done"; exit 1; }
if [ ! -d $d/txt_tess ]; then mv $d/txt $d/txt_tess && cp -r $d/txt_wb $d/txt; fi
cd /home/claude
if [ $v = 39 ]; then python3 /home/claude/ocr/build5.py $d /home/claude/bdrc/out$v.json | tail -1
else out=$(python3 /home/claude/ocr/build4.py $d /home/claude/bdrc/out$v.json | tail -2); echo "$out"
  if echo "$out" | grep -q WHOLE; then cp $d/works.json $d/works_whole.json
    r=$(python3 /home/claude/ocr/build5.py $d /home/claude/bdrc/out$v.json); echo "$r"
    python3 -c "import re,sys;m=re.search(r'(\d+) leaves -> (\d+) works; merged (\d+)','$r');sys.exit(0 if m and int(m[3])<0.3*int(m[1]) else 1)" || cp $d/works_whole.json $d/works.json
  fi
fi
cd /home/claude/norbu-treasury
if [ $v -le 40 ]; then fv=$((v-28)); rm -rf texts/gsung-bum/chodrak-gyatso/v$(printf %02d $fv); python3 /home/claude/ocr/imp7.py $v $fv $d/works.json $( [ -f /home/claude/ocr/t$v.json ] && echo /home/claude/ocr/t$v.json ) > /dev/null
else fv=$((v-40)); rm -rf texts/gsung-bum/mikyo-dorje-sungbum/v$(printf %02d $fv); python3 /home/claude/ocr/imp8.py $v $fv $d/works.json $( [ -f /home/claude/ocr/t$v.json ] && echo /home/claude/ocr/t$v.json ) > /dev/null; fi
echo "finalized v$v"
