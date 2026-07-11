#!/usr/bin/env python3
import argparse
import hashlib
import json
import math
import re
import textwrap
from pathlib import Path


COLORS = {
    "canvas": "#111214",
    "stroke": "#E7E3DC",
    "text": "#F0ECE5",
    "muted": "#C9C3BA",
    "fills": ["#6E2D2D", "#564783", "#064B1A", "#693472", "#623400", "#053B2B", "#174A68"],
}

PATTERN_ITEM_LIMITS = {
    "ladder": (2, 6),
    "thesis-board": (4, 8),
    "process": (2, 5),
    "compare": (2, 8),
    "compare-list": (4, 8),
    "choice-flow": (7, 8),
    "hub": (2, 8),
    "connections": (2, 7),
    "tree": (5, 8),
    "cycle": (5, 7),
    "anatomy": (2, 8),
    "stack": (2, 7),
    "matrix": (4, 4),
    "cards": (2, 8),
    "timeline": (2, 8),
    "overview-infographic": (7, 12),
}


def stable_id(prefix, *parts):
    raw = "|".join(str(part) for part in parts)
    return f"{prefix}_{hashlib.sha1(raw.encode('utf-8')).hexdigest()[:12]}"


def seed_for(*parts):
    raw = "|".join(str(part) for part in parts)
    return int(hashlib.sha1(raw.encode("utf-8")).hexdigest()[:8], 16) % 1000000


def wrap_text(text, width=26):
    text = text.strip()
    if not text:
        return ""
    if "\n" in text:
        return "\n".join(wrap_text(part, width) for part in text.splitlines())
    text = re.sub(r"\s+", " ", text)
    if not re.search(r"[\u4e00-\u9fff]", text):
        return "\n".join(textwrap.wrap(text, width=width, break_long_words=False))

    # Mixed Chinese/English labels are common in tool lists. Keep ASCII product
    # names intact so labels like "Claude" or "Get笔记" are not split mid-word.
    tokens = re.findall(r"[A-Za-z0-9_+./-]+|[\u4e00-\u9fff]|[^\s]", text)
    max_units = max(10, width)
    lines = []
    current = ""
    current_units = 0
    for token in tokens:
        token_units = len(token) if re.match(r"^[A-Za-z0-9_+./-]+$", token) else 2
        if current and current_units + token_units > max_units:
            lines.append(current)
            current = token
            current_units = token_units
        else:
            current += token
            current_units += token_units
    if current:
        lines.append(current)
    return "\n".join(lines)


def base_element(kind, x, y, w, h, key):
    return {
        "id": stable_id(kind, key, x, y, w, h),
        "type": kind,
        "x": x,
        "y": y,
        "width": w,
        "height": h,
        "angle": 0,
        "strokeColor": COLORS["stroke"],
        "backgroundColor": "transparent",
        "fillStyle": "solid",
        "strokeWidth": 2,
        "strokeStyle": "solid",
        "roughness": 1,
        "opacity": 100,
        "groupIds": [],
        "frameId": None,
        "roundness": {"type": 3} if kind in {"rectangle", "diamond"} else None,
        "seed": seed_for(kind, key),
        "version": 1,
        "versionNonce": seed_for("nonce", kind, key),
        "isDeleted": False,
        "boundElements": None,
        "updated": 1,
        "link": None,
        "locked": False,
    }


def rect(x, y, w, h, fill, key):
    el = base_element("rectangle", x, y, w, h, key)
    el["backgroundColor"] = fill
    return el


def ellipse(x, y, w, h, fill, key):
    el = base_element("ellipse", x, y, w, h, key)
    el["backgroundColor"] = fill
    return el


def diamond(x, y, w, h, fill, key):
    el = base_element("diamond", x, y, w, h, key)
    el["backgroundColor"] = fill
    return el


def text(x, y, value, size, key, color=None, w=320, align="left"):
    value = value.strip()
    line_count = max(1, value.count("\n") + 1)
    el = base_element("text", x, y, w, line_count * size * 1.25, key)
    el.update(
        {
            "strokeColor": color or COLORS["text"],
            "backgroundColor": "transparent",
            "text": value,
            "fontSize": size,
            "fontFamily": 1,
            "textAlign": align,
            "verticalAlign": "top",
            "containerId": None,
            "originalText": value,
            "autoResize": True,
            "lineHeight": 1.25,
        }
    )
    return el


def arrow(x1, y1, x2, y2, key):
    el = base_element("arrow", x1, y1, x2 - x1, y2 - y1, key)
    el.update(
        {
            "points": [[0, 0], [x2 - x1, y2 - y1]],
            "lastCommittedPoint": None,
            "startBinding": None,
            "endBinding": None,
            "startArrowhead": None,
            "endArrowhead": "arrow",
        }
    )
    return el


def dashed_arrow(x1, y1, x2, y2, key):
    el = arrow(x1, y1, x2, y2, key)
    el["strokeStyle"] = "dashed"
    return el


def line(x1, y1, x2, y2, key):
    el = base_element("line", x1, y1, x2 - x1, y2 - y1, key)
    el["points"] = [[0, 0], [x2 - x1, y2 - y1]]
    return el


def mark_x(cx, cy, size, key):
    first = line(cx - size / 2, cy - size / 2, cx + size / 2, cy + size / 2, f"{key}-a")
    second = line(cx + size / 2, cy - size / 2, cx - size / 2, cy + size / 2, f"{key}-b")
    for el in (first, second):
        el["strokeColor"] = "#FF7B83"
        el["strokeWidth"] = 9
    return [first, second]


def parse_input(raw):
    lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
    title = "未命名图示"
    subtitle = ""
    items = []
    title_from_heading = False

    for line in lines:
        if line.startswith("#"):
            title = line.lstrip("#").strip()
            title_from_heading = True
            break
    else:
        title = re.sub(r"^[\-*\d.、\s]+", "", lines[0]) if lines else title

    body_lines = []
    for line in lines:
        clean = re.sub(r"^#{1,6}\s*", "", line).strip()
        if clean == title:
            continue
        body_lines.append(line)

    for index, line in enumerate(body_lines):
        clean = re.sub(r"^[\-*]\s+", "", line)
        clean = re.sub(r"^\d+[.)、]\s*", "", clean)
        if not clean:
            continue
        if title_from_heading and index == 0 and not re.match(r"^(?:[-*]\s+|\d+[.)、]\s*)", line):
            subtitle = clean
            continue
        if "|" in clean:
            label, note = [part.strip() for part in clean.split("|", 1)]
        elif ":" in clean and len(clean.split(":", 1)[0]) < 32:
            label, note = [part.strip() for part in clean.split(":", 1)]
        elif "：" in clean and len(clean.split("：", 1)[0]) < 32:
            label, note = [part.strip() for part in clean.split("：", 1)]
        else:
            label, note = clean, ""
        if len(label) > 56 and not re.search(r"[\u4e00-\u9fff]", label):
            words = label.split()
            label = " ".join(words[:7])
            note = note or " ".join(words[7:16])
        elif len(label) > 24 and re.search(r"[\u4e00-\u9fff]", label):
            note = note or label[24:44]
            label = label[:24]
        items.append({"label": label, "note": note})

    if items and not subtitle:
        first_note = items[0]["note"]
        if first_note and len(items) > 3:
            subtitle = first_note
    return title, subtitle, items


def parse_overview_input(raw):
    title, subtitle, _ = parse_input(raw)
    sections = []
    current = None
    for line in raw.splitlines():
        stripped = line.strip()
        if stripped.startswith("## "):
            current = {"title": stripped[3:].strip(), "items": []}
            sections.append(current)
            continue
        if current is None or not re.match(r"^(?:[-*]\s+|\d+[.)、]\s*)", stripped):
            continue
        clean = re.sub(r"^(?:[-*]\s+|\d+[.)、]\s*)", "", stripped)
        if "|" in clean:
            label, note = [part.strip() for part in clean.split("|", 1)]
        else:
            label, note = clean, ""
        current["items"].append({"label": label, "note": note})
    return title, subtitle, sections


def validate_items(pattern, items):
    minimum, maximum = PATTERN_ITEM_LIMITS[pattern]
    count = len(items)
    if minimum <= count <= maximum:
        return
    expected = str(minimum) if minimum == maximum else f"{minimum}-{maximum}"
    raise ValueError(f"pattern '{pattern}' requires {expected} nodes, got {count}")


def header(title_value, subtitle_value):
    elements = [
        text(80, 55, wrap_text(title_value, 34), 36, "title", w=760),
        line(80, 145, 1180, 145, "divider"),
    ]
    if subtitle_value:
        elements.insert(1, text(82, 112, wrap_text(subtitle_value, 62), 18, "subtitle", COLORS["muted"], w=900))
    return elements


def draw_ladder(items):
    elements = []
    base_x, base_y = 95, 650
    bar_h, gap = 70, 26
    for idx, item in enumerate(items):
        y = base_y - idx * (bar_h + gap)
        x = base_x + idx * 55
        w = 320 + idx * 145
        fill = COLORS["fills"][idx % len(COLORS["fills"])]
        elements.append(rect(x, y, w, bar_h, fill, f"ladder-{idx}"))
        elements.append(text(x + 26, y + 22, wrap_text(item["label"], 28), 20, f"label-{idx}", w=w - 52, align="center"))
        if item["note"]:
            elements.append(text(x + w + 25, y + 20, wrap_text(item["note"], 24), 18, f"note-{idx}", COLORS["muted"], w=280))
    return elements


def draw_thesis_board(items):
    elements = []
    top = items[:4]
    x0, y0 = 105, 235
    box_w, box_h, gap = 215, 72, 40
    for idx, item in enumerate(top[:4]):
        x = x0 + idx * (box_w + gap)
        elements.append(rect(x, y0, box_w, box_h, COLORS["fills"][idx % len(COLORS["fills"])], f"thesis-top-{idx}"))
        elements.append(text(x + 18, y0 + 20, wrap_text(item["label"], 16), 17, f"thesis-top-label-{idx}", w=box_w - 36, align="center"))
        if idx < 3:
            elements.append(arrow(x + box_w + 6, y0 + box_h / 2, x + box_w + gap - 8, y0 + box_h / 2, f"thesis-top-arrow-{idx}"))

    relation = items[4:7] if len(items) > 4 else top[:3]
    mid_y = 405
    for idx, item in enumerate(relation[:3]):
        x = 150 + idx * 365
        elements.append(rect(x, mid_y, 280, 86, COLORS["fills"][(idx + 1) % len(COLORS["fills"])], f"thesis-mid-{idx}"))
        elements.append(text(x + 22, mid_y + 24, wrap_text(item["note"] or item["label"], 23), 18, f"thesis-mid-label-{idx}", w=236, align="center"))
        if idx < 2:
            elements.append(text(x + 300, mid_y + 30, "->", 24, f"thesis-mid-arrow-{idx}", COLORS["muted"], w=40, align="center"))

    takeaway = items[-1]["note"] or items[-1]["label"]
    elements.append(rect(280, 620, 720, 92, COLORS["fills"][4], "thesis-takeaway"))
    elements.append(text(330, 646, wrap_text(takeaway, 46), 21, "thesis-takeaway-label", w=620, align="center"))
    return elements


def draw_overview_infographic(sections):
    elements = []
    section_count = len(sections)
    row_gap = 28
    row_height = 158 if section_count <= 3 else 142
    start_y = 180
    content_x = 245
    content_w = 950

    for section_idx, section in enumerate(sections):
        y = start_y + section_idx * (row_height + row_gap)
        items = section["items"]
        elements.append(text(80, y + 10, wrap_text(section["title"], 12), 21, f"overview-section-title-{section_idx}", COLORS["muted"], w=145))
        gap = 22
        card_w = (content_w - gap * (len(items) - 1)) / len(items)
        card_h = row_height - 22
        for item_idx, item in enumerate(items):
            x = content_x + item_idx * (card_w + gap)
            fill = COLORS["fills"][(section_idx * 2 + item_idx) % len(COLORS["fills"])]
            label_wrap = max(18, min(40, int(card_w / 12)))
            note_wrap = max(20, min(60, int(card_w / 12)))
            elements.append(rect(x, y, card_w, card_h, fill, f"overview-card-{section_idx}-{item_idx}"))
            elements.append(text(x + 18, y + 24, wrap_text(item["label"], label_wrap), 19, f"overview-card-label-{section_idx}-{item_idx}", w=card_w - 36, align="center"))
            if item["note"]:
                elements.append(text(x + 18, y + 78, wrap_text(item["note"], note_wrap), 14, f"overview-card-note-{section_idx}-{item_idx}", COLORS["muted"], w=card_w - 36, align="center"))
        if section_idx < section_count - 1:
            divider_y = y + row_height + row_gap / 2
            elements.append(line(80, divider_y, 1195, divider_y, f"overview-section-divider-{section_idx}"))
    return elements


def draw_process(items):
    elements = []
    x, y = 90, 285
    card_w, card_h, gap = 220, 112, 55
    for idx, item in enumerate(items[:5]):
        cx = x + idx * (card_w + gap)
        elements.append(rect(cx, y, card_w, card_h, COLORS["fills"][idx % len(COLORS["fills"])], f"process-{idx}"))
        elements.append(text(cx + 18, y + 24, wrap_text(item["label"], 18), 20, f"label-{idx}", w=card_w - 36, align="center"))
        if item["note"]:
            elements.append(text(cx + 10, y + card_h + 28, wrap_text(item["note"], 22), 17, f"note-{idx}", COLORS["muted"], w=card_w))
        if idx < min(len(items), 5) - 1:
            elements.append(arrow(cx + card_w + 10, y + card_h / 2, cx + card_w + gap - 12, y + card_h / 2, f"arrow-{idx}"))
    return elements


def draw_cycle(items):
    elements = []
    center = items[0]
    steps = items[1:]

    cx, cy = 640, 505
    elements.append(ellipse(cx - 155, cy - 70, 310, 140, COLORS["fills"][1], "cycle-center"))
    elements.append(text(cx - 118, cy - 24, wrap_text(center["label"], 22), 24, "cycle-center-label", w=236, align="center"))
    positions = [(330, 315), (640, 245), (950, 315), (1000, 620), (640, 755), (280, 620)]
    count = min(len(steps), 6)
    for idx, item in enumerate(steps[:count]):
        x, y = positions[idx]
        elements.append(rect(x - 120, y - 42, 240, 84, COLORS["fills"][(idx + 2) % len(COLORS["fills"])], f"cycle-step-{idx}"))
        elements.append(text(x - 95, y - 15, wrap_text(item["label"], 18), 17, f"cycle-step-label-{idx}", w=190, align="center"))
        nx, ny = positions[(idx + 1) % count]
        elements.append(arrow(x + (60 if nx > x else -60), y + (30 if ny > y else -30), nx + (-60 if nx > x else 60), ny + (-30 if ny > y else 30), f"cycle-arrow-{idx}"))
        elements.append(arrow(x + (35 if cx > x else -35), y + (25 if cy > y else -25), cx + (-115 if cx > x else 115), cy + (-40 if cy > y else 40), f"cycle-to-center-{idx}"))
    return elements


def draw_anatomy(items):
    elements = []
    root = items[0]
    parts = items[1:]
    cx, top_y = 640, 235
    elements.append(rect(cx - 180, top_y, 360, 82, COLORS["fills"][2], "anatomy-root"))
    elements.append(text(cx - 135, top_y + 24, wrap_text(root["label"], 24), 22, "anatomy-root-label", w=270, align="center"))
    positions = [(230, 395), (475, 395), (720, 395), (965, 395), (350, 565), (640, 565), (930, 565), (640, 725)]
    for idx, item in enumerate(parts[:8]):
        x, y = positions[idx]
        elements.append(arrow(cx, top_y + 82, x, y, f"anatomy-arrow-{idx}"))
        elements.append(rect(x - 115, y, 230, 78, COLORS["fills"][(idx + 3) % len(COLORS["fills"])], f"anatomy-part-{idx}"))
        elements.append(text(x - 92, y + 22, wrap_text(item["label"], 16), 18, f"anatomy-label-{idx}", w=184, align="center"))
    if root.get("note"):
        elements.append(text(365, 835, wrap_text(root["note"], 46), 19, "anatomy-note", COLORS["muted"], w=550, align="center"))
    return elements


def draw_stack(items):
    elements = []
    stack_items = items
    x, y = 340, 245
    w, h, gap = 600, 70, 20
    for idx, item in enumerate(stack_items[:7]):
        yy = y + idx * (h + gap)
        elements.append(rect(x, yy, w, h, COLORS["fills"][idx % len(COLORS["fills"])], f"stack-{idx}"))
        elements.append(text(x + 35, yy + 20, wrap_text(item["label"], 42), 20, f"stack-label-{idx}", w=w - 70, align="center"))
        if item.get("note"):
            elements.append(text(x + w + 28, yy + 19, wrap_text(item["note"], 20), 16, f"stack-note-{idx}", COLORS["muted"], w=210))
    elements.append(text(245, y + 10, "最高", 16, "stack-high", COLORS["muted"], w=80, align="center"))
    elements.append(text(250, y + (min(len(stack_items), 7) - 1) * (h + gap) + 25, "最低", 16, "stack-low", COLORS["muted"], w=80, align="center"))
    return elements


def draw_compare(items):
    elements = []
    left = items[0::2] or items[:1]
    right = items[1::2] or items[1:2]
    elements.append(line(640, 220, 640, 650, "compare-divider"))
    for side, group, x in [("left", left[:4], 110), ("right", right[:4], 710)]:
        elements.append(text(x, 205, "之前" if side == "left" else "之后", 24, f"{side}-head", COLORS["muted"], w=360))
        for idx, item in enumerate(group):
            y = 260 + idx * 100
            elements.append(rect(x, y, 430, 72, COLORS["fills"][(idx + (3 if side == "right" else 0)) % len(COLORS["fills"])], f"{side}-{idx}"))
            elements.append(text(x + 20, y + 20, wrap_text(item["label"], 26), 19, f"{side}-label-{idx}", w=390))
            if item["note"]:
                elements.append(text(x + 455, y + 18, wrap_text(item["note"], 18), 16, f"{side}-note-{idx}", COLORS["muted"], w=150))
    elements.append(arrow(570, 438, 704, 438, "compare-arrow"))
    return elements


def draw_compare_list(items):
    elements = []
    mid = max(2, math.ceil(len(items) / 2))
    left_header = items[0]
    right_header = items[mid]
    left_rows = items[1:mid]
    right_rows = items[mid + 1 :] if mid < len(items) else items[mid:]

    columns = [
        {"x": 160, "header": left_header, "rows": left_rows[:6], "fill": COLORS["fills"][4], "row_fill": "#1F1F22"},
        {"x": 760, "header": right_header, "rows": right_rows[:6], "fill": COLORS["fills"][3], "row_fill": "#221D2B"},
    ]
    for col_idx, col in enumerate(columns):
        x = col["x"]
        elements.append(rect(x, 215, 455, 88, col["fill"], f"compare-list-head-{col_idx}"))
        elements.append(text(x + 35, 244, wrap_text(col["header"]["label"], 26), 27, f"compare-list-head-label-{col_idx}", w=385, align="center"))
        for idx, row in enumerate(col["rows"]):
            y = 365 + idx * 62
            elements.append(rect(x + 60, y, 335, 43, col["row_fill"], f"compare-list-row-{col_idx}-{idx}"))
            elements.append(text(x + 86, y + 12, wrap_text(row["label"], 24), 15, f"compare-list-row-label-{col_idx}-{idx}", w=283, align="center"))
        note = col["header"].get("note") or (col["rows"][-1].get("note") if col["rows"] else "")
        if note:
            elements.append(text(x + 58, 760, wrap_text(note, 28), 20, f"compare-list-note-{col_idx}", COLORS["muted"], w=340))
    return elements


def draw_choice_flow(items):
    elements = []
    left = items[:6]
    right = items[6:]

    elements.append(text(470, 175, "推荐路径", 26, "choice-left-title", COLORS["text"], w=360, align="center"))
    elements.append(text(855, 175, "偷懒路径", 26, "choice-right-title", COLORS["text"], w=360, align="center"))
    star = text(360, 192, "*", 70, "choice-star", "#B8882A", w=80, align="center")
    elements.append(star)
    elements.extend(mark_x(1015, 220, 100, "choice-x"))

    x = 520
    y_positions = [260, 385, 500, 625, 760]
    elements.append(ellipse(x - 140, y_positions[0], 280, 96, COLORS["fills"][6], "choice-start"))
    elements.append(text(x - 112, y_positions[0] + 26, wrap_text(left[0]["label"], 20), 20, "choice-start-label", w=224, align="center"))
    for idx, y in enumerate(y_positions[1:3], start=1):
        elements.append(arrow(x, y_positions[idx - 1] + 96, x, y, f"choice-arrow-{idx}"))
        elements.append(rect(x - 135, y, 270, 70, "#1F1F22", f"choice-step-{idx}"))
        elements.append(text(x - 112, y + 20, wrap_text(left[idx]["label"], 18), 18, f"choice-step-label-{idx}", w=224, align="center"))

    elements.append(arrow(x, y_positions[2] + 70, x, y_positions[3], "choice-to-diamond"))
    elements.append(diamond(x - 115, y_positions[3], 230, 130, COLORS["fills"][0], "choice-decision"))
    elements.append(text(x - 82, y_positions[3] + 42, wrap_text(left[3]["label"], 14), 18, "choice-decision-label", w=164, align="center"))
    elements.append(text(x - 178, y_positions[3] + 68, "是", 16, "choice-yes", COLORS["muted"], w=80, align="center"))
    elements.append(dashed_arrow(x + 115, y_positions[3] + 64, x + 245, y_positions[2] + 35, "choice-iterate-arrow"))
    elements.append(rect(x + 250, y_positions[2] + 5, 175, 58, "transparent", "choice-iterate"))
    elements.append(text(x + 272, y_positions[2] + 23, "继续迭代", 16, "choice-iterate-label", COLORS["muted"], w=130, align="center"))
    elements.append(text(x + 170, y_positions[3] + 46, "否", 15, "choice-no", COLORS["muted"], w=40, align="center"))
    elements.append(arrow(x, y_positions[3] + 130, x, y_positions[4], "choice-final-arrow"))
    elements.append(ellipse(x - 125, y_positions[4], 250, 92, COLORS["fills"][2], "choice-final"))
    elements.append(text(x - 100, y_positions[4] + 24, wrap_text(left[4]["label"], 18), 19, "choice-final-label", w=200, align="center"))

    rx = 1015
    elements.append(ellipse(rx - 135, 275, 270, 92, COLORS["fills"][6], "choice-bad-start"))
    elements.append(text(rx - 105, 303, wrap_text(right[0]["label"], 19), 19, "choice-bad-label", w=210, align="center"))
    note = right[0].get("note") or right[0]["label"]
    elements.append(arrow(rx, 370, rx + 60, 485, "choice-bad-note-arrow"))
    elements.append(text(rx - 80, 500, wrap_text(note, 28), 25, "choice-bad-note", COLORS["text"], w=420))
    elements.append(arrow(rx + 80, 625, rx + 80, 780, "choice-bad-down"))
    elements.append(ellipse(rx - 55, 790, 270, 92, COLORS["fills"][2], "choice-bad-final"))
    elements.append(text(rx - 28, 817, wrap_text(right[-1]["label"], 18), 19, "choice-bad-final-label", w=216, align="center"))

    if len(items) > 1 and items[1].get("note"):
        elements.append(text(90, 250, wrap_text(items[1]["note"], 20), 17, "choice-side-note", COLORS["muted"], w=220))
    return elements


def draw_hub(items):
    elements = []
    center_x, center_y = 640, 430
    center_label = items[0]["label"]
    satellites = items[1:]
    positions = [
        (470, 205),
        (820, 205),
        (980, 370),
        (860, 610),
        (520, 660),
        (270, 520),
        (230, 330),
        (640, 215),
    ]
    box_w, box_h = 250, 86
    visible = satellites[:8]

    for idx, _item in enumerate(visible):
        x, y = positions[idx]
        elements.append(line(center_x, center_y, x + box_w / 2, y + box_h / 2, f"hub-line-{idx}"))

    elements.append(ellipse(center_x - 170, center_y - 70, 340, 140, COLORS["fills"][1], "hub-center"))
    elements.append(text(center_x - 130, center_y - 30, wrap_text(center_label, 18), 23, "hub-center-label", w=260, align="center"))

    for idx, item in enumerate(visible):
        x, y = positions[idx]
        elements.append(rect(x, y, box_w, box_h, COLORS["fills"][(idx + 1) % len(COLORS["fills"])], f"hub-{idx}"))
        label = item["label"] if re.match(r"^\d+\b", item["label"]) else f"{idx + 1}\n{item['label']}"
        elements.append(text(x + 18, y + 13, wrap_text(label, 16), 17, f"hub-label-{idx}", w=box_w - 36, align="center"))
    return elements


def draw_connections(items):
    elements = []
    root = items[0]
    connectors = items[1:]

    if root.get("note"):
        elements.append(text(150, 210, "背景", 26, "conn-context-title", COLORS["text"], w=360))
        elements.append(rect(150, 265, 500, 128, "#1F1F22", "conn-context"))
        elements.append(text(172, 292, wrap_text(root["note"], 48), 17, "conn-context-copy", COLORS["muted"], w=456))

    elements.append(rect(235, 525, 310, 118, COLORS["fills"][4], "conn-root"))
    elements.append(text(285, 562, wrap_text(root["label"], 20), 30, "conn-root-label", w=210, align="center"))

    stack_x = 760
    stack_y = 245
    gap = 112
    for idx, item in enumerate(connectors[:6]):
        y = stack_y + idx * gap
        fill = COLORS["fills"][6] if idx < 3 else COLORS["fills"][1]
        elements.append(dashed_arrow(545, 584, stack_x, y + 45, f"conn-dashed-{idx}"))
        elements.append(rect(stack_x, y, 250, 82, fill, f"conn-plugin-{idx}"))
        elements.append(text(stack_x + 25, y + 24, wrap_text(item["label"], 18), 22, f"conn-plugin-label-{idx}", w=200, align="center"))
        if item.get("note"):
            out_x = 1135
            elements.append(arrow(stack_x + 250, y + 41, out_x, y + 41, f"conn-output-arrow-{idx}"))
            elements.append(rect(out_x, y - 2, 305, 86, COLORS["fills"][5], f"conn-output-{idx}"))
            elements.append(text(out_x + 25, y + 24, wrap_text(item["note"], 23), 20, f"conn-output-label-{idx}", w=255, align="center"))

    return elements


def draw_tree(items):
    elements = []
    root = items[0]
    branches = items[1:]
    branch_count = 2 if len(branches) <= 5 else 3
    columns = [310, 970] if branch_count == 2 else [250, 640, 1030]
    root_x, root_y = 640, 255

    elements.append(ellipse(root_x - 155, root_y - 48, 310, 96, COLORS["fills"][6], "tree-root"))
    elements.append(text(root_x - 118, root_y - 14, wrap_text(root["label"], 24), 23, "tree-root-label", w=236, align="center"))

    grouped = [[] for _ in range(branch_count)]
    for idx, item in enumerate(branches[:9]):
        grouped[idx % branch_count].append(item)

    for col_idx, group in enumerate(grouped):
        if not group:
            continue
        x = columns[col_idx]
        branch = group[0]
        heading = branch["note"] if branch["note"] and len(branch["note"]) <= 32 else branch["label"]
        elements.append(text(x - 180, 340, f'"{wrap_text(heading, 18)}"', 27, f"tree-side-title-{col_idx}", COLORS["text"], w=360, align="center"))
        elements.append(arrow(root_x + (-70 if x < root_x else 70), root_y + 52, x, 405, f"tree-root-arrow-{col_idx}"))
        elements.append(rect(x - 165, 405, 330, 84, COLORS["fills"][col_idx + 1], f"tree-branch-{col_idx}"))
        elements.append(text(x - 135, 430, wrap_text(branch["label"], 22), 20, f"tree-branch-label-{col_idx}", w=270, align="center"))

        mid_y = 575
        elements.append(arrow(x, 490, x, mid_y, f"tree-down-{col_idx}"))
        elements.append(rect(x - 170, mid_y, 340, 76, "#1F1F22", f"tree-mid-{col_idx}"))
        mid_label = branch["note"] if branch["note"] and branch["note"] != heading else branch["label"]
        elements.append(text(x - 135, mid_y + 22, wrap_text(mid_label, 24), 18, f"tree-mid-label-{col_idx}", w=270, align="center"))

        children = group[1:3]
        child_y = 735
        child_gap = 190 if len(children) == 2 else 0
        child_start = x - child_gap / 2
        for child_idx, child in enumerate(children[:2]):
            cx = child_start + child_idx * child_gap
            elements.append(arrow(x + (-48 if child_idx == 0 else 48), mid_y + 76, cx, child_y, f"tree-child-arrow-{col_idx}-{child_idx}"))
            elements.append(rect(cx - 118, child_y, 236, 68, COLORS["fills"][(col_idx + child_idx + 3) % len(COLORS["fills"])], f"tree-child-{col_idx}-{child_idx}"))
            elements.append(text(cx - 96, child_y + 20, wrap_text(child["label"], 16), 17, f"tree-child-label-{col_idx}-{child_idx}", w=192, align="center"))

    if root.get("note"):
        elements.append(rect(450, 900, 380, 68, COLORS["fills"][2], "tree-summary"))
        elements.append(text(480, 921, wrap_text(root["note"], 28), 20, "tree-summary-label", w=320, align="center"))
    return elements


def draw_matrix(items):
    elements = [line(640, 230, 640, 660, "matrix-v"), line(190, 445, 1090, 445, "matrix-h")]
    positions = [(220, 255), (680, 255), (220, 475), (680, 475)]
    for idx, item in enumerate(items):
        x, y = positions[idx]
        elements.append(rect(x, y, 360, 140, COLORS["fills"][idx % len(COLORS["fills"])], f"matrix-{idx}"))
        elements.append(text(x + 24, y + 35, wrap_text(item["label"], 24), 22, f"matrix-label-{idx}", w=312, align="center"))
        if item["note"]:
            elements.append(text(x + 28, y + 92, wrap_text(item["note"], 26), 15, f"matrix-note-{idx}", COLORS["muted"], w=304, align="center"))
    return elements


def draw_cards(items):
    elements = []
    cols = 3 if len(items) > 4 else 2
    card_w, card_h = (310, 128) if cols == 3 else (430, 130)
    start_x = 125 if cols == 3 else 185
    start_y = 225
    gap_x, gap_y = 55, 42
    for idx, item in enumerate(items):
        row, col = divmod(idx, cols)
        x = start_x + col * (card_w + gap_x)
        y = start_y + row * (card_h + gap_y)
        elements.append(rect(x, y, card_w, card_h, COLORS["fills"][idx % len(COLORS["fills"])], f"card-{idx}"))
        elements.append(text(x + 22, y + 26, wrap_text(item["label"], 22), 21, f"card-label-{idx}", w=card_w - 44, align="center"))
        if item["note"]:
            elements.append(text(x + 24, y + 82, wrap_text(item["note"], 28), 15, f"card-note-{idx}", COLORS["muted"], w=card_w - 48, align="center"))
    return elements


def draw_timeline(items):
    elements = [line(130, 330, 1150, 330, "timeline-line")]
    count = max(2, min(len(items), 10))
    step = 1020 / max(1, count - 1)
    for idx, item in enumerate(items[:count]):
        x = 130 + idx * step
        is_endpoint = idx in {0, count - 1}
        fill = COLORS["fills"][2] if is_endpoint else COLORS["fills"][4]
        elements.append(ellipse(x - 34, 296, 68, 68, fill, f"time-circle-{idx}"))
        elements.append(text(x - 25, 317, wrap_text(item["label"], 6), 16, f"time-circle-label-{idx}", w=50, align="center"))
        caption = item["note"]
        if caption:
            elements.append(text(x - 55, 390, wrap_text(caption, 14), 14, f"time-caption-{idx}", COLORS["muted"], w=110, align="center"))
    beat = items[-1].get("note")
    if beat:
        elements.append(rect(295, 610, 690, 122, COLORS["fills"][6], "timeline-beat"))
        elements.append(text(340, 634, wrap_text(beat, 42), 20, "timeline-beat-label", w=600, align="center"))
    return elements


DRAWERS = {
    "ladder": draw_ladder,
    "thesis-board": draw_thesis_board,
    "process": draw_process,
    "compare": draw_compare,
    "compare-list": draw_compare_list,
    "choice-flow": draw_choice_flow,
    "hub": draw_hub,
    "connections": draw_connections,
    "tree": draw_tree,
    "cycle": draw_cycle,
    "anatomy": draw_anatomy,
    "stack": draw_stack,
    "matrix": draw_matrix,
    "cards": draw_cards,
    "timeline": draw_timeline,
    "overview-infographic": draw_overview_infographic,
}


def build_board(raw, pattern):
    if pattern == "overview-infographic":
        title_value, subtitle_value, sections = parse_overview_input(raw)
        item_count = sum(len(section["items"]) for section in sections)
        if not 2 <= len(sections) <= 4:
            raise ValueError("pattern 'overview-infographic' requires 2-4 sections")
        if any(not 1 <= len(section["items"]) <= 4 for section in sections):
            raise ValueError("each overview section requires 1-4 nodes")
        minimum, maximum = PATTERN_ITEM_LIMITS[pattern]
        if not minimum <= item_count <= maximum:
            raise ValueError(f"pattern 'overview-infographic' requires {minimum}-{maximum} nodes, got {item_count}")
        elements = header(title_value, subtitle_value)
        elements.extend(draw_overview_infographic(sections))
        return {
            "type": "excalidraw",
            "version": 2,
            "source": "https://excalidraw.com",
            "elements": elements,
            "appState": {"viewBackgroundColor": COLORS["canvas"], "gridSize": None},
            "files": {},
        }, pattern

    title_value, subtitle_value, items = parse_input(raw)
    validate_items(pattern, items)
    chosen = pattern
    elements = header(title_value, subtitle_value)
    elements.extend(DRAWERS[chosen](items))
    return {
        "type": "excalidraw",
        "version": 2,
        "source": "https://excalidraw.com",
        "elements": elements,
        "appState": {"viewBackgroundColor": COLORS["canvas"], "gridSize": None},
        "files": {},
    }, chosen


def main():
    parser = argparse.ArgumentParser(description="Create a dark hand-drawn Excalidraw presentation diagram from text.")
    parser.add_argument("--input", required=True, help="Input one-board short specification file")
    parser.add_argument("--pattern", required=True, choices=DRAWERS.keys(), help="Layout pattern selected by the agent")
    parser.add_argument("--output", required=True, help="Output .excalidraw file")
    args = parser.parse_args()

    raw = Path(args.input).read_text(encoding="utf-8")
    try:
        board, chosen = build_board(raw, args.pattern)
    except ValueError as exc:
        parser.error(str(exc))
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(board, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {out} using pattern: {chosen}")


if __name__ == "__main__":
    main()
