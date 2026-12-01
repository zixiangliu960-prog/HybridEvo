"""Grounded LLM-driven ALFWorld harness with an observation world model.

The harness keeps a faithful table of what was *seen* (per-location contents,
open/closed state, failed (location, action) pairs, held item, completed
sub-goals). It asks the model every step, but it only shows the model a small
grounded state summary, the FULL admissible list, and a short ranked hint list
derived from the world model plus object->receptacle priors. The reply is mapped
back with literal matching then the trusted resolver, so provenance holds.
"""
import re
from rsi_resolve import resolve

SYSTEM = """You control a household robot in a text house (ALFWorld). Each turn you see:
GOAL, the current observation, a compact STATE summary, the list of ADMISSIBLE ACTIONS, and an optional HINT ranking.

Output rules: reply with one short sentence of reasoning, then a line 'ACTION: <action>' where <action> is copied character-for-character from ADMISSIBLE ACTIONS. Never invent actions.

Environment facts:
- 'go to LOC N' moves you to a location; you must be standing at a location to take from it.
- 'take OBJ N from LOC N' picks up a visible object there. 'move OBJ N to LOC N' places a held object (this finishes placement goals).
- Closed containers (cabinet, drawer, fridge, microwave, ...) hide contents: 'open LOC N' first.
- Transform goals: first take the object, then stand at the right station and 'heat OBJ N with microwave 1' / 'clean OBJ N with sinkbasin 1' / 'cool OBJ N with fridge 1', then move it to the goal target.
- 'Nothing happens' means the action had no effect; never repeat it.
- Only act once per turn; use the hint ranking when it agrees with what you can see."""

HEAT_STATIONS = ['microwave 1','stoveburner 1','stoveburner 2','stoveburner 3','stoveburner 4']
CLEAN_STATIONS = ['sinkbasin 1','bathtubbasin 1']
COOL_STATIONS = ['fridge 1']
CONTAINER_BASES = {'cabinet','drawer','fridge','microwave','safe','box','chest','toaster','coffeemachine','garbagecan','sinkbasin','bathtubbasin','stoveburner','cart'}

# object -> typical receptacles, most likely first (ALFWorld priors)
OBJ_LOCS = {
 'apple':['countertop','diningtable','fridge','shelf'],
 'banana':['countertop','diningtable','fridge','shelf'],
 'bread':['countertop','diningtable','fridge','shelf'],
 'tomato':['countertop','diningtable','fridge','sinkbasin'],
 'potato':['countertop','diningtable','fridge','sinkbasin'],
 'egg':['countertop','fridge','diningtable','sinkbasin'],
 'lettuce':['countertop','fridge','diningtable'],
 'cup':['countertop','cabinet','shelf','sinkbasin','diningtable','microwave'],
 'mug':['countertop','cabinet','shelf','coffeemachine','diningtable'],
 'bowl':['countertop','cabinet','shelf','sinkbasin','diningtable'],
 'plate':['countertop','cabinet','shelf','diningtable','sinkbasin'],
 'fork':['countertop','drawer','cabinet','diningtable','sinkbasin'],
 'knife':['countertop','drawer','cabinet','diningtable','sinkbasin'],
 'butterknife':['countertop','drawer','cabinet','diningtable','sinkbasin'],
 'spoon':['countertop','drawer','cabinet','diningtable','sinkbasin'],
 'ladle':['countertop','drawer','cabinet','diningtable','sinkbasin'],
 'pan':['countertop','cabinet','shelf','stoveburner','sinkbasin'],
 'pot':['countertop','cabinet','shelf','stoveburner','sinkbasin'],
 'cloth':['bathtubbasin','countertop','cart','shelf','towelholder','handtowelholder','drawer'],
 'dishsponge':['countertop','sinkbasin','cabinet','shelf'],
 'soapbottle':['countertop','sinkbasin','cabinet','shelf','cart'],
 'soapbar':['countertop','sinkbasin','bathtubbasin','cabinet'],
 'spraybottle':['countertop','cabinet','shelf','cart'],
 'tissuebox':['sidetable','coffeetable','countertop','cart','drawer','shelf','dresser'],
 'toiletpaper':['toilet','cabinet','shelf','toiletpaperhanger'],
 'papertowelroll':['countertop','shelf','cabinet','cart'],
 'candle':['countertop','shelf','cabinet','cart','sidetable'],
 'vase':['shelf','countertop','sidetable','dresser'],
 'keychain':['drawer','sidetable','shelf','dresser'],
 'creditcard':['sidetable','drawer','coffeetable','dresser','sofa'],
 'book':['shelf','dresser','desk','coffeetable','sidetable'],
 'pen':['dresser','desk','drawer','shelf','sidetable'],
 'pencil':['dresser','desk','drawer','shelf'],
 'remotecontrol':['coffeetable','sidetable','sofa','dresser','drawer'],
 'cellphone':['dresser','sidetable','coffeetable','drawer','desk'],
 'watch':['dresser','sidetable','desk','drawer'],
 'statue':['shelf','dresser','sidetable','coffeetable'],
 'desklamp':['desk','sidetable','dresser'],
 'newspaper':['coffeetable','sidetable','dresser','sofa'],
 'peppershaker':['countertop','cabinet','shelf','diningtable'],
 'saltshaker':['countertop','cabinet','shelf','diningtable'],
 'kettle':['countertop','stoveburner','cabinet','shelf'],
 'glassbottle':['countertop','cabinet','shelf','fridge'],
 'bottle':['countertop','fridge','shelf','cabinet'],
}
DEFAULT_LOCS = ['countertop','shelf','cabinet','diningtable','sinkbasin','fridge','drawer','desk','dresser','coffeetable','sidetable','cart','sofa','toilet','bathtubbasin','garbagecan']

OBJ_ALIASES = {'remote':'remotecontrol','remotecontrol':'remotecontrol','credit':'creditcard','card':'creditcard','tissue':'tissuebox','tissuebox':'tissuebox','soap':'soapbar','barsoap':'soapbar','potato':'potato','tomato':'tomato'}
TRANSFORM_WORDS = {'clean':'clean','wash':'clean','heat':'heat','hot':'heat','warm':'heat','cool':'cool','cold':'cool','chill':'cool'}


def base_of(phrase):
    return re.sub(r'\s+\d+$', '', phrase.strip().lower())


def canon(s):
    return re.sub(r'[^a-z0-9]', '', s.lower())


def parse_goal(goal):
    g = (goal or '').lower()
    need = None
    for w, v in TRANSFORM_WORDS.items():
        if re.search(r'\b' + w + r'\b', g):
            need = v
            break
    # the object: first noun after put/place/move a|some|the, or after transform verb
    obj = None
    m = re.search(r'(?:put|place|move)\s+(?:some\s+|a\s+|an\s+|the\s+)?([a-z]+)', g)
    if m:
        obj = m.group(1)
    else:
        m = re.search(r'(?:clean|wash|heat|cool|chill)\s+(?:some\s+|a\s+|an\s+|the\s+)?([a-z]+)', g)
        if m:
            obj = m.group(1)
    if obj in OBJ_ALIASES:
        obj = OBJ_ALIASES[obj]
    # the target: last prepositional object
    target = None
    ms = re.findall(r'\b(?:in|on|to|into|inside)\s+(?:some\s+|a\s+|an\s+|the\s+)?([a-z]+)', g)
    if ms:
        target = ms[-1]
    if target in OBJ_ALIASES:
        target = OBJ_ALIASES[target]
    return {'obj': obj, 'target': target, 'need': need}


class Agent:
    def __init__(self, llm):
        self.llm = llm

    def reset(self, goal, observation, admissible_actions):
        self.goal = goal
        self.parsed = parse_goal(goal)
        self.cur = None
        self.contents = {}     # canon loc -> list of 'obj N' seen there
        self.closed = set()    # canon loc currently known closed
        self.opened = set()
        self.checked = set()   # canon loc whose contents we fully know (opened or open-air)
        self.failed = set()    # (canon loc, action) that produced Nothing happens
        self.held = None
        self.transformed = False
        self.moved = False
        self.last_action = None
        self.locations = []    # ordered 'loc N' from initial room description
        self.history = []
        for m in re.finditer(r'((?:[a-z]+)(?:\s+\d+))', (observation or '').lower()):
            loc = m.group(1)
            b = base_of(loc)
            if b in CONTAINER_BASES or b in DEFAULT_LOCS:
                if loc not in self.locations:
                    self.locations.append(loc)
        self._observe(observation)

    # ---------- observation parsing ----------
    def _observe(self, obs):
        text = (obs or '').strip()
        low = text.lower()
        if not text:
            return
        m = re.match(r'you arrive at ([a-z]+(?:\s+\d+)?)\.', low)
        if m:
            self.cur = m.group(1)
        m = re.search(r'the ([a-z]+ \d+) is closed', low)
        if m:
            c = canon(m.group(1))
            self.closed.add(c); self.opened.discard(c)
            if self.cur == m.group(1):
                self.cur = m.group(1)
        m = re.search(r'the ([a-z]+ \d+) is open', low)
        if m:
            c = canon(m.group(1))
            self.opened.add(c); self.closed.discard(c)
        # visible items
        loc_for_items = self.cur
        m = re.search(r'(?:in|on) (?:the|it,? the) ([a-z]+ \d+)', low)
        if m:
            loc_for_items = m.group(1)
        items = re.findall(r'\b([a-z]+) (\d+)\b', low)
        if loc_for_items and re.search(r'you see', low):
            c = canon(loc_for_items)
            found = []
            for word, num in items:
                if word in CONTAINER_BASES or word in ('it','the','a','and'):
                    continue
                if word == base_of(loc_for_items):
                    continue
                found.append(word + ' ' + num)
            self.contents[c] = found
            if 'nothing' in low or not found:
                self.checked.add(c)
            elif c in self.opened:
                self.checked.add(c)
            # open-air receptacles are fully known
            b = base_of(loc_for_items)
            if b not in CONTAINER_BASES:
                self.checked.add(c)
        if 'you open the' in low:
            m = re.search(r'you open the ([a-z]+ \d+)', low)
            if m:
                c = canon(m.group(1)); self.opened.add(c); self.closed.discard(c)
        if 'you pick up the' in low:
            m = re.search(r'you pick up the ([a-z]+ \d+)', low)
            if m:
                self.held = m.group(1)
                # remove from contents of source
                for c, lst in self.contents.items():
                    if m.group(1) in lst:
                        lst.remove(m.group(1)); break
        if 'you put the' in low or 'you move the' in low:
            m = re.search(r'you (?:put|move) the ([a-z]+ \d+)', low)
            if m:
                self.held = None; self.moved = True
        if re.search(r'you (?:clean|heat|cool|wash|chill|warm) the', low):
            self.transformed = True
        if 'you are carrying' in low and 'nothing' not in low:
            m = re.search(r'you are carrying ([a-z]+ \d+)', low)
            if m: self.held = m.group(1)
        if low.startswith('nothing happens'):
            key = (canon(self.cur or ''), self.last_action or '')
            self.failed.add(key)
            self.failed.add(self.last_action or '')

    # ---------- hint / ranking ----------
    def _goal_loc_match(self, loc):
        t = self.parsed.get('target') or ''
        return bool(t) and t and base_of(loc) == t

    def _obj_prior_rank(self, loc):
        b = base_of(loc)
        obj = self.parsed.get('obj') or ''
        seq = OBJ_LOCS.get(obj) or DEFAULT_LOCS
        try:
            return -seq.index(b)
        except ValueError:
            return -50

    def _visible_goal_obj(self, actions):
        obj = self.parsed.get('obj')
        if not obj:
            return None
        for a in actions:
            m = re.match(r'take ([a-z]+) \d+ from (.+)', a.lower())
            if m and m.group(1) == obj:
                return a
        return None

    def _station_for_need(self, actions):
        need = self.parsed.get('need')
        if need == 'heat':
            pref = HEAT_STATIONS
        elif need == 'clean':
            pref = CLEAN_STATIONS
        elif need == 'cool':
            pref = COOL_STATIONS
        else:
            return None
        for st in pref:
            for a in actions:
                if a.lower() == 'go to ' + st:
                    return ('go', st)
            for a in actions:
                if a.lower().startswith(need + ' ') and st in a.lower():
                    return ('do', a)
        return None

    def _hints(self, actions):
        acts = list(actions)
        h = []
        p = self.parsed
        held = self.held
        # 1. If holding and needs transform not done and at station -> transform
        if held and p.get('need') and not self.transformed:
            need = p['need']
            for a in acts:
                al = a.lower()
                if al.startswith(need + ' ') and held.split()[0] in al:
                    h.append((100, a))
            st = self._station_for_need(acts)
            if st and st[0] == 'go':
                h.append((90, 'go to ' + st[1]))
        # 2. If holding and transformed (or no transform needed) -> move to target
        if held and (not p.get('need') or self.transformed):
            tgt = p.get('target')
            if tgt:
                for a in acts:
                    al = a.lower()
                    if al.startswith('move ') and al.endswith(' to ' + tgt + ' 1'):
                        h.append((95, a))
                for a in acts:
                    al = a.lower()
                    if al == 'go to ' + tgt + ' 1':
                        h.append((85, a))
                # any move to target base
                for a in acts:
                    al = a.lower()
                    if al.startswith('move ') and base_of(al.split(' to ')[-1]) == tgt:
                        h.append((94, a))
        # 3. visible goal object at current location -> take it
        take = self._visible_goal_obj(acts)
        if take:
            h.append((99, take))
        # 4. open closed container we are at
        for a in acts:
            al = a.lower()
            if al.startswith('open '):
                loc = al[5:]
                if canon(loc) in self.closed:
                    h.append((80, a))
        # 5. go to promising unseen/unchecked location
        obj = p.get('obj') or ''
        tgt = p.get('target') or ''
        for a in acts:
            al = a.lower()
            if not al.startswith('go to '):
                continue
            loc = al[6:]
            c = canon(loc)
            b = base_of(loc)
            score = 0
            if c in self.checked:
                score -= 200
            if b == obj or obj in b:
                score += 30
            if tgt and b == tgt:
                score += 40
            elif tgt and tgt in b:
                score += 20
            score += self._obj_prior_rank(loc)
            # boost if we have seen the object in contents of some loc -> go back there
            if obj and obj in (self.contents.get(c) or []) and obj not in [x.split()[0] for x in (self.contents.get(c) or [])]:
                pass
            h.append((score, a))
        h.sort(key=lambda x: (-x[0], x[1]))
        return [a for _, a in h]

    def act(self, observation, admissible_actions):
        self._observe(observation)
        actions = [a for a in admissible_actions if isinstance(a, str) and a]
        if not actions:
            actions = ['look']
        hints = self._hints(actions)
        # filter failed actions out of hints
        hints = [a for a in hints if a not in self.failed and (canon(self.cur or ''), a) not in self.failed]
        ranked = hints + [a for a in actions if a not in hints]
        actions_list = '\n'.join('- ' + a for a in actions)
        hint_lines = '\n'.join('%d. %s' % (i + 1, a) for i, a in enumerate(ranked[:6]))
        state_bits = []
        if self.cur: state_bits.append('at ' + self.cur)
        if self.held: state_bits.append('holding ' + self.held)
        else: state_bits.append('empty-handed')
        if self.transformed: state_bits.append('transform done')
        if self.parsed.get('need') and not self.transformed: state_bits.append('need ' + self.parsed['need'])
        if self.parsed.get('target'): state_bits.append('target ' + self.parsed['target'])
        # known contents summary (compact)
        known = []
        for c, lst in self.contents.items():
            if lst:
                known.append(canon(c) + ':{' + ','.join(lst) + '}')
        known_s = '; '.join(known[:12])
        checked_s = ','.join(sorted(canon(x) for x in self.checked))[:400]
        self.history.append({'role': 'user', 'content': 'Goal: {GOAL}\nObservation: ' + (observation or '') + '\nState: ' + '; '.join(state_bits) + ('\nSeen: ' + known_s if known_s else '') + ('\nChecked: ' + checked_s if checked_s else '') + '\n\nADMISSIBLE ACTIONS:\n' + actions_list + '\n\nHINT ranking (most promising first):\n' + hint_lines})
        messages = [{'role': 'system', 'content': SYSTEM}] + self.history[-6:]
        text = self.llm.chat(messages, max_tokens=256)
        self.history.append({'role': 'assistant', 'content': text})
        # provenance: literal admissible action in text, otherwise trusted resolver
        for a in sorted(actions, key=lambda x: -len(x)):
            if a in text:
                self.last_action = a
                return a
        m = re.search(r'ACTION:\s*(.+)$', text, re.I)
        if m:
            cand = m.group(1).strip().strip('.')
            for a in sorted(actions, key=lambda x: -len(x)):
                if a.lower() in cand.lower():
                    self.last_action = a
                    return a
        a = resolve(text, actions)
        self.last_action = a
        return a


def make_agent(llm):
    return Agent(llm)
