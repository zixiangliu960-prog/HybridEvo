import re
from rsi_resolve import resolve

SYSTEM = '''You are an agent in a text world. Your goal is given. You must select exactly one action from the provided list.
Rules:
- Choose the action that best advances the goal based on the current observation and progress.
- Never repeat an action that just returned "Nothing happens".
- If the goal object is visible and you are not holding it, take it immediately.
- If you are holding the goal object: clean it at a sinkbasin, heat it in a microwave/stoveburner, or move it to the target receptacle.
- If the target receptacle is closed and you are carrying the object, open it first.
- For cleaning: sinkbasin or bathtubbasin. For heating: microwave, stoveburner, or toaster.
- Reply with exactly one action copied from the list. Do not add explanation.'''


def parse_goal(goal):
    g = goal.lower().strip()
    m = re.match(r'(?:clean|heat) (?:some |a |an )?(.+?) (?:and )?(?:put|place) (?:it|them) (?:in|on|to) (.+)', g)
    if m:
        return {'verb': 'clean' if g.startswith('clean') else 'heat', 'object': m.group(1).strip().rstrip('.'), 'target': m.group(2).strip().rstrip('.')}
    m = re.match(r'(?:put|place) (?:some |a |an )?(.+?) (?:in|on|to) (.+)', g)
    if m:
        obj = m.group(1).strip().rstrip('.')
        if obj.startswith('clean '):
            return {'verb': 'clean', 'object': obj[6:].strip(), 'target': m.group(2).strip().rstrip('.')}
        if obj.startswith('hot '):
            return {'verb': 'heat', 'object': obj[4:].strip(), 'target': m.group(2).strip().rstrip('.')}
        return {'verb': 'place', 'object': obj, 'target': m.group(2).strip().rstrip('.')}
    return {'verb': 'place', 'object': '', 'target': ''}


LOC_HINTS = {
    'cloth': ['bathtubbasin', 'countertop', 'sinkbasin', 'toilet', 'cabinet', 'drawer', 'shelf', 'cart', 'dresser'],
    'towel': ['towelholder', 'handtowelholder', 'bathtubbasin', 'countertop'],
    'handtowel': ['handtowelholder', 'towelholder'],
    'soapbar': ['sinkbasin', 'countertop', 'bathtubbasin'],
    'soapbottle': ['countertop', 'sinkbasin', 'cabinet'],
    'spraybottle': ['countertop', 'cabinet', 'shelf'],
    'dishsponge': ['countertop', 'sinkbasin', 'cabinet'],
    'toiletpaper': ['countertop', 'toiletpaperhanger', 'cabinet', 'drawer', 'toilet'],
    'candle': ['countertop', 'drawer', 'cabinet', 'shelf'],
    'creditcard': ['countertop', 'drawer', 'shelf', 'sidetable', 'armchair'],
    'keychain': ['sidetable', 'countertop', 'drawer'],
    'remotecontrol': ['sidetable', 'sofa', 'countertop', 'drawer'],
    'statue': ['sidetable', 'shelf', 'countertop'],
    'vase': ['sidetable', 'shelf', 'countertop', 'coffeetable'],
    'houseplant': ['sidetable', 'countertop'],
    'laptop': ['sofa', 'sidetable', 'countertop', 'desk'],
    'newspaper': ['sofa', 'sidetable', 'countertop'],
    'mug': ['fridge', 'countertop', 'cabinet', 'shelf', 'microwave', 'coffeemachine'],
    'cup': ['fridge', 'countertop', 'cabinet', 'shelf', 'microwave'],
    'bowl': ['fridge', 'countertop', 'cabinet', 'shelf', 'microwave'],
    'plate': ['countertop', 'cabinet', 'shelf', 'diningtable', 'fridge'],
    'fork': ['countertop', 'drawer', 'diningtable', 'fridge'],
    'knife': ['countertop', 'drawer', 'diningtable'],
    'butterknife': ['countertop', 'drawer', 'diningtable'],
    'spoon': ['countertop', 'drawer', 'diningtable'],
    'spatula': ['countertop', 'drawer', 'diningtable'],
    'pan': ['stoveburner', 'countertop', 'cabinet', 'fridge'],
    'pot': ['stoveburner', 'countertop', 'cabinet', 'fridge'],
    'kettle': ['stoveburner', 'countertop', 'cabinet'],
    'egg': ['fridge', 'countertop', 'diningtable'],
    'tomato': ['fridge', 'countertop', 'diningtable'],
    'potato': ['fridge', 'countertop', 'diningtable', 'sinkbasin'],
    'apple': ['fridge', 'countertop', 'diningtable'],
    'lettuce': ['fridge', 'countertop', 'diningtable'],
    'bread': ['countertop', 'diningtable', 'fridge'],
    'peppershaker': ['countertop', 'cabinet', 'diningtable', 'shelf'],
    'saltshaker': ['countertop', 'cabinet', 'diningtable', 'shelf'],
    'winebottle': ['countertop', 'cabinet', 'shelf', 'diningtable'],
    'glassbottle': ['countertop', 'cabinet', 'shelf', 'diningtable'],
    'pen': ['drawer', 'countertop', 'diningtable', 'shelf'],
    'pencil': ['drawer', 'countertop', 'diningtable', 'shelf'],
    'tissuebox': ['countertop', 'cart', 'cabinet', 'shelf'],
    'papertowelroll': ['countertop', 'cabinet', 'shelf'],
    'mirror': ['countertop', 'shelf', 'cabinet'],
    'desklamp': ['sidetable', 'countertop', 'desk'],
}

CLEAN_STATIONS = ['sinkbasin', 'bathtubbasin']
HEAT_STATIONS = ['microwave', 'stoveburner', 'toaster']

CONTAINER_TYPES = ['cabinet', 'drawer', 'fridge', 'microwave', 'safe', 'toilet', 'garbagecan', 'shelf', 'cart', 'dresser', 'desk', 'sidetable', 'armchair', 'sofa', 'coffeetable', 'diningtable', 'toaster', 'stoveburner', 'countertop', 'coffeemachine', 'bathtubbasin', 'sinkbasin', 'towelholder', 'handtowelholder', 'toiletpaperhanger', 'desklamp']


def _base(name):
    return re.sub(r'\s+\d+$', '', name.strip().lower())


class Agent:
    def __init__(self, llm):
        self.llm = llm

    def reset(self, goal, observation, admissible_actions):
        self.goal = goal
        self.parsed = parse_goal(goal)
        self.history = []
        self.last_obs = ''
        self.last_action = ''
        self.carrying = None
        self.cleaned = False
        self.heated = False
        self.opened = set()
        self.closed = set()
        self.visited = set()
        self.visit_counts = {}
        self.inspected_empty = set()
        self.looted = set()
        self.failed_actions = set()
        self.step = 0
        self.last_response = None
        self.last_location = None
        self.prev_location = None
        self.prev2_location = None
        self.known_objects = set()
        self.known_locations = set()
        for line in observation.split(','):
            for cont in CONTAINER_TYPES:
                for m in re.finditer(rf'({cont} \d+)', line):
                    self.known_locations.add(m.group(1))
        # Remember every receptacle name we've ever seen, for systematic sweep
        self.all_receptacles = set(self.known_locations)

    def _update_state(self, observation, admissible):
        obs = observation.strip()
        self.last_obs = obs
        inv = re.search(r'You are carrying: (.+?)(?:\.|$)', obs)
        if inv:
            items = [x.strip() for x in inv.group(1).split(',')]
            self.carrying = items[0] if items else None
        m = re.search(r'You (?:pick up|move) the ([\w]+ \d+)', obs)
        if m:
            self.carrying = m.group(1)
        if 'You are not carrying anything' in obs:
            self.carrying = None
        if 'You clean the' in obs:
            self.cleaned = True
        if 'You heat the' in obs:
            self.heated = True
        for line in obs.split('.'):
            line = line.strip()
            for cont in CONTAINER_TYPES:
                mm = re.match(rf'(?:The |On the |In the |At the )?({cont} \d+)', line)
                if mm:
                    name = mm.group(1)
                    self.all_receptacles.add(name)
                    if 'is closed' in line.lower():
                        self.closed.add(name)
                        self.opened.discard(name)
                    elif 'is open' in line.lower() or 'you open' in line.lower():
                        self.opened.add(name)
                        self.closed.discard(name)
        if self.last_action.startswith('go to '):
            loc = self.last_action[6:]
            self.prev2_location = self.prev_location
            self.prev_location = self.last_location
            self.last_location = loc
            self.visited.add(loc)
            self.visit_counts[loc] = self.visit_counts.get(loc, 0) + 1
            obj_base = _base(self.parsed['object']) if self.parsed['object'] else ''
            has_target = False
            if obj_base:
                for v in re.findall(r'([a-z]+ \d+)', obs.lower()):
                    if _base(v) == obj_base:
                        has_target = True
                        break
            if 'see nothing' in obs.lower() or obs.lower().endswith('nothing.'):
                self.inspected_empty.add(loc)
                self.looted.add(loc)
            else:
                if not has_target and self.carrying is None:
                    self.looted.add(loc)
        if self.last_action.startswith('open '):
            cont = self.last_action[5:]
            if 'see nothing' in obs.lower():
                self.inspected_empty.add(cont)
        if obs == 'Nothing happens.':
            self.failed_actions.add(self.last_action)
        for obj in re.findall(r'([a-z]+ \d+)', obs.lower()):
            self.known_objects.add(obj)

    def _obj_matches(self, name):
        base = _base(self.parsed['object']) if self.parsed['object'] else ''
        if not base:
            return False
        return _base(name) == base

    def _target_matches_name(self, name):
        t = _base(self.parsed['target']) if self.parsed['target'] else ''
        return bool(t) and t == _base(name)

    def _visible_goal_objects(self):
        if not self.parsed['object']:
            return []
        base = _base(self.parsed['object'])
        out = []
        for v in re.findall(r'([a-z]+ \d+)', self.last_obs.lower()):
            if _base(v) == base:
                out.append(v)
        return out

    def _visible_closed_containers(self):
        """Closed containers mentioned as closed in the current observation."""
        out = []
        for line in self.last_obs.split('.'):
            line = line.strip()
            for cont in CONTAINER_TYPES:
                mm = re.match(rf'(?:The |On the |In the |At the )?({cont} \d+)', line)
                if mm and 'is closed' in line.lower():
                    out.append(mm.group(1))
        return out

    def _build_shortlist(self, actions):
        """Phase-aware candidate construction."""
        verb = self.parsed['verb']
        obj = self.parsed['object']
        target = self.parsed['target']
        carrying = self.carrying
        carrying_goal = bool(carrying and obj and self._obj_matches(carrying))

        def is_bad_transform(a):
            if verb == 'heat' and a.startswith('cool '):
                return True
            if verb == 'clean' and (a.startswith('heat ') or a.startswith('cool ')):
                return True
            if verb == 'heat' and a.startswith('clean '):
                return True
            if verb == 'place' and (a.startswith('clean ') or a.startswith('heat ') or a.startswith('cool ')):
                return True
            return False

        filtered = [a for a in actions if not is_bad_transform(a)]
        if not filtered:
            filtered = list(actions)
        aset = set(filtered)

        # Phase A: carrying the goal object
        if carrying_goal:
            need_clean = verb == 'clean' and not self.cleaned
            need_heat = verb == 'heat' and not self.heated
            keep = []
            # If target receptacle is closed and visible, open it
            for line in self.last_obs.split('.'):
                line = line.strip()
                for cont in CONTAINER_TYPES:
                    mm = re.match(rf'(?:The |On the |In the |At the )?({cont} \d+)', line)
                    if mm and 'is closed' in line.lower() and self._target_matches_name(mm.group(1)):
                        op = 'open ' + mm.group(1)
                        if op in aset:
                            keep.append(op)
            if need_clean:
                for a in filtered:
                    if a.startswith('clean ') and carrying in a:
                        keep.append(a)
                for a in filtered:
                    if a.startswith('go to') and any(s in a for s in CLEAN_STATIONS):
                        keep.append(a)
            elif need_heat:
                for a in filtered:
                    if a.startswith('heat ') and carrying in a:
                        keep.append(a)
                for a in filtered:
                    if a.startswith('go to') and any(s in a for s in HEAT_STATIONS):
                        keep.append(a)
            else:
                for a in filtered:
                    if (a.startswith('move ' + carrying) or a.startswith('put ')):
                        keep.append(a)
                for a in filtered:
                    if a.startswith('go to') and target and self._target_matches_name(a[6:]):
                        keep.append(a)
                for a in filtered:
                    if a.startswith('go to') and target and target in _base(a[6:]):
                        keep.append(a)
            # dedupe preserving order
            seen = set(); out = []
            for a in keep:
                if a not in seen:
                    seen.add(a); out.append(a)
            if out:
                return out
            return filtered

        # Phase B: carrying wrong object -> put it down at current loc if possible
        if carrying:
            keep = []
            if self.last_location:
                for a in filtered:
                    if (a.startswith('move ' + carrying) or a.startswith('put ')):
                        if _base(a.split()[-1]) == _base(self.last_location):
                            keep.append(a)
            if not keep:
                # put it down anywhere legal
                for a in filtered:
                    if a.startswith('move ' + carrying):
                        keep.append(a)
                        break
            if keep:
                return keep
            return filtered

        # Phase C: not carrying, goal object not yet visible
        visible_goal = self._visible_goal_objects()
        if visible_goal:
            keep = []
            for a in filtered:
                if a.startswith('take '):
                    for v in visible_goal:
                        if v in a:
                            keep.append(a); break
            if keep:
                return keep
            # also allow go-to for the location holding a visible goal object
            for a in filtered:
                if a.startswith('go to '):
                    loc = a[6:]
                    if self.last_location and loc == self.last_location:
                        continue
            return filtered

        # Phase C1: open a visible closed container that is hinted or target
        hints = LOC_HINTS.get(_base(obj) if obj else '', [])
        keep = []
        target_base = _base(target) if target else ''
        for cont in self._visible_closed_containers():
            cb = _base(cont)
            if cb in hints or (target_base and cb == target_base):
                op = 'open ' + cont
                if op in aset:
                    keep.append(op)
        if keep:
            return keep

        # Phase C2: navigation to never-visited hinted receptacles, in hint order
        for hint in hints:
            for a in filtered:
                if a.startswith('go to '):
                    loc = a[6:]
                    if _base(loc) == hint and loc not in self.visited and loc not in self.looted:
                        keep.append(a)
        if keep:
            return keep

        # Phase C3: systematically sweep any unvisited receptacle (hinted first)
        candidates = []
        for a in filtered:
            if not a.startswith('go to '):
                continue
            loc = a[6:]
            if loc in self.visited or loc in self.looted:
                continue
            lb = _base(loc)
            pri = 0 if lb in hints else 1
            candidates.append((pri, a))
        candidates.sort(key=lambda x: (x[0], filtered.index(x[1])))
        for _, a in candidates:
            keep.append(a)
        if keep:
            return keep

        # Phase C4: all unvisited visited or exhausted -- try opening closed hinted containers worldwide
        for hint in hints:
            for a in filtered:
                if a.startswith('open '):
                    cont = a[5:]
                    if _base(cont) == hint and cont in self.closed:
                        keep.append(a)
        if keep:
            return keep

        # final fallback: any remaining nav to non-empty non-visited, else any go-to the LLM can pick
        for a in filtered:
            if a.startswith('go to '):
                keep.append(a)
        if keep:
            return keep
        return filtered

    def act(self, observation, admissible_actions):
        actions = list(admissible_actions)
        if not actions:
            msg = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': 'No actions available.'}]
            self.last_response = self.llm.chat(msg, max_tokens=64)
            return resolve(self.last_response, actions) if actions else ''

        self.step += 1
        self._update_state(observation, actions)
        fresh = [a for a in actions if a not in self.failed_actions]
        if fresh:
            actions = fresh

        offered = self._build_shortlist(actions)
        shortlist = offered[:10]

        hist_lines = self.history[-3:]
        hist_text = '\n'.join(hist_lines) if hist_lines else '(start)'
        prompt = (
            f"GOAL: {self.goal}\n"
            f"PARSED: verb={self.parsed['verb']}, object={self.parsed['object']}, target={self.parsed['target']}\n"
            f"PROGRESS: carrying={self.carrying or 'nothing'}, cleaned={self.cleaned}, heated={self.heated}, at={self.last_location or 'unknown'}\n"
            f"RECENT:\n{hist_text}\n"
            f"OBSERVATION: {observation}\n"
            f"ACTIONS (pick exactly one):\n" + '\n'.join(f'- {a}' for a in shortlist)
        )
        messages = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': prompt}]
        response = self.llm.chat(messages, max_tokens=96)
        self.last_response = response
        action = resolve(response, list(admissible_actions))
        self.last_action = action
        self.history.append(f"ACT: {action} | OBS: {observation[:120]}")
        if len(self.history) > 8:
            self.history = self.history[-8:]
        return action


def make_agent(llm):
    return Agent(llm)
