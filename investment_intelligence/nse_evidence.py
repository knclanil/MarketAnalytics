"""Read-time replacement of legacy extraction, not deletion of source evidence."""
import json


def active_records(records):
    rows=[(r,json.loads(r['payload'])) for r in records]
    def key(f):
        return tuple(f.get(k) for k in ('sha','isin','context_ref','tag','scope','unit','value','end'))
    repaired={key(f) for _,f in rows if f.get('period_evidence')=='DECLARED_REPORTING_PERIOD' and f.get('sha') and f.get('context_ref') and f.get('taxonomy_verified')}
    return [r for r,f in rows if key(f) not in repaired or f.get('period_evidence')=='DECLARED_REPORTING_PERIOD']
