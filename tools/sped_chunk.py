import re, json, sys
D='/home/claude/sped/src/'
def clean(t): return re.sub(r'\s+',' ',t).strip()
def split_long(c, maxw=380):
    w=c['text'].split()
    if len(w)<=maxw: return [c]
    # split on sentence boundaries near maxw
    sents=re.split(r'(?<=[.;:])\s+(?=\(?[A-Z0-9])',c['text']); out=[]; cur=[]
    for s in sents:
        if cur and len(' '.join(cur+[s]).split())>maxw:
            out.append(' '.join(cur)); cur=[]
        cur.append(s)
    if cur: out.append(' '.join(cur))
    return [dict(c, text=t, part=i+1, parts=len(out)) for i,t in enumerate(out)]

# ---------- Article 7 ----------
L=open(D+'a7.txt',encoding='utf-8').read().replace('\f','\n').split('\n')
hdr=re.compile(r'^511 IAC (7-\d+-[\d.]+)\s+(.*)$')
# body starts at first header followed (within 3 lines) by "Sec."
start=next(i for i,l in enumerate(L) if hdr.match(l))
a7=[];cur=None;i=start
while i<len(L):
    l=L[i].strip(); m=hdr.match(l)
    if m and not any(L[j].strip().startswith('Sec.') for j in range(i+1,min(i+4,len(L)))): m=None
    if m:
        title=m.group(2); j=i+1
        while j<len(L) and not L[j].strip().startswith('Sec.') and not hdr.match(L[j].strip()) and j<i+4 and L[j].strip():
            title+=' '+L[j].strip(); j+=1
        cur={'cite':'511 IAC '+m.group(1),'title':clean(title),'lines':[]}; a7.append(cur); i=j; continue
    if cur and l and not re.fullmatch(r'\d+',l) and not re.fullmatch(r'RULE \d+',l): cur['lines'].append(l)
    i+=1
rulenames={}
for k,l in enumerate(L[:start]):
    m=re.fullmatch(r'RULE (\d+)',l.strip())
    if m:
        n=next(x.strip() for x in L[k+1:k+4] if x.strip()); rulenames[m.group(1)]=re.sub(r'\s*\.{2,}.*$','',n).title()
chunks=[]
for c in a7:
    body=clean(' '.join(c['lines']))
    if not body or '(Repealed)' in c['title'] or body.lower().startswith('repealed'): continue
    rule=c['cite'].split('-')[1]
    chunks+=split_long({'src':'A7','sec':f"Rule {rule}: {rulenames.get(rule,'')}".strip(),'title':f"{c['cite']} {c['title']}",'cite':c['cite'],'text':body})

# ---------- Navigating the Course ----------
L=open(D+'ntc.txt',encoding='utf-8').read().replace('\f','\n').split('\n')
toc=set(); sect=''
for l in L[:400]:
    m=re.match(r'^(.+?)\.{4,}\s*\d+\s*$',l.strip())
    if m: toc.add(clean(m.group(1)).upper())
body0=next(i for i,l in enumerate(L) if l.strip()=='SECTION I')
run=re.compile(r'^([A-Z ,()&\-:]+)\s\d+$')
cur=None; out=[]; major=''
skip={'NAVIGATING THE COURSE: FINDING YOUR WAY THROUGH INDIANA’S SPECIAL EDUCATION RULES'}
appendix=next(i for i,l in enumerate(L) if l.strip()=='INDEX' and i>body0)
i=body0
while i<appendix:
    s=L[i].strip()
    if not s or s in skip or (run.match(s) and len(s)<80): i+=1; continue
    if re.fullmatch(r'SECTION [IVX]+',s):
        i+=1; t=[]
        while i<appendix and (not L[i].strip() or L[i].strip().isupper()) and not L[i].strip().startswith('511 IAC') and len(t)<6:
            if L[i].strip(): t.append(L[i].strip())
            i+=1
        major=clean(' '.join(t)).title(); continue
    up=s.upper()
    # headings: match TOC (possibly over two lines)
    two=clean(s+' '+L[i+1].strip()).upper() if i+1<len(L) else ''
    if up in toc or two in toc:
        h = s if up in toc else clean(s+' '+L[i+1].strip())
        if up not in toc: i+=1
        cur={'src':'NTC','sec':major,'title':h.title() if h.isupper() else h,'lines':[]}; out.append(cur); i+=1; continue
    if cur is None: cur={'src':'NTC','sec':major,'title':major,'lines':[]}; out.append(cur)
    if not re.fullmatch(r'511 IAC .*',s) or len(s)>60: cur['lines'].append(s)
    i+=1
for c in out:
    body=clean(' '.join(c['lines']))
    if len(body.split())<15: continue
    chunks+=split_long({'src':'NTC','sec':c['sec'],'title':c['title'],'cite':'','text':body})

# ---------- NOPS ----------
L=open(D+'nops.txt',encoding='utf-8').read().replace('\f','\n').split('\n')
pg=re.compile(r'^\d+\s*\|\s*P a g e')
cur=None; out=[]; major='Introduction'
res_i=max(i for i,l in enumerate(L) if l.strip()=='RESOURCES')
for i,l in enumerate(L[:res_i]):
    s=l.strip()
    if not s or pg.match(s) or re.fullmatch(r'\d+',s): continue
    isMajor = (s.isupper() and len(s)>12 and not s.startswith('•')) or re.match(r'^[A-Z][A-Za-z ,()\-’\']+ \(34 CFR',s)
    isQ = s.endswith('?') and len(s)<170 and not s.startswith('•') and s[0].isupper()
    if isMajor:
        major=re.sub(r'\s*\(34 CFR.*$','',s).title() if s.isupper() else re.sub(r'\s*\(34 CFR.*$','',s)
        cite=re.search(r'\((34 CFR[^)]*)\)',s)
        cur={'src':'NOPS','sec':major,'title':major,'cite':cite.group(1) if cite else '','lines':[]}; out.append(cur); continue
    if isQ:
        cur={'src':'NOPS','sec':major,'title':s,'cite':out[-1]['cite'] if out else '','lines':[]}; out.append(cur); continue
    if cur is None: cur={'src':'NOPS','sec':major,'title':'About this notice','cite':'34 CFR §300.504','lines':[]}; out.append(cur)
    cur['lines'].append(s)
for c in out:
    body=clean(' '.join(c['lines']))
    if len(body.split())<12: continue
    chunks+=split_long({'src':'NOPS','sec':c['sec'],'title':c['title'],'cite':c['cite'],'text':body})
for n,c in enumerate(chunks): c['id']=f"{c['src'].lower()}-{n:04d}"
json.dump(chunks,open(D+'chunks.json','w'),ensure_ascii=False)
import collections
print(len(chunks),collections.Counter(c['src'] for c in chunks))
print('max words',max(len(c['text'].split()) for c in chunks),'total',sum(len(c['text'].split()) for c in chunks))
