"""Source-declared period repair; never infer duration from context identifiers."""
from collections import defaultdict
from datetime import date


def reporting_dates(root, local):
    dates=defaultdict(lambda: defaultdict(set))
    for e in root:
        tag=local(e.tag)
        if tag in ('DateOfStartOfReportingPeriod','DateOfEndOfReportingPeriod') and e.get('contextRef') and e.text:
            dates[e.get('contextRef')][tag].add(e.text.strip())
    return dates


def effective_period(start,end,declared):
    if not start or not declared:return start,end,'CONTEXT'
    a=declared.get('DateOfStartOfReportingPeriod',set()); b=declared.get('DateOfEndOfReportingPeriod',set())
    if not a and not b:return start,end,'CONTEXT'
    if len(a)!=1 or len(b)!=1: return start,end,'AMBIGUOUS'
    s=next(iter(a)); e=next(iter(b))
    try:
        if e!=end or date.fromisoformat(s)>date.fromisoformat(e):return start,end,'AMBIGUOUS'
    except ValueError:return start,end,'AMBIGUOUS'
    return s,e,'DECLARED_REPORTING_PERIOD' if s!=start else 'CONTEXT'
