"""Count numbered main figures/tables in an explicitly purposive JCSM sample.

No manuscript/results are edited. Cached primary JATS is copied into this audit.
Panels within a numbered figure are never counted as separate figures.
"""
from pathlib import Path
import csv,datetime,hashlib,json,re,shutil,statistics,urllib.request
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
PAPER=HERE.parents[1]
V4=PAPER/'v4_clinical_manuscript'
CACHE=HERE/'primary_xml';CACHE.mkdir(exist_ok=True)
CUTOFF=datetime.date(2026,11,7)
old=json.loads((V4/'00_journal/recent_reference_count_benchmark.json').read_text(encoding='utf8'))['articles']
specs=[dict(pmcid=r['pmcid'],doi=r['doi'],cache=r['xml_local'],sample_origin='V4 eight-paper reference benchmark') for r in old]
specs += [
    dict(pmcid='PMC12833496',doi='10.1002/jcsm.70201',sample_origin='Added community-ageing/mortality cohort'),
    dict(pmcid='PMC12894774',doi='10.1002/jcsm.70229',sample_origin='Added clinical longitudinal body-composition cohort'),
]
clinical={'PMC13129677','PMC12304731','PMC12894774'}
def txt(node):return ' '.join(''.join(node.itertext()).split()) if node is not None else ''

def parse(spec):
    pmc=spec['pmcid'];p=CACHE/(pmc+'.xml')
    url=f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/fullTextXML'
    if not p.exists():
        if spec.get('cache'):shutil.copyfile(spec['cache'],p)
        else:
            req=urllib.request.Request(url,headers={'User-Agent':'P06-JCSM-display-audit/1.0'})
            p.write_bytes(urllib.request.urlopen(req,timeout=45).read())
    b=p.read_bytes();root=ET.fromstring(b);meta=root.find('./front/article-meta')
    parents={c:a for a in root.iter() for c in a}
    def eligible(node):
        while node in parents:
            node=parents[node]
            if node.tag in {'supplementary-material','app','ref-list','sub-article'}:return False
        return True
    def displays(tag,prefix):
        out=[]
        for x in root.findall('.//'+tag):
            label=txt(x.find('label'))
            if eligible(x) and re.fullmatch(prefix+r'\s*\d+\.?',label,re.I):
                graphics=[g.get('{http://www.w3.org/1999/xlink}href') for g in x.findall('.//graphic') if g.get('content-type')!='thumb']
                out.append({'id':x.get('id'),'label':label,'caption':txt(x.find('caption')),'graphics':graphics})
        assert len({x['label'] for x in out})==len(out)
        numbers=sorted(int(re.search(r'\d+',x['label']).group()) for x in out)
        assert numbers==list(range(1,len(out)+1)),(pmc,tag,numbers)
        return out
    figures=displays('fig',r'(?:FIGURE|FIG\.?)');tables=displays('table-wrap','TABLE')
    dates=[]
    for d in meta.findall('pub-date'):
        year=int(d.findtext('year'));month=int(d.findtext('month') or 1);day=int(d.findtext('day') or 1)
        date=datetime.date(year,month,day)
        dates.append({'date':date.isoformat(),'precision':'day' if d.findtext('day') else 'month' if d.findtext('month') else 'year','attributes':d.attrib})
        assert date<=CUTOFF,(pmc,'future publication',date)
    assert dates and all(d['date'][:4] in {'2025','2026'} for d in dates),(pmc,dates)
    title=txt(meta.find('title-group/article-title'))
    doi=next(txt(x) for x in meta.findall('article-id') if x.get('pub-id-type')=='doi')
    assert doi.lower()==spec['doi'].lower()
    assert root.get('article-type')=='research-article',(pmc,root.get('article-type'))
    return dict(title=title,doi=doi,year=dates[0]['date'][:4],publication_dates=dates,pmcid=pmc,article_type=root.get('article-type'),
        article_categories=[txt(x) for x in meta.findall('article-categories/subj-group/subject')],
        sample_origin=spec['sample_origin'],population_stratum='Specialist clinical cohort' if pmc in clinical else 'Population/community cohort',
        main_figures=len(figures),main_tables=len(tables),total_main_displays=len(figures)+len(tables),
        figures=figures,tables=tables,
        main_figure_crossreference_ids=sorted(set(x.get('rid') for x in root.findall('.//xref') if x.get('ref-type')=='fig' and x.get('rid') in {f['id'] for f in figures})),
        article_url=f'https://pmc.ncbi.nlm.nih.gov/articles/{pmc}/',doi_url='https://doi.org/'+doi,xml_url=url,xml_file=str(p),xml_sha256=hashlib.sha256(b).hexdigest(),
        counting_method='Primary article JATS fig/table-wrap with consecutive Arabic main labels; ancestors supplementary-material/app/ref-list/sub-article excluded; no supplementary attached files counted; all subpanels remain one numbered figure.')

records=[parse(s) for s in specs]
def stats(rows):
    return {field:dict(mean=statistics.mean(r[field] for r in rows),median=statistics.median(r[field] for r in rows),minimum=min(r[field] for r in rows),maximum=max(r[field] for r in rows)) for field in ['main_figures','main_tables','total_main_displays']}
community=[r for r in records if r['population_stratum']=='Population/community cohort']
data={'checked_on':str(CUTOFF),'sampling':'Purposive sample of ten recent original observational JCSM articles: eight retained from the earlier reference benchmark, plus two relevant 2026 cohorts. Not a random sample, journal-wide mean or acceptance predictor.','n':len(records),'statistics':stats(records),'population_community_subset':{'n':len(community),'statistics':stats(community)},'articles':records}
(HERE/'recent_main_display_benchmark.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
fields=['title','doi','year','pmcid','population_stratum','sample_origin','main_figures','main_tables','total_main_displays','main_figure_labels','main_table_labels','publication_dates','article_type','article_url','doi_url','xml_url','xml_sha256','counting_method']
with (HERE/'recent_main_display_benchmark.csv').open('w',encoding='utf-8-sig',newline='') as h:
    w=csv.DictWriter(h,fieldnames=fields);w.writeheader()
    for r in records:
        row={k:r.get(k,'') for k in fields};row['main_figure_labels']='; '.join(x['label'] for x in r['figures']);row['main_table_labels']='; '.join(x['label'] for x in r['tables']);row['publication_dates']='; '.join(x['date'] for x in r['publication_dates']);w.writerow(row)
print(json.dumps({'n':len(records),'statistics':data['statistics'],'population_community_subset':data['population_community_subset'],'rows':[{k:r[k] for k in ['pmcid','title','main_figures','main_tables','total_main_displays','publication_dates']} for r in records]},indent=2,ensure_ascii=False))
