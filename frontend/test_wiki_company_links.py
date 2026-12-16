import pandas as pd
from frontend.wiki_company_links import company_links

def test_links_and_memberships():
    m = pd.DataFrame([('1','TMPV','Tata Motors Passenger Vehicles','SECTOR','Auto'),('1','TMPV','Tata Motors Passenger Vehicles','FACTOR','Momentum'),('1','TMPV','Tata Motors Passenger Vehicles','FACTOR','Value'),('2','NVDA','NVIDIA','SECTOR','Technology'),('3','unmapped:3','Unknown','SECTOR','Other')],columns=['isin','symbol','name','category','index_name'])
    india = company_links(m.iloc[:3], 'India')
    assert len(india)==2 and set(india.Factor)=={'Momentum','Value'}
    assert set(india.Link)=={'https://www.screener.in/company/TMPV/consolidated/'}
    usa = company_links(m.iloc[3:], 'USA')
    assert len(usa)==1 and usa.iloc[0].Factor==''
    assert usa.iloc[0].Link=='https://finviz.com/stock?t=NVDA&p=d'
    assert company_links(m.iloc[:0], 'USA').empty
