"""Serializable candidate packages and immutable runtime entry points."""
import ast,gzip,hashlib,json
from pathlib import Path
from ..io import put,load
from ..models import capacity_counter
from ..config import current

FILES=('core.py','principles.md','knowledge.json')
def knowledge_text(entries):return json.dumps(entries,ensure_ascii=False,separators=(',',':')) if entries else ''
def package(source,group='hybrid'):
    source=Path(source)
    if group=='hybrid':files={n:(source/n).read_text() for n in FILES};raw=json.dumps(files,sort_keys=True,ensure_ascii=False).encode()
    else:
        files={str(p.relative_to(source)):p.read_text() for p in sorted(source.rglob('*.py')) if p.name not in ('agent.py','rsi_resolve.py')}
        if '_v2_impl.py' in files:files['agent.py']=files.pop('_v2_impl.py')
        elif 'core.py' in files:files['agent.py']=files.pop('core.py')
        elif (source/'agent.py').exists():files['agent.py']=(source/'agent.py').read_text()
        files=dict(sorted(files.items()));raw='\n'.join(files.values()).encode()
    return {'files':files,'gzip_bytes':len(gzip.compress(raw,mtime=0)),'lines':sum(len(s.splitlines()) for n,s in files.items() if n.endswith('.py')),'sha256':hashlib.sha256(raw).hexdigest()}

def materialize(path,files,group='hybrid'):
    from ..proposers.files import safe_files
    safe_files(files)
    if group=='hybrid':
        assert set(files)==set(FILES),'Expected exactly core.py, principles.md, knowledge.json'
    else:
        assert 'agent.py' in files and all(n.endswith('.py') for n in files)
        assert not any(n.split('/')[0] in ('rsi_resolve.py','_v2_impl.py','rsi_resolve','_v2_impl') for n in files)
    assert sum(len(s.encode()) for s in files.values())<=100000
    path=Path(path)
    if path.exists() and any(path.iterdir()):raise ValueError('Refusing to overwrite a materialized candidate')
    for n,s in files.items():put(path/('_v2_impl.py' if group!='hybrid' and n=='agent.py' else n),s)
    if group=='hybrid':put(path/'_v2_impl.py','from core import make_agent\n')
    put(path/'agent.py','from _v2_impl import make_agent\n')
    put(path/'rsi_resolve.py',(Path(__file__).parent/'resolver.py').read_text())
    return path

def content_stats(source,group='hybrid',port=None,count=None):
    count=count or capacity_counter();p=package(source,group)
    for n,s in p['files'].items():
        if n.endswith('.py'):ast.parse(s)
    result={k:v for k,v in p.items() if k!='files'}
    if group=='hybrid':
        k=json.loads(p['files']['knowledge.json']);assert isinstance(k,list)
        assert all(isinstance(x,dict) and set(x)=={'id','text','source'} and isinstance(x['id'],str) and isinstance(x['text'],str) and isinstance(x['source'],(str,list)) for x in k),'invalid knowledge schema'
        assert len({x['id'] for x in k})==len(k),'duplicate knowledge id'
        from ..eval.engine import tasks
        allowed={t['id'] for t in tasks('train')}
        assert all(set([x['source']] if isinstance(x['source'],str) else x['source'])<=allowed for x in k),'source must be supplied training episode IDs'
        pt=count(p['files']['principles.md']);kt=count(knowledge_text(k)) if k else 0
        result.update(knowledge_entries=len(k),principles_tokens=pt,knowledge_tokens=kt,language_tokens=pt+kt)
        assert len(k)<=30 and pt<=600 and kt<=2000,'knowledge_capacity_exceeded'
    return result

def inspect(source,group='hybrid',port=None,count=None):
    from ..sandbox.runner import Sandbox,SandboxError
    try:stats=content_stats(source,group,count=count)
    except (AssertionError,SyntaxError) as e:raise SandboxError(str(e)) from e
    with Sandbox(source,mode='check'):pass
    return stats

def reference(source,evals,val=None):return {'source':str(source),'evals':[str(p) for p in evals],'val':str(val) if val else None}
def parent_summary(parent):
    summaries=[load(Path(p)/'summary.json') for p in parent['evals']]
    result=load(Path(parent['evals'][0])/'summary.json')
    result['train']['success']=sum(s['train']['success'] for s in summaries)/len(summaries)
    for t in result['train']['types']:
        result['train']['types'][t]['success']=sum(s['train']['types'][t]['success'] for s in summaries)/len(summaries)
    return result

def parent_outcomes(parent):
    batches=[[r for r in load(Path(p)/'results.json') if r['split']=='train'] for p in parent['evals']]
    assert all(len(b)==current().get('search_size',50) for b in batches)
    return {r['id']:sum(next(z['success'] for z in b if z['id']==r['id']) for b in batches)/len(batches) for r in batches[0]}
