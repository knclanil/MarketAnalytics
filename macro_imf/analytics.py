"""Pure calculations. Inputs must already be aligned and unit-compatible."""
import math
import statistics

def growth(current, previous, annualization=1):
    if current is None or previous is None or previous<=0 or current<0: return None
    return 100*((current/previous)**annualization-1)

def ratio(numerator, denominator):
    return None if numerator is None or denominator is None or denominator<=0 else 100*numerator/denominator

def regime(growth_change, inflation_change, threshold=0):
    if growth_change is None or inflation_change is None: return None
    if abs(growth_change)<=threshold or abs(inflation_change)<=threshold: return 'Neutral'
    return {(True,True):'Reflation',(True,False):'Goldilocks',(False,True):'Stagflation',(False,False):'Disinflationary slowdown'}[growth_change>0,inflation_change>0]

def concentration(values):
    if not values or any(v is None or v<0 for v in values) or sum(values)==0: return None
    total=sum(values); return sum((v/total)**2 for v in values)

def forecast_errors(pairs):
    errors=[f-a for f,a in pairs if f is not None and a is not None]
    if not errors:return None
    return dict(n=len(errors),bias=statistics.mean(errors),mae=statistics.mean(map(abs,errors)),rmse=math.sqrt(statistics.mean(e*e for e in errors)))
