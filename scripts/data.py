"""Download upstream archives and reconstruct selected games locally, never vendor them."""
import argparse,copy,hashlib,json,os,urllib.request,zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ASSETS={
 'games':('https://github.com/alfworld/alfworld/releases/download/0.4.2/json_2.1.3_tw-pddl.zip','5df77ea759f2211a4106082839ddbbb790f1ba4e7d097ed732cf453f72aa36cf'),
 'annotations':('https://github.com/alfworld/alfworld/releases/download/0.2.2/json_2.1.1_json.zip','25171f16e20ad7b048c47275c45b0babf3aa1cbab29cec97387922350a9844bc')}
def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda:f.read(1024**2),b''):h.update(chunk)
    return h.hexdigest()
def dump(path,obj):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def grammar(game):return json.loads(game['grammar'].split('"""',2)[1])
def human_game(game,text):
    g=copy.deepcopy(game);parts=g['grammar'].split('"""',2);rules=json.loads(parts[1]);assert len(rules['task'])==1
    rules['task'][0]['rhs']='Your task is to: '+text;parts[1]='\n'+json.dumps(rules,ensure_ascii=False,indent=4)+'\n';g['grammar']='"""'.join(parts)
    assert all(g[k]==game[k] for k in game if k!='grammar')
    old=grammar(game);new=grammar(g);old.pop('task');new.pop('task');assert old==new
    return g

def rebuild(games_zip,annotations_zip,out):
    for key,path in [('games',games_zip),('annotations',annotations_zip)]:
        if sha(path)!=ASSETS[key][1]:raise ValueError('Archive checksum mismatch: '+key)
    out=Path(out);data=out/'alfworld';manifests=out/'manifests'
    with zipfile.ZipFile(games_zip) as games,zipfile.ZipFile(annotations_zip) as anns:
        for split in ('search','validation'):
            rows=json.loads((ROOT/'data/alfworld'/f'{split}.json').read_text())
            for row in rows:
                target=data/row['gamefile'];target.parent.mkdir(parents=True,exist_ok=True);target.write_bytes(games.read(row['gamefile']))
                row['game_sha256']=sha(target)
            dump(manifests/(split+'.json'),rows)
        evals=[]
        for level in ('L1','L2','L3'):
            for t in json.loads((ROOT/'data/alfworld'/f'{level}.json').read_text()):
                game=json.loads(games.read(t['original_gamefile']))
                if level=='L2':
                    ann=json.loads(anns.read(t['annotation_file']));text=ann['turk_annotations']['anns'][t['annotation_index']]['task_desc'].strip();game=human_game(game,text)
                path=Path('evaluation')/t['game_id']/level/'game.tw-pddl';dump(data/path,game)
                evals.append({**t,'gamefile':str(path),'game_sha256':sha(data/path),'split':'eval'})
        dump(manifests/'evaluation.json',evals)
    return {'search':50,'validation':36,'evaluation':len(evals),'clean_language':152}

def main():
    os.umask(0o077);p=argparse.ArgumentParser();sub=p.add_subparsers(dest='command',required=True)
    d=sub.add_parser('download');d.add_argument('--output',default='data/local/downloads')
    r=sub.add_parser('rebuild');r.add_argument('--games-zip',required=True);r.add_argument('--annotations-zip',required=True);r.add_argument('--output',default='data/local')
    a=p.parse_args()
    if a.command=='rebuild':print(json.dumps(rebuild(a.games_zip,a.annotations_zip,a.output)));return
    out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    for name,(url,digest) in ASSETS.items():
        target=out/url.rsplit('/',1)[1]
        if not target.exists():
            partial=target.with_suffix('.partial')
            with urllib.request.urlopen(url,timeout=120) as response,partial.open('wb') as f:
                for chunk in iter(lambda:response.read(1024**2),b''):f.write(chunk)
            if sha(partial)!=digest:raise ValueError('Downloaded archive checksum mismatch')
            partial.replace(target)
        if sha(target)!=digest:raise ValueError('Existing archive checksum mismatch')
        print(name,target.name,'verified')
if __name__=='__main__':main()
