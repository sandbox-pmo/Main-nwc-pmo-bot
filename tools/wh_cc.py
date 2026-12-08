"""White Helmet Control Room data from the NORTH WEST Command Center export (an HTML page with a shared-data block).
Produces the same 'const WH' structure as wh.py, joined to the weekly project list (pno = Command Center code)."""
import re, json, datetime, collections, os

_HERE = os.path.dirname(os.path.abspath(__file__))
FLOOR_PNOS = set(json.load(open(os.path.join(_HERE, 'wh_floors.json'), encoding='utf-8')).get('floorPnos', []))


def key(s): return re.sub(r'\s+', '', str(s or '')).upper()
def clean(s): return re.sub(r'\s+', ' ', str(s or '')).strip()


def consultant(s):
    t = clean(s).lower()
    if not t or t == 'none': return 'Not assigned'
    if 'فيوتشر' in t or 'fcc' in t or 'future' in t: return 'FCC'
    if 'دورش' in t or 'dorsch' in t: return 'Dorsch'
    return clean(s)


def shared(path):
    html = open(path, encoding='utf-8').read()
    m = re.search(r'<script id="cc-shared-data"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise ValueError('not a Command Center export (no cc-shared-data block)')
    return json.loads(m.group(1))


def is_cc(path):
    try:
        return 'cc-shared-data' in open(path, encoding='utf-8', errors='ignore').read()
    except Exception:
        return False


def build(path, projects):
    d = shared(path)
    P = []; byPno = {}
    for pr in projects:                                             # the weekly project list (already without deleted contracts)
        p = dict(po=pr['po'], pno=pr['pno'], name=pr['name'], region=pr['areaEn'], reports=0, contractor=pr['contractor'] or 'Not assigned',
                 consultant=consultant(pr['consultant']), floor=pr['pno'] in FLOOR_PNOS, emps=[], obs=0, idx=len(P))
        P.append(p); byPno.setdefault(key(pr['pno']), p['idx'])
    owners = collections.defaultdict(collections.Counter)
    issuers = collections.defaultdict(lambda: {'obs': 0, 'rep': 0, 'projects': set()})
    repRows = unmatchedRep = 0
    for r in d['reports']:
        repRows += 1
        idx = byPno.get(key(r.get('projectCode')))
        who = clean(r.get('owner')) or 'Unknown'
        issuers[who]['rep'] += 1
        if idx is None: unmatchedRep += 1; continue
        P[idx]['reports'] += 1; owners[idx][who] += 1; issuers[who]['projects'].add(idx)
    obsRows = unmatchedObs = 0
    for t in d['tx']:
        obsRows += 1
        idx = byPno.get(key(t.get('projectCode')))
        who = clean(t.get('creator')) or 'Unknown'
        issuers[who]['obs'] += 1
        if idx is None: unmatchedObs += 1; continue
        P[idx]['obs'] += 1; issuers[who]['projects'].add(idx)
    for idx, c in owners.items():
        P[idx]['emps'] = [n for n, _ in c.most_common(3)]
    I = [dict(name=k, obs=v['obs'], rep=v['rep'], projects=sorted(v['projects'])) for k, v in issuers.items()]
    tot_rep = sum(p['reports'] for p in P)
    contr = collections.defaultdict(lambda: {'reports': 0, 'projects': 0})
    for p in P:
        if p['reports'] > 0: contr[p['contractor']]['reports'] += p['reports']; contr[p['contractor']]['projects'] += 1
    cons = collections.defaultdict(lambda: {'reports': 0, 'projects': 0})
    for p in P: cons[p['consultant']]['reports'] += p['reports']; cons[p['consultant']]['projects'] += 1
    reg = collections.defaultdict(lambda: {'reports': 0, 'projects': 0, 'obs': 0})
    for p in P: reg[p['region']]['reports'] += p['reports']; reg[p['region']]['projects'] += 1; reg[p['region']]['obs'] += p['obs']
    return dict(
        kpi=dict(obs=obsRows, reports=tot_rep, issuers=len(I), issuersObs=sum(1 for x in I if x['obs']), issuersRep=sum(1 for x in I if x['rep']),
                 projects=sum(1 for p in P if p['reports'] > 0), projectsAll=len(P), floors=sum(1 for p in P if p['floor']),
                 contractors=sum(1 for v in contr.values() if v['reports'] > 0)),
        projects=P, issuers=I,
        contractors=sorted([dict(name=k, **v) for k, v in contr.items()], key=lambda x: -x['reports']),
        consultants=sorted([dict(name=k, **v) for k, v in cons.items()], key=lambda x: -x['reports']),
        regions=sorted([dict(name=k, **v) for k, v in reg.items()], key=lambda x: -x['reports']),
        check=dict(obsRows=obsRows, obsUnmatched=unmatchedObs, repRows=repRows, repUnmatched=unmatchedRep),
        asOf=as_of(path))


def as_of(path):
    m = re.search(r'(\d{4})-(\d{2})-(\d{2})', os.path.basename(path))
    if not m: return ''
    return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3))).strftime('%d %b %Y')


def js(path, projects):
    d = build(path, projects)
    return 'const WH = ' + json.dumps(d, ensure_ascii=False, separators=(',', ':')) + ';\n', d
