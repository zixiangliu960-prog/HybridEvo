"""Command-line entry point for HybridEvo.

Subcommands:
- ``gate`` / ``tool-gate``: run pre-flight OS sandbox security probes.
- ``evolve``: execute the search-split harness evolution loop.
- ``evaluate``: evaluate a single materialized harness (pass ``--harness``
  with a fresh ``run_dir`` to test a different candidate).
- ``generate-playbook``: synthesize the optional optimizer playbook from
  six explicitly listed evolution chain roots.
"""
import argparse,json,os
from pathlib import Path
from .config import configure
from .io import load,dump

def main():
    """Parse CLI arguments, load explicit YAML config, and dispatch subcommand."""
    os.umask(0o077)
    p=argparse.ArgumentParser();p.add_argument('command',choices=['gate','tool-gate','evolve','evaluate','generate-playbook'])
    p.add_argument('--config',required=True);p.add_argument('--harness');a=p.parse_args();c=configure(a.config)
    if a.command=='gate':
        from .sandbox.gate import main as gate
        result=gate();print(json.dumps({'passed':result['passed'],'tests':len(result['tests'])}));return
    if a.command=='tool-gate':
        from .sandbox.tool_gate import main as gate
        gate();return
    if a.command=='evolve':
        from .evolve.chain import run
        print(json.dumps(run()));return
    if a.command=='generate-playbook':
        from .proposers.playbook import generate
        generate();return
    from .harness.package import package,materialize,inspect
    from .eval.engine import Evaluator,tasks
    source=Path(a.harness or c.get('initial_harness','baselines/initial'));materialized=Path(c['run_dir'])/'evaluation-source'
    files=package(source,c['representation'])['files']
    if not materialized.exists():materialize(materialized,files,c['representation'])
    elif package(materialized,c['representation'])['files']!=files:raise ValueError('Use a fresh run_dir for a different evaluated harness')
    if c['environment']=='scienceworld':
        from .eval.scienceworld import evaluate
        result=evaluate(materialized,load(c['evaluation_manifest']),Path(c['run_dir'])/'evaluation',c['representation'])
    else:
        inspect(materialized,c['representation']);engine=Evaluator()
        try:result=engine.submit(materialized,Path(c['run_dir'])/'evaluation','eval',c['representation'],selected=tasks('eval')).finish()
        finally:engine.close()
    print(json.dumps(result,ensure_ascii=False))
if __name__=='__main__':main()
