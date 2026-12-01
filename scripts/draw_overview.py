"""Draw the editable README architecture figure using only the Python standard library."""
import argparse
import html
import os
from pathlib import Path

WIDTH = 1280
HEIGHT = 876

FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, 'DejaVu Sans', sans-serif"
FONT_MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, 'DejaVu Sans Mono', monospace"


def draw():
    elements = []

    def add(s):
        elements.append(s)

    def rect(x, y, w, h, fill, stroke='none', stroke_width=1.3, radius=14, dash=None, shadow=False):
        attrs = [
            f'x="{x}"', f'y="{y}"', f'width="{w}"', f'height="{h}"',
            f'rx="{radius}"', f'fill="{fill}"',
        ]
        if stroke != 'none':
            attrs.append(f'stroke="{stroke}"')
            attrs.append(f'stroke-width="{stroke_width}"')
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        if shadow:
            attrs.append('filter="url(#soft-shadow)"')
        add('<rect ' + ' '.join(attrs) + '/>')

    def line(x1, y1, x2, y2, color='#94a3b8', width=1.8, arrow_end=None, arrow_start=None, dash=None):
        attrs = [
            f'x1="{x1}"', f'y1="{y1}"', f'x2="{x2}"', f'y2="{y2}"',
            f'stroke="{color}"', f'stroke-width="{width}"', 'stroke-linecap="round"',
        ]
        if arrow_end:
            attrs.append(f'marker-end="url(#{arrow_end})"')
        if arrow_start:
            attrs.append(f'marker-start="url(#{arrow_start})"')
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        add('<line ' + ' '.join(attrs) + '/>')

    def path(d, stroke='none', fill='none', width=2.0, arrow_end=None, arrow_start=None, cap='round', join='round'):
        attrs = [f'd="{d}"', f'fill="{fill}"']
        if stroke != 'none':
            attrs.append(f'stroke="{stroke}"')
            attrs.append(f'stroke-width="{width}"')
            attrs.append(f'stroke-linecap="{cap}"')
            attrs.append(f'stroke-linejoin="{join}"')
        if arrow_end:
            attrs.append(f'marker-end="url(#{arrow_end})"')
        if arrow_start:
            attrs.append(f'marker-start="url(#{arrow_start})"')
        add('<path ' + ' '.join(attrs) + '/>')

    def circle(cx, cy, r, fill='none', stroke='none', width=1.8):
        attrs = [f'cx="{cx}"', f'cy="{cy}"', f'r="{r}"', f'fill="{fill}"']
        if stroke != 'none':
            attrs.append(f'stroke="{stroke}"')
            attrs.append(f'stroke-width="{width}"')
        add('<circle ' + ' '.join(attrs) + '/>')

    def text(x, y, lines, size=13.5, color='#1e293b', weight=400, gap=20,
             anchor='start', mono=False, letter_spacing=None):
        if isinstance(lines, str):
            lines = [lines]
        parts = ''.join(
            f'<tspan x="{x}" dy="{0 if i == 0 else gap}">{html.escape(line)}</tspan>'
            for i, line in enumerate(lines)
        )
        attrs = [
            f'x="{x}"', f'y="{y}"', f'font-size="{size}"',
            f'font-weight="{weight}"', f'fill="{color}"', f'text-anchor="{anchor}"',
        ]
        if mono:
            attrs.append(f'font-family="{FONT_MONO}"')
        if letter_spacing:
            attrs.append(f'letter-spacing="{letter_spacing}"')
        add('<text ' + ' '.join(attrs) + '>' + parts + '</text>')

    def pill_badge(x, y, w, h, label, fill, text_color, stroke='none', size=10.5, weight=700, radius=10, mono=False):
        rect(x, y, w, h, fill, stroke=stroke, stroke_width=1.1, radius=radius)
        text(x + w / 2, y + h / 2 + size * 0.35, label, size=size, color=text_color, weight=weight, anchor='middle', mono=mono)

    # -------------------------------------------------------------------------
    # Friendly rounded-stroke vector icons
    # -------------------------------------------------------------------------
    def icon_robot(cx, cy, stroke='#5b21b6', fill='#ffffff', accent='#ede9fe'):
        """Friendly cartoon robot head for the Editable Hybrid Harness."""
        line(cx, cy - 26, cx, cy - 17, stroke, width=2.4)
        circle(cx, cy - 29, 3.6, fill=accent, stroke=stroke, width=2.2)
        rect(cx - 27, cy - 8, 6, 15, accent, stroke=stroke, stroke_width=2.1, radius=3)
        rect(cx + 21, cy - 8, 6, 15, accent, stroke=stroke, stroke_width=2.1, radius=3)
        rect(cx - 21, cy - 17, 42, 33, fill, stroke=stroke, stroke_width=2.4, radius=12)
        rect(cx - 15, cy - 11, 30, 17, accent, stroke='none', radius=7)
        circle(cx - 7, cy - 3, 2.8, fill=stroke)
        circle(cx + 7, cy - 3, 2.8, fill=stroke)
        path(f'M {cx - 6} {cy + 7} Q {cx} {cy + 11.5} {cx + 6} {cy + 7}', stroke=stroke, width=2.1)

    def icon_shield(cx, cy, stroke='#0d9488', fill='#ccfbf1'):
        """Trusted host shield-check icon."""
        path(
            f'M {cx} {cy - 18} L {cx + 15} {cy - 11} V {cy + 1} '
            f'C {cx + 15} {cy + 10} {cx + 7.5} {cy + 16} {cx} {cy + 19} '
            f'C {cx - 7.5} {cy + 16} {cx - 15} {cy + 10} {cx - 15} {cy + 1} V {cy - 11} Z',
            stroke=stroke, fill=fill, width=2.3,
        )
        path(f'M {cx - 5.5} {cy + 1} L {cx - 1.2} {cy + 5.5} L {cx + 7} {cy - 4.5}', stroke=stroke, width=2.3)

    def icon_chip(cx, cy, stroke='#3730a3', fill='#e0e7ff'):
        """Frozen executor neural chip icon."""
        rect(cx - 12, cy - 12, 24, 24, fill, stroke=stroke, stroke_width=2.2, radius=6)
        rect(cx - 5, cy - 5, 10, 10, '#ffffff', stroke=stroke, stroke_width=1.8, radius=2.5)
        for d in (-6, 0, 6):
            line(cx + d, cy - 18, cx + d, cy - 12, stroke, width=2.0)
            line(cx + d, cy + 12, cx + d, cy + 18, stroke, width=2.0)
            line(cx - 18, cy + d, cx - 12, cy + d, stroke, width=2.0)
            line(cx + 12, cy + d, cx + 18, cy + d, stroke, width=2.0)

    def icon_globe(cx, cy, stroke='#2563eb', fill='#dbeafe'):
        """Rounded environment globe icon."""
        circle(cx, cy, 15.5, fill=fill, stroke=stroke, width=2.2)
        path(f'M {cx - 15} {cy} H {cx + 15}', stroke=stroke, width=1.6)
        path(f'M {cx} {cy - 15.5} C {cx - 8.5} {cy - 8} {cx - 8.5} {cy + 8} {cx} {cy + 15.5}', stroke=stroke, width=1.6)
        path(f'M {cx} {cy - 15.5} C {cx + 8.5} {cy - 8} {cx + 8.5} {cy + 8} {cx} {cy + 15.5}', stroke=stroke, width=1.6)

    def icon_infinity(cx, cy, stroke='#6d28d9'):
        """Evolution flywheel infinity loop icon."""
        path(
            f'M {cx - 10} {cy - 8} C {cx - 19} {cy - 8} {cx - 19} {cy + 8} {cx - 10} {cy + 8} '
            f'C {cx - 3} {cy + 8} {cx + 3} {cy - 8} {cx + 10} {cy - 8} '
            f'C {cx + 19} {cy - 8} {cx + 19} {cy + 8} {cx + 10} {cy + 8} '
            f'C {cx + 3} {cy + 8} {cx - 3} {cy - 8} {cx - 10} {cy - 8} Z',
            stroke=stroke, fill='none', width=2.7,
        )

    def mini_icon(kind, cx, cy, color):
        """16px crisp rounded-stroke mini icons for white pill cards."""
        if kind == 'code':
            path(f'M {cx - 3} {cy - 4.5} L {cx - 7.5} {cy} L {cx - 3} {cy + 4.5}', stroke=color, width=1.8)
            path(f'M {cx + 3} {cy - 4.5} L {cx + 7.5} {cy} L {cx + 3} {cy + 4.5}', stroke=color, width=1.8)
            line(cx + 1.2, cy - 5.5, cx - 1.2, cy + 5.5, color, width=1.6)
        elif kind == 'compass':
            circle(cx, cy, 7.2, stroke=color, width=1.7)
            path(f'M {cx + 3} {cy - 3} L {cx + 1.2} {cy + 1.2} L {cx - 3} {cy + 3} L {cx - 1.2} {cy - 1.2} Z',
                 stroke=color, fill=color, width=1.2)
        elif kind == 'layers':
            path(f'M {cx} {cy - 6.5} L {cx + 7.5} {cy - 2.5} L {cx} {cy + 1.5} L {cx - 7.5} {cy - 2.5} Z', stroke=color, width=1.6)
            path(f'M {cx - 7} {cy + 2} L {cx} {cy + 6} L {cx + 7} {cy + 2}', stroke=color, width=1.6)
        elif kind == 'refresh':
            path(f'M {cx + 5.5} {cy - 2} A 6 6 0 1 0 {cx + 4.5} {cy + 3.5}', stroke=color, width=1.7)
            path(f'M {cx + 3.2} {cy - 5.2} L {cx + 6.2} {cy - 1.5} L {cx + 2.2} {cy - 1}', stroke=color, width=1.7)
        elif kind == 'sliders':
            for dy, kx in [(-4.5, -2.5), (0, 3.0), (4.5, -1.0)]:
                line(cx - 7, cy + dy, cx + 7, cy + dy, color, width=1.5)
                circle(cx + kx, cy + dy, 2.1, fill='#ffffff', stroke=color, width=1.6)
        elif kind == 'book':
            path(f'M {cx - 7} {cy - 5.5} H {cx - 1} A 2 2 0 0 1 {cx + 1} {cy - 3.5} V {cy + 6} H {cx - 7} Z', stroke=color, width=1.6)
            path(f'M {cx + 7} {cy - 5.5} H {cx + 1} A 2 2 0 0 0 {cx - 1} {cy - 3.5} V {cy + 6} H {cx + 7} Z', stroke=color, width=1.6)
        elif kind == 'bookmark':
            path(f'M {cx - 4.8} {cy - 6.8} H {cx + 4.8} V {cy + 6.8} L {cx} {cy + 3.2} L {cx - 4.8} {cy + 6.8} Z',
                 stroke=color, width=1.7)
        elif kind == 'db':
            path(f'M {cx - 6} {cy - 4.5} A 6 2.5 0 1 0 {cx + 6} {cy - 4.5} A 6 2.5 0 1 0 {cx - 6} {cy - 4.5}', stroke=color, width=1.6)
            path(f'M {cx - 6} {cy - 4.5} V {cy + 4.5} A 6 2.5 0 0 0 {cx + 6} {cy + 4.5} V {cy - 4.5}', stroke=color, width=1.6)
            path(f'M {cx - 6} {cy} A 6 2.5 0 0 0 {cx + 6} {cy}', stroke=color, width=1.4)
        elif kind == 'eyeoff':
            path(f'M {cx - 7.5} {cy} Q {cx} {cy - 6.5} {cx + 7.5} {cy} Q {cx} {cy + 6.5} {cx - 7.5} {cy} Z', stroke=color, width=1.6)
            line(cx - 6, cy + 5.5, cx + 6, cy - 5.5, color, width=1.8)
        elif kind == 'proxy':
            path(f'M {cx - 7} {cy - 3} H {cx + 6.5}', stroke=color, width=1.7)
            path(f'M {cx + 3.5} {cy - 6} L {cx + 7} {cy - 3} L {cx + 3.5} {cy}', stroke=color, width=1.7)
            path(f'M {cx + 7} {cy + 3} H {cx - 6.5}', stroke=color, width=1.7)
            path(f'M {cx - 3.5} {cy} L {cx - 7} {cy + 3} L {cx - 3.5} {cy + 6}', stroke=color, width=1.7)
        elif kind == 'shield_sm':
            path(
                f'M {cx} {cy - 7.2} L {cx + 6} {cy - 4.5} V {cy + 0.5} '
                f'C {cx + 6} {cy + 4.2} {cx + 3} {cy + 6.5} {cx} {cy + 7.5} '
                f'C {cx - 3} {cy + 6.5} {cx - 6} {cy + 4.2} {cx - 6} {cy + 0.5} V {cy - 4.5} Z',
                stroke=color, width=1.6,
            )
            path(f'M {cx - 2.5} {cy + 0.5} L {cx - 0.5} {cy + 2.5} L {cx + 3} {cy - 2}', stroke=color, width=1.6)
        elif kind == 'lock':
            rect(cx - 5.5, cy - 1, 11, 8, 'none', stroke=color, stroke_width=1.6, radius=2.2)
            path(f'M {cx - 3.2} {cy - 1} V {cy - 3.8} A 3.2 3.2 0 0 1 {cx + 3.2} {cy - 3.8} V {cy - 1}', stroke=color, width=1.6)
        elif kind == 'file':
            path(f'M {cx - 5.5} {cy - 7} H {cx + 1.5} L {cx + 5.5} {cy - 3} V {cy + 7} H {cx - 5.5} Z', stroke=color, width=1.7)
            line(cx - 2.5, cy + 0.5, cx + 2.5, cy + 0.5, color, width=1.5)
            line(cx - 2.5, cy + 3.8, cx + 2.5, cy + 3.8, color, width=1.5)
        elif kind == 'cpu':
            rect(cx - 4.5, cy - 4.5, 9, 9, 'none', stroke=color, stroke_width=1.6, radius=2)
            for d in (-2, 2):
                line(cx + d, cy - 7.5, cx + d, cy - 4.5, color, width=1.5)
                line(cx + d, cy + 4.5, cx + d, cy + 7.5, color, width=1.5)
                line(cx - 7.5, cy + d, cx - 4.5, cy + d, color, width=1.5)
                line(cx + 4.5, cy + d, cx + 7.5, cy + d, color, width=1.5)
        elif kind == 'branch':
            circle(cx - 4.5, cy - 5, 2.2, stroke=color, width=1.6)
            circle(cx - 4.5, cy + 5, 2.2, stroke=color, width=1.6)
            circle(cx + 4.5, cy + 1, 2.2, stroke=color, width=1.6)
            line(cx - 4.5, cy - 2.8, cx - 4.5, cy + 2.8, color, width=1.6)
            path(f'M {cx - 4.5} {cy - 2.5} C {cx - 4.5} {cy + 1} {cx + 4.5} {cy - 2.5} {cx + 4.5} {cy - 1.2}', stroke=color, width=1.6)
        elif kind == 'check':
            circle(cx, cy, 7.2, stroke=color, width=1.7)
            path(f'M {cx - 3.5} {cy + 0.3} L {cx - 0.8} {cy + 3.1} L {cx + 4.0} {cy - 2.6}', stroke=color, width=1.8)
        elif kind == 'spark':
            path(f'M {cx} {cy - 7.5} L {cx + 2} {cy - 2} L {cx + 7.5} {cy} L {cx + 2} {cy + 2} '
                 f'L {cx} {cy + 7.5} L {cx - 2} {cy + 2} L {cx - 7.5} {cy} L {cx - 2} {cy - 2} Z',
                 stroke=color, fill='#fef3c7', width=1.5)

    def white_pill(x, y, w, h, icon_kind, label, icon_color, text_color='#0f172a', size=13, mono=False):
        rect(x, y, w, h, '#ffffff', stroke='#e2e8f0', stroke_width=1.0, radius=10, shadow=True)
        mini_icon(icon_kind, x + 22, y + h / 2, icon_color)
        text(x + 38, y + h / 2 + size * 0.35, label, size=size, color=text_color, weight=600, mono=mono)

    # Palette
    ink = '#0f172a'
    body = '#334155'
    muted = '#64748b'
    blue = '#2563eb'
    purple = '#5b21b6'
    purple_mid = '#6d28d9'
    amber = '#92400e'
    amber_mid = '#b45309'
    teal = '#0f766e'
    teal_mid = '#0d9488'
    indigo = '#3730a3'
    loop_purple = '#7c69d6'

    # Clean white canvas
    rect(0, 0, WIDTH, HEIGHT, '#ffffff', radius=0)

    # =========================================================================
    # CENTERED HEADER
    # =========================================================================
    text(640, 48, 'HybridEvo · Architecture Overview', size=28, color=ink, weight=700, anchor='middle')
    text(640, 74, 'Keep executor weights fixed · Evolve separated mechanism code and natural-language knowledge',
         size=14.5, color=muted, anchor='middle')

    # =========================================================================
    # TIER 1 (HERO): EDITABLE HYBRID HARNESS (Soft Lavender, y = 94..304)
    # =========================================================================
    rect(36, 94, 1080, 210, 'url(#grad-lavender)', stroke='#d6c9f7', stroke_width=1.4, radius=18)

    # Left identity with friendly cartoon robot
    icon_robot(134, 158, stroke=purple, fill='#ffffff', accent='#ede9fe')
    text(134, 218, ['Editable Hybrid', 'Harness'], size=16.5, color='#1e1b4b', weight=700, gap=21, anchor='middle')
    pill_badge(64, 254, 140, 23, 'CODE + KNOWLEDGE', '#ffffff', purple_mid, stroke='#c4b5fd', size=9.8, radius=11)
    line(232, 112, 232, 286, '#d6c9f7', width=1.4)

    # Sub-panel A: Mechanism Code (How it works)
    rect(248, 108, 436, 182, '#fbfaff', stroke='#d6c9f7', stroke_width=1.3, radius=14)
    mini_icon('code', 270, 131, purple_mid)
    text(286, 136, 'Mechanism Code', size=15.5, color=purple, weight=700)
    pill_badge(438, 119, 78, 22, 'core.py', '#ede9fe', purple, stroke='#c4b5fd', size=11, weight=700, radius=8, mono=True)
    pill_badge(526, 119, 142, 22, 'LINUX OS SANDBOX', '#f1f5f9', '#475569', stroke='#cbd5e1', size=9.5, weight=700, radius=8)
    text(264, 158, 'How the agent works · sees {GOAL} placeholder, never raw goal', size=11.5, color=purple_mid)

    white_pill(264, 172, 196, 38, 'compass', 'Exploration', purple_mid, size=13)
    white_pill(472, 172, 196, 38, 'layers', 'Context & State', purple_mid, size=13)
    white_pill(264, 220, 196, 38, 'refresh', 'Loop Avoidance', purple_mid, size=13)
    white_pill(472, 220, 196, 38, 'sliders', 'Action Ranking', purple_mid, size=13)
    text(466, 279, 'Isolated via unshare + libseccomp + read-only root · Python stdlib only',
         size=11, color=muted, anchor='middle')

    # Sub-panel B: Natural-Language Knowledge (What it knows)
    rect(698, 108, 402, 182, 'url(#grad-amber)', stroke='#f5d38e', stroke_width=1.3, radius=14)
    mini_icon('book', 720, 131, amber_mid)
    text(736, 136, 'Natural-Language Knowledge', size=15.5, color=amber, weight=700)
    text(714, 158, 'What the agent knows · injected in full by trusted host', size=11.5, color=amber_mid)

    rect(714, 172, 370, 40, '#ffffff', stroke='#f3d89c', stroke_width=1.0, radius=10, shadow=True)
    mini_icon('bookmark', 734, 192, amber_mid)
    text(750, 196.5, 'principles.md', size=12.5, color=amber, weight=700, mono=True)
    text(868, 196.5, 'Reusable principles (≤600 tok)', size=12, color=body)

    rect(714, 220, 370, 40, '#ffffff', stroke='#f3d89c', stroke_width=1.0, radius=10, shadow=True)
    mini_icon('db', 734, 240, amber_mid)
    text(750, 244.5, 'knowledge.json', size=12.5, color=amber, weight=700, mono=True)
    text(876, 244.5, 'Experience (≤30 / ≤2k tok)', size=12, color=body)

    text(899, 279, 'Entries cite search episode IDs · frozen Qwen3 tokenizer cap',
         size=11, color='#78350f', anchor='middle')

    # Connector 1 <-> 2 (Harness <-> Trusted Host Boundary)
    line(420, 308, 420, 336, '#64748b', width=2.2, arrow_start='arr-slate', arrow_end='arr-slate')
    text(434, 326, '{GOAL} + obs · LLM call / reply · candidate action', size=11.5, color=body, weight=500)
    line(852, 304, 852, 336, amber_mid, width=2.2, arrow_end='arr-amber')
    text(866, 326, 'All principles & knowledge', size=11.5, color=amber, weight=600)

    # =========================================================================
    # TIER 2: TRUSTED HOST BOUNDARY (Full-Width Soft Mint-Teal, y = 339..445)
    # =========================================================================
    rect(36, 339, 1080, 106, 'url(#grad-mint)', stroke='#9ee5ce', stroke_width=1.4, radius=16)
    icon_shield(80, 392, stroke=teal_mid, fill='#ccfbf1')
    text(110, 384, ['Trusted Host', 'Boundary'], size=16, color=ink, weight=700, gap=20)
    text(110, 426, 'Mediation & Gate', size=11, color=teal, weight=600)
    line(232, 355, 232, 429, '#a7f3d0', width=1.4)

    host_cards = [
        (248, 202, 'eyeoff', 'Goal Masking', 'Raw goal → {GOAL} for code'),
        (464, 214, 'proxy', 'Outbound Proxy', 'Restores goal + injects knowledge'),
        (692, 208, 'shield_sm', 'Action Provenance', 'Reply / resolver · ≥1 call/step'),
        (914, 186, 'lock', 'Budget & Sandbox', 'temp=0 · call & token caps'),
    ]
    for hx, hw, hicon, htitle, hsub in host_cards:
        rect(hx, 353, hw, 62, '#ffffff', stroke='#ccf5e7', stroke_width=1.0, radius=11, shadow=True)
        mini_icon(hicon, hx + 20, 375, teal_mid)
        text(hx + 35, 380, htitle, size=13, color=ink, weight=700)
        text(hx + 14, 402, hsub, size=11, color=muted)

    text(674, 434, 'Input isolation on goal text & output provenance check on actions · ScienceWorld also keeps executor thought private on host',
         size=11, color=teal, anchor='middle')

    # Connector 2 <-> 3 (Trusted Host <-> Frozen Executor & Environment)
    line(288, 449, 288, 476, teal_mid, width=2.2, arrow_start='arr-teal', arrow_end='arr-teal')
    text(302, 467, 'Real goal + knowledge  /  Model reply', size=11.5, color=teal, weight=600)
    line(820, 449, 820, 476, blue, width=2.2, arrow_start='arr-blue', arrow_end='arr-blue')
    text(834, 467, 'Verified action  /  Goal, obs & legal actions', size=11.5, color=blue, weight=600)

    # =========================================================================
    # TIER 3 (DUAL ENGINE ROW): FROZEN EXECUTOR + ENVIRONMENT (y = 479..621)
    # =========================================================================
    # Left Card: Frozen Executor (Soft Periwinkle-Indigo Gradient)
    rect(36, 479, 530, 142, 'url(#grad-indigo)', stroke='#c2cefa', stroke_width=1.3, radius=16)
    icon_chip(82, 534, stroke=indigo, fill='#e0e7ff')
    text(114, 530, ['Frozen', 'Executor'], size=16.5, color=ink, weight=700, gap=21)
    pill_badge(58, 574, 126, 23, 'WEIGHTS FIXED', '#1e293b', '#38bdf8', stroke='#334155', size=10, radius=11)
    line(202, 497, 202, 603, '#c7d2fe', width=1.4)

    exec_bullets = [
        'Receives real task goal & observation',
        'Reads all injected principles & knowledge',
        'Reasons & proposes next environment action',
        'Weights stay frozen (no fine-tuning)',
    ]
    for i, item in enumerate(exec_bullets):
        by = 510 + i * 28
        circle(220, by - 4, 3.0, fill='#4338ca')
        text(233, by, item, size=12.5, color=ink)

    # Right Card: Environment (Soft Sky-Blue Gradient)
    rect(586, 479, 530, 142, 'url(#grad-blue)', stroke='#bfdbfe', stroke_width=1.3, radius=16)
    icon_globe(632, 536, stroke=blue, fill='#dbeafe')
    text(662, 534, 'Environment', size=16.5, color=ink, weight=700)
    pill_badge(610, 574, 152, 23, 'ALFWorld · ScienceWorld', '#ffffff', blue, stroke='#bfdbfe', size=10, weight=700, radius=11)
    line(776, 497, 776, 603, '#bfdbfe', width=1.4)

    env_bullets = [
        'Executes host-verified actions safely',
        'Emits real goal, observations & legal actions',
        'ALFWorld (50 steps) · ScienceWorld (100 steps)',
        'Records search-split episode trajectories',
    ]
    for i, item in enumerate(env_bullets):
        by = 510 + i * 28
        circle(794, by - 4, 3.0, fill=blue)
        text(807, by, item, size=12.5, color=ink)

    # Connector 3 -> 4 (Environment -> Evolution Flywheel)
    line(670, 621, 670, 653, '#6366f1', width=2.3, arrow_end='arr-indigo')
    text(684, 643, 'Search trajectories & outcomes (search split only · monitoring never selects)',
         size=11.5, color=body, weight=500)

    # =========================================================================
    # TIER 4: EVOLUTION FLYWHEEL (Soft Indigo-Lavender Gradient, y = 656..840)
    # =========================================================================
    rect(36, 656, 1080, 184, 'url(#grad-flywheel)', stroke='#cdc2f8', stroke_width=1.4, radius=18)
    icon_infinity(82, 740, stroke=purple_mid)
    text(114, 730, ['Evolution', 'Flywheel'], size=16.5, color='#1e1b4b', weight=700, gap=21)
    text(114, 773, 'Separate optimizer', size=11.5, color=purple_mid, weight=600)
    line(232, 674, 232, 822, '#d6c9f7', width=1.4)

    # 4 White Pipeline Cards inside Evolution Flywheel (y = 672..754)
    stages = [
        (248, 192, 'file', blue, 'Search Traces', ['All failures + 1/type', 'compressed key steps']),
        (462, 214, 'cpu', indigo, 'Optimizer', ['Single-call / coding agent', 'optional playbook (off)']),
        (698, 178, 'branch', purple_mid, '2 Candidates', ['Improve & Explore', 'from same parent']),
        (898, 202, 'check', teal_mid, 'Search-Split Gate', ['≥+3 direct · +1..+2 rerun', '0 provenance violations']),
    ]
    for sx, sw, sicon, scolor, stitle, slines in stages:
        rect(sx, 672, sw, 82, '#ffffff', stroke='#e2e8f0', stroke_width=1.0, radius=12, shadow=True)
        mini_icon(sicon, sx + 22, 694, scolor)
        text(sx + 38, 699, stitle, size=13.5, color=ink, weight=700)
        text(sx + 16, 722, slines, size=11.5, color=muted, gap=17)

    # Mini flow arrows between the 4 stages
    for ax in (442, 678, 878):
        line(ax, 713, ax + 16, 713, '#8b7ad8', width=2.0, arrow_end='arr-loop')

    # Bottom Periodic Consolidation Bar inside Tier 4 (y = 770..822)
    rect(248, 770, 852, 52, 'url(#grad-amber)', stroke='#f5cf7f', stroke_width=1.2, radius=12)
    mini_icon('spark', 272, 796, amber_mid)
    text(290, 792, 'Periodic Consolidation (every 5 rounds)', size=13, color=amber, weight=700)
    text(290, 811, 'Distills search experience → reusable principles & compact mechanisms · 5-task smoke check + compression / new-mechanism gate',
         size=11.5, color='#78350f')

    # =========================================================================
    # SIGNATURE RIGHT-SIDE CURVED FEEDBACK LOOP (Evolution -> Editable Harness)
    # =========================================================================
    path(
        'M 1116 748 H 1172 Q 1196 748 1196 724 V 223 Q 1196 199 1172 199 H 1122',
        stroke=loop_purple, fill='none', width=3.2, arrow_end='arr-loop',
    )
    # Floating pastel oval badge on the feedback loop
    rect(1126, 430, 140, 86, '#f4f0ff', stroke='#bfb0f5', stroke_width=1.4, radius=24, shadow=True)
    text(1196, 455, ['Harness', 'Update'], size=13.5, color=purple, weight=700, gap=17, anchor='middle')
    text(1196, 490, ['Code / knowledge', '(else keep parent)'], size=10.5, color=body, gap=14, anchor='middle')

    # Footer
    text(36, 862, 'Frozen prompts & gates · Goal input isolation · Action provenance check · OS-sandboxed execution',
         size=11.5, color='#94a3b8')
    text(1116, 862, 'hybridevo', size=12, color=purple_mid, weight=700, anchor='end', mono=True)

    defs = '''<defs>
      <linearGradient id="grad-blue" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#f2f7ff"/>
        <stop offset="100%" stop-color="#e4f0ff"/>
      </linearGradient>
      <linearGradient id="grad-lavender" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#f7f4ff"/>
        <stop offset="100%" stop-color="#ede7fe"/>
      </linearGradient>
      <linearGradient id="grad-amber" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#fffdf5"/>
        <stop offset="100%" stop-color="#fef3d6"/>
      </linearGradient>
      <linearGradient id="grad-mint" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#f0fdf9"/>
        <stop offset="100%" stop-color="#ddf8ef"/>
      </linearGradient>
      <linearGradient id="grad-indigo" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#f2f5ff"/>
        <stop offset="100%" stop-color="#e4ebff"/>
      </linearGradient>
      <linearGradient id="grad-flywheel" x1="0%" y1="0%" x2="100%" y2="0%">
        <stop offset="0%" stop-color="#f5f2ff"/>
        <stop offset="100%" stop-color="#eae4ff"/>
      </linearGradient>
      <filter id="soft-shadow" x="-8%" y="-12%" width="116%" height="132%">
        <feDropShadow dx="0" dy="2" stdDeviation="3" flood-color="#1e293b" flood-opacity="0.07"/>
      </filter>
      <marker id="arr-slate" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 1 1.5 L 8.5 5 L 1 8.5 Z" fill="#64748b"/>
      </marker>
      <marker id="arr-teal" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 1 1.5 L 8.5 5 L 1 8.5 Z" fill="#0d9488"/>
      </marker>
      <marker id="arr-blue" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 1 1.5 L 8.5 5 L 1 8.5 Z" fill="#2563eb"/>
      </marker>
      <marker id="arr-amber" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 1 1.5 L 8.5 5 L 1 8.5 Z" fill="#b45309"/>
      </marker>
      <marker id="arr-indigo" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 1 1.5 L 8.5 5 L 1 8.5 Z" fill="#6366f1"/>
      </marker>
      <marker id="arr-loop" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
        <path d="M 1 1.5 L 8.5 5 L 1 8.5 Z" fill="#7c69d6"/>
      </marker>
    </defs>'''

    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-labelledby="title description">\n'
        '<title id="title">HybridEvo: hybrid harness execution and evolution architecture</title>\n'
        '<desc id="description">Tiered architecture of HybridEvo. The Editable Hybrid Harness separates sandboxed '
        'mechanism code (core.py) from natural-language knowledge (principles.md and knowledge.json). Below it, '
        'the Trusted Host Boundary mediates every interaction: masking raw goals to code, restoring the real goal '
        'and injecting all knowledge into requests to the Frozen Executor, enforcing budgets, and checking action '
        'provenance before stepping the Environment. Search trajectories flow from the Environment into the '
        'Evolution Flywheel where a separate optimizer proposes improve and explore candidates, filters them on '
        'the search split, periodically consolidates experience into reusable principles, and loops accepted '
        'updates back into the Editable Hybrid Harness.</desc>\n'
        + defs + f'\n<g font-family="{FONT_SANS}">\n'
        + '\n'.join(elements) + '\n</g>\n</svg>\n'
    )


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
