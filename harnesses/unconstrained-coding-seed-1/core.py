"""Deterministic ALFWorld planner with open-before-place, unopened-container tracking, and a two-phase search that exhaustively explores unvisited receptacles (including ones requiring open) before retrying visited ones."""
import re

OPEN_RECEPS = {'cabinet', 'drawer', 'fridge', 'microwave', 'safe'}
CLEAN_RECEPS = {'sinkbasin', 'bathtubbasin'}
HEAT_RECEPS = {'microwave', 'stoveburner'}
RECEPS = {'cabinet', 'drawer', 'fridge', 'microwave', 'safe', 'countertop', 'diningtable',
          'shelf', 'sinkbasin', 'cart', 'stoveburner', 'toiletpaperhanger', 'handtowelholder',
          'towelholder', 'bathtubbasin', 'coffeemachine', 'toilet', 'garbagecan', 'desk', 'bed'}
NON_OBJ = RECEPS | {'pan', 'pot', 'kettle', 'stoveburner'}

STOP = {'put', 'a', 'some', 'the', 'clean', 'hot', 'heat', 'and', 'in', 'on', 'to', 'it', 'into'}


def _norm(s):
    return re.sub(r'\s+', ' ', s.strip().lower())


def _parse_goal(goal):
    g = _norm(goal)
    clean = 'clean' in g
    heat = ('hot' in g) or ('heat' in g)
    target = None
    m = re.search(r'\b(?:in|on|to)\s+(?:the\s+)?([a-z]+)(?:\s+\d+)?\s*\.?$', g)
    if m:
        target = m.group(1)
    obj = None
    for tok in re.findall(r'[a-z]+', g):
        if tok in STOP:
            continue
        if target and tok == target:
            continue
        if tok in NON_OBJ:
            continue
        obj = tok
        break
    return {'obj': obj, 'target': target, 'clean': clean, 'heat': heat}


class Agent:
    def __init__(self, llm):
        self.llm = llm

    def reset(self, goal, observation, admissible_actions):
        self.goal = goal
        self.plan = _parse_goal(goal)
        self.holding = None
        self.cleaned = False
        self.heated = False
        self.visited = set()
        self.closed = set()   # containers observed closed and not yet opened
        self.opened = set()
        self.empty = set()    # receptacles observed empty or without the target object
        self.seen = {}
        self.last_obs = observation
        self.steps = 0
        self._scan(observation)

    # ---------- observation parsing ----------
    def _cur_loc(self, obs=None):
        low = (obs if obs is not None else self.last_obs).lower()
        m = re.search(r'you (?:are|arrive) (?:in|at|facing) (?:the )?([a-z]+ \d+)', low)
        if m:
            return m.group(1)
        m = re.search(r'arrive at (?:the )?([a-z]+ \d+)', low)
        return m.group(1) if m else None

    def _scan(self, obs):
        low = obs.lower()
        cur = self._cur_loc(obs)
        if cur:
            self.visited.add(cur)
        for mm in re.finditer(r'\b([a-z]+ \d+) is closed', low):
            name = mm.group(1)
            if name.split()[0] in OPEN_RECEPS:
                self.closed.add(name)
        for mm in re.finditer(r'you open the ([a-z]+ \d+)', low):
            name = mm.group(1)
            self.closed.discard(name)
            self.opened.add(name)
        for mm in re.finditer(r'\b([a-z]+)\s+(\d+)\b', low):
            name = mm.group(1)
            if name in NON_OBJ or name == 'you':
                continue
            self.seen.setdefault(name, set()).add(cur)
        obj = self.plan['obj']
        if cur and obj and obj not in low:
            if ('see nothing' in low) or ('arrive at' in low and 'you see' in low):
                self.empty.add(cur)
        if cur and obj and obj in low:
            self.empty.discard(cur)

    def _update_state(self, obs):
        low = obs.lower()
        m = re.search(r'you pick up the ([a-z]+ \d+)', low)
        if m:
            self.holding = m.group(1)
        if re.search(r'you (?:move|put) the .+ (?:to|in|on) the ', low):
            self.holding = None
        if 'you clean the ' in low:
            self.cleaned = True
        if 'you heat the ' in low:
            self.heated = True

    # ---------- action helpers ----------
    def _go(self, acts, recep):
        for a in acts:
            m = re.match(r'go to (.+)$', a)
            if m and m.group(1).split()[0] == recep:
                return a
        return None

    def _goto_any(self, acts, receps, skip_visited=True, skip_empty=True):
        best = None
        for a in acts:
            m = re.match(r'go to (.+)$', a)
            if not m:
                continue
            loc = m.group(1)
            if loc.split()[0] not in receps:
                continue
            if skip_visited and loc in self.visited:
                continue
            if skip_empty and loc in self.empty:
                continue
            return a
        return best

    def _open_first(self, acts):
        for a in acts:
            if a.startswith('open '):
                return a
        return None

    def _target_candidates(self, acts):
        target = self.plan['target']
        out = []
        if not target:
            return out
        for a in acts:
            m = re.match(r'go to (.+)$', a)
            if m and m.group(1).split()[0] == target:
                out.append(m.group(1))
        return out

    def _explore(self, acts):
        op = self._open_first(acts)
        if op:
            return op
        cur = self._cur_loc()
        for cand in ['countertop', 'diningtable', 'shelf', 'fridge', 'cabinet', 'drawer',
                     'sinkbasin', 'cart', 'stoveburner', 'microwave', 'toaster', 'coffeemachine',
                     'garbagecan', 'bathtubbasin', 'toilet', 'desk', 'bed', 'safe',
                     'armchair', 'sofa', 'sidetable', 'dresser', 'handtowelholder', 'towelholder',
                     'toiletpaperhanger']:
            g = self._goto_any(acts, {cand})
            if g and g != 'go to ' + (cur or ''):
                return g
        g = self._goto_any(acts, RECEPS)
        if g:
            return g
        g = self._goto_any(acts, RECEPS, skip_visited=False)
        if g and g != 'go to ' + (cur or ''):
            return g
        for a in acts:
            if a.startswith('go to ') and a != 'go to ' + (cur or ''):
                return a
        return None

    # ---------- planner ----------
    def _plan(self, acts):
        p = self.plan
        obj = p['obj']
        target = p['target']
        holding = self.holding

        if holding:
            # clean step
            if p['clean'] and not self.cleaned:
                for a in acts:
                    if a.startswith('clean ' + holding + ' with '):
                        return a
                g = self._goto_any(acts, CLEAN_RECEPS, skip_visited=False, skip_empty=False)
                if g:
                    return g
                for a in acts:
                    if a.startswith('go to '):
                        return a
            # heat step
            if p['heat'] and not self.heated:
                for a in acts:
                    if a.startswith('heat ' + holding + ' with '):
                        return a
                # need to be at a heat receptacle and it may need opening
                op = self._open_first(acts)
                if op:
                    return op
                g = self._goto_any(acts, HEAT_RECEPS, skip_visited=False, skip_empty=False)
                if g:
                    return g
                for a in acts:
                    if a.startswith('go to '):
                        return a
            # place at target: we must be at target receptacle
            if target:
                # if already at target receptacle, place
                cur = self._cur_loc()
                if cur and cur.split()[0] == target:
                    for a in acts:
                        if a.startswith('move ' + holding + ' to ') or a.startswith('put ' + holding + ' '):
                            return a
                    op = self._open_first(acts)
                    if op:
                        return op
                # navigate toward a target receptacle instance
                cands = self._target_candidates(acts)
                for c in cands:
                    return 'go to ' + c
                for a in acts:
                    if a.startswith('go to ') and target in a:
                        return a
            # fallback: attempt any move/put
            for a in acts:
                if a.startswith('move ' + holding + ' to ') or a.startswith('put ' + holding + ' '):
                    return a
            g = self._explore(acts)
            if g:
                return g
            return acts[0]

        # not holding
        # 1. take the target object if available here
        if obj:
            for a in acts:
                if a.startswith('take '):
                    rest = a[5:]
                    if rest.split()[0] == obj:
                        return a
        # 2. if at a location where object was seen, open any closed container
        op = self._open_first(acts)
        if op:
            return op
        # 3. navigate to a location where the object was seen
        if obj and obj in self.seen:
            for loc in sorted(self.seen[obj], key=lambda x: x or ''):
                if loc:
                    g = self._go(acts, loc.split()[0])
                    if g and loc in self.visited and loc in self.empty:
                        continue
                    if g:
                        return g
        # 4. explore
        g = self._explore(acts)
        if g:
            return g
        return acts[0] if acts else 'look'

    def act(self, observation, admissible_actions):
        self.steps += 1
        self.last_obs = observation
        acts = list(admissible_actions)
        if not acts:
            return 'look'
        self._scan(observation)
        self._update_state(observation)
        planned = self._plan(acts)
        if planned not in acts:
            planned = acts[0]
        return planned


def make_agent(llm):
    return Agent(llm)
