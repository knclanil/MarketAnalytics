"""Conservative taxonomy-aware replay, statement candidates and coverage. No inferred facts."""
import argparse, json, hashlib, sys
from pathlib import Path
from collections import Counter, defaultdict
from decimal import Decimal
from .taxonomy_registry import registry, XI, local
from .annual_recovery import metadata, ET, publish, Warehouse
from .xbrl_recovery import extract
from nse_extractor import MAP
from .xbrl_recovery import EXTRA
PT='{http://www.xbrl.org/2003/instance}periodType'

def index(reg):
    out=defaultdict(set)
    for c in reg['concepts']:
        out['{'+c['namespace']+'}'+c['name']].add(c.get(PT,''))
    return out

def normalize(raw,symbol,isin,concepts):
    root=ET.fromstring(raw)
    ends={e.text for c in root.findall(XI+'context') for e in c.iter() if e.tag in (XI+'endDate',XI+'instant') and e.text}
    facts,issues=extract(raw,symbol,isin,ends,all_periods=True)
    issues=Counter(issues); result=[]
    for e in root:
        if e.get("unitRef") and local(e.tag) not in MAP and local(e.tag) not in EXTRA and local(e.tag)!="BankBalanceOtherThanCashAndCashEquivalents":
            issues["unmapped_tag:"+e.tag]+=1
    for f in facts:
        expected='instant' if f['period']=='INSTANT' else 'duration'
        if concepts.get(f['tag'])!={expected}:
            issues['taxonomy_period_unverified']+=1;continue
        result.append(f)
    return result,dict(issues)

def reconcile(facts):
    groups=defaultdict(lambda:defaultdict(set))
    for f in facts:groups[(f['symbol'],f['scope'],f['start'],f['end'],f['period'])][f['code']].add(Decimal(f['value']))
    out=[]
    for key,g in sorted(groups.items()):
        def val(k):return next(iter(g[k])) if len(g[k])==1 else None
        conflicts=sorted(k for k,v in g.items() if len(v)>1)
        checks={}; ratios={}
        for name,total,parts in [('balance','ASSETS',['LIABILITIES','EQUITY']),('cash_flow','NET_CHANGE_BEFORE_FX',['CFO','CFI','CFF']),('cash_fx','NET_CHANGE',['NET_CHANGE_BEFORE_FX','FX'])]:
            vals=[val(total)]+[val(k) for k in parts]
            if None not in vals:checks[name]=str(vals[0]-sum(vals[1:]))
        revenue=val('REVENUE'); gross=val('GROSS_PROFIT'); cost=val('COGS')
        if revenue is not None and revenue>0:
            if gross is None and cost is not None:gross=revenue-cost
            if gross is not None and not conflicts:ratios['gross_margin_pct']=str(100*gross/revenue)
            if val('NET_PROFIT') is not None and not conflicts:ratios['net_margin_pct']=str(100*val('NET_PROFIT')/revenue)
        out.append(dict(zip(('symbol','scope','start','end','period'),key),codes=sorted(g),conflicts=conflicts,residuals=checks,ratio_candidates=ratios,status='REVIEW_REQUIRED'))
    return out

def main():
    p=argparse.ArgumentParser();p.add_argument('--live',action='store_true');p.add_argument('--out',default='taxonomy-financial-output');a=p.parse_args();out=Path(a.out);out.mkdir(exist_ok=True)
    reg=registry('taxonomy-source/archive.zip'); concepts=index(reg); identities={}; w=None
    if a.live:
        w=Warehouse();state=w.manifest(); identities={r['symbol']:r['isin'] for r in w.client.list_rows(w.client.get_table(state['tables']['dm_company']['target'])) if r['active']}
    facts=[]; reports=[]
    for path in sorted(Path('recovery-fixtures').glob('*.xml')):
        raw=path.read_bytes();root=ET.fromstring(raw); symbols=metadata(root,'Symbol');isins=metadata(root,'ISIN');symbol=next(iter(symbols)) if len(symbols)==1 else '';isin=identities.get(symbol) if a.live else next(iter(isins)) if len(isins)==1 else None
        if not symbol or not isin:reports.append(dict(file=path.name,issues={'identity_unavailable':1},facts=0));continue
        rows,issues=normalize(raw,symbol,isin,concepts);reports.append(dict(file=path.name,issues=issues,facts=len(rows)))
        facts.extend(dict(f,symbol=symbol,isin=isin,sha=hashlib.sha256(raw).hexdigest()) for f in rows)
    unique={json.dumps(f,sort_keys=True) for f in facts}; records=[dict(id=hashlib.sha256(s.encode()).hexdigest(),payload=s) for s in sorted(unique)]
    facts=[json.loads(r['payload']) for r in records]; coverage=reconcile(facts)
    for name,data in [('reports',reports),('coverage',coverage)]: (out/(name+'.json')).write_text(json.dumps(data,indent=2))
    (out/'facts.jsonl').write_text(''.join(json.dumps(r)+'\n' for r in records))
    summary=dict(filings=len(reports),facts=len(records),groups=len(coverage),identity_mode='warehouse' if a.live else 'document_only',published_evidence=publish(w,records) if w else 0,canonical_updated=False)
    (out/'summary.json').write_text(json.dumps(summary,indent=2));print(summary)
if __name__=='__main__':main()
