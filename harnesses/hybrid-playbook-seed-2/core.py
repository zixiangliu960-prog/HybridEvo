"""H4.5: learned storage-affinity + goal-instance take nudge. Extends H4.4 with (1) broader goal-token matching (substring both ways), (2) a monotonic per-(goal-category, receptacle-base) affinity score seeded from static priors and updated whenever a goal-matching object is observed at a receptacle base, and (3) a 'WHERE TO LOOK' ranking line plus a 'TAKE THIS ONE' nudge when a goal-matching instance is visible at the current location. Full admissible list preserved; model picks freely; provenance via resolve."""
import json
import re
from rsi_resolve import resolve

SYSTEM = '''You are an agent acting in a text environment. Complete the goal ({GOAL}) shown in the user message.
Each turn you get an OBSERVATION, a STATE summary, a TARGETS block, a SWEEP PLAN (search priorities), and AVAILABLE_ACTIONS. Reason briefly, then choose ONE action.
Reply with a JSON object with exactly two string fields: "thought" and "action". Copy the action exactly from AVAILABLE_ACTIONS.'''

MECHANICS = '''ALFWorld mechanics:
- Legal primitives are exactly what is in AVAILABLE_ACTIONS: 'go to X', 'take X from Y', 'move X to Y', 'open X', 'close X', 'clean X with Y', 'heat X with Y', 'examine X', 'inventory', 'look'. Do NOT invent 'put', 'place', 'drop', 'use'.
- 'move X to Y' requires standing at Y; go to Y first.
- CLEAN: hold X and stand at sinkbasin 1, then 'clean X with sinkbasin 1'. A 'towel N'/'handtowel N' is NOT a cloth; 'cloth' means a literal 'cloth N' object.
- HEAT: 'move X to microwave 1' (X inside, not held), 'close microwave 1', then 'heat X with microwave 1'. Then open microwave, 'take X from microwave 1', go to target, 'move X to target'. Deliver the SAME instance.
- After 'Nothing happens.', change the precondition (location, held state, open state).
- 50 steps max. Do not re-enter a receptacle already found empty. Follow the SWEEP PLAN ordering; when a spot is EXHAUSTED or marked STALE, leave it and try a fresh instance.
'''

HEAT_OK = re.compile(r"You heat the (.+?) using the microwave", re.I)
CLEAN_OK = re.compile(r"You clean the (.+?) using the sinkbasin", re.I)
ARRIVE = re.compile(r"You arrive at (.+?)\.", re.I)
INV = re.compile(r"You are carrying: (.+?)\.?$", re.I)
INV_NONE = re.compile(r"You are not carrying anything", re.I)
ON_AT = re.compile(r"On the (.+?), you see (.+?)\.", re.I)
IN_IT = re.compile(r"In it, you see (.+?)\.", re.I)
OPEN_OK = re.compile(r"You open the (.+?)\.", re.I)
CLOSE_OK = re.compile(r"You close the (.+?)\.", re.I)
TAKE_OK = re.compile(r"You pick up the (.+?) from the (.+?)\.", re.I)
MOVE_OK = re.compile(r"You move the (.+?) to the (.+?)\.", re.I)
GO_OK = re.compile(r"^go to (.+)$", re.I)
GOAL_PLACE = re.compile(r'put (?:a |an |some |the )?(.+?) (?:in|on|to) (.+?)\.?$', re.I)
GOAL_TRANSFORM = re.compile(r'(heat|clean) (?:a |an |some |the )?(.+?) and put (?:it|them) (?:in|on|to) (.+?)\.?$', re.I)

ALIASES = {
  'cup': ['cup','mug'],'mug': ['mug','cup'],'cloth': ['cloth'],
  'towel': ['towel','handtowel','cloth'],'handtowel': ['handtowel','towel'],
  'egg': ['egg'],'tomato': ['tomato'],'potato': ['potato'],'apple': ['apple'],
  'plate': ['plate'],'bowl': ['bowl'],'pan': ['pan'],'pot': ['pot'],
  'fork': ['fork'],'knife': ['knife','butterknife'],'butterknife': ['butterknife','knife'],
  'spoon': ['spoon'],'spatula': ['spatula'],'bread': ['bread'],'vase': ['vase'],
  'lettuce': ['lettuce'],'creditcard': ['creditcard'],'pen': ['pen'],'pencil': ['pencil'],
  'glassbottle': ['glassbottle'],'winebottle': ['winebottle'],'soapbottle': ['soapbottle'],
  'soapbar': ['soapbar'],'spraybottle': ['spraybottle'],'toiletpaper': ['toiletpaper'],
  'papertowelroll': ['papertowelroll'],'dishsponge': ['dishsponge'],'saltshaker': ['saltshaker'],
  'peppershaker': ['peppershaker'],'kettle': ['kettle'],'houseplant': ['houseplant'],
  'keychain': ['keychain'],'statue': ['statue'],'tissuebox': ['tissuebox'],
  'desklamp': ['desklamp'],'newspaper': ['newspaper'],'pillow': ['pillow'],
  'laptop': ['laptop'],'remotecontrol': ['remotecontrol'],'box': ['box'],
  'candle': ['candle'],'watch': ['watch'],'book': ['book'],'cd': ['cd'],
}

RECEPT_PRIOR = {
  'countertop': 0,'diningtable': 1,'shelf': 2,'fridge': 3,'microwave': 4,
  'toaster': 5,'stoveburner': 6,'sinkbasin': 7,'coffeemachine': 8,
  'sidetable': 9,'dresser': 10,'bathtubbasin': 11,'toilet': 12,
  'toiletpaperhanger': 13,'towelholder': 14,'handtowelholder': 15,
  'garbagecan': 16,'sofa': 18,'armchair': 19,'cabinet': 20,'drawer': 25,
}

CATEGORY_BIAS = {
  'cloth': {'bathtubbasin':-3,'countertop':-1,'cabinet':2,'drawer':3},
  'handtowel': {'handtowelholder':-3,'towelholder':-2,'bathtubbasin':-1},
  'towel': {'towelholder':-3,'handtowelholder':-2,'bathtubbasin':-1},
  'soapbar': {'sinkbasin':-3,'countertop':-1,'cabinet':2},
  'soapbottle': {'sinkbasin':-2,'countertop':-1,'cabinet':1},
  'spraybottle': {'countertop':-2,'cabinet':1,'shelf':-1},
  'toiletpaper': {'toiletpaperhanger':-3,'countertop':-1,'shelf':-1},
  'cup': {'countertop':-2,'diningtable':-1,'cabinet':1,'shelf':-1},
  'mug': {'countertop':-2,'diningtable':-1,'cabinet':1,'shelf':-1},
  'plate': {'countertop':-2,'diningtable':-1,'shelf':-1,'cabinet':2},
  'bowl': {'countertop':-2,'diningtable':-1,'cabinet':1},
  'egg': {'fridge':-3,'countertop':-1,'diningtable':-1},
  'tomato': {'fridge':-3,'countertop':-1,'diningtable':-1},
  'apple': {'fridge':-3,'countertop':-1,'diningtable':-1},
  'potato': {'fridge':-3,'countertop':-1,'diningtable':-1},
  'lettuce': {'fridge':-3,'countertop':-1,'diningtable':-1},
  'bread': {'countertop':-2,'diningtable':-1,'cabinet':1},
  'fork': {'countertop':-2,'diningtable':-1,'drawer':-1},
  'knife': {'countertop':-2,'diningtable':-1,'drawer':-1},
  'butterknife': {'countertop':-2,'diningtable':-1,'drawer':-1},
  'spoon': {'countertop':-2,'diningtable':-1,'drawer':-1},
  'spatula': {'countertop':-2,'diningtable':-1,'drawer':-1},
  'pan': {'countertop':-2,'stoveburner':-2,'cabinet':1},
  'pot': {'countertop':-2,'stoveburner':-2,'cabinet':1},
  'vase': {'shelf':-2,'countertop':-1,'sidetable':-1,'dresser':-1},
  'pen': {'sidetable':-2,'dresser':-2,'countertop':-1,'drawer':-1},
  'pencil': {'sidetable':-2,'dresser':-2,'countertop':-1,'drawer':-1},
  'creditcard': {'sidetable':-2,'dresser':-2,'sofa':-2,'armchair':-2,'countertop':-1,'drawer':-1,'diningtable':-1},
  'keychain': {'sidetable':-2,'dresser':-2,'sofa':-2,'armchair':-2,'shelf':-1,'countertop':-1},
  'remotecontrol': {'sofa':-3,'sidetable':-2,'armchair':-1,'diningtable':-1},
  'statue': {'shelf':-2,'sidetable':-2,'dresser':-1,'countertop':-1,'diningtable':-1},
  'tissuebox': {'sidetable':-2,'dresser':-1,'diningtable':-1,'countertop':-1,'shelf':-1},
  'desklamp': {'sidetable':-2,'dresser':-2,'shelf':-1},
  'newspaper': {'sidetable':-2,'sofa':-1,'diningtable':-1,'shelf':-1,'countertop':-1},
  'pillow': {'sofa':-3,'armchair':-3,'bed':-2},
  'laptop': {'sofa':-2,'sidetable':-2,'diningtable':-1,'desk':-1,'countertop':-1},
  'box': {'shelf':-1,'sidetable':-1,'diningtable':-1,'countertop':-1},
  'candle': {'shelf':-1,'countertop':-1,'diningtable':-1,'sidetable':-1},
  'watch': {'sidetable':-2,'dresser':-2,'countertop':-1,'diningtable':-1},
  'book': {'shelf':-3,'sidetable':-1,'diningtable':-1},
  'cd': {'shelf':-2,'sidetable':-1,'diningtable':-1},
  'houseplant': {'shelf':-1,'countertop':-1,'sidetable':-1},
  'winebottle': {'countertop':-1,'cabinet':-1,'shelf':-1,'fridge':-1},
  'glassbottle': {'countertop':-1,'cabinet':-1,'shelf':-1,'fridge':-1},
  'kettle': {'countertop':-1,'cabinet':-1,'stoveburner':-1},
  'saltshaker': {'countertop':-1,'diningtable':-1,'cabinet':-1},
  'peppershaker': {'countertop':-1,'diningtable':-1,'cabinet':-1},
  'dishsponge': {'sinkbasin':-2,'countertop':-1,'cabinet':-1},
  'papertowelroll': {'countertop':-2,'shelf':-1,'cabinet':-1},
}

FURNITURE = {'sofa','armchair','bed','desk','sidetable','dresser','shelf','cabinet','drawer'}
SURFACE = {'countertop','diningtable','sidetable','dresser','shelf'}


def _norm(s):
    return re.sub(r'\s+',' ',s.strip().lower())


def _split_items(s):
    s = s.strip().rstrip('.')
    if 'nothing' in s.lower():
        return []
    parts = re.split(r",\s*and\s+|,\s*|\s+and\s+", s)
    return [re.sub(r'^an?\s+','',p).strip().rstrip('.') for p in parts if p.strip()]


def _obj_base(name):
    if not isinstance(name,str):
        return ''
    return re.sub(r'\s+\d+$','',name.strip().lower())


def _recept_base(name):
    if not isinstance(name,str):
        return ''
    return re.sub(r'\s+\d+$','',name.strip().lower())


def _matches_goal(obj_name, goal_token):
    if not goal_token:
        return False
    base = _obj_base(obj_name)
    if not base:
        return False
    if base in ALIASES.get(goal_token, [goal_token]):
        return True
    # Broader fuzzy: any goal-token word appears in base, or vice versa.
    if base == goal_token:
        return True
    if goal_token in base or base in goal_token:
        return True
    return False


class Agent:
    def __init__(self,llm):
        self.llm=llm

    def reset(self,goal,observation,admissible_actions):
        self.turns=[]
        self.goal=goal
        self.last_pair=None
        self.repeat_count=0
        self.last_error=None
        self.heat_target=None
        self.clean_target=None
        self.goal_kind=None
        self.goal_token=None
        self.goal_dest=None
        self._parse_goal()
        self.location=None
        self.inventory=[]
        self.open_state={}
        self.contents={}
        self.visited=set()
        self.empty_recepts=set()
        self.candidate_recepts=set()
        self.exhausted=set()
        self.visit_count={}
        self.yield_count={}
        self.stale=set()
        self._just_arrived=None
        self.last_action=None
        self.oscillation=0
        self.recent_locs=[]
        self.instances={}
        self.chosen_instance=None
        self.transformed_instance=None
        self.step=0
        self.steps_since_pickup=0
        self.steps_since_new_visit=0
        self.picked_any=False
        self.all_rooms=set()
        # Learned storage-affinity: base_type -> score.  Seeded from static
        # category bias (negative values = better) then updated whenever a
        # goal-matching object is observed at a receptacle base.
        self.affinity={}
        if self.goal_token:
            bias=CATEGORY_BIAS.get(self.goal_token, {})
            for base, w in bias.items():
                self.affinity[base]=float(w)
        self._absorb(observation)
        self._update_exhaustion()
        self.step=1

    def _parse_goal(self):
        g = (self.goal or '').strip()
        m = GOAL_TRANSFORM.search(g)
        if m:
            verb, obj, dest = m.group(1).lower(), m.group(2).strip().lower(), m.group(3).strip().lower()
            self.goal_kind = 'heat' if verb.startswith('heat') else 'clean'
            self.goal_token = _obj_base(obj)
            self.goal_dest = _obj_base(dest)
            return
        m = GOAL_PLACE.search(g)
        if m:
            obj, dest = m.group(1).strip().lower(), m.group(2).strip().lower()
            self.goal_token = _obj_base(obj)
            self.goal_dest = _obj_base(dest)
            return
        gl = g.lower()
        for tok in ALIASES:
            if re.search(r'\b'+re.escape(tok)+r'\b', gl):
                self.goal_token = tok
                break
        for dest in ('diningtable','countertop','cabinet','fridge','garbagecan','shelf','drawer','microwave','sinkbasin','toaster','coffeemachine','stoveburner','dresser','sidetable','toiletpaperhanger','towelholder','handtowelholder','sofa','armchair','bed','desk'):
            if dest in gl:
                self.goal_dest = dest
                break

    def _see_object(self, name, at_loc):
        n = name.strip()
        if not n:
            return
        base = _obj_base(n)
        if not base:
            return
        ent = self.instances.get(n)
        if ent is None:
            self.instances[n] = {'base': base, 'last_loc': at_loc or ''}
        else:
            if at_loc:
                ent['last_loc'] = at_loc
        if self.goal_token and _matches_goal(n, self.goal_token):
            if self.chosen_instance is None:
                self.chosen_instance = n
            # Update learned storage affinity from observation.
            if at_loc:
                rb = _recept_base(at_loc)
                if rb:
                    cur = self.affinity.get(rb, 0.0)
                    # decrement (better) each time we see the goal object there
                    self.affinity[rb] = min(cur - 1.0, -0.5)

    def _absorb(self, obs):
        if not obs:
            return
        for m in ARRIVE.finditer(obs):
            loc=m.group(1).strip()
            self.location = loc
            self._just_arrived = loc
            key=_norm(loc)
            if key not in self.visited:
                self.visited.add(key)
                self.steps_since_new_visit=0
            self.visit_count[key]=self.visit_count.get(key,0)+1
            self.yield_count.setdefault(key,0)
            if self.visit_count[key]>=2 and self.yield_count[key]==0:
                self.stale.add(key)
        if obs.startswith('-= Welcome') or 'Looking quickly around you' in obs:
            for m in re.finditer(r'a ([a-z]+) (\d+)', obs):
                base=m.group(1).lower(); num=m.group(2)
                self.all_rooms.add('%s %s'%(base,num))
        m = TAKE_OK.search(obs)
        if m:
            item, src = m.group(1).strip(), m.group(2).strip()
            if item not in self.inventory:
                self.inventory.append(item)
            self._see_object(item, None)
            ent = self.instances.get(item)
            if ent is not None:
                ent['last_loc'] = 'agent'
            if src in self.contents:
                self.contents[src] = [x for x in self.contents[src] if x != item]
                if not self.contents[src]:
                    self.empty_recepts.add(_norm(src))
            if self.goal_token and _matches_goal(item, self.goal_token) and self.chosen_instance is None:
                self.chosen_instance = item
            self.picked_any=True
            self.steps_since_pickup=0
            if self.location:
                k=_norm(self.location)
                self.yield_count[k]=self.yield_count.get(k,0)+1
                self.stale.discard(k)
        m = MOVE_OK.search(obs)
        if m:
            item, dst = m.group(1).strip(), m.group(2).strip()
            if item in self.inventory:
                self.inventory.remove(item)
            self.contents.setdefault(dst, [])
            if item not in self.contents[dst]:
                self.contents[dst].append(item)
            self.candidate_recepts.add(_norm(dst))
            self._see_object(item, dst)
            ent = self.instances.get(item)
            if ent is not None:
                ent['last_loc'] = dst
        m = INV.search(obs)
        if m:
            inner = m.group(1).strip()
            if 'nothing' in inner.lower():
                self.inventory = []
            else:
                items = re.split(r",\s*and\s+|,\s*|\s+and\s+", inner)
                self.inventory = [re.sub(r'^an?\s+','',x).strip().rstrip('.') for x in items if x.strip()]
                for it in self.inventory:
                    self._see_object(it, None)
                    ent = self.instances.get(it)
                    if ent is not None:
                        ent['last_loc'] = 'agent'
        elif INV_NONE.search(obs):
            self.inventory = []
        m = OPEN_OK.search(obs)
        if m:
            rec = m.group(1).strip()
            self.open_state[rec]=True
            im = IN_IT.search(obs)
            if im:
                its=_split_items(im.group(1))
                self.contents[rec]=its
                for it in its:
                    self._see_object(it, rec)
                if its:
                    self.candidate_recepts.add(_norm(rec))
                    self.empty_recepts.discard(_norm(rec))
                else:
                    self.empty_recepts.add(_norm(rec))
        m = CLOSE_OK.search(obs)
        if m:
            self.open_state[m.group(1).strip()]=False
        for m in ON_AT.finditer(obs):
            rec, items = m.group(1).strip(), m.group(2).strip()
            its=_split_items(items)
            self.contents[rec]=its
            for it in its:
                self._see_object(it, rec)
            if its:
                self.candidate_recepts.add(_norm(rec))
                self.empty_recepts.discard(_norm(rec))
            else:
                self.empty_recepts.add(_norm(rec))
        m = IN_IT.search(obs)
        if m and self.location:
            its=_split_items(m.group(1))
            self.contents[self.location]=its
            for it in its:
                self._see_object(it, self.location)
            if its:
                self.candidate_recepts.add(_norm(self.location))
                self.empty_recepts.discard(_norm(self.location))
            else:
                self.empty_recepts.add(_norm(self.location))

    def _update_exhaustion(self):
        loc = self._just_arrived
        if not loc or not self.goal_token:
            self._just_arrived = None
            return
        key = _norm(loc)
        if self.goal_dest and _recept_base(loc) == self.goal_dest:
            self._just_arrived = None
            return
        items = self.contents.get(loc)
        if items is None:
            self._just_arrived = None
            return
        for it in items:
            if _matches_goal(it, self.goal_token):
                self._just_arrived = None
                return
        self.exhausted.add(key)
        self._just_arrived = None

    def _note_success(self, obs):
        notes=[]
        m = HEAT_OK.search(obs)
        if m:
            t = m.group(1).strip()
            self.heat_target = t
            self.transformed_instance = t
            notes.append('HEAT SUCCEEDED on %s. Open microwave if closed, take %s, go to goal destination, move it there.'%(t,t))
        m = CLEAN_OK.search(obs)
        if m:
            t = m.group(1).strip()
            self.clean_target = t
            self.transformed_instance = t
            notes.append('CLEAN SUCCEEDED on %s. Carry it to the goal destination and move it there.'%t)
        return notes

    def _goal_hints(self):
        h=[]
        if self.goal_kind == 'heat':
            h.append('Goal needs a HOT item: put it INSIDE microwave 1, close it, then heat it inside.')
            if self.heat_target:
                h.append('Already heated: %s — do not heat again; deliver it.'%self.heat_target)
        if self.goal_kind == 'clean':
            h.append('Goal needs a CLEAN item: hold it at sinkbasin 1 then clean it there.')
            if self.clean_target:
                h.append('Already cleaned: %s — do not clean again; deliver it.'%self.clean_target)
        if self.goal_token == 'cloth':
            h.append("Goal item is a 'cloth N' object (a towel/handtowel will not count).")
        return h

    def _targets_block(self):
        lines=[]
        if self.goal_token:
            lines.append('Goal object: %s'%self.goal_token)
        if self.goal_dest:
            lines.append('Goal destination: %s'%self.goal_dest)
        if self.transformed_instance:
            lines.append('Deliver THIS instance: %s (already transformed)'%self.transformed_instance)
        held_match=None
        for it in self.inventory:
            if self.goal_token and _matches_goal(it, self.goal_token):
                held_match=it; break
        if held_match:
            lines.append('Holding goal object: %s'%held_match)
        elif self.inventory:
            lines.append('Holding (not goal): '+', '.join(self.inventory))
        # Goal-matching instance visible at current location but not held.
        if not held_match and self.location and self.goal_token:
            here = self.contents.get(self.location, [])
            visible = [it for it in here if _matches_goal(it, self.goal_token)]
            if visible:
                lines.append('TAKE THIS ONE now: %s (goal-matching instance on %s).'%(visible[0], self.location))
        if self.goal_token:
            cands=[]
            for name, ent in self.instances.items():
                if _matches_goal(name, self.goal_token):
                    loc = ent.get('last_loc') or 'unknown'
                    cands.append('%s@%s'%(name, loc))
            if cands:
                if self.transformed_instance and self.transformed_instance in self.instances:
                    ti = self.transformed_instance
                    cands = [c for c in cands if not c.startswith(ti+'@')][:9]
                    cands.insert(0, '%s@%s'%(ti, self.instances[ti].get('last_loc') or 'unknown'))
                lines.append('Known %s instances: %s'%(self.goal_token, ', '.join(cands[:10])))
            else:
                lines.append('No %s seen yet; search receptacles.'%self.goal_token)
        return '\n'.join(lines)

    def _state_block(self):
        lines=[]
        lines.append('Location: %s'%(self.location or 'unknown'))
        lines.append('Holding: %s'%(', '.join(self.inventory) if self.inventory else 'nothing'))
        if self.open_state:
            opens=[r for r,v in self.open_state.items() if v]
            if opens:
                lines.append('Open: '+', '.join(sorted(opens)[:12]))
        known=[(r,its) for r,its in self.contents.items() if its]
        if known:
            known.sort(key=lambda x:x[0])
            parts=['%s=[%s]'%(r,', '.join(its[:8])) for r,its in known[:10]]
            lines.append('Known contents: '+'; '.join(parts))
        if self.empty_recepts:
            e=sorted(self.empty_recepts)[:10]
            lines.append('Checked & empty: '+', '.join(e))
        if self.exhausted:
            e=sorted(self.exhausted)[:10]
            lines.append('EXHAUSTED (no goal object): '+', '.join(e))
        return '\n'.join(lines)

    def _recept_rank(self, loc_str):
        base=_recept_base(loc_str)
        rank=float(RECEPT_PRIOR.get(base, 30))
        # Learned affinity replaces static category bias when present.
        if base in self.affinity:
            rank += self.affinity[base]
        elif self.goal_token:
            bias=CATEGORY_BIAS.get(self.goal_token, {})
            rank += bias.get(base, 0)
            if not bias and base in FURNITURE:
                rank -= 1
            if not bias and base in SURFACE:
                rank -= 0.5
        key=_norm(loc_str)
        if key in self.visited:
            rank += 10
        if key in self.empty_recepts:
            rank += 30
        if key in self.exhausted:
            rank += 40
        if key in self.stale:
            rank += 60
        return rank

    def _sweep_plan(self, admissible_actions):
        if self.transformed_instance and self.goal_dest:
            return ''
        cands=[]
        for a in admissible_actions:
            mm=GO_OK.match(a)
            if mm:
                loc=mm.group(1).strip()
                key=_norm(loc)
                if key in self.empty_recepts:
                    continue
                cands.append(loc)
        if not cands:
            for loc in self.all_rooms:
                cands.append(loc)
        seen=set(); uniq=[]
        for loc in cands:
            k=_norm(loc)
            if k in seen: continue
            seen.add(k); uniq.append(loc)
        if not uniq:
            return ''
        uniq.sort(key=self._recept_rank)
        fresh=[]; stale_tail=[]
        for loc in uniq:
            if _norm(loc) in self.stale or _norm(loc) in self.exhausted:
                stale_tail.append(loc)
            else:
                fresh.append(loc)
        top=fresh[:4]
        if self.goal_dest:
            boosted=None
            for loc in uniq:
                if _recept_base(loc)==self.goal_dest:
                    boosted=loc; break
            if boosted and boosted not in top:
                top.insert(0, boosted)
                top=top[:5]
        text='Sweep plan (priority order): ' + ' > '.join(top) + '.'
        if stale_tail:
            text += ' Already checked (skip): ' + ', '.join(stale_tail[:5]) + '.'
        # WHERE TO LOOK: compact learned-affinity guidance.
        if self.goal_token:
            ranked=sorted(self.affinity.items(), key=lambda kv: kv[1])
            names=[b for b,s in ranked if s<0][:3]
            if names:
                text += ' WHERE TO LOOK (learned storage affinity for %s): %s.'%(self.goal_token, ', '.join(names))
        return text

    def _fresh_instance(self, admissible_actions):
        best=None; best_rank=None
        for a in admissible_actions:
            mm=GO_OK.match(a)
            if not mm: continue
            loc=mm.group(1).strip()
            key=_norm(loc)
            if key in self.visited or key in self.exhausted or key in self.empty_recepts or key in self.stale:
                continue
            r=self._recept_rank(loc)
            if best_rank is None or r<best_rank:
                best=loc; best_rank=r
        return best

    def _progress_block(self, admissible_actions):
        lines=[]
        lines.append('Step %d/50. Since last pickup: %d. Since new receptacle: %d.'%(self.step, self.steps_since_pickup, self.steps_since_new_visit))
        if self.goal_token:
            lines.append('Distinct %s seen: %d.'%(self.goal_token, sum(1 for n in self.instances if _matches_goal(n, self.goal_token))))
        if self.stale:
            st=sorted(self.stale)[:6]
            lines.append('DO NOT RETURN to (visited 2+ times, no pickup): '+', '.join(st)+'.')
        if self.exhausted and self.steps_since_pickup>=6:
            fresh=self._fresh_instance(admissible_actions)
            if fresh:
                lines.append('Fresh unvisited instance to try: %s.'%fresh)
        if self.steps_since_new_visit>=8 and self.steps_since_pickup>=8 and self.step>=15:
            lines.append('Cycling without new info. Break the loop: try an unvisited receptacle or open a closed one. Do not re-enter checked-empty, EXHAUSTED, or STALE receptacles.')
        if self.oscillation>=2:
            bouncers=list(dict.fromkeys(self.recent_locs[-4:]))
            if bouncers:
                lines.append('Oscillation detected between %s. Change strategy.'%(' / '.join(bouncers)))
        if self.goal_kind=='heat' and not self.transformed_instance:
            held=None
            for it in self.inventory:
                if self.goal_token and _matches_goal(it, self.goal_token):
                    held=it; break
            mw_state=None
            for r,v in self.open_state.items():
                if _recept_base(r)=='microwave':
                    mw_state=(r,v); break
            if held and mw_state and not mw_state[1]:
                lines.append('HEAT SEQUENCE for %s: (1) open %s if closed, (2) move %s to %s (puts it inside), (3) close %s, (4) heat %s with %s. Do NOT heat while holding.'%(held,mw_state[0],held,mw_state[0],mw_state[0],held,mw_state[0]))
            elif held:
                lines.append('Holding goal %s: go to microwave 1, open if closed, move %s to microwave 1, close it, then heat %s with microwave 1.'%(held,held,held))
        if self.goal_kind=='clean' and not self.transformed_instance:
            held=None
            for it in self.inventory:
                if self.goal_token and _matches_goal(it, self.goal_token):
                    held=it; break
            if held:
                lines.append('CLEAN SEQUENCE for %s: go to sinkbasin 1, then clean %s with sinkbasin 1 (must be holding it).'%(held,held))
        return '\n'.join(lines)

    def act(self,observation,admissible_actions):
        self._absorb(observation)
        self._update_exhaustion()
        new_notes=self._note_success(observation)
        self.steps_since_pickup += 1
        self.steps_since_new_visit += 1
        action_list=list(admissible_actions)
        state=self._state_block()
        targets=self._targets_block()
        hints=self._goal_hints()
        progress=self._progress_block(action_list)
        sweep=self._sweep_plan(action_list)
        fb=[]
        if self.last_error: fb.append(self.last_error)
        if self.repeat_count>0:
            fb.append('Repeated same action+observation %d time(s). Choose a DIFFERENT action.'%self.repeat_count)
        fb.extend(new_notes)
        msg_parts=[]
        msg_parts.append('GOAL: {GOAL}')
        msg_parts.append('OBSERVATION: '+observation)
        msg_parts.append('STATE:\n'+state)
        if targets:
            msg_parts.append('TARGETS:\n'+targets)
        if sweep:
            msg_parts.append('SWEEP PLAN:\n'+sweep)
        msg_parts.append('PROGRESS:\n'+progress)
        if hints:
            msg_parts.append('HINTS: '+' '.join(hints))
        if fb:
            msg_parts.append('FEEDBACK: '+' | '.join(fb))
        msg_parts.append('AVAILABLE_ACTIONS: '+json.dumps(action_list,ensure_ascii=False))
        user_text='\n\n'.join(msg_parts)
        self.turns.append({'role':'user','content':user_text})
        messages=[{'role':'system','content':SYSTEM},{'role':'system','content':MECHANICS}]
        messages.extend(self.turns[-12:])
        response=self.llm.chat(messages,max_tokens=512)
        self.turns.append({'role':'assistant','content':response})
        value=response.strip()
        if value.startswith('```'):
            value=re.sub(r'^```(?:json)?\s*','',value,flags=re.I)
            value=re.sub(r'\s*```$','',value)
        action=None
        try:
            obj=json.loads(value)
            if isinstance(obj,dict) and isinstance(obj.get('action'),str):
                cand=obj['action'].strip()
                if cand not in action_list:
                    self.last_error='Action %r not in AVAILABLE_ACTIONS'%cand
                else:
                    action=cand
                    self.last_error=None
        except Exception:
            self.last_error='Response not valid JSON'
        if action is None:
            action=resolve(response, action_list)
            if not action and action_list:
                action=action_list[0]
        gm=GO_OK.match(action) if isinstance(action,str) else None
        if gm:
            loc=_norm(gm.group(1))
            self.recent_locs.append(loc)
            if len(self.recent_locs)>=4 and self.recent_locs[-4]==self.recent_locs[-2] and self.recent_locs[-3]==self.recent_locs[-1]:
                self.oscillation+=1
            elif len(self.recent_locs)>=2 and self.recent_locs[-1]==self.recent_locs[-2]:
                self.oscillation+=1
            else:
                self.oscillation=0
        elif isinstance(action,str) and (action.startswith('take ') or action.startswith('move ')):
            self.oscillation=0
        pair=(action,observation)
        if pair==self.last_pair:
            self.repeat_count+=1
        else:
            self.repeat_count=0
        self.last_pair=pair
        self.last_action=action
        self.step+=1
        return action


def make_agent(llm):
    return Agent(llm)
