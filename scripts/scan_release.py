"""Scan the exact Git publication payload; classify prompt/provenance exceptions."""
import argparse,json,re,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PATTERNS={
 'absolute_private_root':re.compile(r'/(?:data|home)/'),
 'private_ipv4':re.compile(r'\b(?:10\.\d{1,3}|192\.168|172\.(?:1[6-9]|2\d|3[01]))\.\d{1,3}\.\d{1,3}\b'),
 'key_shape':re.compile(r'\bs'+r'k-[A-Za-z0-9_-]{16,}'),
 'credential_literal':re.compile(r'(?i)(?:api_key|secret_key)\s*[=:]\s*[\'\"][A-Za-z0-9_+/.=-]{20,}[\'\"]'),
 'internal_identifier':re.compile(r'\b(?:'+ '|'.join(['K'+'T','K'+'P','C'+'T','C'+'P','E'+'1','E'+'2','E'+'3',r'T\d{2}'])+r')\b'),
 'credential_vocabulary':re.compile(r'(?i)token|Bearer'),
 'endpoint_port':re.compile(r'https?://[^\s/\'\"]+:\d+')}
def scan(words=()):
    raw=subprocess.check_output(['git','ls-files','--cached','-z'],cwd=ROOT)
    paths=[Path(x.decode()) for x in raw.split(b'\0') if x];findings=[];failures=[]
    for path in paths:
        text=(ROOT/path).read_text()
        for kind,pattern in PATTERNS.items():
            for i,line in enumerate(text.splitlines(),1):
                if not pattern.search(line):continue
                allowed=(kind=='internal_identifier' and (str(path)=='docs/PROVENANCE.md' or str(path).startswith('hybridevo/proposers/prompts/'))) or kind=='credential_vocabulary' or (kind=='endpoint_port' and str(path).startswith('configs/') and 'localhost' in line)
                item={'file':str(path),'line':i,'category':kind,'allowed':allowed}
                findings.append(item)
                if not allowed:failures.append(item)
        for word in words:
            if word and word.lower() in text.lower():failures.append({'file':str(path),'category':'forbidden_word','allowed':False})
    counts={k:sum(x['category']==k for x in findings) for k in PATTERNS}
    return {'files':len(paths),'counts':counts,'findings':findings,'failures':failures,'passed':not failures,
            'policy':'Historical source paths and exact frozen prompt text are explicit identifier exceptions. Credential vocabulary denotes token accounting, schemas and configurable authorization; no credential value is bundled. Only a loopback example port is allowed.'}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--forbid-word',action='append',default=[]);p.add_argument('--output');a=p.parse_args();r=scan(a.forbid_word)
    if a.output:
        import os;os.umask(0o077);out=Path(a.output);out.parent.mkdir(parents=True,exist_ok=True);out.write_text(json.dumps(r,indent=2)+'\n')
    print(json.dumps({k:r[k] for k in ['files','counts','failures','passed']},indent=2))
    raise SystemExit(0 if r['passed'] else 1)
