"""Builds the plain-language pitch deck (white theme).

Usage:
    python pitch-deck/make_deck_simple.py Team14_Case_Precedent_Finder_Simple.pptx

Every slide explains one idea in everyday words: what the problem was,
and how the Case Precedent Finder solves it. Speaker notes on each slide
give the presenter a short script.
"""
import sys

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

OUT = sys.argv[1] if len(sys.argv) > 1 else "Team14_Case_Precedent_Finder_Simple.pptx"

# ---------------------------------------------------------------- palette
# Blue = how it works, Green = good / safe, Orange = risk / warning
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
INK = RGBColor(0x14, 0x20, 0x33)        # headings
BODY = RGBColor(0x47, 0x55, 0x69)       # body text
MUTED = RGBColor(0x64, 0x74, 0x8B)      # captions
LINE = RGBColor(0xDD, 0xE3, 0xEE)
PANEL = RGBColor(0xF5, 0xF7, 0xFB)      # light grey-blue card
BLUE = RGBColor(0x25, 0x63, 0xEB)
BLUE_SOFT = RGBColor(0xE8, 0xEF, 0xFF)
BLUE_INK = RGBColor(0x1E, 0x40, 0xAF)
GREEN = RGBColor(0x16, 0xA3, 0x4A)
GREEN_SOFT = RGBColor(0xE7, 0xF7, 0xEC)
GREEN_INK = RGBColor(0x15, 0x6B, 0x34)
ORANGE = RGBColor(0xEA, 0x58, 0x0C)
ORANGE_SOFT = RGBColor(0xFF, 0xF1, 0xE6)
ORANGE_INK = RGBColor(0x9A, 0x34, 0x12)
RED = RGBColor(0xDC, 0x26, 0x26)
RED_SOFT = RGBColor(0xFE, 0xEC, 0xEC)
RED_INK = RGBColor(0x99, 0x1B, 0x1B)

FONT = "Calibri"

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
M = 0.7                     # side margin
W = 13.333 - 2 * M          # content width
GAP = 0.35                  # standard gap between blocks
page = [0]


# ---------------------------------------------------------------- helpers
def new_slide(bg=WHITE):
    s = prs.slides.add_slide(BLANK)
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = bg
    page[0] += 1
    return s


def shape(s, kind, x, y, w, h, fill=None, line=None, lw=1.0, radius=None):
    shp = s.shapes.add_shape(kind, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None:
        shp.adjustments[0] = radius
    if fill is None:
        shp.fill.background()
    else:
        shp.fill.solid()
        shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(lw)
    shp.shadow.inherit = False
    return shp


def card(s, x, y, w, h, fill=PANEL, line=None, radius=0.08):
    return shape(s, MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h, fill=fill, line=line, radius=radius)


def text(s, x, y, w, h, paras, size=16, color=BODY, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, spacing=1.1, after=0, italic=False):
    """paras: a string, or a list of paragraphs; a paragraph is a string or a
    list of (text, options) runs. Options: size, color, bold, italic."""
    tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = anchor
    if isinstance(paras, str):
        paras = [paras]
    for i, p in enumerate(paras):
        para = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        para.alignment = align
        para.line_spacing = spacing
        para.space_after = Pt(after)
        runs = p if isinstance(p, list) else [(p, {})]
        for rt, opt in runs:
            r = para.add_run()
            r.text = rt
            f = r.font
            f.name = FONT
            f.size = Pt(opt.get("size", size))
            f.bold = opt.get("bold", bold)
            f.italic = opt.get("italic", italic)
            f.color.rgb = opt.get("color", color)
    return tb


def num_circle(s, x, y, label, d=0.55, fill=BLUE, color=WHITE, size=18):
    c = shape(s, MSO_SHAPE.OVAL, x, y, d, d, fill=fill)
    tf = c.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    r.font.name = FONT
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = color
    return c


def arrow(s, x, y, w=0.45, h=0.3, color=BLUE):
    shape(s, MSO_SHAPE.RIGHT_ARROW, x, y, w, h, fill=color)


def kicker(s, t, color=BLUE):
    text(s, M, 0.5, W, 0.35, t.upper(), size=14, color=color, bold=True)


def title(s, t, size=36):
    text(s, M, 0.85, W, 1.0, t, size=size, color=INK, bold=True, spacing=1.0)


def footer(s):
    text(s, M, 7.0, 8, 0.3, "Team 14  ·  Case Precedent Finder", size=11, color=MUTED)
    text(s, 13.333 - M - 1, 7.0, 1, 0.3, str(page[0]), size=11, color=MUTED, align=PP_ALIGN.RIGHT)


def notes(s, t):
    s.notes_slide.notes_text_frame.text = t


# ================================================================ 1. Cover
s = new_slide(BLUE_SOFT)
text(s, M, 0.8, W, 0.4, "TEAM 14  ·  ALPHABET AI HACKATHON  ·  AHMEDABAD", size=14, color=BLUE, bold=True)
text(s, M, 1.7, 9.6, 1.4, "Case Precedent Finder", size=60, color=INK, bold=True, spacing=0.95)
text(s, M, 3.05, 9.2, 1.4,
     "A smart helper for support agents. It finds past fixes, spots problems happening right now, "
     "and warns when an old fix is unsafe.",
     size=22, color=BODY, spacing=1.2)
# three promise chips
chips = [("1", "Find what was solved before"), ("2", "See who is working on it now"), ("3", "Never guess a fix")]
for i, (n, t) in enumerate(chips):
    x = M + i * 3.95
    card(s, x, 4.9, 3.7, 0.9, fill=WHITE, radius=0.2)
    num_circle(s, x + 0.2, 5.075, n, d=0.55, size=16)
    text(s, x + 0.95, 4.9, 2.6, 0.9, t, size=16, color=INK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
text(s, M, 6.55, 9, 0.4, "Problem we faced  ·  How we solved it  ·  Live demo  ·  Results", size=14, color=MUTED)
text(s, 13.333 - M - 3, 6.55, 3, 0.4, "3 Dec 2026", size=14, color=MUTED, align=PP_ALIGN.RIGHT)
notes(s, "Hello, we are Team 14. In one line: when a customer reports a problem, our tool tells the support "
         "agent what was solved before, who is already working on it right now, and which fix is safe for this "
         "customer's version. All data in the demo is made up for a pretend product, so there is no real customer data.")

# ================================================================ 2. Easy words
s = new_slide()
kicker(s, "Before we start")
title(s, "5 words you will hear today, in plain English")
words = [
    ("Support agent (TSR)", "The person who answers a customer's problem ticket."),
    ("Precedent", "A similar problem we have seen and solved before."),
    ("Playbook", "A step-by-step fix guide, like a recipe."),
    ("Known bug", "A mistake in the product that engineers already know about."),
    ("Guardrail", "A safety check that stops the tool from giving a wrong or risky answer."),
]
for i, (w_, d) in enumerate(words):
    y = 2.05 + i * 0.93
    card(s, M, y, W, 0.78, fill=PANEL)
    num_circle(s, M + 0.2, y + 0.14, str(i + 1), d=0.5, size=15)
    text(s, M + 0.95, y, 3.6, 0.78, w_, size=19, color=INK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, M + 4.6, y, W - 4.9, 0.78, d, size=17, color=BODY, anchor=MSO_ANCHOR.MIDDLE)
footer(s)
notes(s, "Quick glossary so everyone follows. Support agent: the person handling the ticket. Precedent: a similar "
         "past case. Playbook: a fix recipe. Known bug: a product mistake engineers already know about. "
         "Guardrail: a safety check.")

# ================================================================ 3. The problem
s = new_slide()
kicker(s, "The problem", color=ORANGE)
title(s, "Every new ticket raises 3 urgent questions")
qs = [("Have we solved this before?", "The answer is buried in thousands of old closed tickets."),
      ("Is someone else fixing it right now?", "Other customers may have the same issue today, but search only looks at old tickets."),
      ("Is there a known bug or a fix guide?", "Bug lists and fix guides are written in engineer language the customer never uses.")]
cw = (W - 2 * GAP) / 3
for i, (q, a) in enumerate(qs):
    x = M + i * (cw + GAP)
    card(s, x, 2.1, cw, 3.0, fill=PANEL)
    num_circle(s, x + 0.35, 2.4, str(i + 1), d=0.65, size=22, fill=ORANGE)
    text(s, x + 0.35, 3.25, cw - 0.7, 0.9, q, size=21, color=INK, bold=True, spacing=1.0)
    text(s, x + 0.35, 4.15, cw - 0.7, 0.9, a, size=15, color=BODY, spacing=1.15)
card(s, M, 5.45, W, 1.2, fill=ORANGE_SOFT)
text(s, M + 0.4, 5.45, W - 0.8, 1.2,
     [[("Today the agent answers these by hand, in 4 different tools. ", {"bold": True, "color": ORANGE_INK}),
       ("It is slow, two agents often chase the same problem, and old fixes get copied onto newer versions where they do not work.",
        {"color": INK})]],
     size=17, anchor=MSO_ANCHOR.MIDDLE, spacing=1.15)
footer(s)
notes(s, "This is the heart of the problem. Before an agent starts troubleshooting, they need three answers. "
         "Today those answers live in four separate tools, so the agent searches each one by hand. That wastes time, "
         "causes duplicate work, and leads to wrong fixes.")

# ================================================================ 4. Why it is hard: 4 tools
s = new_slide()
kicker(s, "Why it is hard today", color=ORANGE)
title(s, "The answers are spread across 4 separate tools")
tools = [("Old solved tickets", "What fixed it last time"),
         ("Open tickets today", "Who has the same issue now"),
         ("Bug list", "What engineers know is broken"),
         ("Fix guides", "Approved step-by-step fixes")]
tw = (W - 3 * GAP) / 4
for i, (h, d) in enumerate(tools):
    x = M + i * (tw + GAP)
    card(s, x, 2.15, tw, 1.55, fill=PANEL)
    text(s, x + 0.3, 2.35, tw - 0.6, 0.45, h, size=19, color=INK, bold=True)
    text(s, x + 0.3, 2.85, tw - 0.6, 0.7, d, size=15, color=BODY)
text(s, M, 4.0, W, 0.45, "What goes wrong because of this:", size=18, color=INK, bold=True)
costs = [("Double work", "Two agents investigate the same live problem without knowing it."),
         ("Wrong fixes", "A fix for an old version is copied onto a new version and breaks it."),
         ("Lost time", "Agents read long dead-end tickets that were never really solved.")]
for i, (h, d) in enumerate(costs):
    x = M + i * (cw + GAP)
    card(s, x, 4.55, cw, 1.95, fill=ORANGE_SOFT)
    text(s, x + 0.3, 4.75, cw - 0.6, 0.45, h, size=20, color=ORANGE_INK, bold=True)
    text(s, x + 0.3, 5.25, cw - 0.6, 1.1, d, size=15, color=INK, spacing=1.15)
footer(s)
notes(s, "Four separate stores of knowledge, and none of them talk to each other. That causes three costs: "
         "double work, wrong fixes on new versions, and time lost reading tickets that lead nowhere.")

# ================================================================ 5. Different words
s = new_slide(BLUE_SOFT)
kicker(s, "The hardest part")
title(s, "Customers and engineers use different words")
card(s, M, 2.15, 5.6, 2.6, fill=WHITE)
text(s, M + 0.4, 2.35, 5.0, 0.4, "THE CUSTOMER WRITES", size=13, color=MUTED, bold=True)
text(s, M + 0.4, 2.8, 5.0, 1.8, "“Reports hang on export after yesterday’s update.”", size=26, color=INK, bold=True, spacing=1.05)
arrow(s, M + 5.75, 3.3, 0.6, 0.4)
card(s, M + 6.5, 2.15, W - 6.5, 2.6, fill=WHITE)
text(s, M + 6.9, 2.35, W - 7.3, 0.4, "THE ENGINEER’S BUG RECORD SAYS  (BUG-2904)", size=13, color=MUTED, bold=True)
text(s, M + 6.9, 2.8, W - 7.3, 1.8, "“Thread-pool starvation & unbounded buffer in CSV export serializer.”",
     size=26, color=INK, bold=True, spacing=1.05)
card(s, M, 5.05, W, 1.55, fill=WHITE)
text(s, M + 0.4, 5.05, W - 0.8, 1.55,
     [[("Almost no words in common, so normal keyword search misses it. ", {"bold": True, "color": BLUE_INK}),
       ("Think of a doctor: the patient says “my stomach hurts”, the doctor writes “gastritis”. "
        "Our tool learns that “hang”, “spins forever” and “starvation” all mean the same thing: a stall.",
        {"color": INK})]],
     size=17, anchor=MSO_ANCHOR.MIDDLE, spacing=1.15)
footer(s)
notes(s, "This is the hardest part. The customer and the engineer describe the same problem with completely "
         "different words. Like a patient and a doctor. Keyword search fails here. Our tool groups words by meaning, "
         "so 'hang' and 'thread-pool starvation' are linked as the same kind of failure.")

# ================================================================ 6. Our solution
s = new_slide()
kicker(s, "Our solution", color=GREEN_INK)
title(s, "Paste the ticket, get one clear briefing in under a second")
flow = [("Understand", "Reads the message and picks out product, version and errors."),
        ("Search", "Looks in all 4 places at once: old tickets, open tickets, bug list and fix guides."),
        ("Check", "Ranks the results and blocks fixes made for a different version."),
        ("Explain", "Shows the best matches, why each one matched, and the next steps to take.")]
fw = (W - 3 * 0.6) / 4
for i, (h, d) in enumerate(flow):
    x = M + i * (fw + 0.6)
    card(s, x, 2.2, fw, 3.05, fill=GREEN_SOFT if i == 3 else PANEL)
    num_circle(s, x + 0.3, 2.5, str(i + 1), d=0.6, size=20, fill=GREEN if i == 3 else BLUE)
    text(s, x + 0.3, 3.3, fw - 0.6, 0.5, h, size=22, color=INK, bold=True)
    text(s, x + 0.3, 3.85, fw - 0.6, 1.35, d, size=15, color=BODY, spacing=1.15)
    if i < 3:
        arrow(s, x + fw + 0.1, 3.55, 0.4, 0.3)
card(s, M, 5.6, W, 1.0, fill=BLUE_SOFT)
text(s, M + 0.4, 5.6, W - 0.8, 1.0,
     [[("A person always stays in control. ", {"bold": True, "color": BLUE_INK}),
       ("The tool writes a draft reply, but nothing is sent to the customer until the agent reads and approves it.", {"color": INK})]],
     size=17, anchor=MSO_ANCHOR.MIDDLE)
footer(s)
notes(s, "Our answer is one screen with four simple stages: understand the message, search all four places at once, "
         "check that each fix fits this customer's version, and explain the result. And the human stays in control: "
         "the tool drafts a reply but never sends it alone.")

# ================================================================ 7. 5 steps in the app
s = new_slide()
kicker(s, "How an agent uses it")
title(s, "The screen walks the agent through 5 easy steps")
steps5 = [("Enter the issue", "Paste the customer’s words or pick a sample ticket."),
          ("Check what AI understood", "Product, version and error codes, each with its source quote."),
          ("Review similar cases", "Best match first, with “why it matched” and how sure we are."),
          ("Follow the next steps", "A tick-list of steps, with commands ready to copy."),
          ("Approve the reply", "Edit the draft, then approve. Every action is logged.")]
sw = (W - 4 * 0.3) / 5
for i, (h, d) in enumerate(steps5):
    x = M + i * (sw + 0.3)
    last = i == 4
    card(s, x, 2.15, sw, 3.45, fill=GREEN_SOFT if last else PANEL)
    num_circle(s, x + 0.3, 2.45, str(i + 1), d=0.62, size=20, fill=GREEN if last else BLUE)
    text(s, x + 0.3, 3.3, sw - 0.5, 0.85, h, size=19, color=INK, bold=True, spacing=1.0)
    text(s, x + 0.3, 4.2, sw - 0.5, 1.3, d, size=15, color=BODY, spacing=1.15)
text(s, M, 5.95, W, 0.9,
     "The same 5 steps appear as a bar at the top of the app. Each step turns green when it is done, "
     "so a new agent always knows what to do next.",
     size=16, color=BODY, spacing=1.15)
footer(s)
notes(s, "This is exactly what the agent sees in the app: a bar with five numbered steps. Enter the issue, check what "
         "the AI understood, review similar cases, follow the steps, approve the reply. Steps go green as you finish "
         "them, so even a new agent can use it without training.")

# ================================================================ 8. Score ingredients
s = new_slide()
kicker(s, "How it picks the best answer")
title(s, "4 simple questions decide how sure we are")
ing = [("Same meaning?", "Does it describe the same kind of problem, even in different words?", 0.92),
       ("Same errors?", "Do the error codes and product part match exactly?", 0.80),
       ("Right version?", "Was this fix made for the customer’s version of the product?", 1.00),
       ("Fix proven?", "Was it really solved, or closed with no reply? Is the guide approved?", 0.88)]
for i, (h, d, v) in enumerate(ing):
    y = 2.05 + i * 1.08
    card(s, M, y, 8.3, 0.9, fill=PANEL)
    num_circle(s, M + 0.2, y + 0.18, str(i + 1), d=0.54, size=16)
    text(s, M + 0.95, y + 0.08, 2.3, 0.75, h, size=19, color=INK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, M + 3.3, y + 0.05, 4.85, 0.8, d, size=15, color=BODY, anchor=MSO_ANCHOR.MIDDLE, spacing=1.05)
# Example score card on the right
rx = M + 8.7
rw = W - 8.7
card(s, rx, 2.05, rw, 4.15, fill=GREEN_SOFT)
text(s, rx + 0.35, 2.3, rw - 0.7, 0.4, "EXAMPLE: BUG-3312", size=13, color=GREEN_INK, bold=True)
text(s, rx + 0.35, 2.75, rw - 0.7, 1.0, "98%", size=60, color=GREEN_INK, bold=True, spacing=0.9)
text(s, rx + 0.35, 3.75, rw - 0.7, 0.4, "sure this is the cause", size=16, color=INK, bold=True)
text(s, rx + 0.35, 4.3, rw - 0.7, 1.8,
     "Every card shows this number and a short “why this matched” note, so the agent can trust it or question it.",
     size=15, color=BODY, spacing=1.15)
footer(s)
notes(s, "Every result is scored by four simple questions: same meaning, same errors, right version, and is the fix "
         "proven. Together they give one confidence number. For the brief's example ticket, the known bug BUG-3312 "
         "scores 98 percent, and the card explains why in one sentence.")

# ================================================================ 9. Safety
s = new_slide()
kicker(s, "Safety first", color=ORANGE)
title(s, "It refuses to guess. These safety checks are always on")
guards = [("Old-version warning", "Fixes made for an older version are marked orange, not offered as the answer.", ORANGE_SOFT, ORANGE_INK),
          ("Risky fix blocked", "If an old fix could break the new version, the plan says “DO NOT apply”.", ORANGE_SOFT, ORANGE_INK),
          ("Live problem alert", "If other customers have the same issue right now, a red banner says so.", RED_SOFT, RED_INK),
          ("Unproven fixes demoted", "Tickets closed without a real fix are ranked lower and labelled.", ORANGE_SOFT, ORANGE_INK),
          ("No guessing", "If a problem is new and nothing matches well, it only suggests collecting details and escalating.", BLUE_SOFT, BLUE_INK),
          ("Human approves", "The customer reply is only a draft until a person approves it.", GREEN_SOFT, GREEN_INK)]
gw = (W - 2 * GAP) / 3
for i, (h, d, bg, ink) in enumerate(guards):
    x = M + (i % 3) * (gw + GAP)
    y = 2.1 + (i // 3) * 2.3
    card(s, x, y, gw, 2.0, fill=bg)
    text(s, x + 0.35, y + 0.3, gw - 0.7, 0.5, h, size=20, color=ink, bold=True)
    text(s, x + 0.35, y + 0.85, gw - 0.7, 1.05, d, size=15, color=INK, spacing=1.15)
footer(s)
notes(s, "Trust matters more than speed. These six checks are always on. The most important two: it blocks old "
         "fixes that could break the new version, and for a brand-new problem it says 'we don't know yet' instead of "
         "inventing an answer.")


# ================================================================ 10-12. Demo stories
def demo(n, label, ticket, quote, found, result, note, result_color=GREEN_INK, result_bg=GREEN_SOFT):
    s = new_slide()
    kicker(s, f"Live demo {n}  ·  {label}")
    card(s, M, 1.05, W, 1.65, fill=PANEL)
    text(s, M + 0.4, 1.2, W - 0.8, 0.35, ticket, size=14, color=MUTED, bold=True)
    text(s, M + 0.4, 1.6, W - 0.8, 1.05, quote, size=20, color=INK, bold=True, spacing=1.1)
    text(s, M, 2.95, W, 0.4, "What the tool found:", size=17, color=INK, bold=True)
    fw_ = (W - (len(found) - 1) * 0.3) / len(found)
    for i, (tag, rid, why, kind) in enumerate(found):
        x = M + i * (fw_ + 0.3)
        bg, ink = {"good": (PANEL, BLUE_INK), "warn": (ORANGE_SOFT, ORANGE_INK), "live": (RED_SOFT, RED_INK)}[kind]
        card(s, x, 3.45, fw_, 2.2, fill=bg)
        text(s, x + 0.3, 3.65, fw_ - 0.6, 0.35, tag, size=13, color=ink, bold=True)
        text(s, x + 0.3, 4.0, fw_ - 0.6, 0.45, rid, size=19, color=INK, bold=True)
        text(s, x + 0.3, 4.5, fw_ - 0.6, 1.1, why, size=14, color=BODY, spacing=1.12)
    card(s, M, 5.9, W, 0.85, fill=result_bg)
    text(s, M + 0.4, 5.9, W - 0.8, 0.85, [[("Result: ", {"bold": True, "color": result_color}), (result, {"color": INK})]],
         size=17, anchor=MSO_ANCHOR.MIDDLE)
    footer(s)
    notes(s, note)


demo(1, "Problem already known + someone fixing it now",
     "TICKET CASE-9104  ·  Severity 2  ·  Gateway v4.2  (the example from the hackathon brief)",
     "“Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80% with a timeout warning, even though CPU and memory look normal.”",
     [("HAPPENING NOW", "CASE-9088  ·  97%", "Another customer, same 80% stall on v4.2, opened 2 hours ago.", "live"),
      ("KNOWN BUG", "BUG-3312  ·  98%", "Connection pool runs out in v4.2. Fix in progress (target 4.2.1).", "good"),
      ("FIX GUIDE", "PB-109  ·  90%", "Approved steps: check the pool, raise the limit, reload, re-run.", "good"),
      ("OLD FIXES BLOCKED", "2 v4.0 fixes", "CASE-7412 and BUG-2811: same symptom, but for v4.0. Marked “DO NOT apply”.", "warn")],
     "the agent links to the live case, follows the approved guide, and avoids the wrong v4.0 fix, without searching 4 tools.",
     "Our first demo is the exact ticket from the brief. In under a second the tool finds the other customer with the "
     "same problem right now, the known bug, and the approved fix guide. It also blocks old v4.0 fixes that look similar "
     "but are for a different version.")

demo(2, "Old fix that would be wrong",
     "TICKET CASE-9109  ·  Severity 3  ·  Gateway v4.2",
     "“Our gateway nodes on v4.2 are experiencing slow batch exports. A colleague mentioned an old JVM G1GC flag fix from v4.0. Should we apply that?”",
     [("OLD v4.0 FIX", "BUG-2811", "Looks very similar, but only for v4.0. Flagged orange.", "warn"),
      ("OLD v4.0 GUIDE", "PB-084", "Legacy memory workaround. Not offered as the fix.", "warn"),
      ("RIGHT FOR v4.2", "PB-109", "The approved v4.2 guide is recommended instead.", "good"),
      ("HAPPENING NOW", "CASE-9088", "A live v4.2 case shows the real cause is elsewhere.", "live")],
     "the tool says “no” to the colleague’s old fix and points to the guide made for v4.2.",
     "This is the version trap. A colleague suggests an old fix from version 4.0. The tool spots that the fix was made "
     "for another version, marks it orange, writes DO NOT apply in the plan, and recommends the guide that is right for 4.2.")

demo(3, "Brand-new problem, no guessing",
     "TICKET CASE-9115  ·  Severity 2  ·  Gateway v4.3-beta",
     "“After enabling FIPS-140 kernel mode on Ubuntu 24.04 with Gateway v4.3-beta, webhook TLS handshakes drop with ‘ERR_KEM_HYBRID_UNSUPPORTED’.”",
     [("NEW PROBLEM", "No confirmed fix", "Nothing known matches this version and error. The tool says so clearly.", "warn"),
      ("COLLECT DETAILS", "PB-001  ·  61%", "Diagnostic guide: logs, traces and system info to gather.", "good"),
      ("NEXT STEP", "Escalate", "Send to engineering with the details collected.", "good")],
     "no made-up root cause. The agent gets a safe plan: collect evidence, then escalate.",
     "The last demo is a problem nobody has seen before. A weaker tool would invent an answer. Ours says plainly that "
     "there is no confirmed fix, recommends only the diagnostic guide PB-001, and suggests escalating to engineering.",
     result_color=BLUE_INK, result_bg=BLUE_SOFT)

# ================================================================ 13. Results
s = new_slide()
kicker(s, "Results", color=GREEN_INK)
title(s, "We tested it on 20 tricky tickets, and it passed them all")
stats = [("20 / 20", "test tickets passed", "Odd wording, live problems, old-version traps and brand-new issues"),
         ("92 / 92", "safety checks passed", "Every guardrail did its job on every test ticket"),
         ("< 1 sec", "to get the briefing", "Under 20 ms on average, versus minutes of manual searching")]
for i, (big, lbl, sub) in enumerate(stats):
    x = M + i * (cw + GAP)
    card(s, x, 2.1, cw, 2.9, fill=GREEN_SOFT)
    text(s, x + 0.4, 2.35, cw - 0.8, 1.1, big, size=54, color=GREEN_INK, bold=True, spacing=0.9)
    text(s, x + 0.4, 3.45, cw - 0.8, 0.45, lbl, size=19, color=INK, bold=True)
    text(s, x + 0.4, 3.95, cw - 0.8, 0.95, sub, size=15, color=BODY, spacing=1.12)
card(s, M, 5.3, W, 1.35, fill=PANEL)
text(s, M + 0.4, 5.3, W - 0.8, 1.35,
     [[("Being honest: ", {"bold": True, "color": INK}),
       ("these 20 tickets were written by our team, so they prove the safety checks work, not how it does on any ticket. "
        "The right answer was in the top 3 results for every ticket, and anyone can re-run all 14 automated tests. "
        "Real customer tickets are the next test.", {"color": BODY})]],
     size=15, anchor=MSO_ANCHOR.MIDDLE, spacing=1.15)
footer(s)
notes(s, "Numbers: 20 out of 20 test tickets pass, 92 out of 92 safety checks pass, and a briefing takes about 18 "
         "milliseconds. To be fair, our team wrote these tickets, so they show the safety checks work. The right answer "
         "was in the top 3 every time, and anyone can re-run the 14 automated tests themselves.")

# ================================================================ 14. How it is built
s = new_slide()
kicker(s, "How it is built")
title(s, "4 simple building blocks, ready for Google Cloud")
layers = [("The screen", "What the agent sees: the 5 steps, result cards, reply draft and action history."),
          ("The coordinator", "A small web service (FastAPI) that takes the ticket and asks the other parts."),
          ("The knowledge store", "All 4 sources in one place, with version and status kept on every record."),
          ("The brain", "Matches by meaning, scores the results, applies safety checks and writes the explanation.")]
for i, (h, d) in enumerate(layers):
    y = 2.05 + i * 1.12
    card(s, M, y, 7.6, 0.95, fill=PANEL)
    num_circle(s, M + 0.2, y + 0.2, str(i + 1), d=0.55, size=16)
    text(s, M + 0.95, y + 0.05, 2.5, 0.85, h, size=19, color=INK, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    text(s, M + 3.45, y + 0.05, 4.0, 0.85, d, size=14, color=BODY, anchor=MSO_ANCHOR.MIDDLE, spacing=1.05)
rx = M + 8.0
rw = W - 8.0
card(s, rx, 2.05, rw, 4.3, fill=BLUE_SOFT)
text(s, rx + 0.35, 2.3, rw - 0.7, 0.4, "NEXT: GOOGLE CLOUD", size=13, color=BLUE_INK, bold=True)
text(s, rx + 0.35, 2.75, rw - 0.7, 3.5,
     [[("Gemini on Vertex AI", {"bold": True, "color": INK}), (" understands meaning even better than our word groups.", {"color": BODY})],
      [("Grounded answers only: ", {"bold": True, "color": INK}), ("if Gemini mentions a record we did not find, its answer is thrown away.", {"color": BODY})],
      [("Keys kept safe ", {"bold": True, "color": INK}), ("in Secret Manager, never in code.", {"color": BODY})],
      [("Easy to rebrand: ", {"bold": True, "color": INK}), ("name, logo and colour live in one settings file.", {"color": BODY})]],
     size=15, spacing=1.1, after=9)
footer(s)
notes(s, "Four building blocks: the screen, a small coordinator service, one knowledge store, and the brain that "
         "matches, scores and checks. Today it runs on a laptop with no AI key needed. Next, Gemini on Google Cloud "
         "replaces our word groups, but only with grounded answers: if Gemini cites a record we did not retrieve, we reject it.")

# ================================================================ 15. Before vs after
s = new_slide()
kicker(s, "What changes for the support team")
title(s, "Before and after")
rows = [("Where to search", "4 separate tools, one by one", "One screen, all 4 at once"),
        ("Customer’s own words", "Keyword search misses the bug", "Matched by meaning"),
        ("Same problem, other customers", "Found late, double work", "Red alert, link the cases"),
        ("Old-version fixes", "Copied by mistake", "Flagged, risky ones blocked"),
        ("Brand-new problem", "Guesswork", "Collect details, then escalate"),
        ("Reply to customer", "Written from scratch", "Draft ready, a person approves")]
colw = [3.6, (W - 3.6) / 2, (W - 3.6) / 2]
tbl = s.shapes.add_table(len(rows) + 1, 3, Inches(M), Inches(1.95), Inches(W), Inches(0.62 * (len(rows) + 1))).table
for ci, w_ in enumerate(colw):
    tbl.columns[ci].width = Inches(w_)
heads = ["", "Before", "With Case Precedent Finder"]
head_fill = [PANEL, ORANGE_SOFT, GREEN_SOFT]
head_ink = [INK, ORANGE_INK, GREEN_INK]
for ci, h in enumerate(heads):
    c = tbl.cell(0, ci)
    c.fill.solid()
    c.fill.fore_color.rgb = head_fill[ci]
    c.text = h
    f = c.text_frame.paragraphs[0].runs[0].font if h else None
    if f:
        f.size = Pt(17); f.bold = True; f.color.rgb = head_ink[ci]; f.name = FONT
for ri, row in enumerate(rows, start=1):
    for ci, v in enumerate(row):
        c = tbl.cell(ri, ci)
        c.fill.solid()
        c.fill.fore_color.rgb = WHITE if ri % 2 else PANEL
        c.text = v
        c.margin_left = Inches(0.15)
        c.vertical_anchor = MSO_ANCHOR.MIDDLE
        f = c.text_frame.paragraphs[0].runs[0].font
        f.size = Pt(16); f.name = FONT
        f.bold = ci != 1
        f.color.rgb = INK if ci == 0 else (BODY if ci == 1 else GREEN_INK)
footer(s)
notes(s, "A simple before-and-after. One screen instead of four tools, matching by meaning instead of keywords, "
         "live problems flagged, risky old fixes blocked, no guessing on new problems, and a reply draft that a person approves.")

# ================================================================ 16. Close
s = new_slide(BLUE_SOFT)
text(s, M, 0.8, W, 0.4, "WHAT COMES NEXT", size=14, color=BLUE, bold=True)
text(s, M, 1.45, 11.5, 1.6, "Every ticket opens with its answers already found.", size=44, color=INK, bold=True, spacing=1.0)
nx = [("Try it on real tickets", "Use real, anonymised tickets and measure the time saved per ticket."),
      ("Switch on Gemini", "Better meaning-matching on Google Cloud, with the same safety checks."),
      ("Learn from feedback", "“Helpful” clicks and “missing info” reports improve fix guides and bug lists.")]
for i, (h, d) in enumerate(nx):
    x = M + i * (cw + GAP)
    card(s, x, 3.55, cw, 2.55, fill=WHITE)
    num_circle(s, x + 0.35, 3.8, str(i + 1), d=0.6, size=18)
    text(s, x + 0.35, 4.55, cw - 0.7, 0.5, h, size=20, color=INK, bold=True)
    text(s, x + 0.35, 5.05, cw - 0.7, 0.95, d, size=15, color=BODY, spacing=1.12)
text(s, M, 6.4, W, 0.5, "Thank you  ·  Team 14  ·  Questions?", size=20, color=INK, bold=True)
notes(s, "To close: our goal is that every ticket opens with its answers already found. Next steps are a pilot on "
         "real anonymised tickets, switching on Gemini on Google Cloud, and using agent feedback to keep improving. "
         "Thank you, happy to take questions or show the live demo.")

prs.save(OUT)
print("saved", OUT, page[0], "slides")
