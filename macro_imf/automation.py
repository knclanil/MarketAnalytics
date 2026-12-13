"""Bounded scheduled collection using the existing IMF store and checkpoints."""
import argparse, json, time
from urllib.parse import urlencode
from .production import Store, Pilot, catalog, structure, normalize, digest, now, XML, CSV

def identity(flow):
    return [flow[k] for k in ('agency','id','version')]

def run(args):
    p=Pilot(args.out); s=Store(); completed=s.done(); errors=[]; results=[]
    deadline=time.monotonic()+args.seconds
    def put(table, rows):
        s.put(table, rows)
    try:
        flows=catalog(p.fetch('/structure/dataflow/*/*/*',XML,'catalogue.xml'))
        if not flows: raise ValueError('Empty catalogue')
        put('dataflows',[dict(f,id=digest(f),flow_id=f['id']) for f in flows])
        put('agencies',[dict(id=a) for a in sorted({f['agency'] for f in flows})])
        # Metadata is collected for every version; historical collection is opt-in by exact ID.
        selected=[f for f in flows if not args.dataset or f['id'] in args.dataset]
        if not selected: raise ValueError('No matching datasets')
        tasks=0
        for f in sorted(selected,key=lambda f:identity(f)):
            ref='/'.join(identity(f)); key=digest(['automation-v1',identity(f),args.mode,args.start,args.end])
            if key in completed or tasks>=args.limit or time.monotonic()>=deadline: continue
            tasks+=1
            try:
                raw=p.fetch('/structure/dataflow/'+ref+'?references=all',XML,key+'.xml')
                dims,meta=structure(raw,f)
                put('metadata',[dict(m,id=digest(m)) for m in meta])
                put('data_structures',[dict(id=digest(identity(f)),flow=ref,dimensions=dims)])
                if args.mode=='backfill':
                    params={k:v for k,v in [('startPeriod',args.start),('endPeriod',args.end)] if v}
                    data=p.fetch('/data/dataflow/'+ref+'/'+'.'.join('*' for _ in dims)+'?'+urlencode(params),CSV,key+'.csv')
                    rows=normalize(data,f,dims,now())
                    put('observations',rows)
                    put('series',[dict(id=r['series_id'],flow=ref,dimensions=r['dimensions']) for r in {r['series_id']:r for r in rows}.values()])
                    s.reconcile('observations',[r['id'] for r in rows])
                    results.append(dict(flow=ref,observations=len(rows),status='persisted; completeness unverified'))
                put('collection_checkpoint',[dict(id=key,flow=ref,mode=args.mode,retrieved=now())])
            except Exception as e: errors.append(dict(flow=ref,error=str(e)))
    except Exception as e: errors.append(dict(stage='pipeline',error=str(e)))
    finally:
        (p.out/'automation-report.json').write_text(json.dumps(dict(errors=errors,results=results,requests=p.log),indent=2))
    return not errors

if __name__=='__main__':
    a=argparse.ArgumentParser(); a.add_argument('--mode',choices=['catalogue','backfill'],default='catalogue'); a.add_argument('--dataset',action='append'); a.add_argument('--start'); a.add_argument('--end'); a.add_argument('--limit',type=int,default=5); a.add_argument('--seconds',type=int,default=900); a.add_argument('--out',default='imf-production'); args=a.parse_args()
    if args.mode=='backfill' and not (args.dataset and args.start and args.end): a.error('Backfill requires explicit dataset and bounded dates')
    if not 1<=args.limit<=20 or not 1<=args.seconds<=1800: a.error('Invalid workload limits')
    raise SystemExit(0 if run(args) else 1)
