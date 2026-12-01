"""Draw the editable README method figure using only the Python standard library."""
import argparse
import html
import os
from pathlib import Path


def draw():
    elements = []

    def rect(x, y, w, h, fill, stroke='none', radius=16, extra=''):
        elements.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="{stroke}" stroke-width="1.5" {extra}/>')

    def text(x, y, lines, size=20, color='#243248', weight=400, gap=28, anchor='start'):
        if isinstance(lines, str):
            lines = [lines]
        parts = ''.join(f'<tspan x="{x}" dy="{0 if i == 0 else gap}">{html.escape(line)}</tspan>' for i, line in enumerate(lines))
        elements.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{parts}</text>')

    def path(d, color='#748298', arrow=True, dash=False):
        marker = 'teal' if color == '#087f83' else 'gray'
        extra = f' marker-end="url(#{marker})"' if arrow else ''
        extra += ' stroke-dasharray="7 6"' if dash else ''
        elements.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"{extra}/>')

    navy = '#18283e'
    muted = '#5d6d82'
    teal = '#087f83'
    purple = '#6552ab'
    amber = '#986412'
    rect(0, 0, 1360, 976, '#ffffff', radius=24)
    rect(40, 38, 10, 55, teal, radius=5)
    text(68, 66, 'HybridEvo', 34, navy, 700)
    text(68, 96, 'Evolve mechanisms and knowledge. Keep executor weights fixed.', 21, muted)
    rect(1056, 43, 264, 44, '#edf7f7', radius=22)
    text(1188, 71, 'HYBRID REPRESENTATION', 15, teal, 700, anchor='middle')

    rect(40, 124, 1280, 468, '#f8fafc', '#dce3eb', 20)
    text(64, 157, '01   EXECUTE', 17, navy, 700)
    text(1278, 157, 'Each candidate runs through this interface', 17, muted, anchor='end')

    # Goal routing: the raw goal travels directly to the trusted host.
    rect(64, 202, 214, 78, '#ffffff', '#dce3eb')
    text(84, 234, 'Real task goal', 21, navy, 600)
    text(84, 260, 'Held by the host', 17, muted)
    path('M 171 280 V 302')
    rect(64, 306, 214, 64, '#eff1f9', '#d9d5ed', 12)
    text(171, 345, 'Mask → {GOAL}', 20, purple, 600, anchor='middle')
    path('M 278 237 H 299 V 185 H 845 V 255', teal)
    rect(521, 172, 200, 25, '#f8fafc', radius=5)
    text(621, 190, 'Bypasses mechanism code', 16, teal, anchor='middle')

    rect(64, 422, 214, 86, '#ffffff', '#dce3eb')
    text(84, 454, 'Environment state', 19, navy, 600)
    text(84, 482, 'Observation + actions', 17, muted)

    # The two editable parts use distinct colors; neither is the executor.
    text(338, 218, 'EDITABLE HARNESS', 16, purple, 700)
    rect(330, 235, 316, 148, '#f2effa', '#d8d0ec')
    text(352, 268, 'Mechanism code', 23, purple, 600)
    text(352, 297, 'How the agent works', 18, purple)
    text(352, 330, ['Explore · avoid loops', 'Manage context · track state'], 18, muted, gap=26)
    path('M 278 338 H 326')
    path('M 278 467 H 302 V 362 H 326')
    path('M 646 309 H 710', teal)
    text(681, 279, ['Context', '+ ranking'], 15, muted, gap=19, anchor='middle')

    rect(330, 407, 316, 114, '#fff7e8', '#ead6ad')
    text(352, 440, 'Natural-language knowledge', 20, amber, 600)
    text(352, 470, 'What the agent knows', 18, amber)
    text(352, 497, 'Principles + reusable experience', 17, muted)
    path('M 646 465 H 710', teal)

    # Both model requests and the action check are trusted host operations.
    rect(714, 259, 262, 262, '#ecf7f6', '#9fcfcb')
    text(738, 296, 'Trusted host', 24, teal, 600)
    text(738, 323, 'Model-request boundary', 17, teal)
    path('M 738 342 H 952', '#a8cfca', arrow=False)
    text(738, 378, ['Restore the real goal', 'Inject all knowledge', 'Forward the model call'], 18, navy, gap=34)
    text(738, 492, 'No weights are updated', 17, muted)
    path('M 976 310 H 1016', teal)

    rect(1020, 259, 268, 116, navy)
    text(1044, 294, 'Frozen executor', 23, '#ffffff', 600)
    text(1044, 325, 'Reasons about the real goal', 17, '#c7d7e9')
    text(1044, 351, 'Returns a proposed action', 17, '#c7d7e9')
    path('M 1154 375 V 398', teal)
    rect(1020, 402, 268, 68, '#ecf7f6', '#9fcfcb', 12)
    text(1154, 429, 'HOST CHECK', 14, teal, 700, anchor='middle')
    text(1154, 453, 'Action provenance', 20, teal, 600, anchor='middle')
    path('M 1154 470 V 494', teal)
    rect(1020, 498, 268, 49, '#ffffff', '#dce3eb', 12)
    text(1154, 529, 'Environment', 20, navy, 600, anchor='middle')
    path('M 1154 547 V 568 H 171 V 512')
    rect(498, 553, 348, 25, '#f8fafc', radius=5)
    text(672, 572, 'New observations + valid actions', 17, muted, anchor='middle')

    # A separate row makes the two-model / two-timescale distinction explicit.
    rect(40, 616, 1280, 310, '#f8fafc', '#dce3eb', 20)
    text(64, 651, '02   EVOLVE', 17, navy, 700)
    text(1278, 651, 'One parent · two proposals · search-set selection', 17, muted, anchor='end')

    rect(64, 680, 218, 126, '#ffffff', '#dce3eb')
    text(84, 710, 'SEARCH TRACES', 15, muted, 700)
    text(84, 743, 'Task experience', 21, navy, 600)
    text(84, 772, 'Outcomes + trajectories', 17, muted)
    path('M 282 743 H 304')

    rect(308, 680, 262, 126, '#ffffff', '#dce3eb')
    text(328, 710, 'OPTIMIZER', 15, muted, 700)
    text(328, 742, 'Single call / coding agent', 18, navy, 600)
    text(328, 773, '+ optional experience playbook', 15, muted)
    path('M 570 743 H 592')

    rect(596, 680, 262, 126, '#f2effa', '#d8d0ec')
    text(616, 710, 'TWO CANDIDATES', 15, purple, 700)
    text(616, 743, 'Improve · Explore', 22, purple, 600)
    text(616, 773, 'Edit code and/or knowledge', 17, muted)
    path('M 858 743 H 880')

    rect(884, 680, 404, 126, '#ecf7f6', '#9fcfcb')
    text(904, 710, 'EVALUATE + SELECT', 15, teal, 700)
    text(904, 742, 'Test on search tasks', 22, teal, 600)
    text(904, 773, 'Accept improvements · retain otherwise', 18, navy)

    path('M 1086 806 V 845 H 173 V 810', teal)
    rect(453, 829, 414, 30, '#f8fafc', radius=6)
    text(660, 850, 'Next round · retain the parent if rejected', 18, teal, anchor='middle')
    text(64, 896, 'Periodic consolidation: experience → reusable principles', 18, amber, 600)
    text(1288, 896, 'Both layers can evolve', 18, muted, anchor='end')

    text(40, 955, 'Frozen prompts and gates · Goal-masked code inputs · Sandboxed candidate execution', 17, muted)
    text(1320, 955, 'hybridevo', 17, teal, 700, anchor='end')

    defs = '''<defs>
      <marker id="gray" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 1 1 L 9 5 L 1 9 Z" fill="#748298"/></marker>
      <marker id="teal" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M 1 1 L 9 5 L 1 9 Z" fill="#087f83"/></marker>
    </defs>'''
    return ('<svg xmlns="http://www.w3.org/2000/svg" width="1360" height="976" viewBox="0 0 1360 976" role="img" aria-labelledby="title description">\n'
            '<title id="title">HybridEvo: hybrid harness execution and evolution</title>\n'
            '<desc id="description">The trusted host masks goal inputs to mechanism code, restores the goal in model requests, and injects natural-language knowledge. A frozen executor proposes actions, whose provenance is checked by the host. A separate optimizer reads search traces, proposes improvement and exploration candidates, and evaluates them before updating the harness. Periodic consolidation turns experience into reusable principles.</desc>\n'
            + defs + '\n<g font-family="Arial, Helvetica, DejaVu Sans, sans-serif">\n'
            + '\n'.join(elements) + '\n</g>\n</svg>\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=Path(__file__).resolve().parents[1] / 'docs/assets/overview.svg')
    args = parser.parse_args()
    os.umask(0o077)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(draw(), encoding='utf-8')
    print(args.output.name)


if __name__ == '__main__':
    main()
