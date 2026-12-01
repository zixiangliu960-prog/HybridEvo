from pathlib import PurePosixPath
import json
from .single import ProposalError,no_leak
def parse_flat(content):
    value=json.loads(content)
    if not isinstance(value,dict) or set(value)!={'hypothesis','files'}:raise ProposalError('expected_hypothesis_and_files')
    if not isinstance(value['hypothesis'],str) or not 1<=len(value['hypothesis'])<=4000:raise ProposalError('invalid_hypothesis')
    files=value['files']
    if not isinstance(files,dict) or 'agent.py' not in files or not 1<=len(files)<=32:raise ProposalError('invalid_files')
    for name,source in files.items():
        path=PurePosixPath(name)
        if (not isinstance(source,str) or path.is_absolute() or '..' in path.parts or name!=str(path)
            or path.suffix!='.py' or any(not part.replace('_','').replace('.','').isalnum() for part in path.parts)):
            raise ProposalError('unsafe_file_name_or_content')
    if any(str(parent) in files for name in files for parent in PurePosixPath(name).parents if str(parent)!='.'):
        raise ProposalError('file_directory_collision')
    if sum(len(s.encode()) for s in files.values())>100000:raise ProposalError('source_package_too_large')
    no_leak(json.dumps(value,ensure_ascii=False))
    return value
