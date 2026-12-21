"""Read local pilot files and print aggregate counts only."""
import json, sys
from pathlib import Path
from collections import Counter
root=Path(sys.argv[1] if len(sys.argv)>1 else 'private')
def read(name):
    return [json.loads(line) for line in (root/(name+'.jsonl')).read_text(encoding='utf8').splitlines() if line.strip()]
events=read('ndr_events')
cases=read('sample_conversations')
print('NDRs',len(events),'brands',len(set(x['brand'] for x in events)))
print('Reasons',Counter(x['reason_code'] for x in events))
print('Preferences',Counter(x['customer']['preferred_language'] for x in events))
print('Cases',len(cases),'brands',len(set(x['brand'] for x in cases)))
print('Languages',Counter(x['language'] for x in cases))
print('Actions',Counter(x['gold']['action'] for x in cases))
print('Distinct sequences',len(set(tuple(x['customer_turns']) for x in cases)))
print('PIN correction cases',sum(bool(x['gold'].get('must_reject_pincode')) for x in cases))
if len(events)!=2000 or len(cases)!=300:
    sys.exit('Unexpected pilot version. Verify files before benchmarking.')
