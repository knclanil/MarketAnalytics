"""Historical research scores; latest revision, not point-in-time. Missing inputs stay missing."""
import numpy as np
import pandas as pd

MODELS={'piotroski':'Piotroski F-Score','gross_profitability':'Novy-Marx gross profitability','accruals':'Cash-flow accrual ratio (Sloan-inspired)','quality_score':'Fundamental quality (custom)','momentum_score':'Fundamental momentum (custom)','safety_score':'Financial safety (custom)','earnings_score':'Earnings quality (custom)','combined_score':'Combined fundamentals (custom)'}

def calculate(history, identities):
    x=history.loc[history.frequency.eq('annual')].copy()
    x['company_id']=x.company_id.astype(str)
    ids=identities[['market','company_id','industry']].copy();ids.company_id=ids.company_id.astype(str)
    x=x.merge(ids.drop_duplicates(),on=['market','company_id'],how='left',validate='many_to_one')
    x.period_end=pd.to_datetime(x.period_end);x=x.sort_values(['market','company_id','period_end']).reset_index(drop=True)
    x['year']=x.period_end.dt.year
    x=x.loc[~x.duplicated(['market','company_id','year'],False)].copy()
    def v(k):return pd.to_numeric(x[k],errors='coerce') if k in x else pd.Series(np.nan,index=x.index)
    def ratio(a,b):return a/b.where(b.gt(0))
    def prior(s):
        g=x.groupby(['market','company_id']);p=s.groupby([x.market,x.company_id]).shift();return p.where((x.period_end-g.period_end.shift()).dt.days.between(350,380))
    eligible=~x.industry.fillna('Unknown').str.contains('bank|financ|insurance|reit|real estate|unknown',case=False,regex=True)
    assets=v('assets'); revenue=v('revenue'); income=v('income'); ocf=v('ocf')
    roa=ratio(income,prior(assets)); gm=ratio(v('gross'),revenue); turnover=ratio(revenue,prior(assets)); leverage=ratio(v('long_debt'),(assets+prior(assets))/2); liquidity=ratio(v('current_assets'),v('current_liabilities'))
    def signal(name,a,b,lower=False):
        if not isinstance(b,pd.Series):b=pd.Series(b,index=x.index)
        x[name]=(a.lt(b) if lower else a.gt(b)).astype(float).where(a.notna()&b.notna()&eligible)
    for name,a,b,lower in [('f_roa',roa,0,False),('f_ocf',ocf,0,False),('f_roa_change',roa,prior(roa),False),('f_accrual',ratio(ocf,prior(assets)),roa,False),('f_leverage',leverage,prior(leverage),True),('f_liquidity',liquidity,prior(liquidity),False),('f_margin',gm,prior(gm),False),('f_turnover',turnover,prior(turnover),False)]:signal(name,a,b,lower)
    issuance=v('verified_common_equity_issuance');x['f_issuance']=issuance.eq(0).astype(float).where(issuance.ge(0)&eligible)
    signals=[k for k in x if k.startswith('f_')];x['piotroski_inputs']=x[signals].notna().sum(axis=1);x['piotroski']=x[signals].sum(axis=1,min_count=9)
    x['gross_profitability']=ratio(v('gross'),assets).where(eligible);x['accruals']=ratio(income-ocf,(assets+prior(assets))/2).where(eligible)
    def percentile(s):return s.where(eligible).groupby([x.market,x.industry,x.year]).transform(lambda a:a.rank(pct=True)*100 if a.count()>=5 else a*np.nan)
    def composite(name, series):
        scores=pd.concat([percentile(s) for s in series],axis=1);x[name+'_inputs']=scores.notna().sum(axis=1);x[name]=scores.mean(axis=1).where(scores.notna().all(axis=1))
    composite('quality_score',[v('operating_margin'),v('roic'),v('fcf_margin'),x.gross_profitability])
    composite('momentum_score',[v('revenue_growth'),v('operating_margin')-prior(v('operating_margin')),v('fcf_margin')-prior(v('fcf_margin')),v('roic')-prior(v('roic')),-(v('debt_assets')-prior(v('debt_assets')))])
    composite('safety_score',[-v('debt_assets'),v('interest_coverage'),liquidity])
    composite('earnings_score',[-x.accruals,v('cash_conversion')])
    x['combined_score']=x[['quality_score','momentum_score','safety_score','earnings_score']].mul([.3,.3,.2,.2]).sum(axis=1,min_count=4)
    x['vintage']='LATEST_NOT_PIT';return x
