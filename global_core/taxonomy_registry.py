"""Offline registry and filing audit. No remote schema resolution or inferred contexts."""
import argparse, hashlib, io, json, zipfile
from collections import Counter, defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET
XSD='{http://www.w3.org/2001/XMLSchema}'
XL='{http://www.w3.org/1999/xlink}'
XI='{http://www.xbrl.org/2003/instance}'
def local(s): return s.rsplit('}',1)[-1]
def registry(path):
    out={k:[] for k in ('packages','schemas','concepts','labels','relationships','references','errors')}
    with zipfile.ZipFile(path) as outer:
        for name in outer.namelist():
            if not name.lower().endswith('.zip'): continue
            raw=outer.read(name); pkg=name; out['packages'].append(dict(package=pkg,sha256=hashlib.sha256(raw).hexdigest()))
            with zipfile.ZipFile(io.BytesIO(raw)) as inner:
                for f in inner.namelist():
                    if not f.lower().endswith(('.xml','.xsd')):continue
                    try: root=ET.fromstring(inner.read(f))
                    except ET.ParseError as e:out['errors'].append(dict(package=pkg,file=f,error=str(e)));continue
                    base=dict(package=pkg,file=f)
                    if root.tag==XSD+'schema':
                        ns=root.get('targetNamespace',''); out['schemas'].append(dict(base,namespace=ns))
                        for e in root:
                            if e.tag==XSD+'element' and e.get('name'):out['concepts'].append(dict(base,namespace=ns,**e.attrib))
                            if local(e.tag) in ('import','include','redefine'):out['references'].append(dict(base,kind=local(e.tag),attributes=e.attrib))
                    for link in root.iter():
                        if link.get(XL+'type')!='extended':continue
                        loc=defaultdict(list); resources=defaultdict(list)
                        for e in link:
                            if e.get(XL+'type')=='locator':loc[e.get(XL+'label')].append(e.get(XL+'href'))
                            if e.get(XL+'type')=='resource':resources[e.get(XL+'label')].append(dict(text=''.join(e.itertext()),attributes=e.attrib))
                        for e in link:
                            if e.get(XL+'type')!='arc':continue
                            row=dict(base,kind=local(e.tag),role=link.get(XL+'role'),attributes=e.attrib,source=loc.get(e.get(XL+'from'),[]),target=loc.get(e.get(XL+'to'),[]),resources=resources.get(e.get(XL+'to'),[]))
                            out['relationships'].append(row)
                            if row['kind']=='labelArc':out['labels'].append(row)
    return out

def audit(folder,reg):
    concepts={(c['namespace'],c['name']) for c in reg['concepts']}; reports=[]
    for p in sorted(Path(folder).glob('*.xml')):
        root=ET.parse(p).getroot(); contexts=Counter(e.get('id') for e in root.findall(XI+'context')); counts=Counter(); namespaces=Counter(); missing=Counter()
        for e in root:
            if not e.get('unitRef'):continue
            ns,tag=e.tag[1:].split('}',1) if e.tag.startswith('{') else ('',e.tag); namespaces[ns]+=1
            counts['numeric']+=1
            counts['known_concept' if (ns,tag) in concepts else 'unknown_concept']+=1
            if contexts[e.get('contextRef')]!=1:counts['invalid_context']+=1;missing[e.get('contextRef')]+=1
        reports.append(dict(file=p.name,counts=dict(counts),namespaces=dict(namespaces),unresolved=dict(missing),schema_refs=[e.get(XL+'href') for e in root if local(e.tag)=='schemaRef']))
    return reports

def main():
    p=argparse.ArgumentParser();p.add_argument('archive');p.add_argument('--filings',default='recovery-fixtures');p.add_argument('--out',default='taxonomy-output');a=p.parse_args(); out=Path(a.out);out.mkdir(parents=True,exist_ok=True);r=registry(a.archive); reports=audit(a.filings,r)
    for k,v in r.items():
        with (out/(k+'.jsonl')).open('w') as f:
            for row in v:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    (out/'filing-audit.json').write_text(json.dumps(reports,indent=2)); totals=Counter();
    for row in reports:totals.update(row['counts'])
    summary=dict(registry={k:len(v) for k,v in r.items()},filings=len(reports),facts=dict(totals),relationship_types=dict(Counter(x['kind'] for x in r['relationships'])));(out/'summary.json').write_text(json.dumps(summary,indent=2));print(json.dumps(summary))
if __name__=='__main__':main()
