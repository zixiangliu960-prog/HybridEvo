import os
from pathlib import Path
import yaml
CONFIG={}

def configure(path=None,values=None):
    global CONFIG
    os.umask(0o077)
    CONFIG=dict(values if values is not None else yaml.safe_load(Path(path).read_text()))
    CONFIG.setdefault('run_dir','runs/default')
    CONFIG.setdefault('representation','hybrid')
    CONFIG.setdefault('rounds',20)
    CONFIG.setdefault('seed',1)
    CONFIG.setdefault('environment','fixture')
    CONFIG.setdefault('fake',True)
    CONFIG['run_dir']=str(Path(CONFIG['run_dir']).resolve())
    Path(CONFIG['run_dir']).mkdir(parents=True,exist_ok=True)
    if 'held_out_markers' not in CONFIG:
        import json
        markers=set()
        for key in ('validation_manifest','evaluation_manifest'):
            if not CONFIG.get(key) or not Path(CONFIG[key]).is_file():continue
            rows=json.loads(Path(CONFIG[key]).read_text())
            if isinstance(rows,dict):rows=rows.get('games',[])
            for row in rows:
                if row.get('id'):markers.add(row['id'])
                path=row.get('original_gamefile',row.get('gamefile'))
                if path:
                    markers.update([path,str(Path(path).parent),Path(path).parent.name])
        CONFIG['held_out_markers']=sorted(markers)
    return CONFIG

def current():
    if not CONFIG:raise RuntimeError('Load an explicit configuration first')
    return CONFIG
