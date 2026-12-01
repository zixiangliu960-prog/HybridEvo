from pathlib import PurePosixPath
def safe_files(files):
    if not isinstance(files,dict) or len(files)>32:raise ValueError('workspace_file_count')
    if sum(len(v.encode()) for v in files.values() if isinstance(v,str))>1024**2:raise ValueError('workspace_total_bytes')
    for name,text in files.items():
        p=PurePosixPath(name)
        if not isinstance(text,str) or p.is_absolute() or '..' in p.parts or name!=str(p) or not p.parts or len(p.parts)>5:raise ValueError('workspace_path')
        if any(not x.replace('_','').replace('-','').replace('.','').isalnum() or x.startswith('.') for x in p.parts):raise ValueError('workspace_name')
        if any(str(parent) in files for parent in p.parents if str(parent)!='.'):raise ValueError('workspace_collision')
    return files
