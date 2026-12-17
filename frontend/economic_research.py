import json,os
from pathlib import Path
import pandas as pd
import streamlit as st

@st.cache_data(ttl=300)
def load(repo,token,local):
    from frontend.data import Reader
    return json.loads(Reader(repo,token,local).get('research.json','economic-research-data'))

def render(repo,token):
    st.title('Economic Research & Commentary')
    st.caption('Original institutional publications and empirical research, in one reading library.')
    tabs=st.tabs(['Latest publications','Historical evidence','Source health'])
    try: snapshot=load(repo,token,os.getenv('RESEARCH_LOCAL',''))
    except Exception: snapshot={'publications':[],'health':[],'updated':'Not published'}
    with tabs[0]:
        st.caption('Collection timestamp: '+snapshot['updated']+' | Descriptions are publisher feed excerpts, not independent analysis.')
        rows=sorted(snapshot['publications'],key=lambda r:r['last_seen'])
        latest={r['id']:r for r in rows}; rows=list(latest.values())
        a,b,c=st.columns([1,1,2])
        region=a.selectbox('Source geography',['All','Global','USA','India'])
        kinds=b.multiselect('Source type',sorted({r['type'] for r in rows}))
        q=c.text_input('Search research').casefold()
        rows=[r for r in rows if (region=='All' or r['region']==region) and (not kinds or r['type'] in kinds) and q in ' '.join(str(r.get(k,'')) for k in ['title','author','institution','description']).casefold()]
        rows.sort(key=lambda r:r.get('published') or '',reverse=True)
        from frontend.design_system import metric_ribbon
        metric_ribbon(st,[('Matching publications',len(rows),None),('Institutions',len({r['institution'] for r in rows}),None),('RBI publications',sum('reserve bank of india' in r['institution'].casefold() or r['institution'].casefold().startswith('rbi') for r in rows),None),('Dated publications',sum(bool(r.get('published')) for r in rows),None)])
        if not rows:st.info('No matching publications. Run the Economic research collection workflow to populate the archive.')
        if rows:
            st.download_button('Export filtered publications',pd.DataFrame(rows).to_csv(index=False),'economic-research.csv','text/csv')
            page=st.number_input('Page',1,max(1,(len(rows)+19)//20),1)
            for r in rows[(page-1)*20:page*20]:
                with st.container(border=True):
                    st.subheader(r['title']);st.caption(f"{r['institution']} | {r['author'] or 'Author not supplied'} | {r['published'] or 'Publication date unavailable'}")
                    st.write(r['description']);st.link_button('Read original publication',r['url'])
    with tabs[1]:
        st.caption('Seed bibliography, not independently reproduced results. No performance figures are inferred.')
        evidence=pd.DataFrame(json.loads((Path(__file__).resolve().parents[1]/'economic_research/evidence.json').read_text()))
        st.dataframe(evidence,hide_index=True,column_config={'url':st.column_config.LinkColumn('Original study')})
        st.download_button('Export evidence bibliography',evidence.to_csv(index=False),'research-evidence.csv','text/csv')
    with tabs[2]:
        st.caption('Source geography is the publisher classification, not necessarily the subject of each article.')
        st.dataframe(pd.DataFrame(snapshot['health']),hide_index=True)
        st.write('Configured candidate sources')
        st.dataframe(pd.DataFrame(json.loads((Path(__file__).resolve().parents[1]/'economic_research/sources.json').read_text())),hide_index=True,column_config={'url':st.column_config.LinkColumn('Feed')})
