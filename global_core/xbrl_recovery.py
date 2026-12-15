"""Strict source-context recovery. XBRL numeric values are already in declared units."""
from collections import Counter
from decimal import Decimal, InvalidOperation
from nse_extractor import ET, X, MAP, local, scope, period
import json
from .xbrl_context import reporting_dates, effective_period
EXTRA={'EmployeeBenefitExpense':('PNL','EMPLOYEE_EXPENSE'),'EmployeesCost':('PNL','EMPLOYEE_EXPENSE'),'PurchasesOfStockInTrade':('PNL','STOCK_PURCHASES'),'ChangesInInventoriesOfFinishedGoodsWorkInProgressAndStockInTrade':('PNL','INVENTORY_CHANGE'),'ProfitLossForThePeriod':('PNL','NET_PROFIT'),'GrossProfit':('PNL','GROSS_PROFIT'),'CostOfSales':('PNL','COGS')}
def metadata(root,tag):
    return {e.text.strip().upper() for e in root if local(e.tag)==tag and e.text and e.text.strip()}
def extract(raw,symbol,isin,ends,filing_scope='UNKNOWN',all_periods=False):
    root=ET.fromstring(raw); issues=Counter(); facts=[]
    if root.tag!=f'{{{X}}}xbrl': raise ValueError('Not XBRL')
    symbols=metadata(root,'Symbol'); isins=metadata(root,'ISIN'); scopes={scope(s) for s in metadata(root,'NatureOfReportStandaloneConsolidated')}
    if (symbols and symbols!={symbol}) or (isins and isins!={isin}): return [],{'document_identity_conflict':1}
    if len(scopes)>1 or (scopes and filing_scope!='UNKNOWN' and filing_scope not in scopes):return [],{'scope_conflict':1}
    sc=next(iter(scopes),filing_scope)
    contexts={}; units={}; declared=reporting_dates(root,local)
    for c in root.findall(f'{{{X}}}context'):
        cid=c.get('id'); ident=c.find(f'.//{{{X}}}identifier'); p=c.find(f'{{{X}}}period')
        if ident is None or p is None or cid in contexts:issues['invalid_context']+=1;contexts[cid]=None;continue
        entity=(ident.text or '').strip().upper(); scheme=ident.get('scheme','').lower()
        valid=(entity==isin if 'isin' in scheme else entity==symbol if 'symbol' in scheme else symbols=={symbol} and isins=={isin} if 'scripcode' in scheme else False)
        start=p.findtext(f'{{{X}}}startDate'); end=p.findtext(f'{{{X}}}endDate') or p.findtext(f'{{{X}}}instant'); dims=[]; cs=sc
        for e in c.iter():
            if local(e.tag) in ('explicitMember','typedMember'):
                axis=e.get('dimension','').lower(); member=scope(local(e.text or ''))
                if 'consolidatedandstandalone' in axis and member!='UNKNOWN':cs=member if cs in ('UNKNOWN',member) else 'UNKNOWN'
                else:dims.append(ET.tostring(e,encoding='unicode'))
        contexts[cid]=(valid,start,end,cs,dims,entity,scheme)
    for u in root.findall(f'{{{X}}}unit'):
        measures=[local(e.text or '') for e in u.iter() if local(e.tag)=='measure']; units[u.get('id')]='INR/share' if measures==['INR','shares'] and u.find(f'{{{X}}}divide') is not None else 'INR' if measures==['INR'] else 'OTHER'
    for e in root:
        if not e.get('unitRef'):continue
        tag=local(e.tag); mapping=EXTRA.get(tag,MAP.get(tag));
        if tag=='BankBalanceOtherThanCashAndCashEquivalents':mapping=('BS','OTHER_BANK_BALANCES')
        c=contexts.get(e.get('contextRef'))
        if c is None:issues['unresolved_context']+=1;continue
        if not mapping:issues['unmapped_tag']+=1;continue
        valid,start,end,cs,dims,entity,scheme=c
        original_start=start
        start,end,period_evidence=effective_period(start,end,declared.get(e.get("contextRef")))
        if period_evidence=="AMBIGUOUS":issues["ambiguous_reporting_dates"]+=1;continue
        if period_evidence=="DECLARED_REPORTING_PERIOD":issues["corrected_context_period"]+=1
        if not valid:issues['identity_unverified']+=1;continue
        if cs not in (('CONSOLIDATED','STANDALONE') if all_periods else ('CONSOLIDATED',)):issues['not_consolidated']+=1;continue
        if dims:issues['dimensional_fact']+=1;continue
        try:
            pt='ANNUAL' if symbol=='NESTLEIND' and start=='2023-01-01' and end=='2024-03-31' else period(start,end); statement,code=mapping; unit=units.get(e.get('unitRef'))
            if end not in ends or pt not in (('ANNUAL','INSTANT','QUARTERLY','HALF_YEARLY','NINE_MONTHS') if all_periods else ('ANNUAL','INSTANT')):issues['outside_annual_target']+=1;continue
            if (statement=='BS')!=(pt=='INSTANT') and code!='CASH_BALANCE':issues['statement_period_mismatch']+=1;continue
            if unit!=('INR/share' if code.endswith('EPS') else 'INR'):issues['unit_mismatch']+=1;continue
            v=Decimal((e.text or '').strip());
            if not v.is_finite():raise ValueError('nonfinite')
            facts.append(dict(tag=e.tag,statement=statement,code=code,start=start or '',end=end,period=pt,scope=cs,dimensions='[]',entity=entity,identifier_scheme=scheme,unit=unit,value=format(v,'f'),raw_value=e.text,decimals=e.get('decimals'),context_ref=e.get('contextRef'),context_start=original_start or '',context_end=end,period_evidence=period_evidence,status='CANDIDATE'))
        except (ValueError,TypeError,InvalidOperation):issues['invalid_value_or_period']+=1
    return facts,dict(issues)
