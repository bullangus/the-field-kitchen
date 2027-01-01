"""Build The Field Kitchen.

Reads every recipe in recipes/<Cuisine>/<Style>/*.md (plus any matching photo in
photos/) and regenerates:
  - the Contents section of README.md (between the CONTENTS markers)
  - the website in docs/ (served by GitHub Pages): a home page, one page per
    cuisine, one page per recipe, the shopping list and "What can I cook?"
    pages, and docs/book.html, the whole book for printing
  - docs/search-index.js, every recipe's details and parsed ingredients, read
    by search, the home page, the shopping list and "What can I cook?"
  - docs/sw.js and docs/manifest.webmanifest, so the site installs and works offline

Standard library only (plus ingredients.py beside it). Run:  python build.py
"""

import hashlib
import html
import itertools
import json
import re
import shutil
import subprocess
import sys
from datetime import date, datetime
from pathlib import Path

from ingredients import ALLERGENS, AVOID, DIETS, LUNCH_SAVING, SWAPS, FOOD_INFLATION, KEEPS, KEEPS_DEFAULT, PACKS, PRICES_CHECKED, AISLES, BAKERY, DAIRY, DELI, MEAT, PRODUCE, GROCERIES, GROCERY_SUGGESTIONS, INGREDIENTS, NAMES, link_loose_words, name_variants, parse_line

ROOT = Path(__file__).parent
RECIPES = ROOT / "recipes"
# Supermarket shortcuts (a jar of butter chicken sauce, a taco kit): on the site and in week
# plans, but not recipes, so not in the printed book or on the cuisine pages.
BASICS = ROOT / "basics"
BASICS_ANCHOR = "basics"  # the Basics section of the week plans page
PHOTOS = ROOT / "photos"
README = ROOT / "README.md"
TEMPLATES = ROOT / "templates"
DOCS = ROOT / "docs"
HOME_PAGE = "index.html"
BOOK_PAGE = "book.html"
LIST_PAGE = "list.html"
COOK_PAGE = "cook.html"
PLANS_PAGE = "plans.html"
STYLESHEET = "style.css"
ICON = "icon.svg"
APP_ICONS = ("icon-192.png", "icon-512.png")
# Just the hat on transparent: Android tints it for themed (Material You) home-screen icons.
MONO_ICONS = ("icon-mono-192.png", "icon-mono-512.png")
FONTS = "fonts"  # woff2 files in templates/fonts, named in style.css
SITE_SCRIPT = "site.js"
HOME_SCRIPT = "home.js"
RECIPE_SCRIPT = "recipe.js"
TOOLS_SCRIPT = "tools.js"
SEARCH_INDEX = "search-index.js"
WORLD_DOTS = "world-dots.json"
MANIFEST = "manifest.webmanifest"
SERVICE_WORKER = "sw.js"
# Upvotes and comments on recipe pages (supabase/setup.sql). Both are public by design: the
# database only lets visitors vote and post comments that stay hidden until approved. Leave
# either empty and recipe pages carry no votes or comments.
FEEDBACK_URL = ""  # Supabase Project URL, e.g. https://abcd1234.supabase.co
FEEDBACK_KEY = ""  # its publishable (or legacy anon) key
PHOTO_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")
PHOTO_WARN_BYTES = 1_500_000
RECENT_COUNT = 5
TONIGHT_COUNT = 3  # quick recipes on the home page's "Cook tonight" tile
# Styles that aren't a meal on their own, so "Cook tonight" and its counter skip them.
NOT_MEALS = ("Sides", "Desserts", "Breads", "Baking", "Eggs")
# Week plans: ready-made sets of weeknight dinners that share ingredients (plans.html).
PLAN_SIZE = 5  # dinners in a plan; listed in the order to cook them (KEEPS), not on set days
PLAN_COUNT = 6
PLAN_SKIP_STYLES = ("Sushi", "Duck")  # built from parts, or kept for a special meal
# Plans are easy regular dinners: no special-occasion, party, barbecue or multi-day cooking.
PLAN_SKIP_TAGS = ("project", "christmas", "party-food", "sunday-roast", "barbecue")
# Plans are cooked after work, so effort is capped: every dinner has a known time of an hour
# or less, at most one runs past PLAN_LONG_MINUTES, at most one is deep-fried, and the five
# nights add up to no more than PLAN_MAX_WEEK_MINUTES at the stove.
PLAN_MAX_MINUTES = 60  # the whole time line, waiting included
PLAN_LONG_MINUTES = 45
PLAN_MAX_LONG = 1
PLAN_MAX_FRIED = 1
PLAN_MAX_WEEK_MINUTES = 180
DEEP_FRIED = r"deep-?fr|for (?:deep-)?frying"  # in the recipe text
PLAN_MAX_SAME = 2  # at most this many dinners from one style, or from one cuisine, in a week
PLAN_MIN_CUISINES = 3
# Sharing fresh food (bought in packs, goes off) saves more than sharing a jar that lasts.
PLAN_FRESH = (PRODUCE, DELI, MEAT, DAIRY, BAKERY)
PLAN_FRESH_WEIGHT = 3
PLAN_EVERYDAY = ("Garlic", "Brown onions")  # in nearly everything, so left out of a plan's headline
PLAN_LUNCHES = 2  # dinners per week marked "cook extra" for lunches
PLAN_KID_PORTION = 0.5  # a child's serving, against an adult's 1, when sizing plans
# Each plan takes the first name here it qualifies for that no earlier plan has taken:
# (name, what to count, which values, at least how many). "cuisines" counts different
# cuisines, "basic" counts basics and "any" always fits, so keep a few of those at the end.
PLAN_NAMES = (
    ("Turn Up the Heat", "tags", ("spicy",), 3),
    ("Winner Winner Chicken Dinner", "category", ("Chicken",), 2),
    ("Pasta La Vista", "category", ("Pasta",), 2),
    ("Oodles of Noodles", "category", ("Noodles",), 2),
    ("Where's the Beef?", "category", ("Beef",), 2),
    ("This Little Piggy", "category", ("Pork",), 2),
    ("Something Fishy", "category", ("Seafood",), 2),
    ("Fakeaway Feast", "basic", (), 1),
    ("Fast and Fabulous", "tags", ("quick",), 3),
    ("Passport Please", "cuisines", (), 5),
    ("Spice Route", "tags", ("spicy",), 2),
    ("Around the World", "cuisines", (), 4),
    ("The Crowd Pleasers", "any", (), 0),
    ("Dinner's Sorted", "any", (), 0),
    ("No-Stress Nights", "any", (), 0),
    ("Happy Plates", "any", (), 0),
    ("Clean Plate Club", "any", (), 0),
    ("Five Nights of Yum", "any", (), 0),
)
KITCHEN_CARD_RECIPES = 3  # recipes shown on each home page cuisine card; the rest are a click away
CARD_TAGS = 3  # style tags shown on each home page cuisine card before "+N"
QUICK_MINUTES = 30
PROJECT_MINUTES = 150  # hands-on time
MAKE_AHEAD_MINUTES = 240  # waiting time (marinating, curing...) that means starting ahead
PASSIVE_WORDS = r"marinat|curing|drying|rising|resting|chilling"
TITLE = "The Field Kitchen"
SUBTITLE = "Recipes from our family table"
AUTHOR = "Angus Field"
ESTABLISHED = 2026
THEME_COLOR = "#8a3b24"
BACKGROUND_COLOR = "#fbf8f3"

REQUIRED = ("title", "cuisine", "category", "serves")
# Inner paths of the 24x24 stroke icons used in the nav bar and on recipe pages.
NAV_ICONS = {
    "menu": '<path d="M4 7h16M4 12h16M4 17h16"/>',
    "chevron": '<path d="m6 9 6 6 6-6"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
    "printer": ('<path d="M6 9V3h12v6"/><rect x="6" y="14" width="12" height="7"/>'
                '<path d="M6 18H4a2 2 0 0 1-2-2v-5a2 2 0 0 1 2-2h16a2 2 0 0 1 2 2v5a2 2 0 0 1-2 2h-2"/>'),
    "moon": '<path d="M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"/>',
    "sun": ('<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4'
            'M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>'),
    "basket": '<path d="M4 9h16l-1.6 9.6a2 2 0 0 1-2 1.7H7.6a2 2 0 0 1-2-1.7z"/><path d="m8 9 4-5 4 5"/><path d="M10 13v3M14 13v3"/>',
    "sparkle": ('<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/>'
                '<path d="M19 15l.7 1.8 1.8.7-1.8.7-.7 1.8-.7-1.8-1.8-.7 1.8-.7z"/>'),
    "play": '<path d="M7 4.5v15l12.5-7.5z"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "box": '<path d="M4 8h16v11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1z"/><path d="M3 5h18v3H3zM10 12h4"/>',
    "calendar": '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
    "share": '<path d="M8 9H7a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-8a2 2 0 0 0-2-2h-1"/><path d="M12 14V3"/><path d="M8.5 6.5L12 3l3.5 3.5"/>',
    "thumb": '<path d="M7 11v8a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1v-7a1 1 0 0 1 1-1h3a4 4 0 0 0 4-4V6a2 2 0 0 1 4 0v5h3a2 2 0 0 1 2 2l-1 5a2 3 0 0 1-2 2h-7a3 3 0 0 1-3-3"/>',
    "heart": '<path d="M12 20.5s-7.5-4.6-7.5-10A4.3 4.3 0 0 1 12 7.9a4.3 4.3 0 0 1 7.5 2.6c0 5.4-7.5 10-7.5 10z"/>',
    "dots": '<circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/>',
    "home": '<path d="M4 11.5 12 4l8 7.5"/><path d="M6 10v9.5h4.5V15h3v4.5H18V10"/>',
}
# Cuisine icons (24x24 outline paths) from Tabler Icons v3.19.0, MIT licence,
# https://tabler.io/icons. New cuisines get the knife and fork until one is added here.
# Some are drawn for this book in the same style (their comments say so); see "Cuisine icons"
# in CLAUDE.md before adding or redrawing one.
CUISINE_ART = {
    'american': '<path d="M4 15h16a4 4 0 0 1 -4 4h-8a4 4 0 0 1 -4 -4z" /> <path d="M12 4c3.783 0 6.953 2.133 7.786 5h-15.572c.833 -2.867 4.003 -5 7.786 -5z" /> <path d="M5 12h14" />',  # burger
    'australian': '<path d="M19 8h-14a6 6 0 0 0 6 6h2a6 6 0 0 0 6 -5.775l0 -.225z" /> <path d="M17 20a2 2 0 1 1 0 -4a2 2 0 0 1 0 4z" /> <path d="M15 14l1 2" /> <path d="M9 14l-3 6" /> <path d="M15 18h-8" /> <path d="M15 5v-1" /> <path d="M12 5v-1" /> <path d="M9 5v-1" />',  # grill
    'british': '<path d="M8.500 9h7" /> <path d="M8.500 9c-2.600 2.300 -2.600 6.700 0 9h7c2.600 -2.300 2.600 -6.700 0 -9" /> <path d="M9.500 9a2.500 2.500 0 0 1 5 0" /> <path d="M12 6.500v-1" /> <path d="M17.300 11.500h.7a2 2 0 0 1 0 4h-.7" /> <path d="M6.600 15c-1.900 -.6 -2.900 -2.300 -3.600 -5l1.500 -.5c.4 1.500 1 2.400 2 2.900" /> <path d="M7 20.500h10" />',  # a teapot with spout, lid and handle, drawn for this book in the Tabler style
    'chinese': '<path d="M4 11h16a1 1 0 0 1 1 1v.5c0 1.5 -2.517 5.573 -4 6.5v1a1 1 0 0 1 -1 1h-8a1 1 0 0 1 -1 -1v-1c-1.687 -1.054 -4 -5 -4 -6.5v-.5a1 1 0 0 1 1 -1z" /> <path d="M19 7l-14 1" /> <path d="M19 2l-14 3" />',  # bowl-chopsticks
    'greek': '<path d="M21 5.6c-3.2 -.7 -6.6 .2 -9.2 2.6" /> <path d="M13.2 6.9q-.9 -3.3 -4.6 -3.7q.5 3.4 4.6 3.7z" /> <path d="M11.9 8.1q-3 -2.3 -6.6 -.7q3 2.6 6.6 .7z" /> <path d="M11.9 8.3c-1.2 .9 -1.9 2 -2.13 3.46" /> <path d="M9.77 11.76a3 4.3 20 1 1 -2.94 8.08a3 4.3 20 1 1 2.94 -8.08z" /> <path d="M16.2 6.1c-.8 1.3 -1.3 2.8 -1.36 4.54" /> <path d="M14.84 10.64a2.9 4.1 -15 1 1 2.12 7.92a2.9 4.1 -15 1 1 -2.12 -7.92z" /> <path d="M6.9 14c-.5 .7 -.7 1.5 -.6 2.4" /> <path d="M14.4 12.8c-.4 .6 -.6 1.3 -.5 2.1" />',  # two olives on a twig, drawn for this book in the Tabler style (no icon set has an olive)
    'indian': '<path d="M4 11h16" /> <path d="M5.500 11c0 4 2.700 7 6.500 7s6.500 -3 6.500 -7" /> <path d="M4 11c-2.200 0 -2.200 2.800 1.800 2.500" /> <path d="M20 11c2.200 0 2.200 2.800 -1.800 2.500" /> <path d="M9.500 20.500h5" /> <path d="M12 3a2.400 2.400 0 0 0 -1 2a2.400 2.400 0 0 0 1 2" /> <path d="M16 3a2.400 2.400 0 0 0 -1 2a2.400 2.400 0 0 0 1 2" /> <path d="M8 3a2.400 2.400 0 0 0 -1 2a2.400 2.400 0 0 0 1 2" />',  # a steaming kadai with its two handles, drawn for this book in the Tabler style
    'italian': '<path d="M12 21.5c-3.04 0 -5.952 -.714 -8.5 -1.983l8.5 -16.517l8.5 16.517a19.09 19.09 0 0 1 -8.5 1.983z" /> <path d="M5.38 15.866a14.94 14.94 0 0 0 6.815 1.634a14.944 14.944 0 0 0 6.502 -1.479" /> <path d="M10.9 8.9a1.1 1.1 0 1 0 2.2 0a1.1 1.1 0 1 0 -2.2 0" /> <path d="M8.4 13.2a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0 -2.4 0" /> <path d="M13.2 12.7a1.2 1.2 0 1 0 2.4 0a1.2 1.2 0 1 0 -2.4 0" />',  # pizza, with pepperoni circles rather than the icon's dots
    'japanese': '<path d="M16.69 7.44a6.973 6.973 0 0 0 -1.69 4.56c0 1.747 .64 3.345 1.699 4.571" /> <path d="M2 9.504c7.715 8.647 14.75 10.265 20 2.498c-5.25 -7.761 -12.285 -6.142 -20 2.504" /> <path d="M18 11v.01" /> <path d="M11.5 10.5c-.667 1 -.667 2 0 3" />',  # fish
    'mexican': '<path d="M13 11c0 2.21 -2.239 4 -5 4s-5 -1.79 -5 -4a8 8 0 1 0 16 0a3 3 0 0 0 -6 0" /> <path d="M16 8c0 -2 2 -4 4 -4" />',  # pepper
    'south african': '<path d="M4.500 10h15" /> <path d="M6 10c-1.700 3 -1 6.500 2 8h8c3 -1.500 3.700 -5 2 -8" /> <path d="M8 10a4 3.500 0 0 1 8 0" /> <path d="M12 6.500v-1" /> <path d="M8.500 18l-1 2.500" /> <path d="M15.500 18l1 2.500" /> <path d="M12 18v2.500" />',  # a three-legged potjie pot, drawn for this book in the Tabler style
    'spanish': '<path d="M5 12a7 7 0 1 0 14 0a7 7 0 1 0 -14 0" /> <path d="M5.100 10.750h-1.350a1.250 1.250 0 0 0 0 2.500h1.350" /> <path d="M18.900 10.750h1.350a1.250 1.250 0 0 1 0 2.500h-1.350" /> <path d="M15.39 11.72a2.2 2.2 0 0 0 -3.11 -3.11z" /> <path d="M8.61 12.28a2.2 2.2 0 0 0 3.11 3.11z" /> <path d="M9 9.200v.01" /> <path d="M15 14.800v.01" />',  # a paella pan from above with lemon wedges, drawn for this book in the Tabler style
    'thai': '<path d="M17.536 3.393c3.905 3.906 3.905 10.237 0 14.143c-3.906 3.905 -10.237 3.905 -14.143 0l14.143 -14.143" /> <path d="M5.868 15.06a6.5 6.5 0 0 0 9.193 -9.192" /> <path d="M10.464 10.464l4.597 4.597" /> <path d="M10.464 10.464v6.364" /> <path d="M10.464 10.464h6.364" />',  # lemon (a lime slice)
    '_default': '<path d="M19 3v12h-5c-.023 -3.681 .184 -7.406 5 -12zm0 12v6h-1v-3m-10 -14v17m-3 -17v3a3 3 0 1 0 6 0v-3" />',  # tools-kitchen-2
}
# Where each cuisine sits on the home page map: (longitude, latitude, label side:
# "start" right of the pin, "end" left of it, "above" over it).
# Add one per new cuisine; cuisines without a place are left off the map.
CUISINE_PLACES = {
    "american": (-98, 39, "end"),
    "australian": (134, -25, "end"),
    "british": (-2, 54, "end"),
    "chinese": (104, 34, "start"),
    "greek": (22, 39, "start"),
    "indian": (78, 22, "end"),
    "italian": (12.5, 42.5, "above"),
    "japanese": (138, 37, "start"),
    "mexican": (-102, 23, "end"),
    "south african": (25, -29, "start"),
    "spanish": (-3.7, 40, "end"),
    "thai": (101, 15, "start"),
}
# A few words from us at the top of a cuisine's page and its divider in the printed book.
# Optional: only cuisines with something personal to say need one.
CUISINE_STORIES = {
    "japanese": "Japanese food is the closest to my heart. I speak Japanese and go back to Japan often, "
                "and these are the dishes I cook to bring a little of it home.",
}
QUICK_CHIPS = (("quick", f"Under {QUICK_MINUTES} min"), ("make-ahead", "Make ahead"), ("project", "Weekend project"))
# Hand-picked tags (a recipe's `tags:` line), in chip order. Others are allowed and sort after.
TAG_ORDER = ("Christmas", "Sunday roast", "Barbecue", "Party food", "Vegetarian", "Vegan", "Spicy")
# Content hash of each stylesheet and script written so far, filled in by write().
ASSET_VERSIONS = {}
# docs/ is fully generated, but these must survive a rebuild.
KEEP_IN_DOCS = {".nojekyll", "CNAME"}


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def parse(path):
    text = path.read_text(encoding="utf-8")
    m = re.match(r"---\n(.*?)\n---\n(.*)", text, re.S)
    if not m:
        sys.exit(f"{path}: missing front matter")
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            meta[key.strip()] = value.strip().strip('"')
    missing = [k for k in REQUIRED if not meta.get(k)]
    if missing:
        sys.exit(f"{path}: missing {', '.join(missing)}")
    meta["body"] = m.group(2)
    meta["path"] = path.relative_to(ROOT).as_posix()
    meta["stem"] = path.stem
    meta["url"] = f"{slug(meta['cuisine'])}/{slug(meta['category'])}/{path.stem}.html"
    return meta


def inline(text):
    text = html.escape(text, quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    text = re.sub(r"\[(.+?)\]\((.+?)\)", r'<a href="\2">\1</a>', text)
    return text


def render(body):
    """Render the small Markdown subset recipes use: ## / ### headings,
    paragraphs, '- ' bullet lists and '1. ' numbered lists."""
    out, para, list_tag = [], [], None

    def flush():
        nonlocal list_tag
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()
        if list_tag:
            out.append(f"</{list_tag}>")
            list_tag = None

    for raw in body.splitlines():
        line = raw.strip()
        item = re.match(r"(-|\d+\.)\s+(.*)", line)
        if not line:
            flush()
        elif line.startswith("### "):
            flush()
            out.append(f'<h5>{inline(line[4:])}</h5>')
        elif line.startswith("## "):
            flush()
            name = line[3:]
            out.append(f'<h4 class="part part-{slug(name)}">{inline(name)}</h4>')
        elif item:
            tag = "ul" if item.group(1) == "-" else "ol"
            if para:
                flush()
            if list_tag != tag:
                flush()
                out.append(f"<{tag}>")
                list_tag = tag
            out.append(f"<li>{inline(item.group(2))}</li>")
        elif list_tag and raw.startswith((" ", "\t")):
            out[-1] = out[-1][:-5] + " " + inline(line) + "</li>"
        else:
            if list_tag:
                flush()
            para.append(line)
    flush()
    return "\n".join(out)


def sections(body):
    """(intro markdown, {heading: markdown}) for a recipe body split on its ## headings."""
    parts = re.split(r"^## (.+)$", body, flags=re.M)
    return parts[0].strip(), {name.strip(): md for name, md in zip(parts[1::2], parts[2::2])}


def bullets(md):
    return re.findall(r"^- (.*)", md or "", re.M)


SPICY_SECTION, SPICY_NAME = "Make It Spicy", "Make it spicy"


def extra_options(parts):
    """Every optional card a recipe has: its topping options, then "Make it spicy"."""
    spicy = [(SPICY_NAME, parts[SPICY_SECTION])] if parts.get(SPICY_SECTION) else []
    return options_of(parts.get("Topping Options")) + spicy


def options_of(md):
    """[(name, markdown)] for each '### Option' in a Topping Options section."""
    chunks = re.split(r"^### (.+)$", md or "", flags=re.M)
    return [(name.strip(), body) for name, body in zip(chunks[1::2], chunks[2::2])]


def find_photos(recipes):
    """Match photos/<recipe file name>.<jpg|jpeg|png|webp> to recipes by file name."""
    if not PHOTOS.is_dir():
        return
    by_stem = {}
    for r in recipes:
        by_stem.setdefault(r["stem"], []).append(r)
    for photo in sorted(PHOTOS.iterdir()):
        if photo.suffix.lower() not in PHOTO_EXTENSIONS:
            continue
        owners = by_stem.get(photo.stem, [])
        if not owners:
            print(f"Warning: {photo.name} doesn't match any recipe file name, so it isn't used.")
            continue
        if len(owners) > 1:
            sys.exit(f"{photo.name} matches more than one recipe: {', '.join(o['path'] for o in owners)}. "
                     "Rename one of the recipe files.")
        if owners[0].get("photo"):
            sys.exit(f"{owners[0]['stem']} has more than one photo in photos/. Keep just one.")
        if photo.stat().st_size > PHOTO_WARN_BYTES:
            print(f"Warning: {photo.name} is {photo.stat().st_size // 1000} KB; "
                  "under about 1 MB keeps the site quick on phones.")
        owners[0]["photo"] = f"photos/{photo.stem}{photo.suffix.lower()}"
        owners[0]["photo_source"] = photo


def load():
    book, recipes = {}, []
    for path in sorted(RECIPES.rglob("*.md")):
        if path.name.startswith("_"):
            continue
        r = parse(path)
        r["added"] = date_added(r)
        r["tags"] = recipe_tags(r)
        recipes.append(r)
        book.setdefault(r["cuisine"], {}).setdefault(r["category"], []).append(r)
    find_photos(recipes)
    # Journal entry numbers, in the order recipes were added to the book.
    for n, r in enumerate(sorted(recipes, key=lambda r: (r["added"], r["title"])), 1):
        r["entry"] = n
    link_related(recipes)
    for cats in book.values():
        for rs in cats.values():
            rs.sort(key=lambda r: r["title"].lower())
    book = {c: dict(sorted(cats.items())) for c, cats in sorted(book.items())}
    for cuisine in book:
        for rs in book[cuisine].values():
            for r in rs:
                r["tone"] = slug(cuisine)  # .tone-<cuisine> in style.css
    return book


def load_basics(book):
    """The basics, as recipe-like entries at basics/<name>.html, coloured like their cuisine."""
    basics = []
    for path in sorted(BASICS.glob("*.md")) if BASICS.exists() else []:
        if path.name.startswith("_"):
            continue
        r = parse(path)
        r.update(basic=True, url=f"basics/{path.stem}.html", added=date_added(r), related=[],
                 tone=slug(r["cuisine"]))
        r["tags"] = recipe_tags(r)
        basics.append(r)
    return sorted(basics, key=lambda r: r["title"].lower())


def link_related(recipes):
    """Resolve each recipe's optional `goes with:` titles into r["related"]. The link runs
    both ways, so listing it on one recipe is enough. An unknown title stops the build."""
    by_title = {r["title"]: r for r in recipes}
    for r in recipes:
        r["related"] = []
    for r in recipes:
        for title in (t.strip() for t in r.get("goes with", "").split(",") if t.strip()):
            other = by_title.get(title)
            if not other:
                sys.exit(f"{r['path']}: 'goes with' names \"{title}\", but no recipe has that title")
            for a, b in ((r, other), (other, r)):
                if b is not a and b not in a["related"]:
                    a["related"].append(b)


def link_mentions(text, r, href):
    """Turn the first mention of each related recipe's title in already-rendered HTML into
    a link, skipping anything inside a tag or an existing link."""
    for other in r["related"]:
        name = html.escape(other["title"], quote=False)
        pattern = re.compile(r"(<a\b.*?</a>|<[^>]+>)|(" + re.escape(name) + r")", re.S)
        done = False

        def swap(m):
            nonlocal done
            if m.group(1) or done:
                return m.group(0)
            done = True
            return f'<a class="xref" href="{href(other)}">{m.group(2)}</a>'
        text = pattern.sub(swap, text)
    return text


def all_recipes(book):
    return [r for cats in book.values() for recipes in cats.values() for r in recipes]


def minutes_in(text):
    """Sum of every '<n> min' and '<n> hr' in text (the upper end of a range counts)."""
    found = re.findall(r"(\d+(?:\.\d+)?)(½)?\s*(hr|min)", text)
    return sum((float(n) + (0.5 if half else 0)) * (60 if unit == "hr" else 1) for n, half, unit in found)


def split_time(r):
    """(hands-on, hands-off) minutes from the time line, or None if it has no times.
    Parts like '+ 30 min marinating' or '(mostly rising)' are waiting, not work."""
    time = r.get("time", "")
    if not re.search(r"\d+\s*(hr|min)", time):
        return None
    active = passive = 0
    for part in re.split(r"[+·]", time):
        if re.search(PASSIVE_WORDS, part, re.I):
            passive += minutes_in(part)
        else:
            active += minutes_in(part)
    return active, passive


def recipe_tags(r):
    """Filter tags for the chips: the style, the hand-picked `tags:` from the front
    matter (Christmas, Spicy...), and the time tags worked out from the recipe."""
    r["labels"] = [t.strip() for t in r.get("tags", "").split(",") if t.strip()]
    tags = [slug(r["category"])] + [slug(t) for t in r["labels"]]
    times = split_time(r)
    active, passive = times if times else (None, 0)
    text = (r.get("time", "") + " " + r["body"]).lower()
    ahead = re.search(r"day before|make ahead|made ahead|make these ahead|ahead of time|curing|drying", text)
    if active is not None and active <= QUICK_MINUTES and not passive and not ahead:
        tags.append("quick")
    if ahead or passive >= MAKE_AHEAD_MINUTES:
        tags.append("make-ahead")
    if (active is not None and active >= PROJECT_MINUTES) or "day before" in r.get("time", "").lower():
        tags.append("project")
    return tags


def quick_tag_labels(r):
    return r["labels"] + [label for key, label in QUICK_CHIPS if key in r["tags"]]


def tag_links(r, root):
    """A recipe's tags as links to the home page with that filter already picked."""
    pairs = [(slug(t), t) for t in r["labels"]] + [(k, label) for k, label in QUICK_CHIPS if k in r["tags"]]
    return "".join(f'<a class="tag" href="{root}{HOME_PAGE}?filter={k}#kitchens">{html.escape(t)}</a>' for k, t in pairs)


def tag_buttons(r):
    """Tags on a recipe card (itself a link, so no links inside): pressing one picks that
    filter on the same page (site.js)."""
    pairs = [(slug(t), t) for t in r["labels"]] + [(k, label) for k, label in QUICK_CHIPS if k in r["tags"]]
    return "".join(f'<span class="tag" data-filter-tag="{k}" role="button" tabindex="0">{html.escape(t)}</span>'
                   for k, t in pairs)


def time_facts(r):
    """[(label, value)] from the time line: 'Prep 15 min · Cook 30 min' -> Prep / Cook tiles."""
    facts = []
    for part in (p.strip() for p in r.get("time", "").split("·") if p.strip()):
        word, _, rest = part.partition(" ")
        if word in ("Prep", "Cook") and rest:
            facts.append((word, rest))
        else:
            facts.append(("Time", part))
    return facts


def total_time(r):
    """'1 hr 15 min' when the time line gives both prep and cook as numbers; 'About …'
    if any of it is a range or an estimate. None for day-before recipes, where a
    total in hours would mislead more than help."""
    time = r.get("time", "")
    parts = [p for p in time.split("·") if p.strip()]
    if len(parts) < 2 or "day" in time.lower() or not all(re.search(r"\d½?\s*(hr|min)", p) for p in parts):
        return None
    rough = re.search(r"about|at least|\d½?\s*[–-]\s*\d", time)
    total = minutes_in(time)
    hours, minutes = divmod(round(total / 5) * 5 if rough else round(total), 60)
    if hours >= 24:
        return None
    text = " ".join(filter(None, [f"{hours} hr" if hours else "", f"{minutes} min" if minutes else ""]))
    return f"About {text}" if rough else text


def contents_md(book):
    if not book:
        return "_No recipes yet._"
    lines = []
    for cuisine, cats in book.items():
        lines.append(f"### {cuisine}")
        for category, recipes in cats.items():
            links = ", ".join(f"[{r['title']}]({r['path']})" for r in recipes)
            lines.append(f"- **{category}:** {links}")
        lines.append("")
    count = len(all_recipes(book))
    lines.append(f"_{count} recipe{'s' if count != 1 else ''}._")
    return "\n".join(lines).strip()


def update_readme(book):
    text = README.read_text(encoding="utf-8")
    new = re.sub(
        r"(<!-- CONTENTS:START -->\n).*?(\n<!-- CONTENTS:END -->)",
        lambda m: m.group(1) + contents_md(book) + m.group(2),
        text,
        flags=re.S,
    )
    README.write_text(new, encoding="utf-8", newline="\n")


def cuisine_url(cuisine):
    return f"{slug(cuisine)}/index.html"


def vt_name(prefix, text):
    # Shared view-transition-name so a title glides between pages; must be unique per page.
    return f' style="view-transition-name: {prefix}-{slug(text)}"'


def allergens(r):
    """The ALLERGENS a recipe's main ingredients match (optional toppings and extras aside)."""
    _, parts = sections(r["body"])
    names = [parse_line(line)["n"] or "" for line in bullets(parts.get("Ingredients"))]
    return [label for label, rx in AVOID
            if label in ALLERGENS and any(re.search(rx, n, re.I) for n in names)]


def allergen_line(r, css="allergens"):
    found = allergens(r)
    if not found:
        return ""
    words = [a.lower() for a in found]
    listed = words[0] if len(words) == 1 else ", ".join(words[:-1]) + " and " + words[-1]
    # Jars and packets are matched on what they usually contain, so readers check the label.
    return f'<p class="{css}"><b>Contains</b> {html.escape(listed)}. Check packet labels.</p>'


def meta_line(r):
    meta = [f"Serves {html.escape(r['serves'])}"]
    if r.get("time"):
        meta.append(html.escape(r["time"]))
    return " · ".join(meta)


def icon_inline():
    # Inline copy of the favicon that follows the text colour, for the nav bar.
    svg = (TEMPLATES / ICON).read_text(encoding="utf-8").strip()
    return (svg.replace('fill="#fbf8f3" stroke="#8a3b24"', 'fill="none" stroke="currentColor"')
               .replace("<svg ", '<svg aria-hidden="true" ', 1))


def cuisine_art(cuisine, css):
    paths = CUISINE_ART.get(cuisine.lower(), CUISINE_ART["_default"])
    # pathLength lets CSS "draw" each line in, whatever its real length.
    paths = paths.replace("<path ", '<path pathLength="1" ')
    # Thinner than the icon set's default 2, since these are shown large.
    return (f'<svg class="{css} draw" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.15" stroke-linecap="round" stroke-linejoin="round">{paths}</svg>')


def intro(r):
    """The recipe's opening paragraph (the lead, before any story paragraphs), as plain text."""
    head = r["body"].split("\n## ", 1)[0].strip().split("\n\n")[0]
    return re.sub(r"[*_]", "", " ".join(head.split()))


def intro_html(intro_md, r, xref):
    """The lead paragraph for the recipe header, then any story paragraphs after it, which
    phones fold behind "Read the story" (recipe.js). Related titles become links."""
    paras = [inline(" ".join(p.split())) for p in intro_md.split("\n\n") if p.strip()]
    if not paras:
        return ""
    lead = f'<p class="hero-intro">{paras[0]}</p>'
    story = ""
    if len(paras) > 1:
        story = ('<div class="hero-story" id="hero-story">' + "".join(f"<p>{p}</p>" for p in paras[1:]) + "</div>"
                 '<button type="button" class="story-toggle" aria-expanded="false" aria-controls="hero-story" hidden>'
                 'Read the story</button>')
    return link_mentions(lead + story, r, xref)


def search_index(book, basics):
    """Every recipe's details for search, the home page, shopping list and "What can I cook?"."""
    entries = []
    for r in all_recipes(book) + basics:
        _, parts = sections(r["body"])
        # Search covers topping options too, so searching a topping finds its recipe.
        lines = bullets(parts.get("Ingredients")) + bullets(parts.get("Topping Options")) + bullets(parts.get(SPICY_SECTION))
        serves = re.match(r"\d+", r["serves"])
        entries.append({"title": r["title"], "cuisine": r["cuisine"], "category": r["category"],
                        # Search finds a recipe by its US and UK ingredient names too ("cilantro").
                        "url": r["url"], "text": " ".join(lines + quick_tag_labels(r) + (["Basic"] if r.get("basic") else []) + [re.sub(r"\\b|\\|s\?", "", v).replace("?", "")
                                                                                for line in lines for v in name_variants(line)]),
                        "meta": html.unescape(meta_line(r)), "intro": intro(r),
                        "photo": r.get("photo", ""), "tags": r["tags"],
                        "serves": int(serves.group()) if serves else 1,
                        "lunch": lunch_score(r), "meal": r["category"] not in NOT_MEALS, "plan": plannable(r),
                        "basic": bool(r.get("basic")),
                        "minutes": plan_minutes(r), "fried": deep_fried(r),
                        "keeps": keeps_days(r), "keepsWhat": keeps_info(r)[1].lower(), "labels": r["labels"],
                        "ingredients": link_loose_words([parse_line(line) for line in bullets(parts.get("Ingredients"))]),
                        "options": [{"name": name, "ingredients": [parse_line(line) for line in bullets(md)]}
                                    for name, md in extra_options(parts)]})
    # The shopping list sorts items typed straight onto it with the same rules as recipe lines.
    shop = {"aisles": list(AISLES),
            "ingredients": [[p, name, aisle, staple] for p, name, aisle, staple in INGREDIENTS if name],
            "groceries": [[p, aisle] for p, aisle in GROCERIES],
            "suggestions": list(GROCERY_SUGGESTIONS),
            "names": [[p, us, uk, lines_only] for p, us, uk, lines_only in NAMES],
            # The week plan rules, so "build my week" in the browser picks the same way the build does.
            "plan": {"size": PLAN_SIZE, "diets": [[label, rule] for label, rule in DIETS], "lunches": PLAN_LUNCHES, "maxSame": PLAN_MAX_SAME, "minCuisines": PLAN_MIN_CUISINES,
                     "fresh": list(PLAN_FRESH), "freshWeight": PLAN_FRESH_WEIGHT, "everyday": list(PLAN_EVERYDAY),
                     "count": PLAN_COUNT, "names": [list(n) for n in PLAN_NAMES],
                     "packs": [list(p) for p in PACKS], "avoid": [list(a) for a in AVOID], "swaps": [[g, p, use, list(only[0]) if only else None] for g, p, use, *only in SWAPS],
                     "pricesChecked": PRICES_CHECKED, "inflation": list(FOOD_INFLATION),
                     "longMinutes": PLAN_LONG_MINUTES, "maxLong": PLAN_MAX_LONG, "maxFried": PLAN_MAX_FRIED,
                     "maxWeekMinutes": PLAN_MAX_WEEK_MINUTES, "kidPortion": PLAN_KID_PORTION, "lunchSaving": list(LUNCH_SAVING)}}
    return ("window.FIELD_KITCHEN_INDEX = " + json.dumps(entries, ensure_ascii=False, indent=0) + ";\n"
            "window.FIELD_KITCHEN_SHOP = " + json.dumps(shop, ensure_ascii=False) + ";\n")


# Shown by recipe.js once the comments load, so a page that can't reach Supabase shows nothing.
COMMENTS_HTML = """<section class="comments" hidden>
    <h2>Comments</h2>
    <ol class="comment-list"></ol>
    <form class="comment-form">
      <label>Name<input name="name" maxlength="60" autocomplete="name" required></label>
      <label>Comment<textarea name="body" maxlength="1000" rows="3" required></textarea></label>
      <input name="website" class="comment-trap" tabindex="-1" autocomplete="off" aria-hidden="true">
      <button type="submit" class="pill pill-outline">Post comment</button>
      <p class="comment-status" role="status"></p>
    </form>
  </section>"""


def svg_icon(name, css=""):
    cls = f' class="{css}"' if css else ""
    return (f'<svg{cls} aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
            f'stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">{NAV_ICONS[name]}</svg>')


def nav_html(book, root, current=None):
    links = []
    for cuisine, cats in book.items():
        here = ' aria-current="page"' if cuisine == current else ""
        n = sum(len(rs) for rs in cats.values())
        links.append(f'<li><a href="{root}{cuisine_url(cuisine)}"{here}>{html.escape(cuisine)}'
                     f'<small>{n}</small></a></li>')
    in_cuisine = " current" if current in book else ""

    def here(page):
        return ' aria-current="page"' if current == page else ""
    return f"""<nav class="site-nav" aria-label="Site" data-root="{root}">
  <div class="inner">
    <a class="home" href="{root}index.html">{icon_inline()}{TITLE}</a>
    <div class="menu" id="site-menu">
      <div class="cuisine-menu">
        <button type="button" class="nav-button cuisine-toggle{in_cuisine}" aria-expanded="false" aria-controls="cuisine-list">Cuisines{svg_icon("chevron", "chevron")}</button>
        <ul class="cuisine-list" id="cuisine-list">{"".join(links)}</ul>
      </div>
      <a class="nav-button" href="{root}{COOK_PAGE}"{here(COOK_PAGE)}>{svg_icon("sparkle")}What can I cook?</a>
      <a class="nav-button" href="{root}{PLANS_PAGE}"{here(PLANS_PAGE)}>{svg_icon("calendar")}Week plans</a>
      <a class="nav-button print" href="{root}{BOOK_PAGE}"{here(BOOK_PAGE)}>{svg_icon("printer")}Print</a>
      <form class="search" role="search">
        <label class="search-field">{svg_icon("search")}<input type="search" placeholder="Search recipes" aria-label="Search recipes or ingredients" autocomplete="off"><kbd title="Ctrl or ⌘ K opens the command palette">/</kbd></label>
        <ul class="search-results" hidden></ul>
      </form>
    </div>
    <a class="nav-button list-link" href="{root}{LIST_PAGE}"{here(LIST_PAGE)} aria-label="Shopping list">{svg_icon("basket")}<span class="list-count" hidden>0</span></a>
    <button type="button" class="nav-button search-toggle" aria-label="Search recipes" hidden>{svg_icon("search")}</button>
    <button type="button" class="nav-button theme-toggle" aria-label="Switch between light and dark">{svg_icon("moon", "moon")}{svg_icon("sun", "sun")}</button>
    <button type="button" class="nav-button menu-toggle" aria-expanded="false" aria-controls="site-menu" aria-label="Menu">{svg_icon("menu")}</button>
  </div>
</nav>
<nav class="tabbar" aria-label="Quick links">
  <a href="{root}index.html"{here(HOME_PAGE)}>{svg_icon("home")}<span>Home</span></a>
  <a href="{root}{PLANS_PAGE}"{here(PLANS_PAGE)}>{svg_icon("calendar")}<span>Plans</span></a>
  <a href="{root}{COOK_PAGE}"{here(COOK_PAGE)}>{svg_icon("sparkle")}<span>Cook</span></a>
  <a href="{root}{LIST_PAGE}"{here(LIST_PAGE)}>{svg_icon("basket")}<span>List</span><span class="list-count" hidden>0</span></a>
</nav>"""


def toc_html(book, href):
    """Contents list grouped by cuisine and style; href(r) gives each recipe's link."""
    if not book:
        return '<li class="empty">No recipes yet.</li>'
    toc = []
    for cuisine, cats in book.items():
        toc.append(f'<li class="toc-cuisine"><a href="{href(cuisine)}">{html.escape(cuisine)}</a><ul>')
        for category, recipes in cats.items():
            toc.append(f'<li class="toc-category"><span>{html.escape(category)}</span><ul>')
            for r in recipes:
                toc.append(f'<li><a href="{href(r)}">{html.escape(r["title"])}</a></li>')
            toc.append("</ul></li>")
        toc.append("</ul></li>")
    return "\n".join(toc)


def source_html(r):
    """'Based on <source>': we change recipes as we cook them, so they aren't copies.
    Our own recipes ("Family recipe", "Our own, ...") are shown as written."""
    if not r.get("source"):
        return ""
    s = r["source"]
    if re.match(r"(family recipe|our own)", s, re.I):
        return f'<p class="source">{html.escape(s)}</p>'
    label = html.escape(re.sub(r"^https?://(www\.)?", "", s).split("/")[0])
    s_html = f'<a href="{html.escape(s)}">{label}</a>' if s.startswith("http") else html.escape(s)
    return f'<p class="source">Based on {s_html}</p>'


def recipe_html(r, root="", anchor=None):
    """A recipe as it appears in the printed book: one plain column."""
    photo = ""
    if r.get("photo"):
        photo = (f'<figure class="recipe-photo"><img src="{root}{r["photo"]}" '
                 f'alt="{html.escape(r["title"])}" loading="lazy"></figure>')
    id_attr = f' id="{anchor}"' if anchor else ""
    return f"""
<article class="recipe"{id_attr}>
  {photo}
  <p class="kicker">{html.escape(r['cuisine'])} · {html.escape(r['category'])}</p>
  <h3>{html.escape(r['title'])}</h3>
  <p class="meta">{meta_line(r)}</p>
  {render(r['body'])}
  {f'<p class="book-leftovers"><b>Leftovers:</b> {inline(r["leftovers"])}</p>' if r.get("leftovers") else ""}
  {goes_with_line(r)}
  {allergen_line(r, "book-allergens")}
  {source_html(r)}
</article>"""


def goes_with_line(r):
    """The printed book's 'Goes well with' line, linking to each recipe's page in the book."""
    if not r["related"]:
        return ""
    links = ", ".join(f'<a href="#{slug(o["url"][:-5])}">{html.escape(o["title"])}</a>' for o in r["related"])
    return f'<p class="goes-with">Goes well with {links}</p>'


def related_html(r, root):
    """'Goes well with' cards at the foot of a recipe page."""
    if not r["related"]:
        return ""
    cards = "".join(
        f'<a class="related-card tone-{o["tone"]}" href="{root}{o["url"]}">'
        f'{cuisine_art(o["cuisine"], "related-art")}'
        f'<span class="related-where">{html.escape(o["cuisine"])} · {html.escape(o["category"])}</span>'
        f'<strong>{html.escape(o["title"])}</strong>'
        f'<small>{meta_line(o)}</small></a>'
        for o in r["related"])
    return f'<section class="related reveal" aria-label="Goes well with"><h2>Goes well with</h2><div class="related-cards">{cards}</div></section>'


def footer_html(book, root, style="slim"):
    """The sign-off: one quiet line on most pages ("slim"), the full signed footer on
    the home page ("full"), and the last page of the printed book ("colophon")."""
    n = len(all_recipes(book))
    meta = (f'<a href="{root}index.html">{TITLE}</a> · Est. {ESTABLISHED} · '
            f'{n} recipe{"s" if n != 1 else ""} and counting')
    if style == "slim":
        return f"""<footer class="site-footer slim">
  <p class="footer-meta">{meta} · Collected, cooked and written down by <span>{AUTHOR}</span></p>
</footer>"""
    hat = icon_inline().replace("<svg ", '<svg class="footer-hat" ', 1)
    css = "site-footer colophon" if style == "colophon" else "site-footer"
    return f"""<footer class="{css}">
  <div class="inner">
    {hat}
    <p class="footer-sign">Collected, cooked and written down by <span>{AUTHOR}</span></p>
    <p class="footer-story">Every recipe here has been made at our table, tweaked a little and argued over a lot. This book is meant to be cooked from: splattered, scribbled in and handed down, like the recipe tins and dog-eared cards that came before it.</p>
    <div class="ornament">· · ·</div>
    <p class="footer-meta">{meta}</p>
  </div>
</footer>"""


def page(book, depth, page_title, content, current=None, main_class=None, footer="slim"):
    root = "../" * depth
    template = (TEMPLATES / "page.html").read_text(encoding="utf-8")
    return (template.replace("{{PAGE_TITLE}}", html.escape(page_title))
                    .replace("{{ROOT}}", root)
                    .replace("{{NAV}}", nav_html(book, root, current))
                    .replace("{{MAIN_CLASS}}", f' class="{main_class}"' if main_class else "")
                    .replace("{{CONTENT}}", content)
                    .replace("{{FOOTER}}", footer_html(book, root, footer)))


def date_added(r):
    # Timestamp of the commit that first added the file (full time, so recipes added
    # the same day still sort newest first); uncommitted recipes count as added now.
    try:
        out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%aI", "--", r["path"]],
                             cwd=ROOT, capture_output=True, text=True, timeout=10).stdout.split()
    except (OSError, subprocess.SubprocessError):
        out = []
    return out[-1] if out else datetime.now().astimezone().isoformat(timespec="seconds")


def nice_date(iso):
    d = date.fromisoformat(iso[:10])
    return f"{d.day} {d.strftime('%b %Y')}"


def chips_html(recipes, with_styles=True):
    """One compact filter row: All, the time chips, the hand-picked occasion & diet
    chips, and (optionally) a style dropdown. Only filters that match something show."""
    counts = {}
    for r in recipes:
        for t in r["tags"]:
            counts[t] = counts.get(t, 0) + 1
    labels = {t for r in recipes for t in r["labels"]}
    ordered = [t for t in TAG_ORDER if t in labels] + sorted(labels - set(TAG_ORDER))
    time_chips = [(key, label) for key, label in QUICK_CHIPS if counts.get(key)]
    tag_chips = [(slug(t), t) for t in ordered]
    styles = sorted({r["category"] for r in recipes}) if with_styles else []
    if not (time_chips or tag_chips or styles):
        return ""

    def chip(key, label):
        n = counts[key]
        return (f'<button type="button" class="chip" data-filter="{key}" aria-pressed="false" '
                f'title="{n} recipe{"s" if n != 1 else ""}">{html.escape(label)}</button>')
    parts = ['<button type="button" class="chip" data-filter="" aria-pressed="true">All</button>']
    parts += [chip(k, l) for k, l in time_chips]
    if time_chips and tag_chips:
        parts.append('<span class="chip-sep" aria-hidden="true"></span>')
    parts += [chip(k, l) for k, l in tag_chips]
    select = ""
    if styles:
        # A custom menu rather than a <select>, whose option list can't be styled.
        options = '<li><button type="button" data-style="" aria-selected="true">Any style</button></li>' + "".join(
            f'<li><button type="button" data-style="{slug(s)}" aria-selected="false">{html.escape(s)}'
            f'<small>{counts[slug(s)]}</small></button></li>'
            for s in styles)
        select = (f'<div class="style-menu"><button type="button" class="style-toggle" aria-expanded="false" '
                  f'aria-haspopup="listbox" aria-label="Filter by style"><span>Any style</span>{svg_icon("chevron", "chevron")}</button>'
                  f'<ul class="style-list" role="listbox" aria-label="Styles">{options}</ul></div>')
    # One line: the chips scroll sideways if they don't fit; the style dropdown stays put.
    return (f'<div class="chips" role="group" aria-label="Filter recipes" hidden>'
            f'<div class="chip-track">{"".join(parts)}</div>{select}</div>'
            '<p class="filter-empty" hidden>Nothing matches that filter yet.</p>')


def world_map(book):
    """Dotted world map with a glowing pin per cuisine, linking to its page."""
    data = json.loads((TEMPLATES / WORLD_DOTS).read_text(encoding="utf-8"))
    land = "".join(f"M{x:g} {y:g}h0" for x, y in data["dots"])
    pins = []
    for i, (cuisine, cats) in enumerate(book.items()):
        place = CUISINE_PLACES.get(cuisine.lower())
        if not place:
            print(f"Note: {cuisine} has no CUISINE_PLACES entry, so it isn't on the home page map.")
            continue
        lon, lat, side = place
        x, y = lon + 180, 80 - lat
        n = sum(len(rs) for rs in cats.values())
        # Label to the right ("start"), left ("end") or centred above the pin ("above").
        dx, dy, anchor = {"start": (4.5, 1.4, "start"), "end": (-4.5, 1.4, "end"), "above": (0, -4.5, "middle")}[side]
        pins.append(
            f'<a class="pin tone-{slug(cuisine)}" href="{cuisine_url(cuisine)}" '
            f'aria-label="{html.escape(cuisine)}: {n} recipe{"s" if n != 1 else ""}">'
            # A wider see-through circle, so a fingertip doesn't have to land on the dot itself.
            f'<circle class="pin-hit" cx="{x:g}" cy="{y:g}" r="6"/>'
            f'<circle class="pin-pulse" cx="{x:g}" cy="{y:g}" r="3"/>'
            f'<circle class="pin-dot" cx="{x:g}" cy="{y:g}" r="{1.6 + min(n, 6) * 0.25:g}"/>'
            f'<text x="{x + dx:g}" y="{y + dy:g}" text-anchor="{anchor}">{html.escape(cuisine)}</text></a>')
    return f"""
  <section class="atlas reveal" id="atlas" aria-label="Where our recipes come from">
    <div class="section-head">
      <h2>Field map</h2>
    </div>
    <div class="atlas-map">
      <svg viewBox="0 0 {data['width']} {data['height']}" role="img" aria-label="World map with a pin for each cuisine">
        <path class="land" d="{land}"/>
        {"".join(pins)}
      </svg>
    </div>
  </section>"""


def masthead_title():
    """The title stacked a word to a line, its middle word in italic: The / *Field* / Kitchen."""
    words = TITLE.split()
    if len(words) < 3:
        return html.escape(TITLE)
    first, middle, last = words[0], " ".join(words[1:-1]), words[-1]
    # A pencil stroke under the middle word, drawn in once (style.css).
    underline = ('<svg class="scribble" viewBox="0 0 200 24" aria-hidden="true" preserveAspectRatio="none">'
                 '<path pathLength="1" d="M3 15 C 40 7, 85 5, 122 10 S 178 19, 197 8"/></svg>')
    return f'<span>{html.escape(first)}</span><em>{html.escape(middle)}{underline}</em><span>{html.escape(last)}</span>'


def home_html(book):
    recipes = all_recipes(book)
    count, cuisines = len(recipes), len(book)
    quick = [r for r in recipes if "quick" in r["tags"] and r["category"] not in NOT_MEALS]
    hat = icon_inline().replace("<svg ", '<svg class="hat" ', 1)
    # The masthead's moving band: every cuisine, in its own colour.
    marquee = "".join(f'<span class="tone-{slug(c)}"><i></i>{html.escape(c)}</span>' for c in book)

    def plural(n, word):
        return f"{n} {word}{'' if n == 1 else 's'}"

    pick = recipes[0] if recipes else None
    feature = ""
    if pick:
        photo = pick.get("photo", "")
        feature = f"""
    <section class="tile tile-feature reveal" aria-live="polite">
      <figure class="feature-photo"{'' if photo else ' hidden'}><img src="{photo}" alt=""></figure>
      <p class="eyebrow">Why not cook…</p>
      <h2><a href="{pick['url']}">{html.escape(pick['title'])}</a></h2>
      <p class="feature-where">{html.escape(pick['cuisine'])} · {html.escape(pick['category'])}</p>
      <p class="feature-meta">{meta_line(pick)}</p>
      <p class="feature-intro">{html.escape(intro(pick))}</p>
      <div class="tile-actions">
        <a class="pill pill-light" href="{pick['url']}">Open recipe</a>
        <button type="button" class="pill pill-ghost feature-next" hidden>Pick another</button>
      </div>
    </section>"""

    added = sorted(recipes, key=lambda r: r["entry"], reverse=True)[:RECENT_COUNT]  # newest entries first
    recent = "".join(
        f'<li><b class="entry-tag">Nº {r["entry"]}</b><a href="{r["url"]}">{html.escape(r["title"])}</a>'
        f'<span>{nice_date(r["added"])}</span></li>'
        for r in added
    )

    # Quick wins for tonight (home.js reshuffles them), and a tile home.js fills with
    # this reader's own favourites and recently opened recipes.
    tonight = ""
    if quick:
        picks = "".join(
            f'<li><a href="{r["url"]}"><strong>{html.escape(r["title"])}</strong>'
            f'<span>{html.escape(r["cuisine"])} · {html.escape(r["category"])}</span>'
            f'<small>{meta_line(r)}</small></a></li>'
            for r in quick[:TONIGHT_COUNT])
        tonight = f"""
    <section class="tile tile-tonight reveal">
      <div class="tonight-head">
        <div>
          <p class="eyebrow">Cook tonight</p>
          <h2>On the table in under {QUICK_MINUTES} minutes</h2>
        </div>
        <button type="button" class="pill pill-outline pill-sm tonight-shuffle" hidden>Shuffle</button>
      </div>
      <ul class="tonight-list" data-count="{TONIGHT_COUNT}" data-skip="{html.escape(",".join(NOT_MEALS))}">{picks}</ul>
    </section>
    <section class="tile tile-yours reveal" hidden>
      <p class="eyebrow">Your kitchen</p>
      <div class="yours-favs" hidden><h3>{svg_icon("heart")}Favourites</h3><ul></ul></div>
      <div class="yours-recent" hidden><h3>Recently opened</h3><ul></ul></div>
    </section>"""

    cards = []
    for i, (cuisine, cats) in enumerate(book.items()):
        n = sum(len(rs) for rs in cats.values())
        # At most three style tags, so every card's tags fit on one line.
        names = list(cats)
        tags = "".join(f'<a class="tag" href="{cuisine_url(cuisine)}#{slug(c)}">{html.escape(c)}</a>' for c in names[:CARD_TAGS])
        if len(names) > CARD_TAGS:
            hidden = ", ".join(names[CARD_TAGS:])
            tags += (f'<a class="tag tag-more" href="{cuisine_url(cuisine)}" title="{html.escape(hidden)}">'
                     f'+{len(names) - CARD_TAGS}</a>')
        items = "".join(
            f'<li data-tags="{" ".join(r["tags"])}">'
            + (f'<img class="thumb" src="{r["photo"]}" alt="" loading="lazy">' if r.get("photo") else "")
            + f'<div><a href="{r["url"]}"{vt_name("r", r["url"][:-5])}>{html.escape(r["title"])}</a>'
            f'<span>{html.escape(r.get("time") or "Serves " + r["serves"])}</span></div></li>'
            for rs in cats.values() for r in rs
        )
        cards.append(f"""
      <article class="kitchen filter-group tone-{slug(cuisine)} reveal" data-limit="{KITCHEN_CARD_RECIPES}" data-tilt>
        {cuisine_art(cuisine, "kitchen-art")}
        <header>
          <h3><a href="{cuisine_url(cuisine)}"{vt_name("c", cuisine)}>{html.escape(cuisine)}</a></h3>
          <span class="kitchen-count" data-n="{n}">{n}</span>
        </header>
        <div class="tags">{tags}</div>
        <ul>{items}</ul>
        <a class="kitchen-more" href="{cuisine_url(cuisine)}">{f"All {n} {html.escape(cuisine)} recipes" if n > KITCHEN_CARD_RECIPES else f"All {html.escape(cuisine)} recipes"} →</a>
      </article>""")

    content = f"""
  <div class="bento">
    <header class="tile tile-hero masthead reveal">
      <div class="seal" aria-hidden="true">
        <svg class="seal-ring" viewBox="0 0 120 120"><defs><path id="seal-path" d="M60,60 m-47,0 a47,47 0 1,1 94,0 a47,47 0 1,1 -94,0"/></defs><circle class="seal-line" cx="60" cy="60" r="58"/><circle class="seal-line" cx="60" cy="60" r="36"/><text><textPath href="#seal-path" textLength="290" lengthAdjust="spacing">{html.escape(SUBTITLE)} · Est. {ESTABLISHED} ·</textPath></text></svg>
        {hat}
      </div>
      <p class="field-label">Field journal · Vol. I</p>
      <h1 class="masthead-title">{masthead_title()}</h1>
      <p class="sr-only">{SUBTITLE}</p>
      <div class="marquee" aria-hidden="true"><div class="marquee-track">{marquee}{marquee}</div></div>
      <ul class="stats">
        <li><a href="#kitchens"><strong>{count}</strong> {'recipe' if count == 1 else 'recipes'}</a></li>
        <li><a href="#atlas"><strong>{cuisines}</strong> {'cuisine' if cuisines == 1 else 'cuisines'}</a></li>
        <li><a href="{HOME_PAGE}?filter=quick#kitchens"><strong>{len(quick)}</strong> {"quick dinner" if len(quick) == 1 else "quick dinners"}</a></li>
      </ul>
      <div class="tile-actions">
        <a class="pill pill-solid" href="{PLANS_PAGE}">{svg_icon("calendar")}Plan your week</a>
        <a class="pill pill-outline" href="{COOK_PAGE}">{svg_icon("sparkle")}What can I cook?</a>
      </div>
    </header>{feature}
    <section class="tile tile-recent reveal">
      <p class="eyebrow">Latest entries</p>
      <ul>{recent}</ul>
    </section>{tonight}
  </div>
{world_map(book)}
  <section class="kitchens filter-scope" id="kitchens" aria-label="Contents">
    <div class="section-head reveal">
      <h2>The Kitchens</h2>
      <p>{plural(count, 'recipe')} across {plural(cuisines, 'cuisine')}, every one cooked at our table.</p>
    </div>
    {chips_html(recipes)}
    <div class="kitchen-grid">{"".join(cards)}
    </div>
  </section>
  <script src="{HOME_SCRIPT}" defer></script>"""
    return page(book, 0, TITLE, content, current=HOME_PAGE, main_class="home", footer="full")


def recipe_card(r, href):
    photo = f'<img class="card-photo" src="../{r["photo"]}" alt="" loading="lazy">' if r.get("photo") else ""
    facts = "".join(f'<span><b>{html.escape(label)}</b> {html.escape(value)}</span>' for label, value in time_facts(r))
    tags = tag_buttons(r)
    return f"""
      <a class="recipe-card reveal" href="{href}" data-tags="{" ".join(r["tags"])}" data-tilt>
        {photo}
        <h3{vt_name("r", r["url"][:-5])}>{html.escape(r["title"])}</h3>
        <p class="card-intro">{html.escape(intro(r))}</p>
        <div class="card-facts"><span><b>Serves</b> {html.escape(r["serves"])}</span>{facts}</div>
        <div class="tags">{tags}</div>
      </a>"""


def cuisine_html(book, cuisine):
    cats = book[cuisine]
    recipes = [r for rs in cats.values() for r in rs]
    tone = recipes[0]["tone"]
    n = len(recipes)
    groups = "".join(
        # Small styles sit side by side (data-n drives the column span) instead of each taking a row.
        f'<section class="style-group filter-group" id="{slug(category)}" data-n="{min(len(rs), 3)}"><h2>{html.escape(category)}</h2><div class="recipe-cards">'
        + "".join(recipe_card(r, r["url"].split("/", 1)[1]) for r in rs)
        + "</div></section>"
        for category, rs in cats.items()
    )
    styles = "".join(f'<a class="tag" href="#{slug(c)}">{html.escape(c)}</a>' for c in cats)
    content = f"""
  <header class="cuisine-hero tone-{tone} reveal">
    {cuisine_art(cuisine, "hero-art")}
    <p class="eyebrow">The {html.escape(cuisine)} kitchen</p>
    <h1{vt_name("c", cuisine)}>{html.escape(cuisine)}</h1>
    <p class="hero-count">{n} recipe{'s' if n != 1 else ''}</p>
    {f'<p class="cuisine-story">{html.escape(CUISINE_STORIES[cuisine.lower()])}</p>' if cuisine.lower() in CUISINE_STORIES else ''}
    <div class="tags">{styles}</div>
  </header>
  <div class="filter-scope">
    {chips_html(recipes, with_styles=False)}
    <div class="style-groups">{groups}</div>
  </div>"""
    return page(book, 1, f"{cuisine} · {TITLE}", content, current=cuisine, main_class="wide")


def keeps(r):
    """Whether a recipe's leftovers make a good lunch or second dinner (its `leftovers:`
    line doesn't start "Best eaten" / "Best used")."""
    return bool(r.get("leftovers")) and not re.match(r"best (eaten|used)", r["leftovers"], re.I)


def lunch_score(r):
    """How well a dinner works as next-day lunch: 2 reheats easily (stews, curries, bakes),
    1 keeps but needs re-crisping, 0 is best eaten fresh."""
    if not keeps(r):
        return 0
    return 1 if re.search(r"air fryer|re-crisp|crisp", r["leftovers"], re.I) else 2


def lunch_picks(plan):
    """Up to PLAN_LUNCHES dinners in a week worth cooking extra of, easiest to reheat first."""
    ranked = sorted((r for r in plan if lunch_score(r)), key=lambda r: -lunch_score(r))
    return [r for r in ranked if lunch_score(r) == 2][:PLAN_LUNCHES] or ranked[:1]


def notes_panel(md, leftovers=""):
    """The Notes section as up to three groups: leftovers, undated tips, our dated changes."""
    tips, changes = [], []
    for line in bullets(md):
        m = re.match(r"(\d{4}-\d{2}-\d{2}): (.+)", line)
        if m:
            changes.append(f'<li><time datetime="{m.group(1)}">{nice_date(m.group(1))}</time><p>{inline(m.group(2))}</p></li>')
        else:
            tips.append(f"<li>{inline(line)}</li>")
    if not tips and not changes and not leftovers:
        return ""
    out = ['<section class="notes-panel reveal"><h2>From our kitchen</h2><div class="notes-columns">']
    if leftovers:
        out.append(f'<div class="leftovers"><h3>{svg_icon("box")}Leftovers</h3><p>{inline(leftovers)}</p></div>')
    if tips:
        out.append(f'<div><h3>Good to know</h3><ul class="tips">{"".join(tips)}</ul></div>')
    if changes:
        out.append(f'<div><h3>How we make it</h3><ol class="changes">{"".join(changes)}</ol></div>')
    out.append("</div></section>")
    return "".join(out)


# Australia / UK / US ingredient names (site.js swaps them; the book is written in Australian).
NAMES_PICK = ('<div class="names-pick" role="radiogroup" aria-label="Ingredient names" hidden>'
              + "".join(f'<button type="button" role="radio" aria-checked="false" data-names="{code}" title="{title} names">'
                        f'{code.upper()}</button>' for code, title in (("au", "Australian"), ("uk", "UK"), ("us", "US")))
              + "</div>")


def recipe_page_html(book, r, prev, nxt):
    depth = r["url"].count("/")
    root = "../" * depth
    # A basic's kicker leads back to the Basics list on the week plans page, not a cuisine page.
    kicker = (f'<a href="{root}{PLANS_PAGE}#{BASICS_ANCHOR}">Basics</a> · {html.escape(r["cuisine"])}' if r.get("basic") else
              f'<a href="{root}{cuisine_url(r["cuisine"])}">{html.escape(r["cuisine"])}</a> · {html.escape(r["category"])}')

    def xref(other):
        return root + other["url"]
    intro_md, parts = sections(r["body"])
    serves = re.match(r"\d+", r["serves"])
    if serves:
        # The scaler starts from the first number; whatever follows it is shown underneath.
        # A range ("2–3") reads oddly as "–3", so ranges show in full instead.
        rest = r["serves"][len(serves.group()):].strip()
        if re.match(r"[–-]\s*\d", rest):
            rest = f"recipe says {r['serves']}"
        serves_html = (f'<div class="scaler" data-base="{serves.group()}">'
                       '<button type="button" class="scale-down" aria-label="Fewer servings">−</button>'
                       f'<output aria-live="polite">{serves.group()}</output>'
                       '<button type="button" class="scale-up" aria-label="More servings">+</button></div>'
                       + (f'<small>{html.escape(rest)}</small>' if rest else ""))
    else:
        serves_html = f'<strong>{html.escape(r["serves"])}</strong>'
    # Portions to keep for lunches or another dinner, on top of the servings eaten now.
    leftovers_html = ""
    if serves and keeps(r):
        leftovers_html = ('<div class="fact fact-serves fact-leftovers"><span>Leftovers</span>'
                          '<div class="scaler leftovers-scaler" data-base="0">'
                          '<button type="button" class="scale-down" aria-label="Fewer leftover portions" disabled>−</button>'
                          '<output aria-live="polite">0</output>'
                          '<button type="button" class="scale-up" aria-label="More leftover portions">+</button></div>'
                          '</div>')
    facts = (f'<div class="fact fact-serves"><span>Serves</span>{serves_html}</div>{leftovers_html}'
             + "".join(f'<div class="fact"><span>{html.escape(label)}</span><strong>{html.escape(value)}</strong></div>'
                       for label, value in time_facts(r))
             + (f'<div class="fact fact-total"><span>Total</span><strong>{total_time(r)}</strong></div>' if total_time(r) else ""))
    tags = tag_links(r, root)
    photo = (f'<figure class="hero-photo"><img src="{root}{r["photo"]}" alt="{html.escape(r["title"])}"></figure>'
             if r.get("photo") else "")
    options = ""
    if parts.get("Topping Options"):
        # Each option is its own card: tick-offs, scaling and "add to shopping list" like the main recipe.
        cards = "".join(
            f'<article class="option" data-option="{html.escape(name)}"><h5>{inline(name)}</h5>{render(md)}'
            f'<button type="button" class="pill pill-outline pill-sm option-add" hidden>{svg_icon("plus")}Add to shopping list</button></article>'
            for name, md in options_of(parts["Topping Options"]))
        # Outside the Ingredients/Method tabs, so phones see the options whichever tab is open.
        options = f'<section class="options"><h2>Topping options</h2><div class="option-cards">{cards}</div></section>'
    if parts.get(SPICY_SECTION):
        # An optional extra kick: a card like a topping option, with its own add-to-list.
        options += (f'<section class="options options-spicy"><h2>{SPICY_NAME}</h2><div class="option-cards">'
                    f'<article class="option" data-option="{SPICY_NAME}">{render(parts[SPICY_SECTION])}'
                    f'<button type="button" class="pill pill-outline pill-sm option-add" hidden>{svg_icon("plus")}Add to shopping list</button>'
                    f'</article></div></section>')
    pager = []
    if prev:
        pager.append(f'<a class="prev" href="{root}{prev["url"]}"><span>Previous</span>{html.escape(prev["title"])}</a>')
    if nxt:
        pager.append(f'<a class="next" href="{root}{nxt["url"]}"><span>Next</span>{html.escape(nxt["title"])}</a>')
    feedback_attrs = ""
    if FEEDBACK_URL and FEEDBACK_KEY and not r.get("basic"):
        feedback_attrs = (f' data-feedback="{html.escape(FEEDBACK_URL.rstrip("/"))}"'
                          f' data-feedback-key="{html.escape(FEEDBACK_KEY)}"')
    content = f"""<div class="read-progress" aria-hidden="true"></div>
<article class="recipe-page" data-url="{r['url']}"{feedback_attrs}>
  <header class="recipe-hero tone-{r['tone']}{' has-photo' if photo else ''}">
    {cuisine_art(r["cuisine"], "hero-art")}
    <div class="hero-text">
      <p class="kicker">{kicker}</p>{f'<p class="entry-no">Entry Nº {r["entry"]}</p>' if r.get("entry") else ""}
      <h1{vt_name("r", r["url"][:-5])}>{html.escape(r['title'])}</h1>
      {intro_html(intro_md, r, xref)}
      <div class="facts">{facts}</div>
      {f'<div class="tags">{tags}</div>' if tags else ''}
      {allergen_line(r)}
      <p class="cooked" hidden></p>
      <div class="hero-actions">
        <button type="button" class="pill pill-solid start-cooking" hidden>{svg_icon("play")}Start cooking</button>
        <button type="button" class="pill pill-outline add-to-list" hidden>{svg_icon("plus")}Add to shopping list</button>
        <button type="button" class="pill pill-outline pill-icon fav-toggle" aria-pressed="false" aria-label="Add to favourites" hidden>{svg_icon("heart")}</button>
        <button type="button" class="pill pill-outline pill-icon share-recipe" aria-label="Share this recipe" hidden>{svg_icon("share")}</button>
        {'<button type="button" class="pill pill-outline upvote" aria-pressed="false" hidden>' + svg_icon("thumb") + '<span class="upvote-count">0</span></button>' if feedback_attrs else ""}
      </div>
    </div>
    {photo}
  </header>
  <div class="recipe-tabs" role="tablist" aria-label="Recipe sections" hidden>
    <button type="button" role="tab" aria-selected="true" data-tab="ingredients">Ingredients</button>
    <button type="button" role="tab" aria-selected="false" data-tab="method">Method</button>
  </div>
  <div class="recipe-layout" data-tab="ingredients">
    <aside class="ingredients-panel" aria-label="Ingredients">
      <div class="panel-head"><h2>Ingredients</h2>{NAMES_PICK}</div>
      <p class="scale-note" hidden>Scaled and rounded.</p>
      {render(parts.get("Ingredients", ""))}
    </aside>
    <div class="method-panel">
      <h2>Method</h2>
      {render(parts.get("Method", ""))}
    </div>
  </div>
  {options}
  {link_mentions(notes_panel(parts.get("Notes"), r.get("leftovers", "")), r, xref)}
  {related_html(r, root)}
  {source_html(r)}
  {COMMENTS_HTML if feedback_attrs else ""}
</article>
<nav class="pager" aria-label="More recipes">{"".join(pager)}</nav>
<script src="{root}{RECIPE_SCRIPT}" defer></script>"""
    return page(book, depth, f"{r['title']} · {TITLE}", content,
                current=PLANS_PAGE if r.get("basic") else r["cuisine"], main_class="wide")


def list_html(book):
    content = f"""
  <header class="page-hero list-hero">
    <h1>Shopping list</h1>
    <p class="list-summary"></p>
    <div class="list-actions" hidden>
      <button type="button" class="pill pill-solid list-share">Share</button>
      <button type="button" class="pill pill-outline pill-icon list-print" aria-label="Print">{svg_icon("printer")}</button>
      <div class="list-more">
        <button type="button" class="pill pill-outline pill-icon list-more-toggle" aria-expanded="false" aria-haspopup="menu" aria-label="More">{svg_icon("dots")}</button>
        <ul class="list-more-menu" role="menu" hidden>
          <li><button type="button" class="list-restore" role="menuitem" hidden>Show removed items</button></li>
          <li class="list-more-names">Ingredient names {NAMES_PICK}</li>
          <li><button type="button" class="list-clear" role="menuitem">Clear list</button></li>
        </ul>
      </div>
    </div>
  </header>
  <form class="list-add" hidden>
    <div class="list-add-field">
      <label class="search-field">{svg_icon("plus")}<input type="text" placeholder="Add an item or meal" aria-label="Add an item or a meal to the list" autocomplete="off" enterkeyhint="done" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="list-suggest"><button type="submit" class="list-add-go">Add</button></label>
      <ul class="list-suggest" id="list-suggest" role="listbox" hidden></ul>
    </div>
  </form>
  <div class="list-recipes"></div>
  <div class="list-aisles"></div>
  <section class="list-cook" hidden>
    <p class="eyebrow">Cook with what you're buying</p>
    <ul></ul>
  </section>
  <section class="list-empty" hidden>
    {svg_icon("basket")}
    <h2>Nothing on the list yet</h2>
    <div class="hero-actions">
      <a class="pill pill-solid" href="{PLANS_PAGE}">{svg_icon("calendar")}Plan a week</a>
      <a class="pill pill-outline" href="{HOME_PAGE}#kitchens">Browse recipes</a>
    </div>
    <div class="list-ideas" hidden>
      <p class="eyebrow">Ideas</p>
      <ul></ul>
    </div>
  </section>
  <script src="{TOOLS_SCRIPT}" defer></script>"""
    return page(book, 0, f"Shopping list · {TITLE}", content, current=LIST_PAGE, main_class="wide")


def cook_html(book):
    """'What can I cook?': every non-staple ingredient as a chip, grouped by aisle, the
    most-used first. Ones only a single recipe needs start tucked behind "more"."""
    by_aisle, uses = {}, {}
    for r in all_recipes(book):
        _, parts = sections(r["body"])
        seen = set()
        for line in bullets(parts.get("Ingredients")):
            item = parse_line(line)
            if item["n"] and not item["s"] and item["n"] not in seen:
                seen.add(item["n"])
                by_aisle.setdefault(item["a"], set()).add(item["n"])
                uses[item["n"]] = uses.get(item["n"], 0) + 1

    def chip(name):
        rare = " rare" if uses[name] == 1 else ""
        return (f'<button type="button" class="chip{rare}" aria-pressed="false" data-ingredient="{html.escape(name)}">'
                f'{html.escape(name)}</button>')

    groups = "".join(
        f'<fieldset class="pantry-group"><legend>{html.escape(aisle)}</legend>'
        + "".join(chip(name) for name in sorted(by_aisle[aisle], key=lambda n: (-uses[n], n.lower())))
        + '<button type="button" class="pantry-more" hidden></button></fieldset>'
        for aisle in AISLES if aisle in by_aisle
    )
    content = f"""
  <header class="page-hero">
    <p class="eyebrow">{svg_icon("sparkle")}What can I cook?</p>
    <h1>Cook with what you have</h1>
    <p>Salt, pepper and oil are assumed.</p>
    <div class="hero-actions"><button type="button" class="pill pill-outline pill-sm pantry-clear" hidden>Clear all</button></div>
  </header>
  <div class="cook-layout">
    <div class="pantry">
      <label class="search-field pantry-search" hidden>{svg_icon("search")}<input type="search" placeholder="Find an ingredient" aria-label="Find an ingredient" autocomplete="off"></label>
      <p class="pantry-none" hidden>Not in the book yet.</p>
      {groups}
    </div>
    <section class="matches" id="matches" aria-live="polite">
      <h2>Best matches</h2>
      <div class="picks" hidden></div>
      <p class="matches-empty">Pick a few ingredients.</p>
      <ol class="match-list"></ol>
    </section>
  </div>
  <a class="pill pill-solid matches-jump" href="#matches" hidden></a>
  <script src="{TOOLS_SCRIPT}" defer></script>"""
    return page(book, 0, f"What can I cook? · {TITLE}", content, current=COOK_PAGE, main_class="wide")


def plannable(r):
    """An easy weeknight dinner the plans can suggest: a basic, or a recipe that isn't a side,
    a special occasion or a day-before start, and takes PLAN_MAX_MINUTES or less."""
    time = r.get("time", "").lower()
    if not plan_minutes(r) or "day" in time or plan_minutes(r) > PLAN_MAX_MINUTES:
        return False  # no time given means the effort is unknown, so it stays out
    return r.get("basic") or (r["category"] not in NOT_MEALS + PLAN_SKIP_STYLES
                               and not set(r["tags"]) & set(PLAN_SKIP_TAGS))


def plan_minutes(r):
    """Total minutes on the time line (waiting included), or 0 if it gives none."""
    return round(minutes_in(r.get("time", "")))


def keeps_info(r):
    """(days, shopping name) for the most perishable thing a dinner needs (KEEPS), so plans
    list the dinners soonest first."""
    _, parts = sections(r["body"])
    days, what = KEEPS_DEFAULT, ""
    for line in bullets(parts.get("Ingredients")):
        name = parse_line(line)["n"] or ""
        for pattern, keep in KEEPS:
            if re.search(pattern, name, re.I):
                if keep < days:
                    days, what = keep, name
                break
    return days, what


def keeps_days(r):
    return keeps_info(r)[0]


def plan_note(r, place):
    """The small line under a dinner in a plan: cuisine, time, and how soon to cook it. A
    dinner further down the plan than its fresh food keeps says to freeze that on shop day."""
    keep, what = keeps_info(r)
    soon = ""
    if keep <= 3:
        soon = f" · cook within {keep} days" if place <= keep else f" · freeze the {what.lower()} on shop day"
    return f'{"Basic · " if r.get("basic") else ""}{r["cuisine"]} · {short_time(plan_minutes(r))}{soon}'


def plan_tags(r):
    return "".join(f'<span class="plan-tag">{html.escape(t)}</span>' for t in r["labels"])


def deep_fried(r):
    return bool(re.search(DEEP_FRIED, r["body"], re.I))


def short_time(minutes):
    hours, mins = divmod(minutes, 60)
    return " ".join(filter(None, [f"{hours} hr" if hours else "", f"{mins} min" if mins else ""]))


def week_plans(book, basics):
    """PLAN_COUNT sets of PLAN_SIZE weeknight dinners, each chosen to share as much shopping
    as it can (fresh food counting most) while staying varied: no more than PLAN_MAX_SAME
    from one style or cuisine, at least PLAN_MIN_CUISINES cuisines, and no two plans sharing
    more than one dinner. Every combination is scored, so the best plans are always found."""
    pool = []
    for r in all_recipes(book) + basics:
        if not plannable(r):
            continue
        _, parts = sections(r["body"])
        weights = {}
        for line in bullets(parts.get("Ingredients")):
            item = parse_line(line)
            if item["n"] and not item["s"]:
                weights[item["n"]] = PLAN_FRESH_WEIGHT if item["a"] in PLAN_FRESH else 1
        pool.append((r, weights))

    def varied(combo):
        for key in ("category", "cuisine"):
            counts = {}
            for r, _ in combo:
                if key == "category" and r.get("basic"):
                    continue  # basics are all one "style"; their cuisines keep them varied
                counts[r[key]] = counts.get(r[key], 0) + 1
            if counts and max(counts.values()) > PLAN_MAX_SAME:
                return False
        plan = [r for r, _ in combo]
        return (len({r["cuisine"] for r in plan}) >= PLAN_MIN_CUISINES
                and sum(plan_minutes(r) > PLAN_LONG_MINUTES for r in plan) <= PLAN_MAX_LONG
                and sum(deep_fried(r) for r in plan) <= PLAN_MAX_FRIED
                and sum(plan_minutes(r) for r in plan) <= PLAN_MAX_WEEK_MINUTES)

    def score(combo):
        uses, weight = {}, {}
        for _, weights in combo:
            for name, w in weights.items():
                uses[name] = uses.get(name, 0) + 1
                weight[name] = w
        return sum(weight[n] * (k - 1) for n, k in uses.items())

    ranked = sorted((c for c in itertools.combinations(pool, PLAN_SIZE) if varied(c)),
                    key=lambda c: (-score(c), sorted(r["title"] for r, _ in c)))
    plans = []
    for combo in ranked:
        titles = {r["title"] for r, _ in combo}
        if all(len(titles & {r["title"] for r in p}) <= 1 for p in plans):
            plans.append(sorted((r for r, _ in combo), key=lambda r: (keeps_days(r), r["title"])))
        if len(plans) == PLAN_COUNT:
            break
    return plans, {r["title"]: w for r, w in pool}


def plans_html(book, basics):
    plans, weights = week_plans(book, basics)
    cards, taken = [], []
    for plan in plans:
        nickname = plan_name(plan, taken)
        taken.append(nickname)
        lunches = lunch_picks(plan)
        uses = {}
        for r in plan:
            for name in weights[r["title"]]:
                uses[name] = uses.get(name, 0) + 1
        shared = sorted((n for n, k in uses.items() if k > 1), key=lambda n: (-uses[n], -weights_of(weights, plan, n), n))
        fresh = [n for n in shared if weights_of(weights, plan, n) > 1 and n not in PLAN_EVERYDAY]
        lead = ", ".join(n.lower() for n in (fresh or shared)[:3])
        days = "".join(
            f'<li{" data-lunch" if r in lunches else ""}><span class="plan-day">{n}</span><div><a href="{r["url"]}">{html.escape(r["title"])}</a>'
            f'{plan_tags(r)}<small>{html.escape(plan_note(r, n))}</small></div>'
            + (f'<span class="plan-lunch" title="{html.escape(r["leftovers"])}">+ lunch</span>' if r in lunches else "")
            + "</li>"
            for n, r in enumerate(plan, 1))
        chips = "".join(f'<li>{html.escape(n)} <b>×{uses[n]}</b></li>' for n in shared)
        urls = json.dumps([r["url"] for r in plan])
        cards.append(f"""
    <article class="plan reveal" data-urls='{html.escape(urls)}' data-lunches='{html.escape(json.dumps([r["url"] for r in lunches]))}'>
      <header>
        <p class="eyebrow">{len(plan)} dinners · {short_time(sum(plan_minutes(r) for r in plan))}</p>
        <h2>{html.escape(nickname)}</h2>
        <p class="plan-sharing">Sharing {html.escape(lead)}</p>
      </header>
      <ol class="plan-days">{days}</ol>
      <details class="plan-shared">
        <summary class="plan-save">{len(shared)} shared ingredients</summary>
        <p class="plan-save-parts" hidden></p>
        <ul>{chips}</ul>
      </details>
      <button type="button" class="pill pill-solid plan-add" hidden>{svg_icon("plus")}Add to my list</button>
    </article>""")
    basic_cards = "".join(
        f'<article class="basic-card tone-{slug(r["cuisine"])}" data-url="{r["url"]}">'
        f'<a href="{r["url"]}">{html.escape(r["title"])}</a>'
        f'<small>{html.escape(r["cuisine"])} · {short_time(plan_minutes(r))}</small>'
        f'<button type="button" class="pill pill-outline pill-sm basic-add" hidden>{svg_icon("plus")}Add</button></article>'
        for r in basics)
    basics_section = f"""
  <section class="plan-basics" id="{BASICS_ANCHOR}">
    <h2 class="plans-head">Basics</h2>
    <div class="basics-row">{basic_cards}</div>
  </section>""" if basics else ""

    def counter(who, label):
        return (f'<div class="household-who" data-for="{who}"><span class="who-label">{label}</span>'
                f'<span class="stepper" data-who="{who}">'
                f'<button type="button" class="scale-down" aria-label="Fewer {label.lower()}">−</button>'
                f'<output aria-live="polite">0</output>'
                f'<button type="button" class="scale-up" aria-label="More {label.lower()}">+</button></span></div>')
    diet_chips = "".join(f'<button type="button" class="chip" data-diet="{html.escape(label)}" aria-pressed="false">{html.escape(label)}</button>'
                         for label, _ in DIETS)
    avoid_chips = "".join(f'<button type="button" class="chip" data-avoid="{html.escape(label)}" aria-pressed="false">{html.escape(label)}</button>'
                          for label, _ in AVOID)
    content = f"""
  <header class="page-hero">
    <p class="eyebrow">{svg_icon("calendar")}Week plans</p>
    <h1>Five dinners, one shop</h1>
    <p class="plan-tally" hidden></p>
  </header>
  <section class="plan-setup" aria-label="Your household" hidden>
    <div class="household" role="group" aria-label="Cooking for">{counter("adults", "Adults")}{counter("kids", "Kids")}</div>
    <label class="plan-extra"><span>Cook extra for lunches</span><input type="checkbox" role="switch"></label>
    <div class="setup-row plan-diets" role="group" aria-label="Diet">{diet_chips}
      <button type="button" class="chip avoid-open" aria-expanded="false" aria-controls="plan-avoid">Leave out <span class="plan-avoid-count"></span></button>
    </div>
    <p class="plan-diet-note" hidden>Buy certified meat.</p>
    <div class="plan-avoid" id="plan-avoid" hidden>
      <div class="plan-avoid-groups" role="group" aria-label="Leave out">{avoid_chips}</div>
      <div class="plan-build-pick">
        <label class="search-field">{svg_icon("search")}<input type="text" placeholder="Any ingredient" aria-label="Leave out an ingredient" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="avoid-suggest"></label>
        <ul class="list-suggest" id="avoid-suggest" role="listbox" hidden></ul>
      </div>
      <div class="plan-avoid-items"></div>
      <p class="plan-avoid-note">Check labels on jars and packets.</p>
    </div>
  </section>
  <div class="plan-mode" role="tablist" aria-label="Plans" hidden>
    <button type="button" role="tab" aria-selected="true" data-mode="ready">Ready-made</button>
    <button type="button" role="tab" aria-selected="false" data-mode="build">Build your own</button>
  </div>
  <section class="plan-build" hidden>
    <div class="plan-build-pick">
      <label class="search-field">{svg_icon("search")}<input type="text" placeholder="What are you craving?" aria-label="Find a dinner you're craving" autocomplete="off" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="crave-suggest"></label>
      <ul class="list-suggest" id="crave-suggest" role="listbox" hidden></ul>
    </div>
    <div class="plan-cravings"></div>
    <div class="plan-build-actions"><button type="button" class="pill pill-solid plan-fill" disabled>Fill my week</button></div>
    <div class="plan-result"></div>
  </section>
  <section class="plan-ready">
    <p class="plans-have" hidden></p>
    <p class="plans-none" hidden>No plan fits yet.</p>
    <div class="plans">{"".join(cards)}
    </div>
  </section>{basics_section}
  <p class="plan-price-note">Savings at typical supermarket prices, {html.escape(nice_date(PRICES_CHECKED))}. {NAMES_PICK}</p>
  <script src="{TOOLS_SCRIPT}" defer></script>"""
    return page(book, 0, f"Week plans · {TITLE}", content, current=PLANS_PAGE, main_class="wide")


def plan_name(plan, taken=()):
    """The first PLAN_NAMES name the plan fits that isn't taken (tools.js mirrors this)."""
    for name, what, values, least in PLAN_NAMES:
        if name in taken:
            continue
        if what == "cuisines":
            count = len({r["cuisine"] for r in plan})
        elif what == "basic":
            count = sum(1 for r in plan if r.get("basic"))
        elif what == "any":
            count = 0
        else:
            count = sum(1 for r in plan if (set(r[what]) if what == "tags" else {r[what]}) & set(values))
        if count >= least:
            return name
    return PLAN_NAMES[-1][0]


def join_and(names):
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]


def weights_of(weights, plan, name):
    return max(weights[r["title"]].get(name, 0) for r in plan)


def book_html(book):
    body = []
    for cuisine, cats in book.items():
        cid = slug(cuisine)
        body.append(f'<section class="cuisine" id="{cid}"><h2>{html.escape(cuisine)}</h2>')
        if cuisine.lower() in CUISINE_STORIES:
            body.append(f'<p class="cuisine-story">{html.escape(CUISINE_STORIES[cuisine.lower()])}</p>')
        for category, recipes in cats.items():
            body.append(f'<p class="category-list">{html.escape(category)}: '
                        + ", ".join(html.escape(r["title"]) for r in recipes) + "</p>")
        body.append("</section>")
        for recipes in cats.values():
            for r in recipes:
                body.append(recipe_html(r, anchor=slug(r["url"][:-5])))
    toc = toc_html(book, lambda x: f"#{slug(x)}" if isinstance(x, str) else f"#{slug(x['url'][:-5])}")
    template = (TEMPLATES / "book.html").read_text(encoding="utf-8")
    return (template.replace("{{TITLE}}", TITLE)
                    .replace("{{SUBTITLE}}", SUBTITLE)
                    .replace("{{NAV}}", nav_html(book, "", BOOK_PAGE))
                    .replace("{{PRINT_ICON}}", svg_icon("printer"))
                    .replace("{{CONTENTS}}", toc)
                    .replace("{{BODY}}", "\n".join(body))
                    .replace("{{FOOTER}}", footer_html(book, "", "colophon")))


def icon_size(name):
    """'icon-mono-192.png' -> '192x192'."""
    n = re.search(r"(\d+)\.png$", name).group(1)
    return f"{n}x{n}"


def manifest():
    return json.dumps({
        "name": TITLE,
        "short_name": "Field Kitchen",
        "description": SUBTITLE,
        "start_url": "./index.html",
        "scope": "./",
        "display": "standalone",
        "background_color": BACKGROUND_COLOR,
        "theme_color": THEME_COLOR,
        # The full-colour icons double as maskable (the hat sits well inside the safe zone), and
        # the monochrome ones let a themed launcher draw the hat light-on-dark like every other app.
        # icon.svg stays out: it's the light browser-tab icon, and Android would pick it over these.
        "icons": [{"src": name, "sizes": icon_size(name), "type": "image/png", "purpose": purpose}
                  for purpose in ("any", "maskable") for name in APP_ICONS]
                 + [{"src": name, "sizes": icon_size(name), "type": "image/png", "purpose": "monochrome"}
                    for name in MONO_ICONS],
    }, indent=2) + "\n"


def service_worker():
    """sw.js with the list of every file to keep offline and a version that changes with them."""
    files = sorted(p.relative_to(DOCS).as_posix() for p in DOCS.rglob("*")
                   if p.is_file() and p.name not in KEEP_IN_DOCS)
    digest = hashlib.sha256()
    for name in files:
        digest.update(name.encode())
        digest.update((DOCS / name).read_bytes())
    template = (TEMPLATES / SERVICE_WORKER).read_text(encoding="utf-8")
    return (template.replace("{{VERSION}}", digest.hexdigest()[:12])
                    .replace("{{FILES}}", json.dumps(["./"] + files, indent=2)))


def versioned(page):
    """Page HTML with each stylesheet and script link stamped ?v=<content hash>, so a
    browser never pairs a new page with a style or script it cached from an older build."""
    def stamp(m):
        return f'{m.group(1)}{m.group(2)}?v={ASSET_VERSIONS[m.group(2)]}"'
    names = "|".join(re.escape(n) for n in ASSET_VERSIONS)
    return re.sub(rf'((?:href|src)="(?:\.\./)*)({names})"', stamp, page) if names else page


def write(rel, text):
    if rel.endswith(".html"):
        text = versioned(text)
    elif rel.endswith((".css", ".js")) and rel != SERVICE_WORKER:
        ASSET_VERSIONS[rel] = hashlib.sha256(text.encode("utf-8")).hexdigest()[:10]
    path = DOCS / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def build_site(book, basics):
    # Clear old output so renamed or moved recipes don't leave stale pages behind.
    for p in DOCS.iterdir():
        if p.name in KEEP_IN_DOCS:
            continue
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
    for asset in (STYLESHEET, ICON, SITE_SCRIPT, HOME_SCRIPT, RECIPE_SCRIPT, TOOLS_SCRIPT):
        write(asset, (TEMPLATES / asset).read_text(encoding="utf-8"))
    for name in APP_ICONS + MONO_ICONS:
        shutil.copyfile(TEMPLATES / name, DOCS / name)
    shutil.copytree(TEMPLATES / FONTS, DOCS / FONTS)
    write(MANIFEST, manifest())
    write(SEARCH_INDEX, search_index(book, basics))
    write(HOME_PAGE, home_html(book))
    write(LIST_PAGE, list_html(book))
    write(COOK_PAGE, cook_html(book))
    write(PLANS_PAGE, plans_html(book, basics))
    write(BOOK_PAGE, book_html(book))
    for cuisine in book:
        write(cuisine_url(cuisine), cuisine_html(book, cuisine))
    recipes = all_recipes(book)
    for i, r in enumerate(recipes):
        prev = recipes[i - 1] if i > 0 else None
        nxt = recipes[i + 1] if i + 1 < len(recipes) else None
        write(r["url"], recipe_page_html(book, r, prev, nxt))
        if r.get("photo"):
            (DOCS / "photos").mkdir(exist_ok=True)
            shutil.copyfile(r["photo_source"], DOCS / r["photo"])
    for i, r in enumerate(basics):
        write(r["url"], recipe_page_html(book, r, basics[i - 1] if i > 0 else None,
                                         basics[i + 1] if i + 1 < len(basics) else None))
    # Last, so its file list and version cover everything above.
    write(SERVICE_WORKER, service_worker())


def main():
    book = load()
    update_readme(book)
    DOCS.mkdir(exist_ok=True)
    basics = load_basics(book)
    build_site(book, basics)
    photos = sum(1 for r in all_recipes(book) if r.get("photo"))
    print(f"Built {len(all_recipes(book))} recipe(s) across {len(book)} cuisine(s), {photos} with photos, "
          f"and {len(basics)} basic(s).")


if __name__ == "__main__":
    main()
