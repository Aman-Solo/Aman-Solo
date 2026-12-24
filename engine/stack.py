"""The tech stack, in seventeen styles. engine/profile.py uses this file.

Your tools are listed in profile.json under "tech". A tool with a logo in icons.json gets that logo,
any other tool gets its first letters.
"""
import json
import math
import random
from pathlib import Path
from types import SimpleNamespace as Box

ENGINE = Path(__file__).parent
ICONS = {name.lower(): icon for name, icon in json.loads((ENGINE / "icons.json").read_text(encoding="utf-8")).items()}
W = 860
TECH = [
    {"name": "AI and data", "items": ["Python", "NumPy", "Pandas", "Jupyter", "pytest"]},
    {"name": "Languages", "items": ["C++", "Java", "JavaScript", "TypeScript", "Dart"]},
    {"name": "Web and mobile", "items": ["React", "Node.js", "Express", "Flutter", "Tailwind CSS"]},
    {"name": "Databases and tools", "items": ["PostgreSQL", "SQLite", "Git", "GitHub", "OpenGL"]},
]
SYMBOLS = {"Python": "Py", "NumPy": "Np", "Pandas": "Pd", "Jupyter": "Ju", "pytest": "Pt", "C++": "C+", "Java": "Jv", "JavaScript": "Js",
           "TypeScript": "Ts", "Dart": "Da", "React": "Re", "Node.js": "No", "Express": "Ex", "Flutter": "Fl", "Tailwind CSS": "Tw",
           "PostgreSQL": "Pg", "SQLite": "Sq", "Git": "Gi", "GitHub": "Gh", "OpenGL": "Gl"}
LABELS = {"Tailwind CSS": "Tailwind", "GitHub Actions": "Actions", "Raspberry Pi": "Pi", "Unreal Engine": "Unreal", "Google Cloud": "GCP"}


def load(kit):
    """Borrow the drawing helpers of profile.py."""
    globals().update({k: kit[k] for k in ("say", "esc", "tip", "mark", "panel", "THEMES", "orbiting", "ellipse")})


# ------------------------------------------------------------- the tools

def prepare(t, tech, projects):
    """The groups of tools with their colours, logos and hover texts for one theme."""
    dark = t is THEMES["dark"]
    fourth = ("#ff9f6e", "#a9572f", "#ffc9ab") if dark else ("#c2410c", "#6a2006", "#ef9f78")
    tones, groups, number = [t["bar"], t["bar2"], (*t["bar3"][:2], "#a5f0e2" if dark else "#6fcfc0"), fourth], [], 0
    for i, g in enumerate(tech):
        items = []
        for name in g["items"]:
            icon, number = ICONS.get(name.lower()), number + 1
            used = [p["title"] for p in projects if any(tag.lower() == name.lower() or tag.lower().startswith(name.lower()) and tag[len(name):].isdigit()
                                                        or tag.lower() == LABELS.get(name, name).lower() for tag in p.get("tags", []))]
            hint = f"{name}\n{g['name']}" + ("\nUsed in " + "\nUsed in ".join(used[:4]) if used else "")
            items.append(Box(name=name, label=LABELS.get(name, name), group=i, number=number, hint=hint, used=len(used), c=tones[i % 4],
                             d=icon and icon["d"], color=icon["dark" if dark else "light"] if icon else tones[i % 4][0],
                             symbol=SYMBOLS.get(name) or name[:2].capitalize()))
        groups.append(Box(name=g["name"], c=tones[i % 4], items=items, hint=g["name"] + "\n" + ", ".join(g["items"])))
    return groups


def every(groups):
    return [it for g in groups for it in g.items]


def summary(tech):
    return "\n".join(["My tech stack"] + [f"{g['name']}: {', '.join(g['items'])}" for g in tech])


def logo(it, x, y, size):
    """A logo with its middle at x, y."""
    if it.d:
        return f'<path transform="translate({x-size/2:.1f} {y-size/2:.1f}) scale({size/24:.3f})" d="{it.d}" fill="{it.color}"/>'
    return say(x, y + size * 0.3, it.symbol, round(size * 0.8), it.color, 800, "middle")


def heading(t, title, note):
    return say(28, 42, title, 17, t["ink"], 700) + say(28, 63, note, 13.5, t["muted"])


def key(t, groups, x, y, anchor="start"):
    """The colours of the groups, in a row."""
    widths = [len(g.name) * 7.1 + 36 for g in groups]
    x -= {"middle": sum(widths) / 2, "end": sum(widths)}.get(anchor, 0)
    out = ""
    for g, w in zip(groups, widths):
        out += mark(g.hint, f'<rect x="{x:.1f}" y="{y-10}" width="12" height="12" fill="{g.c[0]}"/>' + say(round(x + 18, 1), y, g.name, 13, t["muted"], 600))
        x += w
    return out


def solid(x, y, w, h, d, face, side, edge, inner=""):
    """A block: a front face with its right and bottom sides."""
    return (f'<path d="M{x+w:.1f} {y:.1f}l{d} {d}v{h}l{-d} {-d}z" fill="{side}" opacity=".7"/><path d="M{x:.1f} {y+h:.1f}l{d} {d}h{w}l{-d} {-d}z" fill="{side}"/>'
            f'<rect x="{x:.1f}" y="{y:.1f}" width="{w}" height="{h}" fill="{face}" stroke="{edge}" stroke-width="1.2"/>{inner}')


def loop(what, values, seconds, begin=0.0, times="", extra=""):
    """An animation that never ends."""
    return (f'<animate attributeName="{what}" values="{values}" dur="{seconds}s" begin="{-abs(begin):.2f}s" repeatCount="indefinite"' + (f' keyTimes="{times}"' if times else "") + f"{extra}/>")


def move(kind, values, seconds, begin=0.0, times="", extra=""):
    return (f'<animateTransform attributeName="transform" type="{kind}" values="{values}" dur="{seconds}s" begin="{-abs(begin):.2f}s" repeatCount="indefinite"'
            + (f' keyTimes="{times}"' if times else "") + f"{extra}/>")


SMOOTH = ' calcMode="spline" keySplines=".45 0 .55 1;.45 0 .55 1"'


def brain_art(t, cx, cy, s):
    dark = t is THEMES["dark"]
    art = json.loads((ENGINE / "brain.json").read_text())["dark" if dark else "light"]
    tones = ("#4c62b8", "#6a8fee", "#9dc0ff", "#e8efff") if dark else ("#8fa2f5", "#4a63f0", "#2437c8", "#0b0e24")
    return (f'<g transform="translate({cx-46*s:.1f} {cy-35*s:.1f}) scale({s})" fill="none" stroke-linecap="round" stroke-dasharray="0 1">'
            + "".join(f'<path d="{d}" stroke="{c}" stroke-width="{w}"/>' for d, c, w in zip(art, tones, (0.4, 0.6, 0.8, 1))) + "</g>")


def disc(t, it, x, y, r, size):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{t["chip"][0]}" stroke="{it.c[0]}" stroke-width="2.2"/>' + logo(it, x, y, size)


# ------------------------------------------------------------- the styles

def panels(t, groups):
    """One panel per group, one tile per tool."""
    out = {}
    for i, g in enumerate(groups, 1):
        rows = math.ceil(len(g.items) / 5)
        body = say(24, 38, g.name, 18, t["ink"], 700)
        for k, it in enumerate(g.items):
            x, y = 32 + k % 5 * 72.5, 58 + k // 5 * 100
            body += mark(it.hint, solid(x, y, 52, 52, 6, t["chip"][0], it.color, t["chip"][1], logo(it, x + 26, y + 26, 30)) + say(x + 29, y + 80, it.label, 12.5, t["chip"][2], 600, "middle"))
        out[f"stack-{i}"] = (panel(t, 420, 166 + (rows - 1) * 100, g.hint.replace("\n", ": "), body), 417, g.hint.replace("\n", ": "), g.hint)
    return out


def floors(t, groups):
    """A system drawn floor by floor, with data moving between the floors."""
    pitch, H, body = 118, 96 + 118 * len(groups), heading(t, "How it all stacks up", "Every floor stands on the one below")
    x0, wide = 196, 580
    for i in range(len(groups) - 1):  # the lifts
        top, bottom = 178 + i * pitch, 178 + (i + 1) * pitch - 62
        for k in range(4):
            x, c = x0 + 118 + k * 116 + 40, groups[i + 1 if k % 2 else i].c[0]
            up = f"M{x} {bottom + 34}V{top - 6}"
            body += (f'<path d="M{x} {top}V{bottom + 34}" stroke="{t["line"]}" stroke-width="1.5" stroke-dasharray="3 5" fill="none"/>'
                     f'<rect x="-5" y="-5" width="10" height="10" fill="{c}"><animateMotion dur="{2.4 + k * .35:.2f}s" begin="{-(i * .7 + k * .9):.2f}s" repeatCount="indefinite" path="{up if k % 2 else f"M{x} {top - 6}V{bottom + 34}"}"/></rect>')
    for i in range(len(groups) - 1, -1, -1):
        g, y = groups[i], 152 + i * pitch
        n = len(g.items)
        step, art = (wide - 40) / max(n, 5), ""
        art += (f'<path d="M{x0} {y}l44 -34h{wide}l-44 34z" fill="{g.c[2]}"/><path d="M{x0+wide} {y}l44 -34v26l-44 34z" fill="{g.c[1]}"/>'
                f'<rect x="{x0}" y="{y}" width="{wide}" height="26" fill="{g.c[0]}"/>')
        for k, it in enumerate(g.items):
            x = x0 + 40 + k * step + (step - 56) / 2
            face = t["chip"][0]
            art += mark(it.hint, f'<path d="M{x:.1f} {y-66}l9 -8h54l-9 8z" fill="{it.color}"/><path d="M{x+54:.1f} {y-66}l9 -8v54l-9 8z" fill="{it.color}" opacity=".65"/>'
                        f'<rect x="{x:.1f}" y="{y-66}" width="54" height="54" fill="{face}" stroke="{t["chip"][1]}" stroke-width="1.2"/>' + logo(it, x + 27, y - 39, 31)
                        + say(round(x + 27, 1), y + 18, it.label, 13, t["bg"], 700, "middle"))
        words = g.name.split(" and ")
        names = [words[0] + " and", words[1]] if len(words) == 2 and len(g.name) > 13 else [g.name]
        art += mark(g.hint, "".join(say(172, y - 14 + j * 19, line, 15, g.c[0], 700, "end") for j, line in enumerate(names)))
        body += f'<g>{art}{move("translate", "0 0;0 -6;0 0", 5, i * 1.3, "0;.5;1", SMOOTH)}</g>'
    return {"stack-1": (panel(t, W, H, "My tech stack as the floors of a system", body), 838, "My tech stack as the floors of a system", "")}


def neural(t, groups):
    """A network that thinks with my tools: one layer per group."""
    most, H = max(len(g.items) for g in groups), 130 + 74 * max(len(g.items) for g in groups)
    rnd, body, spots = random.Random(5), heading(t, "A network of tools", "Signals run from layer to layer"), []
    gap = 640 / max(len(groups) - 1, 1)
    for i, g in enumerate(groups):
        top = 136 + (most - len(g.items)) * 37
        spots.append([(105 + i * gap, top + k * 74, it) for k, it in enumerate(g.items)])
    lines = signals = nodes = ""
    for left, right in zip(spots, spots[1:]):
        pairs = [(a, b) for a in left for b in right]
        lines += f'<path d="{"".join(f"M{a[0]+26:.0f} {a[1]}L{b[0]-26:.0f} {b[1]}" for a, b in pairs)}" stroke="{t["line"]}" stroke-width="1.1" opacity=".5" fill="none"/>'
        for a, b in rnd.sample(pairs, min(11, len(pairs))):
            signals += (f'<circle r="4.2" fill="{a[2].c[0]}"><animateMotion dur="{rnd.uniform(1.8, 3.4):.2f}s" begin="{-rnd.uniform(0, 4):.2f}s" repeatCount="indefinite" '
                        f'path="M{a[0]+26:.0f} {a[1]}L{b[0]-26:.0f} {b[1]}"/></circle>')
    for i, column in enumerate(spots):
        nodes += mark(groups[i].hint, say(round(column[0][0]), 92, groups[i].name, 13.5, groups[i].c[0], 700, "middle"))
        for x, y, it in column:
            nodes += (f'<circle cx="{x:.0f}" cy="{y}" r="25" fill="none" stroke="{it.c[0]}" stroke-width="2">{loop("r", "25;36", 2.6, rnd.uniform(0, 2.6))}{loop("opacity", ".7;0", 2.6, 0)}</circle>'
                      + mark(it.hint, disc(t, it, x, y, 25, 27) + say(round(x), y + 41, it.label, 12.5, t["ink"], 600, "middle")))
    return {"stack-1": (panel(t, W, H, "My tech stack as a neural network", body + lines + signals + nodes), 838, "My tech stack as a neural network", "")}


def around(n, cx, cy, rx, ry):
    """n points spread evenly along an ellipse, starting at the top."""
    fine = [(cx + rx * math.sin(a), cy - ry * math.cos(a)) for a in (2 * math.pi * i / 1440 for i in range(1441))]
    run = [0.0]
    for p, q in zip(fine, fine[1:]):
        run.append(run[-1] + math.dist(p, q))
    out, j = [], 0
    for i in range(n):
        want = run[-1] * (i + 0.5) / n
        while run[j] < want:
            j += 1
        out.append(fine[j])
    return out


def mind(t, groups):
    """My brain in the middle, wired to every tool."""
    tools, cx, cy, H = every(groups), 425, 296, 574
    lines = signals = nodes = ""
    for i, (it, (x, y)) in enumerate(zip(tools, around(len(tools), cx, cy - 8, 356, 200))):
        a = math.atan2((y - cy) / 200, (x - cx) / 356)
        sx, sy, bend = cx + 104 * math.cos(a), cy + 70 * math.sin(a), 16 * (1 if i % 2 else -1)
        path = f"M{sx:.0f} {sy:.0f}Q{(sx+x)/2 - math.sin(a)*bend:.0f} {(sy+y)/2 + math.cos(a)*bend:.0f} {x:.0f} {y:.0f}"
        lines += f'<path d="{path}" stroke="{it.c[0]}" stroke-width="1.8" fill="none" opacity=".45"/>'
        for k in range(2):
            signals += f'<circle r="3.8" fill="{it.c[0] if k else t["hot"]}"><animateMotion dur="3.6s" begin="{-(i * .83 + k * 1.8) % 3.6 - 3.6:.2f}s" repeatCount="indefinite" path="{path}"/></circle>'
        nodes += mark(it.hint, disc(t, it, x, y, 23, 25) + say(round(x), round(y + 39), it.label, 12.5, t["ink"], 600, "middle"))
    body = heading(t, "What my brain runs on", "Every tool is one thought away") + lines + signals + brain_art(t, cx, cy - 4, 2.5) + nodes + key(t, groups, cx, H - 24, "middle")
    return {"stack-1": (panel(t, W, H, "My tech stack wired to my brain", body), 838, "My tech stack wired to my brain", "")}


def circuit(t, groups):
    """A circuit board: every tool is a chip on the same processor."""
    H, cx, cy, body = 510, 425, 262, heading(t, "One board, every chip", "Data never stops flowing to the core")
    dots = "".join(f"M{x} {y}h.1" for x in range(24, 840, 22) for y in range(90, H - 20, 22))
    body += f'<path d="{dots}" stroke="{t["line"]}" stroke-width="2" stroke-linecap="round" opacity=".45" fill="none"/>'
    traces = pulses = chips = ""
    for i, g in enumerate(groups[:4]):
        left, upper = i % 2 == 0, i < 2
        y0, side = 104 if upper else 312, 1 if left else -1
        chips += mark(g.hint, say(28 if left else 822, y0 - 9 if upper else y0 + 176, g.name, 13.5, g.c[0], 700, "start" if left else "end"))
        for k, it in enumerate(g.items[:6]):
            row, col = divmod(k, 3)
            x = 28 + col * 100 if left else 822 - 88 - col * 100
            y = y0 + row * 92
            mid, lane = x + 44, y0 + 68 + 5 + k * 3
            pin = cy - 50 + (0 if upper else 55) + k * 9
            turn = cx - side * (92 - k * 5 if upper else 67 + k * 5)
            path = f"M{mid} {y + 34}V{lane}H{turn}V{pin}H{cx - side * 58}"
            traces += f'<path d="{path}" stroke="{it.c[0]}" stroke-width="2" stroke-linejoin="round" fill="none" opacity=".55"/>'
            pulses += f'<circle r="4" fill="{it.c[2] if t is THEMES["dark"] else it.c[0]}"><animateMotion dur="{3 + k * .3:.1f}s" begin="{-(i * .9 + k * .7):.2f}s" repeatCount="indefinite" path="{path}"/></circle>'
            pins = "".join(f"M{x-6} {y+12+j*15}h100" for j in range(4))
            chips += (f'<path d="{pins}" stroke="{it.c[0]}" stroke-width="4" fill="none"/>'
                      + mark(it.hint, solid(x, y, 88, 64, 5, t["chip"][0], it.c[1], t["chip"][1], logo(it, x + 44, y + 25, 27) + say(x + 44, y + 55, it.label, 12.5, t["ink"], 600, "middle"))
                             + f'<circle cx="{x+9}" cy="{y+9}" r="2.6" fill="{it.c[0]}"/>'))
    pins = "".join(f"M{cx-66} {cy-50+j*9}h132M{cx-50+j*9} {cy-66}v132" for j in range(12))
    core = (f'<path d="{pins}" stroke="{t["muted"]}" stroke-width="3" fill="none"/>' + solid(cx - 56, cy - 56, 112, 112, 7, t["ramp"][2][0], t["ramp"][0][2], t["edge"])
            + f'<rect x="{cx-40}" y="{cy-40}" width="80" height="80" fill="none" stroke="{t["bg"]}" stroke-width="2.5">{loop("opacity", "1;.25;1", 2.4)}</rect>'
            + say(cx, cy + 5, "AI", 40, t["bg"], 800, "middle") + say(cx, cy + 27, "core", 14, t["bg"], 700, "middle"))
    return {"stack-1": (panel(t, W, H, "My tech stack as a circuit board", body + traces + pulses + chips + core), 838, "My tech stack as a circuit board", "")}


def keyboard(t, groups):
    """A keyboard that keeps typing: every key is a tool."""
    rows, body = len(groups), heading(t, "My keyboard", "Every key is a tool I type with")
    H, tools = 92 + rows * 78 + 76, every(groups)
    order = list(range(len(tools)))
    random.Random(11).shuffle(order)
    beat, seconds = 0.42, max(0.42 * len(tools), 6)
    body += f'<rect x="20" y="80" width="810" height="{H-100}" fill="{t["empty"][0]}" stroke="{t["edge"]}" stroke-width="1.5"/>'

    def cap(x, y, w, art, c, turn=None, h=54):
        press = ""
        if turn is not None:
            at = turn * beat / seconds
            press = move("translate", "0 0;0 0;0 7;0 7;0 0;0 0", f"{seconds:.2f}", 0, f"0;{at:.4f};{at+.06/seconds:.4f};{at+.2/seconds:.4f};{at+.3/seconds:.4f};1")
        glow = f'<rect x="{x-3:.1f}" y="{y-3}" width="{w+6:.1f}" height="{h+16}" fill="{c[0]}" opacity=".22"/>'
        return (glow + f'<rect x="{x:.1f}" y="{y+8}" width="{w:.1f}" height="{h+2}" fill="{c[1]}"/>'
                f'<g><rect x="{x:.1f}" y="{y}" width="{w:.1f}" height="{h}" fill="{t["bg"]}" stroke="{c[0]}" stroke-width="1.6"/>{art}{press}</g>')

    n = 0
    for i, g in enumerate(groups):
        y, first = 94 + i * 78, 148 + i * 13
        w = (782 - first - 8 * len(g.items)) / len(g.items)
        words = g.name.split(" and ")
        names = [words[0] + " and", words[1]] if len(words) == 2 and len(g.name) * 7.6 + 28 > first else [g.name]
        body += mark(g.hint, cap(34, y, first, "".join(say(48, y + (32 if len(names) == 1 else 24) + j * 18, line, 14, g.c[0], 700) for j, line in enumerate(names)), g.c))
        for k, it in enumerate(g.items):
            x = 34 + first + 8 + k * (w + 8)
            body += mark(it.hint, cap(x, y, w, logo(it, x + w / 2, y + 20, 24) + say(round(x + w / 2, 1), y + 46, it.label, 12.5, t["ink"], 600, "middle"), it.c, order[n]))
            n += 1
    y, c = 94 + rows * 78, (t["line"], t["edge"], t["ink"])
    body += cap(34, y, 120, say(94, y + 27, "Ctrl", 14, t["muted"], 600, "middle"), c, None, 42) + cap(162, y, 500, say(412, y + 27, "space for the next one", 14, t["muted"], 600, "middle"), c, None, 42)
    body += cap(670, y, 146, say(743, y + 27, "Enter", 14, t["muted"], 600, "middle"), c, None, 42)
    return {"stack-1": (panel(t, W, H, "My tech stack as a keyboard", body), 838, "My tech stack as a keyboard", "")}


def periodic(t, groups):
    """A periodic table of tools: every element flips between its symbol and its logo."""
    tools, body = every(groups), ""
    n = len(tools)
    if n == 20:  # the famous outline: high at both ends
        places = [(c, r) for c, high in ((0, 4), (1, 3), (2, 2), (3, 1), (6, 1), (7, 2), (8, 3), (9, 4)) for r in range(4 - high, 4)]
        H = 458
    else:
        places = [(i % 10, i // 10) for i in range(n)]
        H = 116 + math.ceil(n / 10) * 92
    for i, (it, (c, r)) in enumerate(zip(tools, places)):
        x, y = 28 + c * 80, (74 if n == 20 else 84) + r * 90
        cx, cy, start = x + 37, y + 41, -((c * .55 + r * .9) % 9)
        front = say(-30, -23, it.number, 12, it.c[0], 700) + say(0, 10, it.symbol, 30, t["ink"], 800, "middle")
        back = logo(it, 0, -7, 36)
        body += mark(it.hint, solid(x, y, 74, 82, 5, t["chip"][0], it.c[0], it.c[0], say(cx, y + 74, it.label, 12.2 if len(it.label) < 10 else 11.6, t["muted"], 600, "middle"))
                     + "".join(f'<g transform="translate({cx} {cy})"><g>{face}{move("scale", v, 9, start, "0;.52;.56;.6;.94;.97;1")}</g></g>'
                               for face, v in ((front, "1 1;1 1;0 1;0 1;0 1;0 1;1 1"), (back, "0 1;0 1;0 1;1 1;1 1;0 1;0 1"))))
    if n == 20:
        body += say(425, 60, "The elements of my stack", 19, t["ink"], 700, "middle") + say(425, 83, "Each one keeps flipping between symbol and logo", 13.5, t["muted"], 400, "middle")
        for k, g in enumerate(groups):
            body += mark(g.hint, f'<rect x="{290 + k % 2 * 128}" y="{112 + k // 2 * 26}" width="12" height="12" fill="{g.c[0]}"/>' + say(309 + k % 2 * 128, 123 + k // 2 * 26, g.name, 13, t["muted"], 600))
        for k, g in enumerate(groups[:3]):  # an atom in the gap
            path = f"M{425-70} 330A70 24 0 1 1 {425+70} 330A70 24 0 1 1 {425-70} 330"
            body += (f'<g transform="rotate({k * 60} 425 330)"><path d="{path}" stroke="{g.c[0]}" stroke-width="2" fill="none" opacity=".6"/>'
                     f'<circle r="5.5" fill="{g.c[0]}"><animateMotion dur="{2.6 + k * .5}s" begin="{-k * .8}s" repeatCount="indefinite" path="{path}"/></circle></g>')
        body += f'<circle cx="425" cy="330" r="13" fill="{groups[-1].c[0]}">{loop("r", "12;15;12", 2.4)}</circle>'
    else:
        body += heading(t, "The elements of my stack", "Each one keeps flipping between symbol and logo")
    return {"stack-1": (panel(t, W, H, "My tech stack as a periodic table", body), 838, "My tech stack as a periodic table", "")}


def carousel(t, groups):
    """Rings of cards that never stop turning, every other one the other way."""
    tools, seconds, body = every(groups), 44, heading(t, "Always in rotation", f"{len(every(groups))} tools that never stand still")
    rings = [groups[i:i + 2] for i in range(0, len(groups), 2)]
    H = 104 + 214 * len(rings)
    for n, ring in enumerate(rings):
        cx, cy, rx, ry, items = 425, 186 + n * 214, 334, 58, every(ring)
        path = ellipse(cx, cy, rx, ry) if n % 2 == 0 else f"M{cx+rx} {cy}A{rx} {ry} 0 0 0 {cx-rx} {cy}A{rx} {ry} 0 0 0 {cx+rx} {cy}"
        fine = [(rx * math.cos(a), (ry if n % 2 == 0 else -ry) * math.sin(a)) for a in (2 * math.pi * i / 720 for i in range(721))]
        run, depth = [0.0], []
        for p, q in zip(fine, fine[1:]):
            run.append(run[-1] + math.dist(p, q))
        for k in range(17):  # how close a card is to you, at even steps of time
            j = next(i for i, v in enumerate(run) if v >= run[-1] * k / 16 - 1e-6)
            depth.append((1 + fine[j][1] / ry) / 2)
        sizes, lights = ";".join(f"{0.58 + 0.52 * d:.2f}" for d in depth), ";".join(f"{0.3 + 0.7 * min(1, d * 1.5):.2f}" for d in depth)
        far = near = ""
        for i, it in enumerate(items):
            phase = i / len(items)
            card = (f'<g>{tip(it.hint)}<g>' + solid(-50, -44, 100, 84, 7, t["chip"][0], it.c[0], it.c[0], logo(it, 0, -11, 40) + say(0, 31, it.label, 14, t["ink"], 700, "middle"))
                    + loop("opacity", lights, seconds, phase * seconds) + "</g>" + move("scale", sizes, seconds, phase * seconds) + "</g>")
            halves = orbiting(card, path, seconds, phase)
            a, b = halves if n % 2 == 0 else halves[::-1]  # turning the other way swaps front and back
            far, near = far + a, near + b
        names = " / ".join(g.name for g in ring)
        body += (f'<ellipse cx="{cx}" cy="{cy+14}" rx="{rx}" ry="{ry}" fill="none" stroke="{t["line"]}" stroke-width="1.5" stroke-dasharray="2 7" stroke-linecap="round"/>' + far
                 + mark("\n\n".join(g.hint for g in ring), key(t, ring, cx, cy + 2, "middle").replace(f'fill="{t["muted"]}"', f'fill="{t["ink"]}"')) + near)
    return {"stack-1": (panel(t, W, H, "My tech stack on turning rings", body), 838, "My tech stack on turning rings", "")}


def orbits(t, groups):
    """A solar system: the brain is the sun, every group is an orbit."""
    H, cx, cy, body = 520, 425, 260, heading(t, "My solar system", "Every group has its own orbit")
    rnd = random.Random(8)
    body += "".join(f'<circle cx="{rnd.randint(195, 655)}" cy="{rnd.randint(20, H-20)}" r="{rnd.uniform(.8, 1.9):.1f}" fill="{t["muted"]}" opacity=".5"/>' for _ in range(60))
    body += f'<circle cx="{cx}" cy="{cy}" r="50" fill="{t["hot"]}" opacity=".12">{loop("r", "46;58;46", 4)}</circle>' + brain_art(t, cx, cy, 0.86)
    ships = ""
    for i, g in enumerate(groups):
        r, seconds = 80 + i * (150 / max(len(groups) - 1, 1)), 26 + i * 12
        path = ellipse(cx, cy, r, r)
        body += f'<circle cx="{cx}" cy="{cy}" r="{r:.0f}" fill="none" stroke="{g.c[0]}" stroke-width="1.6" opacity=".45"/>'
        for k, it in enumerate(g.items):
            ships += f'<g>{disc(t, it, 0, 0, 20, 23)}<animateMotion dur="{seconds}s" begin="{-(k / len(g.items) + i * .13) * seconds:.2f}s" repeatCount="indefinite" path="{path}"/></g>'
    room = min(218, (H - 104) / max(1, math.ceil(len(groups) / 2)))  # for one list at the side
    row = min(22, (room - 34) / max(len(g.items) for g in groups))
    for i, g in enumerate(groups):
        left, y = i % 2 == 0, round(112 + i // 2 * room)
        x, anchor = (28, "start") if left else (822, "end")
        body += mark(g.hint, say(x, y, g.name, 14.5, g.c[0], 700, anchor))
        for k, it in enumerate(g.items):
            body += mark(it.hint, say(x, round(y + 24 + k * row, 1), it.name, 14 if row > 17 else 12, t["ink"], 500, anchor))
    return {"stack-1": (panel(t, W, H, "My tech stack as a solar system", body + ships), 838, "My tech stack as a solar system", "")}


def blocks(t, groups):
    """Blocks fall into place, tower by tower, and start again."""
    high, body = max(len(g.items) for g in groups), ""
    base, seconds = 100 + high * 60, 16
    H, wide = base + 52, (794 - 20 * (len(groups) - 1)) / len(groups)
    for i, g in enumerate(groups):
        x = 28 + i * (wide + 20)
        body += f'<rect x="{x:.1f}" y="{base}" width="{wide:.1f}" height="8" fill="{g.c[0]}"/>' + mark(g.hint, say(round(x + wide / 2, 1), base + 30, g.name, 14, g.c[0], 700, "middle"))
        for k, it in enumerate(g.items):
            y = base - (k + 1) * 60 + 4
            fall = 12 - y  # waits behind the title
            a, b = (0.4 + k * 0.62) / seconds, (seconds - 1.2 - (len(g.items) - 1 - k) * 0.25) / seconds
            drop = move("translate", f"0 {fall};0 {fall};0 0;0 -9;0 0;0 0;0 {fall};0 {fall}", seconds, i * 3.1,
                        f"0;{a:.4f};{a+.5/seconds:.4f};{a+.62/seconds:.4f};{a+.74/seconds:.4f};{b:.4f};{b+.7/seconds:.4f};1",
                        ' calcMode="spline" keySplines="0 0 1 1;.6 0 .9 .6;.2 .6 .4 1;.6 0 .8 .4;0 0 1 1;.6 0 .9 .5;0 0 1 1"')
            body += mark(it.hint, solid(x, y, round(wide - 7, 1), 50, 7, t["chip"][0], it.c[0], it.c[0], logo(it, x + 32, y + 25, 29) + say(round(x + 58, 1), y + 30, it.label, 15, t["ink"], 700) if wide > 150 else logo(it, x + 18, y + 25, 22) + say(round(x + 33, 1), y + 29, it.label, 11.5, t["ink"], 700)) + drop)
    body += f'<rect x="4" y="3" width="845" height="76" fill="{t["bg"]}"/>' + heading(t, "Built block by block", "It keeps building itself")
    return {"stack-1": (panel(t, W, H, "My tech stack as falling blocks", body), 838, "My tech stack as falling blocks", "")}


def belts(t, groups):
    """A small factory: every group rides its own conveyor belt."""
    pitch, body = 88, heading(t, "The production line", "Every group on its own belt")
    H = 100 + pitch * len(groups)
    clip = '<defs><clipPath id="belt"><rect x="186" y="70" width="646" height="2000"/></clipPath></defs>'
    for i, g in enumerate(groups):
        y, one = 90 + i * pitch, 146
        length, seconds = one * len(g.items), 7 * len(g.items)
        ride = f"0 0;{-length} 0" if i % 2 == 0 else f"{-length} 0;0 0"
        row = "".join(solid(190 + k * one, y, 126, 46, 6, t["chip"][0], it.c[0], it.c[0], logo(it, 190 + k * one + 23, y + 23, 25) + say(190 + k * one + 42, y + 28, it.label, 13, t["ink"], 700))
                      for k, it in enumerate(g.items * (math.ceil(660 / length) + 1)))
        body += f'<g clip-path="url(#belt)"><g>{row}{move("translate", ride, seconds)}</g></g>'
        dash = "0;-24" if i % 2 else "0;24"
        body += (f'<rect x="186" y="{y+54}" width="646" height="13" fill="{t["empty"][1]}"/><path d="M186 {y+60.5}H832" stroke="{g.c[0]}" stroke-width="3" stroke-dasharray="12 12" fill="none">{loop("stroke-dashoffset", dash, 1.24)}</path>')
        words = g.name.split(" and ")
        names = [words[0] + " and", words[1]] if len(words) == 2 and len(g.name) > 13 else [g.name]
        body += mark(g.hint, solid(28, y - 6, 152, 70, 7, g.c[0], g.c[1], g.c[1], "".join(say(44, y + (35 if len(names) == 1 else 25) + j * 21, line, 16, t["bg"], 700) for j, line in enumerate(names)))
                     + f'<rect x="188" y="{y-6}" width="644" height="74" fill="transparent"/>')
    return {"stack-1": (panel(t, W, H, "My tech stack on conveyor belts", clip + body), 838, "My tech stack on conveyor belts", "")}


PATTERNS = [[(.02, .22), (.26, .74), (.50, .22), (.74, .78), (.98, .26)], [(.00, .06), (.25, .32), (.49, .64), (.75, 1.0), (.98, .42)],
            [(.46, -.08), (.50, .54), (.06, .40), (.95, .30), (.77, 1.08)], [(.02, .84), (.28, .26), (.60, .00), (.96, .30), (.72, .96)]]
JOINS = [[(0, 1), (1, 2), (2, 3), (3, 4)], [(0, 1), (1, 2), (2, 3), (3, 4), (2, 4)], [(0, 1), (2, 1), (1, 3), (1, 4)], [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)]]


def stars(t, groups):
    """A night sky where every group is a constellation."""
    H, rnd = 90 + 216 * math.ceil(len(groups) / 2), random.Random(21)
    sky = "".join(f'<circle cx="{rnd.randint(14, 836)}" cy="{rnd.randint(80, H-24)}" r="{rnd.uniform(.8, 2):.1f}" fill="{t["muted"]}" opacity=".55">'
                  + (loop("opacity", ".7;.1;.7", f"{rnd.uniform(2, 5):.1f}", rnd.uniform(0, 5)) if k % 3 == 0 else "") + "</circle>" for k in range(110))
    body = ""
    for i, g in enumerate(groups):
        x0, y0, n = 74 + i % 2 * 412, 116 + i // 2 * 210, len(g.items)
        shape = PATTERNS[i % 4] if n == 5 else [(.5 + .48 * math.sin(2 * math.pi * k / n), .5 - .48 * math.cos(2 * math.pi * k / n)) for k in range(n)]
        joins = JOINS[i % 4] if n == 5 else [(k, (k + 1) % n) for k in range(n)] if n > 1 else []
        at = [(x0 + 290 * p[0], y0 + 122 * p[1]) for p in shape]
        lines = "".join(f"M{at[a][0]:.0f} {at[a][1]:.0f}L{at[b][0]:.0f} {at[b][1]:.0f}" for a, b in joins)
        body += f'<path d="{lines}" stroke="{g.c[0]}" stroke-width="1.8" stroke-dasharray="7 6" fill="none" opacity=".75">{loop("stroke-dashoffset", "0;-26", 2)}</path>'
        for (x, y), it in zip(at, g.items):
            body += (f'<circle cx="{x:.0f}" cy="{y:.0f}" r="30" fill="{g.c[0]}" opacity=".15">{loop("r", "26;34;26", 3.2, rnd.uniform(0, 3))}</circle>'
                     + mark(it.hint, disc(t, it, x, y, 22, 25) + say(round(x), round(y + 38), it.label, 12.5, t["ink"], 600, "middle")))
    comet = (f'<g><path d="M0 0L-70 -21" stroke="{t["hot"]}" stroke-width="2.4" stroke-linecap="round" opacity=".8"/><circle r="3" fill="{t["hot"]}"/>'
             f'<animateMotion dur="7s" repeatCount="indefinite" path="M-90 60L1000 387" keyPoints="0;1;1" keyTimes="0;.28;1" calcMode="linear"/></g>')
    body = sky + comet + body + heading(t, "Constellations", "My tools, written in the stars") + key(t, groups, 822, 42, "end")
    return {"stack-1": (panel(t, W, H, "My tech stack as constellations", body), 838, "My tech stack as constellations", "")}


def rack(t, groups):
    """A server rack that never sleeps: every tool is a running unit."""
    pitch, rnd, body = 88, random.Random(4), heading(t, "Always running", "Every tool is a live unit in the rack")
    H = 106 + pitch * len(groups)
    body += f'<rect x="20" y="78" width="810" height="{H-100}" fill="{t["empty"][0]}" stroke="{t["edge"]}" stroke-width="1.5"/>'
    for i, g in enumerate(groups):
        y = 88 + i * pitch
        w = 520 / len(g.items)
        words = g.name.split(" and ")
        names = [words[0] + " and", words[1]] if len(words) == 2 and len(g.name) > 13 else [g.name]
        body += solid(30, y, 782, 72, 6, t["chip"][0], g.c[1], t["chip"][1])
        body += mark(g.hint, f'<rect x="30" y="{y}" width="8" height="72" fill="{g.c[0]}"/>' + "".join(say(52, y + (41 if len(names) == 1 else 31) + j * 20, line, 15, g.c[0], 700) for j, line in enumerate(names)))
        for k, it in enumerate(g.items):
            x = 186 + k * w
            lights = "".join(f'<rect x="{x+w-24:.1f}" y="{y+13+j*11}" width="8" height="6" fill="{(t["hot"], it.c[0], it.c[0])[j]}">{loop("opacity", "1;.15;1;1;.15;1", f"{rnd.uniform(.9, 2.6):.2f}", rnd.uniform(0, 3), "0;.2;.4;.6;.8;1", " calcMode=\"discrete\"")}</rect>' for j in range(3))
            body += mark(it.hint, f'<rect x="{x:.1f}" y="{y+7}" width="{w-8:.1f}" height="58" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.3"/>' + logo(it, x + (w - 16) / 2 - 4, y + 27, 25)
                         + say(round(x + (w - 8) / 2, 1), y + 57, it.label, 12.5, t["ink"], 600, "middle") + lights)
        fx, fy = 762, y + 36
        blades = "".join(f'<path d="M{fx} {fy}q4 -14 14 -21q8 8 2 18q-6 6 -16 3z" transform="rotate({a} {fx} {fy})" fill="{g.c[0]}"/>' for a in range(0, 360, 60))
        body += (f'<circle cx="{fx}" cy="{fy}" r="29" fill="{t["bg"]}" stroke="{t["line"]}" stroke-width="1.5"/><g>{blades}{move("rotate", f"0 {fx} {fy};360 {fx} {fy}", f"{1.6 + i * .3:.1f}")}</g>'
                 f'<circle cx="{fx}" cy="{fy}" r="5" fill="{g.c[1]}"/>')
    return {"stack-1": (panel(t, W, H, "My tech stack as a server rack", body), 838, "My tech stack as a server rack", "")}


def helix(t, groups):
    """A strand of DNA: my tools are the genes."""
    tools, H, cy, high, seconds = every(groups), 414, 238, 78, 9
    step = 780 / max(len(tools) - 1, 1)
    waves = [math.sin(2 * math.pi * k / 24) for k in range(25)]
    body = heading(t, "It's in my DNA", "Every rung carries a tool") + key(t, groups, 822, 42, "end")
    rungs = back = front = labels = ""
    for i, it in enumerate(tools):
        x, phase = 36 + i * step, i / 9
        begin = -(phase % 1) * seconds
        ys = [f"{cy - high * s:.1f}" for s in waves]
        zs = [f"{cy + high * s:.1f}" for s in waves]
        rungs += (f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{cy}" y2="{cy}" stroke="{it.c[0]}" stroke-width="3" opacity=".5">{loop("y1", ";".join(ys), seconds, begin)}{loop("y2", ";".join(zs), seconds, begin)}</line>')
        points = ";".join(f"{(1 + s) / 2:.3f}" for s in waves)
        sizes = ";".join(f"{0.84 + 0.2 * math.cos(2 * math.pi * k / 24):.2f}" for k in range(25))
        rail = f"M{x:.1f} {cy + high}V{cy - high}"
        times = ";".join(f"{k / 24:.4f}" for k in range(25))
        back += (f'<circle r="8" fill="{it.c[1]}"><animateMotion dur="{seconds}s" begin="{begin:.2f}s" repeatCount="indefinite" path="{f"M{x:.1f} {cy - high}V{cy + high}"}" keyPoints="{points}" keyTimes="{times}" calcMode="linear"/></circle>')
        front += (f'<g><g>{disc(t, it, 0, 0, 18, 20)}{move("scale", sizes, seconds, begin)}</g><animateMotion dur="{seconds}s" begin="{begin:.2f}s" repeatCount="indefinite" path="{rail}" keyPoints="{points}" keyTimes="{times}" calcMode="linear"/></g>')
        y = 122 if i % 2 == 0 else 366
        labels += mark(it.hint, say(round(min(max(x, 56), 796), 1), y, it.label, 12.5, t["ink"], 600, "middle"))
        labels += f'<path d="M{x:.1f} {y + 8 if y < cy else y - 15}v{10 if y < cy else -10}" stroke="{it.c[0]}" stroke-width="2.5" fill="none"/>'
    strands = ""
    for side, colour, wide in ((1, t["line"], 5), (-1, t["muted"], 3)):
        shapes = []
        for f in range(13):
            shapes.append("M" + "L".join(f"{x} {cy + side * high * math.sin(2 * math.pi * (f / 12 + (x - 36) / step / 9)):.0f}" for x in range(4, 849, 13)))
        strands += f'<path d="{shapes[0]}" stroke="{colour}" stroke-width="{wide}" fill="none" opacity=".6" stroke-linejoin="round">{loop("d", ";".join(shapes), seconds)}</path>'
    return {"stack-1": (panel(t, W, H, "My tech stack as DNA", body + strands + rungs + back + front + labels), 838, "My tech stack as DNA", "")}


def bubbles(t, groups):
    """Glass bubbles: the more projects use a tool, the bigger it gets."""
    tools, H, rnd = every(groups), 500, random.Random(3)
    home = {i: (150 + i % 4 * 183, 290 + (-26 if i % 2 else 26)) for i in range(len(groups))}
    spots = [[home[it.group][0] + rnd.uniform(-60, 60), home[it.group][1] + rnd.uniform(-90, 90), 41 + 6 * min(it.used, 3)] for it in tools]
    for step in range(700):  # push apart until nothing touches
        pull = 0.012 * (1 - step / 700)
        for it, p in zip(tools, spots):
            p[0] += (home[it.group][0] - p[0]) * pull
            p[1] += (home[it.group][1] - p[1]) * pull * 0.6
        for a in range(len(spots)):
            for b in range(a + 1, len(spots)):
                p, q = spots[a], spots[b]
                dx, dy = q[0] - p[0], q[1] - p[1]
                far, want = math.hypot(dx, dy) or 0.1, p[2] + q[2] + 9
                if far < want:
                    f = (want - far) / far / 2
                    p[0], p[1], q[0], q[1] = p[0] - dx * f, p[1] - dy * f, q[0] + dx * f, q[1] + dy * f
        for p in spots:
            p[0], p[1] = min(max(p[0], 24 + p[2]), 826 - p[2]), min(max(p[1], 86 + p[2]), H - 52 - p[2])
    defs = "".join(f'<radialGradient id="g{i}" cx=".34" cy=".28" r=".85"><stop stop-color="{g.c[2]}" stop-opacity=".55"/><stop offset=".55" stop-color="{g.c[0]}" stop-opacity=".2"/><stop offset="1" stop-color="{g.c[0]}" stop-opacity=".5"/></radialGradient>'
                   for i, g in enumerate(groups))
    body = f"<defs>{defs}</defs>" + heading(t, "Floating ideas", "Bigger means more of my projects use it")
    for k in range(26):  # small ones rising behind
        x, r, seconds = rnd.randint(30, 820), rnd.uniform(3, 8), rnd.uniform(7, 14)
        body += (f'<circle r="{r:.1f}" fill="none" stroke="{t["line"]}" stroke-width="1.4"><animateMotion dur="{seconds:.1f}s" begin="{-rnd.uniform(0, 14):.1f}s" repeatCount="indefinite" path="M{x} {H-58}V84"/></circle>')
    for it, (x, y, r) in zip(tools, spots):
        body += (f'<g>{tip(it.hint)}<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{t["bg"]}"/><circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="url(#g{it.group % 4})" stroke="{it.c[0]}" stroke-width="1.8"/>'
                 f'<path d="M{x-r*.62:.1f} {y-r*.38:.1f}A{r*.74:.1f} {r*.74:.1f} 0 0 1 {x-r*.1:.1f} {y-r*.74:.1f}" stroke="#ffffff" stroke-width="3" stroke-linecap="round" fill="none" opacity=".75"/>'
                 + logo(it, x, y - 6, round(r * 0.74)) + say(round(x, 1), round(y + r * 0.62, 1), it.label, 12.5 if len(it.label) < 10 else 11.6, t["ink"], 700, "middle")
                 + move("translate", f"0 0;{rnd.uniform(-5, 5):.1f} {-rnd.uniform(6, 10):.1f};0 0", f"{rnd.uniform(3.6, 6):.1f}", rnd.uniform(0, 6), "0;.5;1", SMOOTH) + "</g>")
    body += key(t, groups, 425, H - 24, "middle")
    return {"stack-1": (panel(t, W, H, "My tech stack as bubbles", body), 838, "My tech stack as bubbles", "")}


def hive(t, groups):
    """A honeycomb: the cells rise one after another, like a wave."""
    tools, r, body = every(groups), 57, heading(t, "The hive", "Every cell does its part")
    rows, left, wide = [], list(tools), 7
    while left:
        rows.append(left[:wide])
        left, wide = left[wide:], 13 - wide
    H, dx = 132 + 92 * len(rows) + 58, r * math.sqrt(3) + 9
    for j, row in enumerate(rows):
        for k, it in enumerate(row):
            x, y = 425 + (k - (len(row) - 1) / 2) * dx, 156 + j * 92
            pts = [(x + r * math.sin(math.pi / 3 * a), y - r * math.cos(math.pi / 3 * a)) for a in range(6)]
            side = f"M{pts[4][0]:.1f} {pts[4][1]:.1f}V{pts[4][1]+10:.1f}L{x:.1f} {pts[3][1]+10:.1f}L{pts[2][0]:.1f} {pts[2][1]+10:.1f}V{pts[2][1]:.1f}L{x:.1f} {pts[3][1]:.1f}z"
            face = "M" + "L".join(f"{a:.1f} {b:.1f}" for a, b in pts) + "z"
            body += mark(it.hint, f'<path d="{side}" fill="{it.c[1]}"/><path d="{face}" fill="{t["chip"][0]}" stroke="{it.c[0]}" stroke-width="2.4"/>'
                         + f'<path d="{face}" fill="{it.c[0]}" opacity="0">{loop("opacity", "0;.34;0;0", 5, 5 - (k * .32 + j * .5) % 5, "0;.1;.3;1")}</path>'
                         + logo(it, x, y - 9, 34) + say(round(x, 1), round(y + 27, 1), it.label, 12.8, t["ink"], 700, "middle")
                         + move("translate", "0 0;0 -10;0 0;0 0", 5, 5 - (k * .32 + j * .5) % 5, "0;.1;.3;1"))
    body += key(t, groups, 425, H - 24, "middle")
    return {"stack-1": (panel(t, W, H, "My tech stack as a honeycomb", body), 838, "My tech stack as a honeycomb", "")}


def slots(t, groups):
    """A slot machine that always wins: every stop lines up a whole group."""
    n, reels, cell, H = len(groups), max(len(g.items) for g in groups), 150, 366
    wide, seconds, body = (700 - 10 * (reels - 1)) / reels, 3.6 * n, ""
    for k in range(reels):
        x, strip = 46 + k * (wide + 10), ""
        body += f'<rect x="{x:.1f}" y="120" width="{wide:.1f}" height="{cell}" fill="{t["chip"][0]}"/>'
        for j in range(2 * n + 1):
            g, y = groups[j % n], 120 + j * cell
            if k < len(g.items):
                it = g.items[k]
                strip += logo(it, x + wide / 2, y + 62, 60) + say(round(x + wide / 2, 1), y + 118, it.label, 16, t["ink"], 700, "middle")
            strip += f'<path d="M{x:.1f} {y}h{wide:.1f}" stroke="{t["line"]}" stroke-width="1.5"/>'
        stops, times = [], []
        for j in range(n):  # wait, spin once round and one further, then quietly step back a whole turn
            begin = j / n
            stops += [-j * cell, -j * cell, -(j + n + 1) * cell + 14, -(j + n + 1) * cell]
            times += [begin, begin + (2.2 + k * .16) / seconds, begin + (3.1 + k * .1) / seconds, begin + (3.2 + k * .1) / seconds]
        stops, times = stops + [0], times + [1]
        eased = ";".join("0 0 1 1" if i % 4 != 1 else ".5 0 .3 1" for i in range(len(stops) - 1))
        path = f'<clipPath id="r{k}"><rect x="{x:.1f}" y="120" width="{wide:.1f}" height="{cell}"/></clipPath>'
        # the step back happens between two equal key times, so nobody sees it
        values, moments = [], []
        for i, (v, m) in enumerate(zip(stops, times)):
            values.append(v)
            moments.append(m)
            if i % 4 == 3:
                back = -(((i // 4) + 1) % n) * cell
                values.append(back)
                moments.append(m)
        eased = ";".join(".5 0 .3 1" if values[i] > values[i + 1] + cell else "0 0 1 1" for i in range(len(values) - 1))
        body += (f"<defs>{path}</defs>" + f'<g clip-path="url(#r{k})"><g>{strip}'
                 + move("translate", ";".join(f"0 {v}" for v in values), f"{seconds:.1f}", 0, ";".join(f"{m:.4f}" for m in moments), f' calcMode="spline" keySplines="{eased}"') + "</g></g>")
    body += (f'<path d="M46 130h700M46 260h700" stroke="{t["bg"]}" stroke-width="20" opacity=".45"/><rect x="40" y="114" width="712" height="{cell+12}" fill="none" stroke="{t["hot"]}" stroke-width="3"/>'
             f'<path d="M26 184l14 11l-14 11zM766 184l-14 11l14 11z" fill="{t["hot"]}">{loop("opacity", "1;.2;1", 1.2)}</path>')
    lever = f'<path d="M800 250V150" stroke="{t["muted"]}" stroke-width="7"/><circle cx="800" cy="142" r="15" fill="{t["hot"]}"/>'
    body += (f'<rect x="784" y="228" width="32" height="46" fill="{t["edge"]}"/><g>{lever}'
             + move("translate", "0 0;0 0;0 46;0 0;0 0", 3.6, 0, f"0;{2.0/3.6:.3f};{2.2/3.6:.3f};{2.6/3.6:.3f};1") + "</g>")
    for j, g in enumerate(groups):  # the sign that lights up when its group is showing
        x, w = 46 + j * 706 / n, 706 / n - 10
        on = ";".join("1" if i == j else "0" for i in range(n))
        shift = ";".join(f"{max(0, i / n - .06):.4f}" if i else "0" for i in range(n))
        sign = lambda ink: say(round(x + w / 2, 1), 314, g.name, 14.5 if len(g.name) < 17 else 13.5, ink, 700, "middle")
        body += mark(g.hint, f'<rect x="{x+1:.1f}" y="293" width="{w-2:.1f}" height="32" fill="{t["bg"]}" stroke="{g.c[0]}" stroke-width="2"/>' + sign(g.c[0]) + f'<g><rect x="{x:.1f}" y="292" width="{w:.1f}" height="34" fill="{g.c[0]}"/>' + sign(t["bg"])
                     + loop("opacity", on, f"{seconds:.1f}", 0, shift, ' calcMode="discrete"') + "</g>")
    body += "".join(f'<circle cx="{58 + i * 26}" cy="98" r="4" fill="{(t["hot"], groups[i % n].c[0])[i % 2]}">{loop("opacity", "1;.15", .9, .45 * (i % 2), "", " calcMode=\"discrete\"")}</circle>' for i in range(27))
    body += heading(t, "Jackpot, every time", "Pull the lever and a whole group lines up")
    return {"stack-1": (panel(t, W, H, "My tech stack as a slot machine", body), 838, "My tech stack as a slot machine", "")}


STACKS = {"panels": panels, "floors": floors, "neural": neural, "mind": mind, "circuit": circuit, "keyboard": keyboard, "periodic": periodic, "carousel": carousel,
          "orbits": orbits, "blocks": blocks, "belts": belts, "stars": stars, "rack": rack, "helix": helix, "bubbles": bubbles, "hive": hive, "slots": slots}
