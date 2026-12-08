from pathlib import Path
import urllib.request,urllib.parse,json,concurrent.futures,xml.etree.ElementTree as ET,statistics,datetime,time
BASE=Path(__file__).resolve().parents[1];R=BASE/'03_references';J=BASE/'00_journal';R.mkdir(exist_ok=True,parents=True);J.mkdir(exist_ok=True,parents=True)
C=R/'public_metadata_cache';C.mkdir(exist_ok=True)
def fetch(url,path):
    if path.exists():return path.read_bytes()
    req=urllib.request.Request(url,headers={'User-Agent':'P06-reference-verification/1.0 (academic manuscript audit)'})
    err=None
    for k in range(3):
        try:
            b=urllib.request.urlopen(req,timeout=40).read();path.write_bytes(b);return b
        except Exception as e:err=e;time.sleep(.5*(k+1))
    raise err
def epmc(doi):
    url='https://www.ebi.ac.uk/europepmc/webservices/rest/search?'+urllib.parse.urlencode({'query':'DOI:"'+doi+'"','format':'json','resultType':'core','pageSize':5})
    d=json.loads(fetch(url,C/(doi.replace('/','_')+'_epmc.json')))
    rows=[r for r in d['resultList']['result'] if r.get('doi','').lower()==doi.lower()]
    return rows[0] if rows else None
def crossref(doi):
    url='https://api.crossref.org/works/'+urllib.parse.quote(doi,safe='')
    d=json.loads(fetch(url,C/(doi.replace('/','_')+'_crossref.json')));return d['message']
BENCHMARK=['10.1002/jcsm.13723','10.1002/jcsm.13788','10.1002/jcsm.70078','10.1002/jcsm.13824','10.1002/jcsm.70353','10.1002/jcsm.70272','10.1002/jcsm.70292','10.1002/jcsm.70024']
def bench(doi):
    e=epmc(doi);assert e and e.get('pmcid'),(doi,e)
    pmc=e['pmcid'];u=f'https://www.ebi.ac.uk/europepmc/webservices/rest/{pmc}/fullTextXML';p=C/(pmc+'.xml')
    root=ET.fromstring(fetch(u,p));refs=root.findall('./back/ref-list/ref')
    cats=[''.join(x.itertext()) for x in root.findall('./front/article-meta/article-categories/subj-group/subject')]
    if not refs:refs=root.findall('./back//ref-list/ref')
    if not refs:
        lists=root.findall('.//ref-list');assert len(lists)==1
        refs=lists[0].findall('ref')
    return dict(doi=doi,title=e['title'],year=e['pubYear'],pmcid=pmc,pmid=e['id'],journal=e['journalInfo']['journal']['title'],article_categories=cats,article_type=root.attrib.get('article-type'),reference_count=len(refs),last_reference_label=''.join(refs[-1].find('label').itertext()) if refs[-1].find('label') is not None else refs[-1].attrib.get('id'),method='count primary JATS ref-list/ref; some Europe PMC conversions place it within body instead of back; all8 have one main reference list; supplementary attached files excluded',url='https://pmc.ncbi.nlm.nih.gov/articles/'+pmc+'/',xml_url=u,xml_local=str(p),reference_labels=[''.join(x.find('label').itertext()) if x.find('label') is not None else x.attrib.get('id') for x in refs])
def main():
    results=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        fs={pool.submit(bench,d):d for d in BENCHMARK}
        for f in concurrent.futures.as_completed(fs):
            try:r=f.result();results.append(r);print('COUNT',r['doi'],r['reference_count'],r['article_categories'],flush=True)
            except Exception as e:print('ERROR',fs[f],repr(e),flush=True)
    results.sort(key=lambda x:BENCHMARK.index(x['doi']));v=[r['reference_count'] for r in results]
    summary=dict(checked_on='2026-11-07',sampling='Purposive sample of eight recent JCSM original observational articles on muscle function, ageing, body weight or clinical prognosis; not a random journal-wide estimate',n=len(results),mean=statistics.mean(v) if v else None,median=statistics.median(v) if v else None,range=[min(v),max(v)] if v else None,articles=results)
    (J/'recent_reference_count_benchmark.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False),encoding='utf-8')
    print('SUMMARY',summary['n'],summary['mean'],summary['median'],summary['range'],flush=True)
if __name__=='__main__':main()
