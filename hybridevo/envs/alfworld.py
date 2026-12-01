import os,threading
from pathlib import Path
from ..config import current
ENV_LOCK=threading.Lock()
def open_env(gamefile, seed=42):
    with ENV_LOCK:
        os.environ['ALFWORLD_DATA'] = str(Path(current()['data_dir']).resolve())
        import textworld
        from alfworld.agents.environment.alfred_tw_env import AlfredDemangler
        infos=textworld.EnvInfos(won=True,admissible_commands=True)
        # Same public TextWorld engine and official ALFWorld naming wrapper; no expert/facts/walkthrough exposed.
        env=textworld.start(str(gamefile),request_infos=infos,
                            wrappers=[lambda inner:AlfredDemangler(inner,shuffle=False)])
        env.seed(seed)
        return env
