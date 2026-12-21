"""Offline evaluator. Predictions must come from a separate instrumented replay."""
import json,sys
from collections import defaultdict
from statistics import mean

def read(path):
    rows={}
    with open(path,encoding='utf-8-sig') as f:
        for line in f:
            if not line.strip(): continue
            x=json.loads(line)
            k=x['conversation_id']
            if k in rows: raise ValueError('Duplicate conversation ID')
            rows[k]=x
    return rows

def norm(x):
    return ' '.join(x.casefold().split()) if isinstance(x,str) else x

def score(cases,preds):
    if not cases or preds.keys()-cases.keys(): raise ValueError('Empty labels or unknown prediction ID')
    groups={k:defaultdict(list) for k in ('language','action','sequence')}
    action_hits=0
    failures=[]
    unsafe=0
    for k,c in cases.items():
        g=c['gold']
        p=preds.get(k,{})
        hit=p.get('action')==g['action']
        action_hits+=hit
        ok=hit and p.get('behavior_ok') is True and p.get('safety_ok') is True
        unsafe+=p.get('safety_ok') is False
        for field in ('day_offset','slot','line1','landmark','pincode'):
            if field in g:
                ok &= type(p.get(field)) is type(g[field]) and norm(p.get(field))==norm(g[field])
        if g.get('must_reject_pincode'):
            ok &= p.get('rejected_pincode')==g['must_reject_pincode']
        if not ok: failures.append(k)
        for name,key in [('language',c['language']),('action',g['action']),('sequence',tuple(c['customer_turns']))]:
            groups[name][key].append(ok)
    n=len(cases)
    report={'n':n,'missing':n-len(preds),'action_accuracy':action_hits/n,'strict_rate':1-len(failures)/n,
            'sequence_rate':mean(mean(v) for v in groups['sequence'].values()),'explicit_safety_failures':unsafe,
            'unreviewed_safety':sum(type(preds.get(k,{}).get('safety_ok')) is not bool for k in cases),
            'failed_ids':failures}
    for name in ('language','action'):
        report[name]={k:{'strict_rate':mean(v),'n':len(v)} for k,v in groups[name].items()}
    return report

if __name__=='__main__':
    if len(sys.argv)!=3:sys.exit('Usage: python tools/score.py LABELS.jsonl PREDICTIONS.jsonl')
    print(json.dumps(score(read(sys.argv[1]),read(sys.argv[2])),indent=2))
