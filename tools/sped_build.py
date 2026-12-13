import json,re,os
c=json.load(open('/home/claude/sped/src/chunks.json'))
fix={'511 Iac 7-44-6)':'Interim Alternative Educational Setting for Weapons, Drugs, or Serious Bodily Injury','§300.532; 511 Iac 7-44-7)':'Interim Alternative Educational Setting for Risk of Harm',"The Public School'S Expense":'Unilateral Placement in a Nonpublic School at Public Expense'}
def tidy(t):
    t=fix.get(t,t); t=re.sub(r'\s*\((511 Iac|34 CFR)[^)]*\)\s*$','',t)
    for a,b in [('Iac','IAC'),('Iep','IEP'),('Ferpa','FERPA'),('Fape','FAPE'),('Ccc','CCC'),('Iaes','IAES')]: t=re.sub(r'\b'+a+r'\b',b,t)
    return t.replace("'S ","'s ").replace('Parentallyplaced','Parentally-Placed')
for x in c: x['sec']=tidy(x['sec']); x['title']=tidy(x['title'])
old=json.load(open('/home/claude/sped/app/kb.json'))
kb={'version':old['version'],'sources':old['sources'],'chunks':[{k:x[k] for k in ['id','src','sec','title','cite','text']} for x in c],'resources':old['resources']}
json.dump(kb,open('/home/claude/sped/app/kb.json','w'),ensure_ascii=False)
print(len(kb['chunks']),os.path.getsize('/home/claude/sped/app/kb.json'))
