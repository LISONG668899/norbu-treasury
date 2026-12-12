import re, pyewts
from pyewts.ACIP import ACIPtoEWTS
W = pyewts.pyewts()

def acip_to_bo(raw):
    t = raw.replace('\r', '')
    t = re.sub(r'[^\x20-\x7e\n]', '', t)
    t = re.sub(r'\[[^\]\[]{0,300}\]', ' ', t)      # editorial comments
    t = t.replace('[', '').replace(']', '')          # stray brackets
    t = t.replace('/', '')                           # ACIP corrections markers left raw
    seen = [False]
    def pm(m):
        if not seen[0]:
            seen[0] = True
            return ' ' + re.sub(r'@\w+', '', m.group(0)) + ' '
        return ' '                                   # later page fronts: drop yig mgo
    t = re.sub(r'@\w+\s*(?:[*#]+\s*,?\s*,?\s*)?', pm, t)
    t = re.sub(r'\s+', ' ', t).strip()
    out = W.toUnicode(ACIPtoEWTS(t))
    out = out.replace('༎', '། །').replace('༑', '།')
    out = re.sub(r'ང།', 'ང་།', out)
    return re.sub(r'\s+', ' ', out).strip()

def wylie_title(s):
    return W.toUnicode(ACIPtoEWTS(s.strip(' +'))).strip()
