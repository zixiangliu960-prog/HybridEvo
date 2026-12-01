import re
GOAL="{GOAL}"
def goal_body(goal):
    return re.sub(r'^Task description:\s*', '', goal, flags=re.I).strip()

def hide_goal(text,goal):
    # reset/info uses "Task Description", action task uses "Task description".
    # Hide both full value and body, then conservatively mask task-description lines.
    for secret in (goal,goal_body(goal)):
        if secret:text=text.replace(secret,GOAL)
    text=re.sub(r'(?im)^Task description:\s*', '', text)
    return re.sub(r'(?im)^.*?Your task is to\b[^\n]*',GOAL,text)
