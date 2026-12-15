"""Evidence-preserving conflict diagnosis; never infer a revision from recency."""
from decimal import Decimal
import json


def resolve(facts):
    values={(f.get('start',''), Decimal(f['value'])) for f in facts}
    if len(values)==1:
        return next(iter(values))[1], 'AGREEMENT'
    if len({f.get('start','') for f in facts})>1:
        return None, 'REPORTING_DURATION_MISMATCH'
    # Explicit exchange-verified supersession only; legacy evidence has no such link.
    hashes={f.get('sha') for f in facts}
    for f in facts:
        superseded=set(f.get('verified_supersedes',[]))
        if f.get('revision_verified') is True and f.get('sha') and None not in hashes and hashes-{f['sha']} <= superseded:
            current={Decimal(g['value']) for g in facts if g.get('sha')==f['sha']}
            if len(current)==1:
                return next(iter(current)), 'VERIFIED_REVISION'
    if len({f.get('tag') for f in facts})>1:
        return None, 'TAXONOMY_MAPPING_REVIEW'
    if len(hashes)==1 and None not in hashes:
        return None, 'WITHIN_FILING_DISAGREEMENT'
    return None, 'CROSS_FILING_DISAGREEMENT_UNVERIFIED'


def evidence(facts):
    return json.dumps([{k:f.get(k) for k in ('sha','source','tag','start','end','value','decimals','context_ref','context_start','context_end','period_evidence','scope','unit','dimensions')} for f in facts],sort_keys=True)
