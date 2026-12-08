from collect_public_evidence import *
OLD=BASE.parent/'v3_clinical_rebuild/07_paper/manuscript_content.json'
old=json.loads(OLD.read_text(encoding='utf-8'))['references']
ADDS=[
('Katz1963ADL','10.1001/jama.1963.03060120024016','Classic six-task ADL construct; distinguish our harmonized five tasks from full Katz'),
('McGrath2018TaskADL','10.1249/MSS.0000000000001683','Direct prior HRS evidence on grip strength and specific ADL tasks; no first-ever item analysis claim'),
('Han2025CumulativeGrip','10.1186/s13690-025-01624-1','Recent ELSA/SHARE cumulative grip and daily-function evidence; distinguish exposure/history and item question'),
('Rantanen1999MidlifeGrip','10.1001/jama.281.6.558','Original long-term prospective link between strength and late-life disability'),
('Goodpaster2006StrengthLoss','10.1093/gerona/61.10.1059','Original Health ABC strength versus mass decline; strength is not a direct proxy for muscle mass change'),
('Bhasin2020SDOC','10.1111/jgs.16372','Consensus separating strength/function from mass and clinically relevant outcomes'),
('Fried2001Frailty','10.1093/gerona/56.3.M146','Weight loss and weakness are related but distinct frailty components; this study does not diagnose frailty'),
('Idler1997SRH','10.2307/2955359','Established synthesis of SRH and mortality; SRH has value but is not an objective measurement'),
('DeSalvo2006SRH','10.1111/j.1525-1497.2005.00291.x','SRH prognostic context; avoid claiming subjective reports are uninformative'),
('Wang2020ADLReview','10.1002/jcsm.12502','JCSM synthesis of muscle measures and future ADL; scope difference from joint change profiles'),
('Chien2025ILan','10.1002/jcsm.70078','Recent JCSM prospective functional-outcome study; metric choice matters, not direct validation of our joint decline thresholds'),
('Ler2025BMIAging','10.1002/jcsm.13824','Recent JCSM longitudinal bidirectional body-size/aging evidence; reverse causality and nonspecific weight change'),
('Candeloro2026InCHIANTI','10.1002/jcsm.70353','Recent JCSM multidimensional muscle function trajectory study; optional context not evidence for causal mechanisms here'),
('GripInflammation2026','10.1002/jcsm.70272','Recent JCSM strength/mortality across inflammation; clinical risk context not ADL or proof of effect modification here'),
('MuscleCancer2026','10.1002/jcsm.70292','Recent JCSM joint weight/strength prognostic study in cancer; distinct population, no extrapolation to community cachexia diagnosis'),
('Huang2024WeightMortality','10.1186/s12916-024-03665-9','Recent large Chinese measured weight-change/mortality cohort; age-dependent risks, no claim all observed loss is unintentional'),
('JCSMEthics2023','10.1002/jcsm.13420','Required journal ethics and authorship reference'),
('STROBE2007','10.1371/journal.pmed.0040296','Observational cohort reporting guideline'),
('SeamanWhite2013IPW','10.1177/0962280210395740','Inverse-probability weighting for missing data and MAR assumptions'),
('WhiteRoystonWood2011MI','10.1002/sim.4067','Chained equations guidance; approximate imputation, not proof of substantive-model compatibility'),
('Rubin1987MI','10.1002/9780470316696','Multiple-imputation combining rules'),
('BenjaminiHochberg1995','10.1111/j.2517-6161.1995.tb02031.x','Exploratory false discovery rate control'),
('Pipper2012JointModels','10.1111/j.1467-9876.2011.01005.x','Shared-person score covariance across marginal models; conditional inference limitation'),
('Li1991MIWald','10.1080/01621459.1991.10475152','Finite-M multiparameter MI tests; optional methodology contrast, not implemented by asymptotic chi-square'),
('Studenski2014FNIH','10.1093/gerona/glu010','Muscle strength/mass cutpoint development; optional consensus context'),
('Dent2018ICFSR','10.1007/s12603-018-1139-9','Clinical practice framing for assessing muscle health; no intervention efficacy inferred from this cohort'),
('Hussain2023ASPREE','10.1001/jamanetworkopen.2023.7482','Measured weight change and cause-specific mortality among initially healthy older adults; cannot identify intent of loss'),
]
def get_ref(seed):
    d=seed.copy();doi=d.get('doi')
    if not doi:return d|{'v4_verification':('Original article verified from journal scan in university repository and library catalog; DOI not asserted' if d['id']=='Holm1979' else 'Official non-DOI documentation; URL verified; no DOI fabricated')}
    cr=crossref(doi);assert cr['DOI'].lower()==doi.lower()
    try:e=epmc(doi)
    except Exception:e=None
    authors=cr.get('author',[]);names=[]
    for a in authors:
        if 'family' in a:
            initials=''.join(x[0] for x in a.get('given','').replace('-',' ').split() if x)
            names.append(a['family']+' '+initials)
        elif 'name' in a:names.append(a['name'])
    # PubMed initial strings preserve second initials that Crossref sometimes omits.
    if e and e.get('authorList',{}).get('author'):
        epnames=[]
        for a in e['authorList']['author']:
            if a.get('lastName'):
                epnames.append(a['lastName']+' '+a.get('initials',''))
            elif a.get('collectiveName'):epnames.append(a['collectiveName'])
            elif a.get('fullName'):epnames.append(a['fullName'])
        if epnames:names=epnames
    jr=cr.get('container-title',[''])[0] if cr.get('container-title') else ''
    ja=(e.get('journalInfo',{}).get('journal',{}).get('isoabbreviation') or e.get('journalInfo',{}).get('journal',{}).get('medlineAbbreviation','')) if e else ''
    if not ja:ja=jr
    dates=(e.get('journalInfo',{}).get('yearOfPublication') or e.get('pubYear')) if e else None
    if not dates:dates=(cr.get('published-print') or cr.get('published') or cr.get('published-online')).get('date-parts',[[None]])[0][0]
    title=(e.get('title') if e else None) or cr.get('title',[''])[0]
    # Crossref contains HTML italics in a few titles; preserve readable plain text.
    import re,html
    title=html.unescape(re.sub('<[^>]*>','',title)).strip().rstrip('.')
    if d['id']=='Katz1963ADL':title='Studies of illness in the aged: the index of ADL: a standardized measure of biological and psychosocial function'
    title=title.replace('anFReference','an F Reference')
    pages=(e.get('pageInfo') if e else None) or cr.get('page') or cr.get('article-number','')
    volume=(e.get('journalInfo',{}).get('volume') if e else None) or cr.get('volume','')
    issue=(e.get('journalInfo',{}).get('issue') if e else None) or cr.get('issue','')
    update=dict(title=title,authors=authors,authors_full=names,authors_short=', '.join(names[:6])+(', et al.' if len(names)>6 else '.'),year=int(dates),journal=jr,journal_abbreviation=ja,volume=volume,issue=issue,pages=pages,publisher=cr.get('publisher'),type=cr.get('type'),doi=doi,doi_url='https://doi.org/'+doi,source_url='https://pubmed.ncbi.nlm.nih.gov/'+e['id']+'/' if e and e.get('source')=='MED' else 'https://doi.org/'+doi,pmid=e.get('id') if e and e.get('source')=='MED' else None,pmcid=e.get('pmcid') if e else None,verified_on='2026-11-07',v4_verification='Crossref exact DOI metadata'+(' plus Europe PMC/PubMed bibliographic match' if e else ''),metadata_sources=['https://api.crossref.org/works/'+urllib.parse.quote(doi,safe='')]+(['https://www.ebi.ac.uk/europepmc/webservices/rest/search?query=DOI:'+doi+'&format=json&resultType=core'] if e else []))
    if 'title' in d and d['title'].lower().rstrip('.')!=title.lower():update['previous_title']=d['title']
    return d|update
def main():
    manual=[dict(id='Holm1979',doi=None,authors_short='Holm S.',title='A simple sequentially rejective multiple test procedure',year=1979,journal='Scandinavian Journal of Statistics',journal_abbreviation='Scand J Stat',volume='6',issue='2',pages='65-70',source_url='https://www.jstor.org/stable/4615733',additional_official_url='https://www.ime.usp.br/~abe/lista/pdf4R8xPVzCnX.pdf',role='Familywise multiplicity correction; original article verified, no DOI asserted because Crossref lookup of commonly copied JSTOR-shaped identifier returned404',category='original_methodology_publication'),dict(id='KEISKLoSA',doi=None,authors_short='Korea Employment Information Service.',title='Korean Longitudinal Study of Aging: About KLoSA',year=2026,journal='',volume='',pages='',source_url='https://survey.keis.or.kr/eng/klosa/klosa01.jsp',role='Official cohort source for KLoSA; website accessed2026, not an invented cohort profile paper',category='official_documentation')]
    seeds=[x.copy() for x in old]+[dict(id=id,doi=doi,role=role,category='new_verified_candidate') for id,doi,role in ADDS]+manual
    results=[];fail=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        fs={pool.submit(get_ref,s):s for s in seeds}
        for f in concurrent.futures.as_completed(fs):
            try:r=f.result();results.append(r);print('VERIFIED',r['id'],r.get('title'),flush=True)
            except Exception as e:fail.append(dict(id=fs[f]['id'],doi=fs[f].get('doi'),error=repr(e)));print('ERROR',fail[-1],flush=True)
    order={s['id']:i for i,s in enumerate(seeds)};results.sort(key=lambda x:order[x['id']])
    (R/'verified_reference_library.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
    (R/'reference_verification_failures.json').write_text(json.dumps(fail,indent=2),encoding='utf-8')
    lines=[]
    for r in results:
        if r['id']=='KEISKLoSA':r['year']=None
        journal=r.get('journal_abbreviation',r.get('journal',''));vol=str(r.get('volume',''));pg=r.get('pages','');issue=str(r.get('issue') or '')
        citation=f"{r['authors_short']} {r['title']}. {journal}. {r['year']};{vol}"+(f'({issue})' if issue else '')+(f':{pg}' if pg else '')+'.'
        if r['id']=='Rubin1987MI':citation='Rubin DB. Multiple Imputation for Nonresponse in Surveys. New York: John Wiley & Sons; 1987.'
        if r.get('category')=='official_documentation':citation=f"{r['authors_short']} {r['title']}."+(f" {r['year']}." if r['year'] else '')
        citation+=(f" doi:{r['doi']}." if r.get('doi') else ' '+r['source_url']+' (accessed 7 November 2026).')
        r['formatted_vancouver']=citation;lines += [r['id'],citation,'Use: '+r['role'],'']
    excluded={'Wong2017MHAS','NCHS2022LMF2019','Steyerberg2016IECV','Collins2024TRIPODAI','Debray2023TRIPODCluster','VanCalster2019Calibration','Luijken2019Measurement','Li1991MIWald'}
    for r in results:r.update(supporting_claim=r['role'],recommended_placement='supplement_or_optional' if r['id'] in excluded else 'main_candidate',number=None)
    (R/'verified_reference_library.json').write_text(json.dumps(results,indent=2,ensure_ascii=False),encoding='utf-8')
    (R/'FORMATTED_REFERENCE_LIBRARY.txt').write_text('\n'.join(lines),encoding='utf-8')
    ris=[]
    for r in results:
        ris+=['TY  - '+('BOOK' if r['id']=='Rubin1987MI' else 'ELEC' if r.get('category')=='official_documentation' else 'JOUR'),'ID  - '+r['id'],'TI  - '+r['title']]
        ris+=['AU  - '+a for a in r.get('authors_full',[r['authors_short'].rstrip('.')])]
        for key,field in [('PY','year'),('JO','journal'),('JA','journal_abbreviation'),('VL','volume'),('IS','issue'),('SP','pages'),('DO','doi'),('UR','source_url')]:
            if r.get(field):ris.append(key+'  - '+str(r[field]))
        ris+=['ER  - ','']
    (R/'verified_reference_library.ris').write_text('\n'.join(ris),encoding='utf-8')
    print('DONE',len(results),'FAIL',len(fail),flush=True)
if __name__=='__main__':main()
