"""H7: Category-alias recognition + (action,obs) repeat demotion on top of H4's affordance state machine + frontier ordering."""
import json
import re

from rsi_resolve import resolve

SYSTEM = '''You are an ALFWorld agent. Goal token {GOAL} is substituted by the host.
Each step you get: a compact state, an AFFORDANCE line showing the current required subgoal, recent feedback, a SEARCH FRONTIER summary, and a ranked list of legal actions.
Reply with JSON {"thought": short, "action": exact_copy_of_one_legal_action}.
The ranked list puts the action that advances the CURRENT subgoal first. Prefer the first few unless you have a concrete reason.
Rules: unsuccessful action proves nothing; do not repeat an action that already failed twice; when carrying the target and at the destination, MOVE it now; to heat, put target inside a CLOSED microwave then heat target with microwave 1; to clean, hold target at a sinkbasin then clean target with sinkbasin 1; open closed receptacles before taking from or moving into them. When the AFFORDANCE line says COMPLETE do NOT re-take or re-move the target. Never spam examine/look/inventory: if the observation did not change, a different action is required.'''

HEAT_HINT = 'Heat: target must be inside a CLOSED microwave, then heat target with microwave 1. If microwave open and target inside, close it then heat. Never open/close in a loop.'
CLEAN_HINT = 'Clean: hold target at sinkbasin 1, then clean target with sinkbasin 1. Do not clean soapbar/soapbottle.'
PLACE_HINT = 'Place: take target, go to destination, open if closed, then move target to destination. If carrying at destination, move now.'

CLOSED_HINT = 'Closed receptacles must be opened before taking or moving into them.'

RECEP_PRIORITY = {
    'countertop': 0, 'diningtable': 1, 'sidetable': 1, 'coffeetable': 1,
    'shelf': 2, 'fridge': 2, 'cabinet': 3, 'drawer': 4, 'microwave': 5,
    'sinkbasin': 2, 'stoveburner': 5, 'toaster': 6, 'garbagecan': 6,
    'handtowelholder': 1, 'towelholder': 1, 'toilet': 2, 'toiletpaperhanger': 1,
    'bathtubbasin': 3, 'dresser': 3, 'safe': 4, 'armchair': 2, 'sofa': 2,
    'coffeemachine': 5,
}

# Recognition-only category -> concrete surface-form stems.
# Used to answer 'is this observed entity the goal category?'
CATEGORY_ALIASES = {
    'cloth': ('cloth', 'handtowel', 'towel', 'papertowel'),
    'towel': ('towel', 'handtowel'),
    'handtowel': ('handtowel', 'towel'),
    'toiletpaper': ('toiletpaper', 'papertowel'),
    'papertowel': ('papertowel', 'toiletpaper'),
    'plate': ('plate', 'dish'),
    'dish': ('dish', 'plate'),
    'cup': ('cup', 'mug', 'glassbottle'),
    'mug': ('mug', 'cup'),
    'bowl': ('bowl',),
    'pan': ('pan', 'pot'),
    'pot': ('pot', 'pan'),
    'knife': ('knife', 'butterknife'),
    'butterknife': ('butterknife', 'knife'),
    'fork': ('fork',),
    'spoon': ('spoon',),
    'spatula': ('spatula',),
    'apple': ('apple',),
    'lettuce': ('lettuce',),
    'tomato': ('tomato',),
    'potato': ('potato',),
    'bread': ('bread',),
    'egg': ('egg',),
    'peppershaker': ('peppershaker',),
    'saltshaker': ('saltshaker',),
    'soapbar': ('soapbar',),
    'soapbottle': ('soapbottle',),
    'spraybottle': ('spraybottle',),
    'candle': ('candle',),
    'statue': ('statue',),
    'vase': ('vase',),
    'winebottle': ('winebottle', 'glassbottle'),
    'glassbottle': ('glassbottle', 'winebottle'),
    'pillow': ('pillow',),
    'remotecontrol': ('remotecontrol',),
    'creditcard': ('creditcard',),
    'laptop': ('laptop',),
    'book': ('book',),
    'pen': ('pen', 'pencil'),
    'pencil': ('pencil', 'pen'),
    'keychain': ('keychain',),
    'baseballbat': ('baseballbat',),
    'basketball': ('basketball',),
}


def _base(name):
    return re.split(r'\s+', name.strip().lower())[0] if name else ''


def _stem(word):
    return re.sub(r'\d+$', '', (word or '').strip().lower()).strip()


class Agent:
    def __init__(self, llm):
        self.llm = llm

    def reset(self, goal, observation, admissible_actions):
        self.goal = goal or ''
        self.history = [{'role': 'system', 'content': SYSTEM}]
        self.failed_actions = {}
        self.repeat_sig = {}
        self.feedback = []
        self.carrying = ''
        self.cleaned = set()
        self.heated = set()
        self.opened = set()
        self.closed = set()
        self.location = ''
        self.last_action = None
        self.last_sig = None
        self.searched = {}
        self.visited = set()
        self.target = self._target_noun()
        self.dest = self._dest_noun()
        self.taken = False
        self.cleaned_target = False
        self.heated_target = False
        self.delivered = False
        self.target_seen = False
        self.step = 0
        self._note_observation(observation or '')

    def _target_noun(self):
        g = self.goal.lower()
        m = re.search(r'(?:put a (?:hot |clean )?|heat (?:some )?|clean (?:some )?|put some )([a-z]+)', g)
        if m:
            return m.group(1)
        return ''

    def _dest_noun(self):
        g = self.goal.lower()
        m = re.search(r' in (?:the )?([a-z]+)', g) or re.search(r' on (?:the )?([a-z]+)', g) or re.search(r' to (?:the )?([a-z]+)', g)
        if m:
            return m.group(1)
        return ''

    def _is_target(self, name):
        if not self.target:
            return False
        low = (name or '').lower()
        if not low:
            return False
        tgt = self.target
        if tgt in low:
            return True
        aliases = CATEGORY_ALIASES.get(tgt, ())
        stem = _stem(low)
        for a in aliases:
            if a == stem or a in low:
                return True
        return False

    def _note_observation(self, obs):
        if not obs:
            return
        low = obs.lower()
        m = re.search(r'you arrive at ([^.]+?)\.', low)
        if m:
            self.location = m.group(1).strip()
            self.visited.add(self.location)
        m = re.search(r'you arrive at ([^.]+?)\.(.+)$', low, re.S)
        if m:
            name = m.group(1).strip()
            tail = m.group(2)
            empty = 'you see nothing' in tail
            contents = set()
            for cm in re.finditer(r'(?:in it, you see|on the [a-z0-9 ]+, you see|you see) ([^.]+)', tail):
                for it in re.split(r',\s*and\s+|,\s*|\s+and\s+', cm.group(1)):
                    it = it.strip().strip('.')
                    if it and it != 'nothing':
                        contents.add(it)
                        if self._is_target(it):
                            self.target_seen = True
            self.searched[name] = frozenset(contents) if not empty else frozenset()
        m = re.search(r'you pick up the ([^.]+?) from', low) or re.search(r'you pick up the ([^.]+?)\.', low)
        if m:
            self.carrying = m.group(1).strip()
            if self._is_target(self.carrying):
                self.taken = True
        m = re.search(r'you move the ([^.]+?) to the ([^.]+?)\.', low)
        if m:
            obj = m.group(1).strip()
            dest = m.group(2).strip()
            if self._is_target(obj) and self.dest and self.dest in dest:
                ok_clean = ('clean' not in self.goal.lower()) or self.cleaned_target
                ok_heat = ('heat' not in self.goal.lower() and 'hot ' not in self.goal.lower()) or self.heated_target
                if ok_clean and ok_heat:
                    self.delivered = True
            if self.carrying and obj in self.carrying:
                self.carrying = ''
        m = re.search(r'you clean the ([^.]+?) using', low)
        if m:
            name = m.group(1).strip()
            self.cleaned.add(name)
            if self._is_target(name):
                self.cleaned_target = True
        m = re.search(r'you heat the ([^.]+?) using', low)
        if m:
            name = m.group(1).strip()
            self.heated.add(name)
            if self._is_target(name):
                self.heated_target = True
        m = re.search(r'you open the ([^.]+?)\.', low)
        if m:
            name = m.group(1).strip()
            self.opened.add(name)
            self.closed.discard(name)
            m2 = re.search(r'you open the [^.]+?\.(.+)$', low, re.S)
            if m2 and 'you see' in m2.group(1):
                for it in re.split(r',\s*and\s+|,\s*|\s+and\s+', re.sub(r'.*you see', '', m2.group(1))):
                    it = it.strip().strip('.')
                    if it and it != 'nothing' and self._is_target(it):
                        self.target_seen = True
        m = re.search(r'you close the ([^.]+?)\.', low)
        if m:
            name = m.group(1).strip()
            self.closed.add(name)
            self.opened.discard(name)
        m = re.search(r'you are carrying: ([^.]+?)\.', low)
        if m:
            self.carrying = m.group(1).strip()

    def _needs_clean(self):
        return 'clean' in self.goal.lower()

    def _needs_heat(self):
        g = self.goal.lower()
        return 'heat' in g or 'hot ' in g

    def _context_hint(self):
        if self._needs_heat():
            return HEAT_HINT
        if self._needs_clean():
            return CLEAN_HINT
        return PLACE_HINT

    def _affordance(self):
        if self.delivered:
            return ('COMPLETE', 'Goal is SATISFIED. Do not take or move the target again. Choose any non-destructive action from the list.')
        carrying_target = bool(self.target and self.carrying and self._is_target(self.carrying))
        if not carrying_target:
            if self.taken:
                return ('REACQUIRE', 'Target was carried but no longer is; re-take it if it is here.')
            if not self.target_seen:
                return ('FIND', 'Locate the target: go to unsearched receptacles (frontier order).')
            return ('TAKE', 'Target is visible nearby: take it.')
        if self._needs_heat() and not self.heated_target:
            return ('HEAT', 'Target carried but not heated: go to microwave 1, open it, move target in, close, heat target with microwave 1.')
        if self._needs_clean() and not self.cleaned_target:
            return ('CLEAN', 'Target carried but not cleaned: go to sinkbasin 1, then clean target with sinkbasin 1.')
        at_dest = bool(self.dest and self.location and self.dest in self.location)
        if at_dest:
            return ('DELIVER', 'Carrying prepared target at destination: MOVE target now.')
        return ('GOTO_DEST', 'Carrying prepared target: go to the destination.')

    def _frontier_summary(self, actions):
        targets = []
        for a in actions:
            m = re.match(r'go to (.+)$', a)
            if m:
                name = m.group(1).strip()
                if name not in self.searched and name not in self.visited:
                    targets.append(name)
        def key(n):
            b = _base(n)
            mm = re.search(r'(\d+)', n)
            num = int(mm.group(1)) if mm else 0
            return (RECEP_PRIORITY.get(b, 9), num)
        targets.sort(key=key)
        seen_with = [n + '=[' + ','.join(sorted(c)[:3]) + ']' for n, c in self.searched.items() if c]
        parts = []
        if targets:
            parts.append('unseen: ' + ', '.join(targets[:8]))
        if seen_with:
            parts.append('seen-with-contents: ' + '; '.join(seen_with[-4:]))
        # known-location for target: any searched receptacle whose contents match target
        match_locs = []
        for n, c in self.searched.items():
            for it in c:
                if self._is_target(it):
                    match_locs.append(n)
                    break
        if match_locs:
            parts.append('target-seen-at: ' + ', '.join(match_locs[:4]))
        return ' | '.join(parts) if parts else 'all nearby places inspected'

    def _order_slate(self, actions, observation):
        stage, _ = self._affordance()
        carrying_target = bool(self.target and self.carrying and self._is_target(self.carrying))
        at_dest = bool(self.dest and self.location and self.dest in self.location)
        scored = []
        for idx, a in enumerate(actions):
            low = a.lower()
            score = 100
            is_take_target = low.startswith('take ') and self._is_target(low.split(' from ')[0][5:])
            is_move_target_dest = low.startswith('move ') and self._is_target(low.split(' to ')[0][5:]) and self.dest and self.dest in low
            is_heat_target = low.startswith('heat ') and self._is_target(low.split(' with ')[0][5:])
            is_clean_target = low.startswith('clean ') and self._is_target(low.split(' with ')[0][6:])
            is_goto = low.startswith('go to ')
            is_open = low.startswith('open ')
            is_close = low.startswith('close ')
            is_lookalike = low in ('look', 'inventory', 'help') or low.startswith('examine ')
            if stage == 'COMPLETE' and (is_take_target or is_move_target_dest):
                score = 90
            elif stage == 'DELIVER' and is_move_target_dest and at_dest and carrying_target:
                score = 0
            elif stage == 'HEAT' and is_heat_target:
                score = 1
            elif stage == 'HEAT' and is_move_target_dest and self.carrying and 'microwave' in low:
                score = 2
            elif stage == 'HEAT' and is_close and 'microwave' in low and self.carrying and 'microwave' in self.location:
                score = 3
            elif stage == 'HEAT' and is_open and 'microwave' in low:
                score = 4
            elif stage == 'HEAT' and is_goto and 'microwave' in low:
                score = 5
            elif stage == 'CLEAN' and is_clean_target:
                score = 1
            elif stage == 'CLEAN' and is_goto and 'sinkbasin' in low:
                score = 2
            elif stage == 'TAKE' and is_take_target:
                score = 0
            elif stage == 'REACQUIRE' and is_take_target:
                score = 0
            elif stage == 'GOTO_DEST' and is_goto and self.dest and self.dest in low:
                score = 0
            elif stage == 'GOTO_DEST' and is_open and self.dest and self.dest in low:
                score = 1
            elif is_take_target and not carrying_target and stage in ('FIND', 'TAKE'):
                score = 6
            elif is_open:
                m = re.match(r'open (.+)', a, re.I)
                if m and m.group(1).strip() not in self.searched:
                    score = 12
                else:
                    score = 30
            elif is_goto:
                m = re.match(r'go to (.+)', a, re.I)
                if m:
                    name = m.group(1).strip()
                    # boost go-to for receptacles known to hold a target-match
                    holds_match = any(self._is_target(it) for it in self.searched.get(name, ()))
                    if name in self.searched and not holds_match:
                        score = 50
                    elif name in self.visited and not holds_match:
                        score = 40
                    elif holds_match:
                        score = 2
                    else:
                        score = 10 + RECEP_PRIORITY.get(_base(name), 9)
                else:
                    score = 20
            elif is_close:
                score = 60
            elif is_lookalike:
                score = 80
            if self.failed_actions.get(a, 0) >= 2:
                score += 40
            # repeat-of-(action, obs-signature) demotion
            rep = self.repeat_sig.get(a, 0)
            if rep >= 1:
                score += 20 * rep
            if self.delivered and (is_take_target or is_move_target_dest):
                score += 50
            scored.append((score, idx, a))
        scored.sort(key=lambda t: (t[0], t[1]))
        return [a for _, _, a in scored]

    def _status(self):
        parts = ['goal={GOAL}']
        if self.target:
            parts.append('target=' + self.target)
        if self.dest:
            parts.append('dest=' + self.dest)
        if self.carrying:
            parts.append('carrying=' + self.carrying)
        if self.location:
            parts.append('at=' + self.location)
        parts.append('seen_target=' + ('yes' if self.target_seen else 'no'))
        if self._needs_clean():
            parts.append('cleaned=' + ('yes' if self.cleaned_target else 'no'))
        if self._needs_heat():
            parts.append('heated=' + ('yes' if self.heated_target else 'no'))
        parts.append('delivered=' + ('yes' if self.delivered else 'no'))
        return '; '.join(parts)

    def act(self, observation, admissible_actions):
        self.step += 1
        self._note_observation(observation or '')
        actions_list = list(admissible_actions)
        stage, affordance_desc = self._affordance()
        slate = self._order_slate(actions_list, observation)
        message = {
            'state': self._status(),
            'affordance_stage': stage,
            'affordance': affordance_desc,
            'last_observation': (observation or '')[:500],
            'recent_feedback': self.feedback[-2:],
            'search_frontier': self._frontier_summary(actions_list),
            'mechanics': self._context_hint(),
            'closed_reminder': CLOSED_HINT,
            'available_actions_ranked': slate,
        }
        if self.last_action:
            message['last_action'] = self.last_action
        self.history = [self.history[0]] + [m for m in self.history[1:] if m.get('role') in ('user', 'assistant')][-4:]
        self.history.append({'role': 'user', 'content': json.dumps(message, ensure_ascii=False)})
        response = self.llm.chat(self.history.copy(), max_tokens=384)
        self.history.append({'role': 'assistant', 'content': response or ''})

        action = None
        value = (response or '').strip()
        if value.startswith('```'):
            value = re.sub(r'^```(?:json)?\s*', '', value, flags=re.I)
            value = re.sub(r'\s*```$', '', value)
        try:
            obj = json.loads(value)
            if isinstance(obj, dict) and isinstance(obj.get('action'), str):
                cand = obj['action'].strip()
                if cand in actions_list:
                    action = cand
        except Exception:
            pass
        if action is None and response:
            action = resolve(response, actions_list)
        if action is None and actions_list:
            action = actions_list[0]

        obs = observation or ''
        low_obs = obs.lower()
        sig = re.sub(r'\s+', ' ', obs.strip().lower())[:120]
        if self.last_action == action and self.last_sig == sig:
            self.repeat_sig[action] = self.repeat_sig.get(action, 0) + 1
        else:
            # decay previous action's repeat counter when action changes
            if action in self.repeat_sig:
                self.repeat_sig[action] = max(0, self.repeat_sig[action] - 0)
        self.last_sig = sig
        self.feedback.append((obs or '')[:120])
        if 'nothing happens' in low_obs:
            self.failed_actions[action] = self.failed_actions.get(action, 0) + 1
        self.last_action = action
        return action


def make_agent(llm):
    return Agent(llm)
