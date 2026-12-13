"""Unit-explicit calculations; no inferred source mappings."""
import math

def ratio(a,b,scale=100):
    return None if a is None or b is None or b<=0 else scale*a/b

def debt_stabilizer(debt,interest,growth):
    if any(v is None for v in (debt,interest,growth)) or growth<=-100:return None
    return debt*(interest-growth)/(100+growth)

def reserve_months(reserves,annual_imports):
    return ratio(reserves,annual_imports,12)

def concentration(values):
    if not values or any(v is None or v<0 for v in values) or sum(values)<=0:return None
    return sum((v/sum(values))**2 for v in values)

def price_return(current,previous):
    r=ratio(current,previous)
    return None if r is None else r-100

def drawdowns(values):
    peak=None; out=[]
    for v in values:
        if v is None or v<=0:out.append(None);continue
        peak=v if peak is None else max(peak,v)
        out.append(price_return(v,peak))
    return out
