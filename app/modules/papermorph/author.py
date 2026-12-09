"""Build every chapter the way a Papermorph lesson is built.

Each line becomes a picture beat: the object is on the board, and it moves
when the narration reaches the word that names the move. The question is a
later beat, after those pictures, and its replies are written from the lines.
"""

from __future__ import annotations

import json
import re
from html import escape
from typing import Any


def show_title(title: str) -> str:
    title = re.sub(r"\s+", " ", (title or "").strip())
    if title.islower():
        return title[:1].upper() + title[1:]
    return title


def brief_for(title: str, points: list[str]) -> dict[str, Any]:
    lesson = lesson_for(title, points)
    ask = lesson["asks"][0]
    return {
        "title": lesson["title"],
        "points": points,
        "prompt": ask["prompt"],
        "choices": ask["options"],
        "correct_index": ask["correct"],
        "beats": [
            {"watch": scene["watch"], "change": scene["change"], "mark": scene["mark"], "beside": scene["beside"]}
            for scene in lesson["scenes"]
        ],
    }


def render_lesson(title: str, points: list[str]) -> tuple[str, dict[str, Any]]:
    lesson = lesson_for(title, points)
    ask = lesson["asks"][0]
    narration = {
        "voice": "en-IN-NeerjaNeural",
        "rate": "-4%",
        "beats": {"intro": f"[[sub]]{lesson['title']}."},
    }
    for scene in lesson["scenes"]:
        narration["beats"][scene["id"]] = scene["say"]
    narration["beats"]["q1"] = "Quick check."
    narration["beats"]["finish"] = ask["yes"]
    data = json.dumps(
        {
            "title": lesson["title"],
            "opening": _clip(lesson["opening"], 110),
            "scenes": lesson["scenes"],
            "ask": ask,
        },
        ensure_ascii=False,
    )
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(lesson['title'])}</title>
<link rel="stylesheet" href="../lib/engine.css">
<link rel="expect" href="#bar" blocking="render">
</head>
<body>
<script src="../lib/engine.js"></script>
<script src="audio/en/timings.js"></script>
<script>
'use strict';
const BRIEF = {data};
const CHAPTER = {{ number: 1, title: BRIEF.title, minutes: 2, language: 'en' }};

function yard(p) {{
  mk('rect', {{ x: 0, y: 0, width: 1600, height: 900, fill: '#14342c' }}, p);
  mk('rect', {{ x: 0, y: 620, width: 1600, height: 280, fill: '#2f6b45' }}, p);
  mk('rect', {{ x: 0, y: 600, width: 1600, height: 26, fill: '#8fd18a' }}, p);
}}
function castKid(p, x, y, scale) {{
  const g = G(p, {{ x: x, y: y, s: scale || 1 }});
  mk('rect', {{ x: -22, y: -78, width: 16, height: 70, rx: 7, fill: '#243044' }}, g);
  mk('rect', {{ x: 8, y: -78, width: 16, height: 70, rx: 7, fill: '#243044' }}, g);
  mk('rect', {{ x: -36, y: -168, width: 72, height: 96, rx: 20, fill: '#e07a3d', stroke: '#1d2b27', 'stroke-width': 4 }}, g);
  mk('rect', {{ x: -62, y: -150, width: 26, height: 16, rx: 8, fill: '#f2c7a2' }}, g);
  mk('rect', {{ x: 36, y: -150, width: 26, height: 16, rx: 8, fill: '#f2c7a2' }}, g);
  mk('circle', {{ cy: -204, r: 34, fill: '#f2c7a2', stroke: '#1d2b27', 'stroke-width': 4 }}, g);
  mk('circle', {{ cx: -11, cy: -210, r: 4, fill: '#1d2b27' }}, g);
  mk('circle', {{ cx: 11, cy: -210, r: 4, fill: '#1d2b27' }}, g);
  path(g, 'M-12 -190 Q0 -180 12 -190', {{ stroke: '#1d2b27', 'stroke-width': 3, fill: 'none', 'stroke-linecap': 'round' }});
  return g;
}}
function lane(p) {{
  yard(p);
  mk('rect', {{ x: 0, y: 650, width: 1600, height: 160, fill: '#4a5560' }}, p);
  for (let i = 0; i < 8; i++) mk('rect', {{ x: 70 + i * 190, y: 722, width: 84, height: 10, rx: 4, fill: '#f4f7fb' }}, p);
}}
function coachBus(p, x) {{
  const g = G(p, {{ x: x, y: 590 }});
  mk('rect', {{ x: -160, y: -78, width: 320, height: 128, rx: 22, fill: '#f4c542', stroke: '#1d2b27', 'stroke-width': 5 }}, g);
  mk('rect', {{ x: -110, y: -124, width: 210, height: 52, rx: 14, fill: '#f4c542', stroke: '#1d2b27', 'stroke-width': 5 }}, g);
  mk('rect', {{ x: -90, y: -110, width: 52, height: 30, rx: 4, fill: '#d7e6ee' }}, g);
  mk('rect', {{ x: -22, y: -110, width: 52, height: 30, rx: 4, fill: '#d7e6ee' }}, g);
  mk('rect', {{ x: 46, y: -110, width: 42, height: 30, rx: 4, fill: '#d7e6ee' }}, g);
  mk('circle', {{ cx: -90, cy: 50, r: 24, fill: '#1d2b27' }}, g);
  mk('circle', {{ cx: 90, cy: 50, r: 24, fill: '#1d2b27' }}, g);
  mk('circle', {{ cx: -90, cy: 50, r: 8, fill: '#d7e6ee' }}, g);
  mk('circle', {{ cx: 90, cy: 50, r: 8, fill: '#d7e6ee' }}, g);
  return g;
}}
function garden(p) {{
  yard(p);
  const g = G(p, {{ x: 860, y: 640 }});
  path(g, 'M-30 10 Q-80 40 -110 90 M30 10 Q80 40 110 90', {{ stroke: '#c4a574', 'stroke-width': 7, fill: 'none', 'stroke-linecap': 'round' }});
  mk('rect', {{ x: -10, y: -210, width: 20, height: 220, rx: 8, fill: '#3f6b45' }}, g);
  mk('ellipse', {{ cx: -86, cy: -160, rx: 90, ry: 40, fill: '#3dbe6e', stroke: '#145c32', 'stroke-width': 4 }}, g);
  mk('ellipse', {{ cx: 90, cy: -120, rx: 78, ry: 34, fill: '#2f9d58', stroke: '#145c32', 'stroke-width': 4 }}, g);
  mk('ellipse', {{ cx: 8, cy: -230, rx: 62, ry: 32, fill: '#57d98a', stroke: '#145c32', 'stroke-width': 4 }}, g);
  return g;
}}
function sunDisc(p) {{
  const g = G(p, {{ x: 260, y: 170 }});
  mk('circle', {{ r: 58, fill: '#f4c542' }}, g);
  for (let i = 0; i < 8; i++) {{
    const a = i * Math.PI / 4;
    path(g, 'M' + Math.cos(a) * 74 + ' ' + Math.sin(a) * 74 + ' L' + Math.cos(a) * 108 + ' ' + Math.sin(a) * 108, {{ stroke: '#f4c542', 'stroke-width': 8, 'stroke-linecap': 'round' }});
  }}
  return g;
}}
function handCart(p, x) {{
  const g = G(p, {{ x: x, y: 600 }});
  mk('rect', {{ x: -70, y: -48, width: 140, height: 64, rx: 8, fill: '#d08a45', stroke: '#6b3e16', 'stroke-width': 4 }}, g);
  mk('circle', {{ cx: -36, cy: 24, r: 16, fill: '#1d2b27' }}, g);
  mk('circle', {{ cx: 36, cy: 24, r: 16, fill: '#1d2b27' }}, g);
  return g;
}}
function moveArrow(p, x, y, dir, word) {{
  const g = G(p, {{ x: x, y: y, o: 0 }});
  const len = 180 * dir;
  path(g, 'M0 0 H' + len, {{ stroke: COL.task, 'stroke-width': 10, 'stroke-linecap': 'round' }});
  path(g, 'M' + len + ' 0 l' + (-dir * 22) + ' -16 M' + len + ' 0 l' + (-dir * 22) + ' 16', {{ stroke: COL.task, 'stroke-width': 10, fill: 'none', 'stroke-linecap': 'round' }});
  T(g, word, {{ x: len / 2, y: -36, size: 28, anchor: 'middle', weight: 700, fill: COL.task }});
  return g;
}}
function skyStorm(p) {{
  mk('rect', {{ x: 0, y: 0, width: 1600, height: 900, fill: '#0e2a33' }}, p);
  mk('rect', {{ x: 0, y: 640, width: 1600, height: 260, fill: '#164e63' }}, p);
  mk('path', {{ d: 'M980 640 L1240 500 L1600 560 L1600 900 L980 900 Z', fill: '#3f6b45' }}, p);
  const g = G(p, {{ x: 720, y: 320 }});
  for (let i = 1; i <= 4; i++) mk('circle', {{ r: 26 + i * 30, fill: 'none', stroke: '#d7e6ee', 'stroke-width': 8, 'stroke-dasharray': '32 18' }}, g);
  mk('circle', {{ r: 18, fill: '#f7f3ea' }}, g);
  return g;
}}
function riverBed(p) {{
  yard(p);
  path(p, 'M0 760 C400 700 700 820 1100 740 C1300 700 1450 760 1600 730 L1600 900 L0 900 Z', {{ fill: '#1d6f93' }});
  return p;
}}
function beside(p, shot, m, x, y) {{
  const word = T(p, shot.beside, {{ x: x, y: y, size: 42, anchor: 'start', weight: 700, fill: '#f4c542', o: 0 }});
  const line = T(p, shot.caption, {{ x: x, y: y + 46, size: 24, anchor: 'start', weight: 650, fill: '#f4f7fb', o: 0 }});
  show(word, m('go'));
  show(line, m('go'));
}}
function playBeat(shot, m, D) {{
  const p = panel(0);
  const span = Math.max(.7, (D || 3) - m('go') - .2);
  const kind = shot.kind;
  if (kind === 'bus') {{
    lane(p);
    castKid(p, 1240, 640, .9);
    const bus = coachBus(p, 280);
    beside(p, shot, m, 90, 150);
    tw(bus, {{ x: 980 }}, m('go'), span, io);
  }} else if (kind === 'road') {{
    lane(p);
    const kid = castKid(p, 340, 640, 1.05);
    beside(p, shot, m, 90, 150);
    tw(kid, {{ x: 1120 }}, m('go'), span, io);
  }} else if (kind === 'push') {{
    yard(p);
    const pull = shot.motion === 'pull';
    const kid = castKid(p, pull ? 1040 : 500, 640, 1.05);
    const cart = handCart(p, pull ? 820 : 720);
    beside(p, shot, m, 90, 140);
    show(moveArrow(p, pull ? 760 : 640, 500, pull ? -1 : 1, shot.beside), m('go'));
    tw(kid, {{ x: pull ? 760 : 820 }}, m('go'), span, io);
    tw(cart, {{ x: pull ? 540 : 1040 }}, m('go'), span, io);
  }} else if (kind === 'storm') {{
    const spin = skyStorm(p);
    beside(p, shot, m, 90, 120);
    clockRun(t => put(spin, {{ r: t * 36 }}), D || 3);
  }} else if (kind === 'plant' || kind === 'sun' || kind === 'water') {{
    const plant = kind === 'water' ? riverBed(p) : garden(p);
    if (kind === 'sun' || /sun|light/i.test(shot.caption)) sunDisc(p);
    beside(p, shot, m, 90, 180);
    const rising = /water|rain|root|up into/i.test(shot.change + ' ' + shot.caption);
    const leaving = /sugar|oxygen|down/i.test(shot.change + ' ' + shot.caption);
    if (rising || leaving || shot.motion === 'push' || shot.motion === 'rise') {{
      for (let i = 0; i < 3; i++) {{
        const drop = G(p, {{ x: 860 + (i - 1) * 28, y: leaving ? 430 : 620, o: 0 }});
        mk('circle', {{ r: 9, fill: leaving ? '#f4c542' : '#7ec8e3' }}, drop);
        show(drop, m('go'));
        tw(drop, {{ y: leaving ? 700 : 400 }}, m('go') + i * .18, span, io);
      }}
    }} else {{
      tw(plant, {{ s: 1.08 }}, m('go'), .7, io);
    }}
  }} else {{
    yard(p);
    const kid = castKid(p, 1080, 640, 1.2);
    beside(p, shot, m, 90, 200);
    if (shot.motion === 'shake' || shot.motion === 'heat') clockRun(t => put(kid, {{ x: 1080 + Math.sin(t * 18) * 10 }}), D || 3);
    else tw(kid, {{ s: 1.08 }}, m('go'), .6, io);
  }}
}}

const BEATS = [
  ['intro', BRIEF.title, (m) => {{
    const p = panel(0);
    const kind = BRIEF.scenes[0] ? BRIEF.scenes[0].kind : 'person';
    if (kind === 'bus' || kind === 'road') lane(p);
    else if (kind === 'storm') skyStorm(p);
    else if (kind === 'water') riverBed(p);
    else if (kind === 'plant' || kind === 'sun') garden(p);
    else yard(p);
    const title = T(p, BRIEF.title, {{ x: 800, y: 250, size: 72, weight: 700, anchor: 'middle', o: 0 }});
    const line = T(p, BRIEF.opening, {{ x: 800, y: 340, size: 28, fill: '#f4f7fb', anchor: 'middle', o: 0 }});
    show(title, m('sub'));
    show(line, m('sub'));
  }}],
  ...BRIEF.scenes.map(shot => [shot.id, shot.label, (m, D) => playBeat(shot, m, D)]),
  ['q1', 'Quick check', () => {{ panel(0); }}, {{ ask: done => quiz(BAND, [{{
    id: 'c-idea',
    prompt: [BRIEF.ask.prompt],
    build: choice(BRIEF.ask.options.map(option => [option]), BRIEF.ask.correct, BRIEF.ask.yes, BRIEF.ask.no),
  }}], done) }}],
  ['finish', 'Finished', () => {{ panel(0); }}, {{ ask: finishCard }}],
].map(([id, name, run, extra]) => ({{ id, title: name, run, ...extra }}));

boot();
</script>
</body>
</html>
"""
    return html, narration


def _scenes(title: str, sentences: list[str]) -> list[dict[str, Any]]:
    """One picture beat per sentence. The [[go]] mark sits on the word that moves the picture."""
    scenes: list[dict[str, Any]] = []
    for index, sentence in enumerate(sentences):
        motion, word = _motion(sentence)
        actor = _actor(sentence, title, word)
        kind = _place(sentence, title)
        label = _picture_label(word, actor, motion)
        watch, change = _beat_plan(sentence, title, kind, motion, actor)
        mark = _mark_word(sentence, word)
        scenes.append(
            {
                "id": f"s{index}",
                "kind": kind,
                "motion": motion,
                "actor": _clip(actor, 18),
                "label": label,
                "watch": watch,
                "change": change,
                "mark": mark,
                "beside": label,
                "caption": _clip(_period(sentence).rstrip("."), 72),
                "say": _marked(sentence, mark),
            }
        )
    return scenes


def _place(sentence: str, title: str) -> str:
    """Which drawn scene this sentence needs: a bus, a road, a person, a plant, and so on."""
    text = f"{title} {sentence}".lower()
    if re.search(r"\b(bus|buses|car|cars|truck|traffic)\b", text):
        return "bus"
    if re.search(r"\b(road|street|highway)\b", text):
        return "road"
    if re.search(r"\b(push|pull|pushes|pulls|cart|force)\b", text):
        return "push"
    if re.search(r"\b(storm|cyclone|cyclones|wind|cloud|clouds)\b", text):
        return "storm"
    plant = re.search(
        r"\b(leaf|leaves|plant|chlorophyll|photosynthesis|sugar|oxygen|stomata|carbon|root|roots|stem)\b",
        text,
    )
    if re.search(r"\b(sun|sunlight)\b", text) and not plant:
        return "sun"
    if re.search(r"\b(heat|warm|temperature)\b", text) and not plant:
        return "sun"
    if plant:
        return "plant"
    if re.search(r"\b(water|rain|river|sea|ocean)\b", text):
        return "water"
    return "person"


def _beat_plan(sentence: str, title: str, kind: str, motion: str, actor: str) -> tuple[str, str]:
    """What the eye watches, and the change that happens on the marked word."""
    spoken = _clip(_period(sentence).rstrip("."), 88)
    if kind == "bus":
        return "the bus", "The bus drives along the road."
    if kind == "road":
        return "the person on the road", "The person walks the road."
    if kind == "push":
        if motion == "pull":
            return "the person and the cart", "The pull draws the cart back."
        return "the person and the cart", "The push runs from the hands through the cart."
    if kind == "storm":
        return "the storm", "The storm turns over the coast."
    if kind == "plant" and motion == "push" and re.search(r"\bwater\b", sentence, re.I):
        return "water in the stem", "Water rises through the stem into the leaf."
    if kind == "plant" and re.search(r"\b(sun|sunlight)\b", sentence, re.I):
        return "sunlight on the leaf", spoken
    if kind == "water":
        return "the water", spoken
    if kind == "plant":
        return "the plant", spoken
    if kind == "sun":
        return "the sun", spoken
    return actor or title, spoken


def _mark_word(sentence: str, word: str) -> str:
    if word:
        return word
    for token in re.findall(r"[A-Za-z']+", sentence):
        if token.lower() not in {"a", "an", "the", "of", "and", "to", "in", "on"}:
            return token
    return "go"


def _picture_label(word: str, actor: str, motion: str) -> str:
    if (word or "").lower() in {"", "is", "are", "means", "called"} or motion == "show":
        label = actor or motion
    else:
        label = word or motion
    label = _clip(label, 18)
    return label[:1].upper() + label[1:] if label else motion


def _motion(sentence: str) -> tuple[str, str]:
    patterns = (
        (r"\bpulls?\b", "pull"),
        (r"\bpushes?\b", "push"),
        (r"\brises?\b|\brising\b", "rise"),
        (r"\bfalls?\b|\bfalling\b", "fall"),
        (r"\bspins?\b|\bturns?\b", "spin"),
        (r"\bshakes?\b|\bvibrat\w*", "shake"),
        (r"\btravels?\b|\bmoves?\b|\bflows?\b", "push"),
        (r"\bheat\b|\bwarm\w*|\btemperatur\w*", "heat"),
        (r"\b(?:is|are|means|called)\b", "show"),
    )
    for pattern, motion in patterns:
        found = re.search(pattern, sentence, re.I)
        if found:
            return motion, found.group(0)
    return "show", ""


def _actor(sentence: str, title: str, word: str) -> str:
    raw = sentence.strip().rstrip(".")
    if re.match(r"^(it|they|this|that)\b", raw, re.I):
        return title
    if not word:
        return title
    head = re.split(rf"\b{re.escape(word)}\b", raw, maxsplit=1, flags=re.I)[0]
    head = re.sub(r"^(a|an|the)\s+", "", head.strip(" ,"), flags=re.I).strip()
    if not head:
        return title
    return " ".join(head.split()[:3])


def _marked(sentence: str, word: str) -> str:
    text = _period(sentence)
    if not word:
        return f"[[go]]{text}"
    found = re.search(rf"\b{re.escape(word)}\b", text, re.I)
    if not found:
        return f"[[go]]{text}"
    return f"{text[:found.start()]}[[go]]{text[found.start():]}"


def lesson_for(title: str, points: list[str]) -> dict[str, Any]:
    shown = show_title(title)
    unique: list[str] = []
    for point in points:
        text = re.sub(r"\s+", " ", point).strip()
        if text and (not unique or text.lower() != unique[-1].lower()):
            unique.append(text)
    subject = shown
    asks = []
    for sentence in unique:
        ask = _parse(sentence, shown, subject, unique)
        subject = ask["subject"] or subject
        asks.append(ask)
    return {
        "title": shown,
        "opening": _period(unique[0]),
        "scenes": _scenes(shown, unique),
        "asks": asks,
    }


def _parse(sentence: str, title: str, carried: str, siblings: list[str]) -> dict[str, Any]:
    raw = re.sub(r"\s+", " ", sentence).strip().rstrip(".")
    others = [item for item in siblings if item.lower() != sentence.lower()]
    called = re.match(r"^(?P<x>.+?)\s+is called\s+(?P<y>.+)$", raw, re.I)
    if called:
        return _called(called.group("x"), called.group("y"), title, others)
    same = re.match(r"^(?P<x>.+?)\s+is not the same as\s+(?P<y>.+)$", raw, re.I)
    if same:
        return _not_same(same.group("x"), same.group("y"), title, carried)
    means = re.match(r"^(?P<x>.+?)\s+means\s+(?P<y>.+)$", raw, re.I)
    if means:
        return _means(means.group("x"), means.group("y"), others)
    is_line = re.match(r"^(?P<x>.+?)\s+(?:is|are)\s+(?P<y>.+)$", raw, re.I)
    if is_line:
        return _is_line(is_line.group("x"), is_line.group("y"), title, carried, others)
    verb = re.match(
        r"^(?:it|they|this|that)\s+(?P<rest>.+)$",
        raw,
        re.I,
    )
    if verb:
        return _does(carried or title, verb.group("rest"), others)
    headed = re.match(r"^(?P<x>.+?)\s+(?P<rest>(?:moves|flows|travels|pushes|pulls|shakes|rises|falls|grows|spins)\b.*)$", raw, re.I)
    if headed:
        return _does(headed.group("x"), headed.group("rest"), others)
    return _claim(title, raw, others)


def _called(definition: str, name: str, title: str, others: list[str]) -> dict[str, Any]:
    answer = _or_phrase(definition)
    true = f"{answer} is called a {_bare(name)}." if " " not in _bare(name) else f"{answer} is called {_bare(name)}."
    if _same(name, title):
        prompt = f"What is a {_bare(title).lower()}?" if " " not in _bare(title) else f"What is {_bare(title)}?"
        options = [answer]
        replies = [true]
        parts = _or_parts(definition)
        if len(parts) >= 2:
            for index, part in enumerate(parts[:2]):
                options.append(f"Only {_or_phrase(part)[0].lower()}{_or_phrase(part)[1:]}")
                other = parts[1 - index]
                replies.append(f"{_or_phrase(other)} counts as well. {true}")
        else:
            options, replies = _with_others(answer, true, others)
        return _pack(prompt, options, true, replies, title)
    prompt = f"What is {answer[0].lower()}{answer[1:]} called?"
    return _pack(prompt, [ _cap(name), *[_clip(_period(item).rstrip('.'), 80) for item in others[:2]] ], true, [true, true, true], definition)


def _is_line(subject: str, complement: str, title: str, carried: str, others: list[str]) -> dict[str, Any]:
    who = carried if _pronoun(subject) else subject
    if _same(who, title) or _same(subject, title):
        who = title
    answer = _cap(complement) if re.match(r"^(a|an|the)\b", complement, re.I) else _cap(complement)
    if re.match(r"^a |^an ", complement, re.I):
        answer = complement[0].upper() + complement[1:]
    true = f"{_cap(who)} is {complement}."
    bare = _bare(who)
    if re.match(r"^(a|an|the)\s+", who, re.I):
        prompt = f"What is {who[0].lower()}{who[1:]}?"
    elif " " not in bare:
        prompt = f"What is {bare.lower()}?"
    else:
        prompt = f"What is {who}?"
    options, replies = _with_others(answer, true, others)
    return _pack(prompt, options, true, replies, who)


def _does(subject: str, rest: str, others: list[str]) -> dict[str, Any]:
    who = subject.strip()
    action = rest.strip().rstrip(".")
    true = f"{_cap(who)} {action[0].lower()}{action[1:]}."
    prompt = f"What does {_bare(who).lower()} do?"
    answer = _cap(action)
    options, replies = _with_others(answer, true, others)
    return _pack(prompt, options, true, replies, who)


def _means(subject: str, complement: str, others: list[str]) -> dict[str, Any]:
    true = f"{_cap(subject)} means {complement}."
    prompt = f"What does {_bare(subject).lower()} mean?"
    answer = _cap(complement) if re.match(r"^(a|an|the)\b", complement, re.I) else _cap(complement)
    if re.match(r"^(a|an|the)\b", complement, re.I):
        answer = complement[0].upper() + complement[1:]
    options, replies = _with_others(answer, true, others)
    return _pack(prompt, options, true, replies, subject)


def _not_same(subject: str, other: str, title: str, carried: str) -> dict[str, Any]:
    who = carried if _pronoun(subject) else subject
    if _same(who, title):
        who = title
    true = f"{_cap(who)} is not the same as {other}."
    prompt = f"Is {_bare(who).lower()} the same as {other}?"
    return _pack(prompt, ["No", "Yes", _cap(other)], true, [true, true, true], who)


def _claim(title: str, raw: str, others: list[str]) -> dict[str, Any]:
    true = _period(raw)
    prompt = f"Which of these is true of {_bare(title).lower()}?"
    options, replies = _with_others(_clip(true.rstrip("."), 90), true, others)
    return _pack(prompt, options, true, replies, title)


def _with_others(answer: str, true: str, others: list[str]) -> tuple[list[str], list[str]]:
    options = [answer]
    replies = [true]
    for other in others:
        if len(options) >= 3:
            break
        label = _clip(_period(other).rstrip("."), 80)
        if label.lower() == answer.lower():
            continue
        options.append(label)
        replies.append(f"{_period(other)} {true}")
    if len(options) < 3:
        negated = _negate(answer)
        if negated.lower() not in {item.lower() for item in options}:
            options.append(negated)
            replies.append(true)
    while len(options) < 3:
        options.append(f"Not {answer[0].lower()}{answer[1:]}")
        replies.append(true)
    return options, replies


def _pack(prompt: str, options: list[str], yes: str, replies: list[str], subject: str) -> dict[str, Any]:
    cleaned = []
    seen: set[str] = set()
    paired: list[str] = []
    for option, reply in zip(options, replies):
        key = option.lower()
        if key in seen:
            continue
        seen.add(key)
        cleaned.append(option)
        paired.append(reply)
    while len(cleaned) < 3:
        extra = f"Not {cleaned[0][0].lower()}{cleaned[0][1:]}"
        if extra.lower() in seen:
            extra = f"{extra} ({len(cleaned)})"
        seen.add(extra.lower())
        cleaned.append(extra)
        paired.append(yes)
    no: list[str | None] = []
    for index, reply in enumerate(paired[:3]):
        no.append(None if index == 0 else reply or yes)
    return {
        "subject": subject,
        "prompt": prompt,
        "options": cleaned[:3],
        "correct": 0,
        "yes": yes,
        "no": no,
    }


def _or_phrase(text: str) -> str:
    made = _or_answer(text)
    if made:
        return made
    if re.match(r"^(a|an|the)\b", text.strip(), re.I):
        value = text.strip()
        return value[0].upper() + value[1:]
    return "A " + _bare(text)


def _or_answer(text: str) -> str:
    if not re.search(r"\bor\b", text, re.I):
        return ""
    left, right = re.split(r"\s+or\s+", text, maxsplit=1, flags=re.I)
    head, _, tail = right.partition(" of ")
    suffix = f" of {tail}" if tail else ""
    return f"A {_bare(left)} or a {_bare(head)}{suffix}"


def _or_parts(text: str) -> list[str]:
    if not re.search(r"\bor\b", text, re.I):
        return []
    left, right = re.split(r"\s+or\s+", text, maxsplit=1, flags=re.I)
    head, _, tail = right.partition(" of ")
    suffix = f" of {tail}" if tail else ""
    return [f"{_bare(left)}{suffix}", f"{_bare(head)}{suffix}"]


def _negate(answer: str) -> str:
    if answer.lower().startswith("not "):
        return answer[4:].capitalize()
    return f"Not {answer[0].lower()}{answer[1:]}"


def _pronoun(text: str) -> bool:
    return bool(re.match(r"^(it|they|this|that)$", text.strip(), re.I))


def _same(left: str, right: str) -> bool:
    return re.sub(r"[^a-z0-9]+", "", left.lower()) == re.sub(r"[^a-z0-9]+", "", right.lower())


def _bare(text: str) -> str:
    return re.sub(r"^(a|an|the)\s+", "", re.sub(r"\s+", " ", text).strip(), flags=re.I)


def _cap(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return text
    return text[0].upper() + text[1:]


def _period(text: str) -> str:
    text = _cap(re.sub(r"\s+", " ", text).strip().rstrip("."))
    return f"{text}." if text else ""


def _clip(text: str, limit: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = text[:limit].rsplit(" ", 1)[0].rstrip(",;:")
    return cut or text[:limit]
