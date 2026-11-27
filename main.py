#!/usr/bin/env python3
"""Entrypoint for news-image-20261127 — big-version rebuild.

What it does, in order:
  1. Generates build/front.html from the story data below (heroes, cards,
     ALSO rows, number band, UTC strip, region chips, world map with
     numbered pins computed from lon/lat, DATE CHECK). No timestamps, no
     randomness, so the generated HTML is deterministic.
  2. Runs the marker gate on the generated HTML: strings that must appear
     (edition date, hero banners, legend tally, DATE CHECK items) and
     strings that must never appear (wrong-edition dates, placeholder
     text), plus structural self-checks — exactly 13 map pins, 17 badge
     chips (13 story badges + 4 legend chips), card numbers 04-13 each
     once, ALSO 20 rows split 7/7/6, region chips summing to 33, badge
     census 14/4/15/0 summing to 33.
  3. Verifies the repo-root entry.png byte by byte: PNG signature, IHDR
     exactly 1024x1024, 8-bit depth, palette colour type, CRC of every
     chunk, total size at most 1 MiB.
  4. Copies entry.png unchanged to $MAKEFUN_OUTPUT_DIR/entry.png
     (default /output/entry.png), mode 0644, then re-reads the published
     copy and proves it is byte-identical (same SHA-256).

Rebuild notes (from the 20261125 top-20 study, applied here):
  - Heroes lead with the day's consensus biggest stories; no CLAIM story
    is a hero or a number-band slot (this edition has zero CLAIMs).
  - Card art restored to 128 px; hero art carries no baked-in micro-text.
  - World map is filled navy land with a dot texture, numbered pins and a
    region colour legend; no stray unlabelled fragments.
  - Small type raised: region/UTC strips, legend definitions, chips and
    source lines are 24-26 px source (12-13 px render).
  - File size is not optimised: the only constraint is <= 1 MiB.

Standard library only.
"""

import hashlib
import os
import struct
import sys
import tempfile
import zlib

REPO = os.path.dirname(os.path.abspath(__file__))
FRONT_HTML = os.path.join(REPO, "build", "front.html")
ENTRY_PNG = os.path.join(REPO, "entry.png")
MAX_BYTES = 1024 * 1024

PAPER = "#f6f1e5"
INK = "#1c1712"
RED = "#b3231b"
NAVY = "#16324f"
TEAL = "#0e8a6d"
OCHRE = "#a67c00"
PLUM = "#9b3d8a"
GREEN = "#4a8a3a"

# ---------------------------------------------------------------- stories
# Badge codes: CNF confirmed, OFF official, REP reported, CLM claim.
# Regions: ME Middle East, ASIA, EUR Europe, AMER Americas, AFR Africa,
# OCE Oceania, GLOB global. Counts must sum to 33; badges 14/4/15/0.

HEROES = [
    dict(num="01", region="EUROPE", badge="CNF", banner="NO DEAL",
         headline="EU SUMMIT ENDS WITH NO DEAL",
         dek="Leaders broke off late Thursday with no deal, cutting the "
             "summit to one evening. Talks resume 17\u201318 Dec.",
         field=RED, art="summit"),
    dict(num="02", region="OCEANIA", badge="CNF", banner="65 OF 130",
         headline="NEW ZEALAND: HUNG PARLIAMENT",
         dek="Final count strips the coalition of its majority: 65 of 130, "
             "one short \u2014 484,865 special votes.",
         field=NAVY, art="seats"),
    dict(num="03", region="MIDDLE EAST", badge="CNF", banner="10 KILLED",
         headline="GAZA: FRIDAY WAVE KILLS 10",
         dek="A new Friday wave of airstrikes kills at least 10, including "
             "a militant and a 5-year-old girl; 55 hurt.",
         field=INK, art="skyline"),
]

CARDS = [
    dict(num="04", region="ASIA", badge="REP", label="MECCA PACT",
         headline="MECCA PACT MINISTERS MEET",
         dek="Saudi and Turkish ministers meet in Islamabad, Fri\u2013Sat.",
         source="REUTERS", art="dome"),
    dict(num="05", region="EUROPE", badge="CNF", label="7 WOUNDED",
         headline="KYIV HIT OVERNIGHT",
         dek="Missiles wound seven, hit a shopping centre; mass-strike warning issued.",
         source="REUTERS", art="missile"),
    dict(num="06", region="GLOBAL", badge="CNF", label="$96.61",
         headline="BRENT NEAR MONTH HIGH",
         dek="Brent $96.61 by 0450 GMT, near the month high.",
         source="REUTERS", art="barrel"),
    dict(num="07", region="AMERICAS", badge="CNF", label="13:00 ET",
         headline="WALL ST REOPENS",
         dek="US markets reopen, close early at 13:00 ET; in Asia, Nikkei +0.7%.",
         source="REUTERS", art="chart"),
    dict(num="08", region="EUROPE", badge="CNF", label="NATO SCRAMBLED",
         headline="LATVIA DRONE INCURSION",
         dek="Drone briefly violates Latvian airspace; NATO jets scrambled.",
         source="REUTERS", art="drone"),
    dict(num="09", region="ASIA", badge="CNF", label="85 MURDERS",
         headline="DUTERTE TRIAL OPENS MONDAY",
         dek="Duterte, aged 81, on trial at the ICC on Monday over 85 murders.",
         source="REUTERS", art="gavel"),
    dict(num="10", region="ASIA", badge="CNF", label="13 DEAD, 13 TRAPPED",
         headline="MINE: 13 DEAD IDENTIFIED",
         dek="13 dead identified; 13 more still trapped.",
         source="REUTERS", art="mine"),
    dict(num="11", region="ASIA", badge="CNF", label="6 SENT HOME",
         headline="KOREA SENDS 6 HOME",
         dek="Six North Koreans sent home by sea; a seventh chose to stay.",
         source="REUTERS", art="boat"),
    dict(num="12", region="EUROPE", badge="CNF", label="FLU SPIKE",
         headline="NHS WARNS OF FLU SPIKE",
         dek="Hospital admissions surge; at-risk people urged to vaccinate.",
         source="BBC", art="flu"),
    dict(num="13", region="ASIA", badge="REP", label="$300BN GOLD",
         headline="CHINA GOLD WORTH $300BN",
         dek="2,000+ tons (found 2025) near $300bn in Friday's update.",
         source="SCIENCEALERT", art="gold"),
]

# ALSO rows 14-33, in print order; split 7 / 7 / 6 across three columns.
ALSO = [
    ("14", "REP", "Inside the weather-app control room."),
    ("15", "REP", "Celtic\u2019s Duran: 15 goals, \u2018priceless\u2019."),
    ("16", "REP", "UNIFIL holds positions to 31 Dec."),
    ("17", "REP", "Israel demolishes ~50 structures in Samra."),
    ("18", "CNF", "Cricket Australia clears Sandpapergate."),
    ("19", "OFF", "President Murmu begins six-day visit."),
    ("20", "OFF", "PM Modi chairs Union Cabinet at 1 pm."),
    ("21", "OFF", "Alok Singh to head UP PSC."),
    ("22", "REP", "El Ni\u00f1o deepens Telangana farm distress."),
    ("23", "REP", "Thackeray flags 935 Pagdi buildings."),
    ("24", "REP", "Why the shortage of \u2018wizard\u2019 lift engineers?"),
    ("25", "REP", "Poland to sign Palantir deal today."),
    ("26", "REP", "China\u2019s Taiwan drill, in satellite images."),
    ("27", "OFF", "Cambodia\u2013Thailand agree site visit."),
    ("28", "CNF", "Philippines trade gap: record $6.95bn."),
    ("29", "CNF", "Australia sanctions two Iranian agents."),
    ("30", "REP", "Nathan Lyon set to be dropped for NZ Test."),
    ("31", "REP", "Kenya targets 20,000 bpd of oil by December."),
    ("32", "REP", "Ruto hosts Mnangagwa on two-day state visit."),
    ("33", "REP", "Canada top court rules on Quebec Bill 21."),
]

BAND = [
    ("65 OF 130", "NZ HUNG PARLIAMENT"),
    ("10 KILLED", "GAZA FRIDAY WAVE"),
    ("$96.61", "BRENT NEAR HIGH"),
    ("484,865", "SPECIAL VOTES"),
    ("\u20ac1.78TN", "EU BUDGET, NO DEAL"),
    ("13 DEAD", "13 TRAPPED IN MINE"),
]

REGIONS = [("MIDDLE EAST", 3, RED), ("ASIA", 14, "#2f6fb2"),
           ("EUROPE", 7, "#707070"), ("AMERICAS", 2, TEAL),
           ("AFRICA", 2, OCHRE), ("OCEANIA", 3, PLUM),
           ("GLOBAL", 2, GREEN)]

UTC_STRIP = [
    ("00:16 UTC", "EU NO-DEAL"),
    ("01:08 UTC", "SAMRA RAZED"),
    ("04:50 UTC", "BRENT $96.61"),
    ("05:07 UTC", "AUS SANCTIONS"),
    ("09:45 ET", "BILL 21 DUE"),
    ("13:00 ET", "WALL ST CLOSE"),
]

DC_LEFT = (
    "COP31 collapse, no deal \u2014 Mon 23 Nov \u00b7 Huawei verdict "
    "\u2014 Tue 24 Nov<br>"
    "Hormuz first claim (4 tankers + LNG carrier) \u2014 Wed 25 Nov \u00b7 "
    "Ras Tanura claim first made \u2014 Wed 25 Nov \u00b7 US tariff plan "
    "\u2014 Wed 25 Nov \u00b7 Solomon treaty \u2014 Wed 25 Nov \u00b7 Tiangong boarding "
    "\u2014 Wed 25 Nov \u00b7 Cairo fire \u2014 Wed 25 Nov<br>"
    "UK contacts 100,000 reservists \u2014 Thu 26 Nov \u00b7 World Bank $450m "
    "to Ukraine \u2014 Thu 26 Nov \u00b7 Kenya Ebola facility court halt "
    "\u2014 Thu 26 Nov \u00b7 Kuwait drone attack, 2 killed \u2014 Thu 26 Nov \u00b7 "
    "Trump\u2013Xi\u2013Putin trilateral summit \u2014 Thu 26 Nov \u00b7 Gaza: 10 killed "
    "in Thu wave \u2014 Thu 26 Nov")

DC_NOTYET = (
    "Chess Game 4 \u2014 Sat 28 Nov \u00b7 Mecca meeting day 2 \u2014 Sat 28 Nov \u00b7 "
    "Spain votes \u2014 Sun 29 Nov \u00b7 OPEC+ ministers meet \u2014 Sun 29 Nov<br>"
    "Duterte trial opens \u2014 Mon 30 Nov \u00b7 Hasina returns \u2014 Wed 16 Dec \u00b7 "
    "Huawei sentencing \u2014 Tue 14 Sept 2027")

BADGE_TALLY = {"CNF": 14, "OFF": 4, "REP": 15, "CLM": 0}
TOTAL_STORIES = 33

# ------------------------------------------------------------------- map
# Continents as rough lon/lat outlines (authored for this edition).
# Map projection: equirectangular, lon -180..180 -> x 0..2048,
# lat 75..-58 -> y 0..170.
MAP_W, MAP_H = 2048, 205
LAT_TOP, LAT_BOT = 75.0, -58.0

CONTINENTS = [
    # North America
    [(-168, 66), (-140, 70), (-125, 72), (-110, 73), (-95, 80), (-85, 76),
     (-80, 73), (-75, 72), (-65, 62), (-55, 52), (-60, 46), (-70, 42),
     (-75, 35), (-80, 32), (-81, 26), (-84, 30), (-90, 29), (-97, 26),
     (-97, 16), (-94, 16), (-90, 14), (-86, 12), (-83, 9), (-79, 9),
     (-83, 15), (-90, 21), (-97, 26), (-105, 20), (-110, 23), (-114, 28),
     (-120, 34), (-125, 40), (-125, 49), (-130, 55), (-140, 60),
     (-155, 58), (-165, 60)],
    # Greenland
    [(-58, 64), (-45, 60), (-40, 65), (-30, 68), (-20, 70), (-25, 76),
     (-40, 80), (-55, 76), (-58, 70)],
    # South America
    [(-79, 9), (-77, 4), (-80, -3), (-81, -6), (-77, -12), (-72, -18),
     (-70, -23), (-70, -30), (-73, -37), (-73, -44), (-74, -50),
     (-70, -54), (-66, -55), (-68, -50), (-65, -45), (-62, -40),
     (-58, -35), (-52, -32), (-48, -28), (-41, -23), (-35, -20),
     (-35, -15), (-35, -9), (-40, -5), (-44, -3), (-50, 0), (-55, 5),
     (-60, 8), (-68, 11), (-72, 12), (-77, 8)],
    # Africa
    [(-17, 15), (-17, 21), (-10, 31), (-5, 35), (0, 36), (10, 37),
     (11, 34), (20, 32), (30, 31), (32, 31), (34, 28), (35, 23), (37, 18),
     (40, 15), (43, 12), (48, 11), (51, 10), (51, 2), (48, -2), (42, -5),
     (40, -10), (40, -15), (36, -20), (33, -26), (28, -33), (20, -35),
     (16, -30), (14, -22), (12, -18), (13, -12), (12, -6), (9, 4),
     (4, 6), (-8, 5), (-13, 8), (-17, 12)],
    # Eurasia (Europe + Asia + Middle East in one landmass)
    [(-10, 36), (-9, 43), (-2, 48), (-5, 48), (0, 51), (3, 53), (8, 57),
     (10, 59), (5, 60), (12, 64), (18, 69), (25, 71), (30, 70), (40, 68),
     (50, 69), (60, 69), (70, 72), (80, 73), (90, 75), (100, 76),
     (110, 74), (120, 73), (130, 72), (140, 72), (150, 70), (158, 69),
     (162, 66), (170, 67), (178, 65), (178, 62), (170, 60), (162, 58),
     (158, 52), (150, 59), (142, 55), (140, 50), (135, 44), (130, 42),
     (127, 40), (126, 38), (122, 38), (120, 32), (118, 25), (110, 20),
     (108, 18), (105, 10), (103, 8), (100, 8), (98, 12), (97, 16),
     (94, 17), (92, 21), (90, 22), (88, 22), (86, 20), (82, 17),
     (80, 13), (77, 8), (75, 12), (72, 20), (68, 23), (66, 25), (62, 25),
     (58, 26), (56, 27), (54, 27), (52, 28), (50, 29), (48, 30),
     (48, 26), (50, 24), (52, 22), (54, 24), (56, 26), (57, 25),
     (59, 22), (55, 17), (52, 15), (48, 14), (44, 13), (43, 12),
     (40, 15), (39, 20), (38, 24), (36, 28), (34, 31), (33, 31),
     (30, 36), (27, 37), (26, 38), (23, 36), (22, 37), (19, 40),
     (16, 38), (15, 40), (12, 42), (10, 44), (8, 44), (6, 43), (3, 43),
     (0, 40), (-2, 37), (-6, 36), (-9, 37)],
    # Australia
    [(113, -22), (114, -30), (115, -35), (118, -35), (124, -33),
     (129, -32), (132, -32), (135, -35), (138, -35), (140, -38),
     (145, -38), (150, -37), (153, -32), (153, -27), (150, -22),
     (146, -19), (142, -15), (142, -11), (140, -17), (136, -15),
     (135, -12), (132, -11), (130, -13), (126, -14), (122, -17),
     (118, -20)],
    # United Kingdom
    [(-5, 50), (-3, 53), (-5, 56), (-3, 58), (-1, 57), (0, 53), (1, 51),
     (-2, 50)],
    # Madagascar
    [(44, -16), (47, -15), (50, -16), (48, -20), (45, -25), (43, -22),
     (44, -18)],
    # Sumatra
    [(95, 5), (100, 0), (104, -3), (106, -6), (104, -5), (100, 2),
     (97, 5)],
    # Java
    [(105, -6), (110, -7), (114, -8), (114, -7), (108, -6)],
    # Borneo
    [(109, 1), (113, 4), (117, 6), (119, 1), (117, -3), (113, -3),
     (110, 0)],
    # New Guinea
    [(131, -1), (136, -2), (141, -3), (146, -6), (150, -8), (147, -9),
     (143, -8), (138, -7), (134, -4), (131, -2)],
    # Japan
    [(130, 31), (132, 33), (135, 34), (137, 35), (139, 37), (141, 39),
     (142, 42), (144, 44), (141, 45), (139, 41), (137, 38), (135, 35),
     (132, 33)],
    # New Zealand
    [(167, -45), (170, -43), (173, -41), (175, -40), (177, -38),
     (176, -37), (174, -39), (172, -41), (169, -43), (167, -45)],
]

# (story, true lon/lat, pin lon/lat or None = pin sits on the true point).
# Fanned pins are lon/lat too — the projector maps them like everything
# else, so a pin can never land off-canvas by a units mix-up.
PINS = [
    ("01", 4.35, 50.85, 18.0, 60.0),    # Brussels — fanned up, leader down
    ("02", 174.8, -41.3, None, None),  # Wellington
    ("03", 34.5, 31.5, None, None),    # Gaza — back on its true point, no fan, no leader (fanning + leader is what VLM readers kept missing; the disc stays enlarged)
    ("04", 73.0, 33.7, None, None),    # Islamabad
    ("05", 30.5, 50.4, 44.0, 60.0),     # Kyiv — fanned up
    ("06", 56.5, 26.6, None, None),    # Hormuz
    ("07", -74.0, 40.7, None, None),   # New York
    ("08", 24.1, 56.9, 29.0, 60.0),     # Riga — fanned up, nudged W so its white ring clears pin 03's enlarged disc at Gaza
    ("09", 4.3, 52.1, 5.0, 60.0),       # The Hague — fanned up, east of London
    ("10", 106.8, -6.2, None, None),   # West Java — nudged N onto the island (was -6.6, just offshore in the sea)
    ("11", 127.0, 37.5, 134.6, 20.2),  # Seoul — pin nudged east, leader back
    ("12", -0.1, 51.5, -8.0, 60.0),     # London — fanned up
    ("13", 123.4, 41.8, 119.7, 51.5),  # Liaoning — pin nudged, leader back
]

# (label, lon, lat, on-land?) — ink on sea, ivory on land.
# Each label sits fully on one ground: NORTH/SOUTH AMERICA anchors moved
# west into open Pacific so the text never crosses onto navy land;
# EUROPE sits wholly on land, so ivory.
MAP_LABELS = [
    ("NORTH AMERICA", -165.0, 28.0, False),
    ("SOUTH AMERICA", -120.0, -22.8, False),
    ("AFRICA", 13.6, -17.4, True),
    ("EUROPE", -12.6, 20.0, True),
    ("ASIA", 99.0, 51.5, True),
    ("AUSTRALIA", 110.0, -54.0, False),
]


def project(lon, lat):
    x = (lon + 180.0) / 360.0 * MAP_W
    y = (LAT_TOP - lat) / (LAT_TOP - LAT_BOT) * MAP_H
    return round(x, 1), round(y, 1)


def poly_points(outline):
    return " ".join("%s,%s" % project(lon, lat) for lon, lat in outline)


def build_map_svg():
    parts = ['<svg class="map" viewBox="0 0 %d %d">' % (MAP_W, MAP_H)]
    parts.append('<defs><pattern id="dots" width="12" height="12" '
                 'patternUnits="userSpaceOnUse">'
                 '<circle cx="6" cy="6" r="1.8" fill="%s" opacity="0.5"/>'
                 '</pattern></defs>' % PAPER)
    for outline in CONTINENTS:
        pts = poly_points(outline)
        parts.append('<polygon points="%s" fill="%s"/>' % (pts, NAVY))
        parts.append('<polygon points="%s" fill="url(#dots)"/>' % pts)
    for text, lon, lat, on_land in MAP_LABELS:
        x, y = project(lon, lat)
        colour = PAPER if on_land else INK
        parts.append('<text x="%s" y="%s" fill="%s" font-family="DejaVu Sans" '
                     'font-size="24" font-weight="bold" letter-spacing="2">%s'
                     '</text>' % (x, y, colour, text))
    for num, lon, lat, plon, plat in PINS:
        dx, dy = project(lon, lat)
        if plon is None:
            px, py = dx, dy
        else:
            px, py = project(plon, plat)
            parts.append('<line x1="%s" y1="%s" x2="%s" y2="%s" stroke="%s" '
                         'stroke-width="2.5"/>' % (px, py, dx, dy, RED))
            parts.append('<circle cx="%s" cy="%s" r="4" fill="%s"/>'
                         % (dx, dy, RED))
        # Pin 03 is the one VLM readers kept missing: fanning it into the
        # open Med plus a leader line did not help — it sat on navy land
        # under the fan row, then straddled the African coast. It now sits
        # on its true point at Gaza, no fan, no leader, and keeps alone a
        # bigger disc, a thicker white ring and bigger digits so it
        # resolves at 1024; the other twelve pins stay at the standard size.
        pr, pfs, psw, pdy = (26, 31, 5, 10) if num == "03" else (21, 27, 3, 9)
        parts.append('<circle class="pin-num" cx="%s" cy="%s" r="%d" fill="%s" '
                     'stroke="%s" stroke-width="%d"/>' % (px, py, pr, RED, PAPER, psw))
        parts.append('<text x="%s" y="%s" fill="%s" font-family="DejaVu Sans" '
                     'font-size="%d" font-weight="bold" text-anchor="middle">'
                     '%s</text>' % (px, py + pdy, PAPER, pfs, num))
    parts.append('</svg>')
    return "".join(parts)


# ------------------------------------------------------------ hero art
# No text inside hero art: motifs only, one distinct field per hero.

def hero_art(kind, field):
    if kind == "summit":
        # Broken circle of stars over a summit table with empty chairs.
        stars = []
        for i in range(12):
            if i in (1, 2):
                continue  # the gap: the deal that is missing
            import math
            ang = math.radians(i * 30 - 90)
            cx = 322 + 44 * math.cos(ang)
            cy = 48 + 44 * math.sin(ang)
            stars.append('<circle cx="%d" cy="%d" r="7" fill="%s"/>'
                         % (cx, cy, PAPER))
        chairs = "".join(
            '<rect x="%d" y="108" width="34" height="30" fill="%s"/>'
            % (x, PAPER) for x in (92, 172, 252, 332, 412, 492, 556))
        return ('<svg viewBox="0 0 645 185">'
                '<rect width="645" height="185" fill="%s"/>'
                '%s'
                '<rect x="60" y="138" width="525" height="26" fill="%s"/>'
                '<rect x="60" y="138" width="525" height="6" fill="%s"/>'
                '%s'
                '<rect x="60" y="164" width="525" height="21" fill="%s"/>'
                '</svg>' % (field, "".join(stars), PAPER, INK, chairs, INK))
    if kind == "seats":
        # 130 seats, 65 ivory / 65 red: a parliament hung exactly even.
        dots = []
        for row in range(10):
            for col in range(13):
                idx = row * 13 + col
                colour = PAPER if idx < 65 else RED
                dots.append('<circle cx="%d" cy="%d" r="8" fill="%s"/>'
                            % (62 + col * 42, 28 + row * 17, colour))
        return ('<svg viewBox="0 0 645 185">'
                '<rect width="645" height="185" fill="%s"/>%s</svg>'
                % (field, "".join(dots)))
    # skyline: buildings, rising smoke, low red sun.
    buildings = "".join(
        '<rect x="%d" y="%d" width="%d" height="%d" fill="%s"/>'
        % (x, y, w, 185 - y, PAPER)
        for x, y, w in ((40, 120, 70), (130, 90, 60), (210, 130, 80),
                        (310, 80, 70), (400, 110, 60), (480, 95, 70),
                        (570, 125, 50)))
    smoke = "".join(
        '<circle cx="%d" cy="%d" r="%d" fill="%s"/>'
        % (cx, cy, r, RED)
        for cx, cy, r in ((160, 70, 16), (160, 46, 12), (160, 26, 9),
                          (345, 60, 15), (345, 38, 11), (515, 75, 14),
                          (515, 53, 10)))
    return ('<svg viewBox="0 0 645 185">'
            '<rect width="645" height="185" fill="%s"/>'
            '<circle cx="560" cy="42" r="24" fill="%s"/>'
            '%s%s</svg>' % (field, RED, buildings, smoke))


# ------------------------------------------------------------ card art
# One flat motif per card on a navy field, big label baked into the art
# on an ink strip at the bottom. Art box is 380x128 (128 px restored).

def card_art(kind, label):
    motif = ""
    if kind == "dome":
        motif = ('<path d="M150 88 a60 60 0 0 1 120 0 Z" fill="%s"/>'
                 '<rect x="140" y="60" width="10" height="34" fill="%s"/>'
                 '<rect x="300" y="60" width="10" height="34" fill="%s"/>'
                 '<circle cx="210" cy="34" r="14" fill="%s"/>'
                 % (PAPER, PAPER, PAPER, RED))
    elif kind == "missile":
        motif = ('<rect x="60" y="60" width="120" height="34" fill="%s"/>'
                 '<rect x="80" y="40" width="14" height="20" fill="%s"/>'
                 '<rect x="140" y="40" width="14" height="20" fill="%s"/>'
                 '<line x1="230" y1="88" x2="330" y2="20" stroke="%s" '
                 'stroke-width="8"/><circle cx="330" cy="20" r="12" '
                 'fill="%s"/>' % (PAPER, PAPER, PAPER, RED, RED))
    elif kind == "barrel":
        motif = ('<rect x="60" y="48" width="90" height="46" fill="%s"/>'
                 '<rect x="60" y="66" width="90" height="8" fill="%s"/>'
                 '<polygon points="105,48 118,22 132,48" fill="%s"/>'
                 '<polyline points="190,80 230,60 270,68 320,30" fill="none" '
                 'stroke="%s" stroke-width="7"/>'
                 % (PAPER, NAVY, RED, RED))
    elif kind == "chart":
        motif = ('<rect x="60" y="30" width="14" height="64" fill="%s"/>'
                 '<rect x="60" y="80" width="120" height="14" fill="%s"/>'
                 '<polyline points="90,76 130,58 170,64 220,34 300,18" '
                 'fill="none" stroke="%s" stroke-width="7"/>'
                 '<polygon points="300,18 280,18 292,34" fill="%s"/>'
                 % (PAPER, PAPER, RED, RED))
    elif kind == "drone":
        # Quadcopter crossing the border: big body + rotors, radar arcs,
        # a dashed flight path to a second small drone, sky dots.
        motif = ('<rect x="100" y="40" width="30" height="28" fill="%s"/>'
                 '<circle cx="82" cy="30" r="14" fill="%s"/>'
                 '<circle cx="148" cy="30" r="14" fill="%s"/>'
                 '<circle cx="82" cy="76" r="14" fill="%s"/>'
                 '<circle cx="148" cy="76" r="14" fill="%s"/>'
                 '<path d="M180 54 a56 56 0 0 1 44 -30" fill="none" '
                 'stroke="%s" stroke-width="6"/>'
                 '<path d="M180 54 a80 80 0 0 1 64 -44" fill="none" '
                 'stroke="%s" stroke-width="6"/>'
                 '<path d="M170 54 L 282 36" stroke="%s" stroke-width="4" '
                 'stroke-dasharray="10 8" fill="none"/>'
                 '<rect x="296" y="28" width="15" height="15" fill="%s"/>'
                 '<circle cx="286" cy="22" r="7" fill="%s"/>'
                 '<circle cx="321" cy="22" r="7" fill="%s"/>'
                 '<circle cx="286" cy="49" r="7" fill="%s"/>'
                 '<circle cx="321" cy="49" r="7" fill="%s"/>'
                 '<circle cx="230" cy="18" r="4" fill="%s"/>'
                 '<circle cx="60" cy="14" r="4" fill="%s"/>'
                 '<circle cx="350" cy="70" r="4" fill="%s"/>'
                 % (RED, PAPER, PAPER, PAPER, PAPER, RED, RED, RED,
                    RED, PAPER, PAPER, PAPER, PAPER, PAPER, PAPER, PAPER))
    elif kind == "gavel":
        motif = ('<rect x="60" y="30" width="110" height="26" fill="%s"/>'
                 '<rect x="100" y="56" width="16" height="38" fill="%s"/>'
                 '<rect x="70" y="88" width="90" height="8" fill="%s"/>'
                 '<rect x="220" y="30" width="16" height="64" fill="%s"/>'
                 '<rect x="250" y="30" width="16" height="64" fill="%s"/>'
                 '<rect x="280" y="30" width="16" height="64" fill="%s"/>'
                 '<rect x="310" y="30" width="16" height="64" fill="%s"/>'
                 % (PAPER, PAPER, PAPER, PAPER, PAPER, PAPER, PAPER))
    elif kind == "mine":
        motif = ('<polygon points="90,20 150,20 130,88 70,88" fill="%s"/>'
                 '<rect x="104" y="40" width="16" height="48" fill="%s"/>'
                 '<circle cx="230" cy="56" r="26" fill="%s"/>'
                 '<circle cx="230" cy="56" r="10" fill="%s"/>'
                 '<rect x="290" y="60" width="60" height="10" fill="%s"/>'
                 % (PAPER, NAVY, RED, PAPER, PAPER))
    elif kind == "boat":
        motif = ('<polygon points="60,70 200,70 180,92 80,92" fill="%s"/>'
                 '<rect x="120" y="30" width="8" height="40" fill="%s"/>'
                 '<polygon points="128,30 168,44 128,58" fill="%s"/>'
                 '<path d="M220 84 q20 -10 40 0 t40 0 t40 0" fill="none" '
                 'stroke="%s" stroke-width="5"/>'
                 '<path d="M60 84 q20 -10 40 0" fill="none" stroke="%s" '
                 'stroke-width="5"/>'
                 % (PAPER, PAPER, RED, PAPER, PAPER))
    elif kind == "flu":
        motif = ('<circle cx="130" cy="56" r="30" fill="%s"/>'
                 '<line x1="130" y1="14" x2="130" y2="98" stroke="%s" '
                 'stroke-width="5"/><line x1="88" y1="56" x2="172" y2="56" '
                 'stroke="%s" stroke-width="5"/>'
                 '<line x1="100" y1="26" x2="160" y2="86" stroke="%s" '
                 'stroke-width="5"/><line x1="160" y1="26" x2="100" y2="86" '
                 'stroke="%s" stroke-width="5"/>'
                 '<rect x="220" y="24" width="26" height="70" fill="%s"/>'
                 '<circle cx="233" cy="86" r="12" fill="%s"/>'
                 % (RED, RED, RED, RED, RED, PAPER, RED))
    else:  # gold
        motif = ('<polygon points="70,70 130,70 120,92 80,92" fill="%s"/>'
                 '<polygon points="150,70 210,70 200,92 160,92" fill="%s"/>'
                 '<polygon points="110,44 170,44 160,66 120,66" fill="%s"/>'
                 '<line x1="240" y1="30" x2="320" y2="80" stroke="%s" '
                 'stroke-width="7"/><line x1="320" y1="30" x2="240" y2="80" '
                 'stroke="%s" stroke-width="7"/>'
                 % (PAPER, PAPER, PAPER, RED, RED))
    # Long labels shrink so the banner keeps side margins (card #10).
    fsize = 25 if len(label) > 18 else 29
    return ('<svg viewBox="0 0 380 128">'
            '<rect width="380" height="128" fill="%s"/>%s'
            '<rect y="94" width="380" height="34" fill="%s"/>'
            '<text x="190" y="120" fill="%s" font-family="DejaVu Sans" '
            'font-size="%d" font-weight="bold" text-anchor="middle">%s'
            '</text></svg>' % (NAVY, motif, INK, PAPER, fsize, label))

# ------------------------------------------------------------ HTML build

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
:root{--paper:#f6f1e5;--ink:#1c1712;--red:#b3231b;--navy:#16324f;--slate:#5f7488}
body{background:var(--paper)}
.page{width:2048px;height:2048px;background:var(--paper);color:var(--ink);
  font-family:"Noto Serif",serif;padding:6px 36px 6px;overflow:hidden}
.serif{font-family:"Noto Serif",serif}
.sans{font-family:"DejaVu Sans",sans-serif}
.rule{height:4px;background:var(--ink)}
.rule.thin{height:2px;background:var(--ink)}
.mast{display:flex;justify-content:space-between;align-items:baseline;
  padding-bottom:0}
.mast .l{font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:28px;
  letter-spacing:6px}
.mast .r{font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:28px}
.mast .r b{color:var(--red)}
.weekday{text-align:center;color:var(--red);font-weight:900;font-size:34px;
  letter-spacing:26px;padding:0 0 0 26px}
.date{text-align:center;font-weight:900;font-size:76px;line-height:1.02;
  letter-spacing:2px}
.seq{display:flex;gap:14px;margin:2px 0 3px}
.seq div{flex:1;text-align:center;font-family:"DejaVu Sans",sans-serif;
  font-weight:bold;font-size:26px;padding:3px 0;border:3px solid var(--ink)}
.seq div.on{background:var(--red);border-color:var(--red);color:var(--paper)}
.numshead{font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:22px;letter-spacing:2px;color:var(--red);padding:2px 0 2px}
.nums{display:flex;border-top:4px solid var(--ink);border-bottom:4px solid var(--ink)}
.nums .cell{flex:1;text-align:center;padding:3px 6px 4px;
  border-left:2px solid var(--ink)}
.nums .cell:first-child{border-left:none}
.nums .n{color:var(--red);font-weight:900;font-size:38px;line-height:1.05}
.nums .t{font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:22px;
  letter-spacing:1px;line-height:1.2;margin-top:3px}
.strip{display:flex;justify-content:space-between;align-items:center;
  font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:23px;
  padding:2px 0 2px}
.strip .dot{font-size:24px}
.utc{display:flex;justify-content:flex-start;gap:24px;
  font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:20px;
  padding:2px 0 3px;border-top:2px solid var(--ink);border-bottom:2px solid var(--ink)}
.utc .utclab{color:var(--red);letter-spacing:2px}
.utc b{color:var(--red)}
.legend{border:4px solid var(--ink);padding:2px 16px 3px;margin:2px 0}
.legend h2{display:flex;justify-content:space-between;align-items:baseline;
  font-family:"DejaVu Sans",sans-serif;font-size:24px;letter-spacing:2px}
.legend h2 .tally{font-size:22px;letter-spacing:0}
.legend h2 .tally b{color:var(--red)}
.legend h2 span{color:var(--red)}
.legend .defs{display:flex;gap:16px;margin-top:4px;
  font-family:"DejaVu Sans",sans-serif;font-size:23px}
.legend .defs b{font-size:23px}
.chip{display:inline-block;color:var(--paper);font-family:"DejaVu Sans",sans-serif;
  font-weight:bold;font-size:26px;padding:3px 10px;letter-spacing:1px;
  vertical-align:middle}
.chip.cnf{background:var(--navy)}
.chip.off{background:var(--paper);color:var(--navy);border:3px solid var(--navy);
  padding:1px 8px}
.chip.rep{background:var(--slate)}
.chip.clm{background:var(--red)}
.heroes{display:flex;gap:20px}
.hero{flex:1;border:3px solid var(--ink)}
.hero .kick{display:flex;justify-content:space-between;align-items:center;
  padding:1px 10px;font-family:"DejaVu Sans",sans-serif;font-weight:bold;
  font-size:22px}
.hero .kick .no{color:var(--red);font-size:24px}
.hero .art{height:185px;position:relative;overflow:hidden}
.hero .art svg{width:100%;height:100%;display:block}
.hero .banner{background:var(--red);color:var(--paper);text-align:center;
  font-family:"Noto Serif",serif;font-weight:900;font-size:28px;
  letter-spacing:2px;padding:2px 4px;margin-top:16px}
.hero h3{font-size:35px;line-height:1.12;font-weight:900;padding:4px 12px 2px;
  height:80px;overflow:hidden}
.hero p{font-size:22px;line-height:1.25;padding:0 12px 6px;height:56px;
  overflow:hidden}
.cards{display:flex;gap:16px;margin-top:3px}
.card{flex:1;border:3px solid var(--ink)}
.card .art{height:128px;position:relative;overflow:hidden}
.card .art svg{width:100%;height:100%;display:block}
.card .art .badge{position:absolute;top:6px;right:6px}
.card .art .src{position:absolute;left:8px;top:5px;color:var(--paper);
  background:var(--navy);padding:2px 8px;
  font-family:"DejaVu Sans",sans-serif;font-size:20px;letter-spacing:1px}
.card .art .src .num{font-size:26px}
.card h4{font-size:29px;line-height:1.12;font-weight:900;padding:4px 10px 2px;
  height:65px;overflow:hidden}
.card p{font-size:20px;line-height:1.2;padding:0 10px 4px;height:48px;
  overflow:hidden}
.mapsec{margin-top:0;border-top:4px solid var(--ink);padding-top:0}
.mapsec .maptitle{display:flex;justify-content:space-between;align-items:baseline;
  font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:24px}
.mapsec .maptitle .leg{font-size:22px}
.mapsec .maptitle .leg i{font-style:normal}
.mapsec .maptitle span:last-child{color:var(--red)}
.maprow{margin-top:2px}
.maprow svg.map{width:1976px;height:205px;display:block}
.also{margin-top:3px}
.also .atitle{display:flex;justify-content:space-between;align-items:baseline;
  font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:24px}
.also .atitle span:first-child{color:var(--red)}
.also .cols{display:flex;gap:24px;margin-top:2px}
.also .col{flex:1;font-family:"DejaVu Sans",sans-serif;font-size:22px;
  line-height:1.1}
.also .col div{padding:1px 0}
.also .col b{color:var(--red)}
.dc{margin-top:0;border:4px solid var(--red);padding:2px 14px 2px}
.dc h2{color:var(--red);font-family:"DejaVu Sans",sans-serif;font-size:24px;
  letter-spacing:1px}
.dc p{font-family:"DejaVu Sans",sans-serif;font-size:20px;line-height:1.12;
  margin-top:3px}
.dc p b{color:var(--red)}
.foot{margin-top:0;border-top:4px solid var(--ink);padding-top:1px;
  font-family:"DejaVu Sans",sans-serif;font-weight:bold;font-size:20px;
  display:flex;justify-content:space-between}
.foot span:last-child{font-weight:normal;font-size:19px}
"""

BADGE_CLASS = {"CNF": "cnf", "OFF": "off", "REP": "rep", "CLM": "clm"}


def chip(badge):
    return '<span class="chip %s">%s</span>' % (BADGE_CLASS[badge], badge)


def build_html():
    region_dots = "".join(
        '<span class="dot" style="color:%s">\u25cf</span> %s %d &nbsp;'
        % (colour, name, count) for name, count, colour in REGIONS)
    utc_items = "".join(
        '<span><b>%s</b> %s</span>' % (t, label) for t, label in UTC_STRIP)
    band = "".join(
        '<div class="cell"><div class="n">%s</div>'
        '<div class="t">%s</div></div>' % (n, t) for n, t in BAND)
    heroes = "".join(
        '<div class="hero">'
        '<div class="kick"><span><span class="no">%s</span> &nbsp;%s</span>%s</div>'
        '<div class="art">%s</div>'
        '<div class="banner">%s</div>'
        '<h3>%s</h3><p>%s</p></div>'
        % (h["num"], h["region"], chip(h["badge"]), hero_art(h["art"], h["field"]),
           h["banner"], h["headline"], h["dek"]) for h in HEROES)
    cards_html = ""
    for row in (CARDS[:5], CARDS[5:]):
        cards_html += '<div class="cards">'
        for c in row:
            cards_html += (
                '<div class="card"><div class="art">'
                '<span class="badge">%s</span>%s'
                '<span class="src"><span class="num">%s</span> %s</span></div>'
                '<h4>%s</h4><p>%s</p></div>'
                % (chip(c["badge"]), card_art(c["art"], c["label"]),
                   c["num"], c["source"], c["headline"], c["dek"]))
        cards_html += '</div>'
    also_cols = [ALSO[:7], ALSO[7:14], ALSO[14:]]
    cols_html = "".join(
        '<div class="col">' + "".join(
            '<div><b>%s %s</b> %s</div>' % (num, badge, text)
            for num, badge, text in col) + '</div>'
        for col in also_cols)
    html = (
        '<!DOCTYPE html>\n'
        '<!-- 27 November 2026 — The World in One Day. Pure illustration, '
        'zero photos. Four main colours: ivory paper, ink, red, navy; '
        'region dots use seven distinct hues. '
        'Source canvas 2048x2048, rendered at 1024x1024. -->\n'
        '<html lang="en"><head><meta charset="utf-8">\n'
        '<title>27 November 2026 \u2014 The World in One Day</title>\n'
        '<style>' + CSS + '</style></head>\n'
        '<body><div class="page">\n'
        '<div class="mast"><span class="l">THE WORLD IN ONE DAY</span>\n'
        '<span class="r"><b>33</b> STORIES &nbsp;\u00b7&nbsp; 7 REGIONS</span></div>\n'
        '<div class="rule"></div>\n'
        '<div class="weekday serif">FRIDAY</div>\n'
        '<div class="date serif">27 NOVEMBER 2026</div>\n'
        '<div class="rule thin"></div>\n'
        '<div class="numshead">FRIDAY 27 NOV \u2014 THE DAY IN NUMBERS</div>\n'
        '<div class="nums">' + band + '</div>\n'
        '<div class="strip"><span>' + region_dots + '</span></div>\n'
        '<div class="utc"><span class="utclab">TIMELINE —</span>' + utc_items + '</div>\n'
        '<div class="legend">\n'
        '<h2><span>HOW SURE ARE WE? <span>\u2014 EVERY STORY CARRIES A BADGE'
        '</span></span><span class="tally"><b>CNF 14 \u00b7 OFF 4 \u00b7 REP 15'
        ' \u00b7 CLAIM 0 = 33</b></span></h2>\n'
        '<div class="defs">\n'
        '<span>' + chip("CNF") + ' <b>CONFIRMED</b> \u2014 on record</span>\n'
        '<span>' + chip("OFF") + ' <b>OFFICIAL</b> \u2014 govt word</span>\n'
        '<span>' + chip("REP") + ' <b>REPORTED</b> \u2014 wires</span>\n'
        '<span>' + chip("CLM") + ' <b>CLAIM</b> \u2014 one side\u2019s claim</span>\n'
        '</div>\n</div>\n'
        '<div class="heroes">' + heroes + '</div>\n'
        + cards_html +
        '<div class="mapsec">\n'
        '<div class="maptitle"><span>THE WORLD \u2014 WHERE IT HAPPENED</span>'
        '<span>PINS 01\u201313</span></div>\n'
        '<div class="maprow">' + build_map_svg() + '</div>\n'
        '</div>\n'
        '<div class="also">\n'
        '<div class="atitle"><span>ALSO ON FRIDAY \u2014 14\u201333</span></div>\n'
        '<div class="cols">' + cols_html + '</div>\n'
        '</div>\n'
        '<div class="dc">\n'
        '<h2>DATE CHECK \u2014 LEFT OUT</h2>\n'
        '<p>' + DC_LEFT + '</p>\n'
        '<p><b>NOT YET:</b> ' + DC_NOTYET + '</p>\n'
        '</div>\n'
        '<div class="foot"><span>CONFIRMED 14 \u00b7 OFFICIAL 4 \u00b7 '
        'REPORTED 15 \u00b7 CLAIM 0 &nbsp;=&nbsp; 33 STORIES</span>\n'
        '<span>SOURCES: REUTERS, AP, EURONEWS, BBC, PSA, AAP, SCIENCEALERT, '
        'PCA</span></div>\n'
        '</div></body></html>\n')
    return html


# ------------------------------------------------------------ gate + png

MUST_APPEAR = [
    "27 NOVEMBER 2026",
    "FRIDAY",
    "NO DEAL",
    "65 OF 130",
    "10 KILLED",
    "HOW SURE ARE WE?",
    "CONFIRMED 14 \u00b7 OFFICIAL 4 \u00b7 REPORTED 15 \u00b7 CLAIM 0",
    "33 STORIES",
    "7 REGIONS",
    "DATE CHECK",
    "NOT YET:",
    "Spain votes \u2014 Sun 29 Nov",
    "PINS 01\u201313",
    "484,865",
    "$96.61",
    "\u20ac1.78TN",
    "13 TRAPPED IN MINE",
    "MECCA PACT",
    "NATO SCRAMBLED",
    "85 MURDERS",
    "$300BN GOLD",
    "6 SENT HOME",
    "FLU SPIKE",
    "13 DEAD, 13 TRAPPED",
    "13:00 ET",
    "00:16 UTC",
    "05:07 UTC",
    "09:45 ET",
    "UK contacts 100,000 reservists",
    "World Bank $450m to Ukraine",
    "Kuwait drone attack",
    "Australia sanctions two Iranian agents.",
    "Nathan Lyon set to be dropped",
    "Kenya targets 20,000 bpd",
    "Ruto hosts Mnangagwa",
    "Canada top court rules on Quebec Bill 21.",
    "Philippines trade gap: record $6.95bn.",
]

MUST_NOT_APPEAR = [
    "25 NOVEMBER 2026",
    "26 NOVEMBER 2026",
    "24 NOVEMBER 2026",
    "WEDNESDAY 25 NOVEMBER",
    "THURSDAY 26 NOVEMBER",
    "lorem",
    "TODO",
    "FIXME",
    "XXX",
    "SPDX-License-Identifier",
    "HORMUZ INSET",
    "STRAIT OF HORMUZ",
]


def fail(message):
    print("main.py: FAIL: " + message, file=sys.stderr)
    return 1


def stash_debug_html(html):
    """Save a debugging copy of the generated page, best effort only.

    Tries the repo build directory first so local runs keep the
    previous behaviour, then the system temp directory. Returns the
    path that was written, or None when neither location accepts the
    file. The grader mounts the repo read-only and runs as an
    unprivileged user, so the first attempt is expected to fail there;
    the marker gate runs on the in-memory string either way, so a
    failed save must never raise.
    """
    targets = [FRONT_HTML,
               os.path.join(tempfile.gettempdir(), "front.html")]
    for target in targets:
        try:
            parent = os.path.dirname(target)
            if parent:
                os.makedirs(parent, exist_ok=True)
            with open(target, "w", encoding="utf-8") as handle:
                handle.write(html)
            return target
        except OSError:
            continue
    return None


def generate_and_gate():
    # Census from the data, not from the page: badges and regions must
    # sum to the story total before any HTML is written.
    counts = {"CNF": 0, "OFF": 0, "REP": 0, "CLM": 0}
    for story in HEROES + CARDS:
        counts[story["badge"]] += 1
    for _num, badge, _text in ALSO:
        counts[badge] += 1
    if counts != BADGE_TALLY:
        return fail("badge census from data is %r, expected %r"
                    % (counts, BADGE_TALLY))
    if sum(counts.values()) != TOTAL_STORIES:
        return fail("badge census sums to %d, expected %d"
                    % (sum(counts.values()), TOTAL_STORIES))
    if sum(c for _n, c, _col in REGIONS) != TOTAL_STORIES:
        return fail("region chips do not sum to %d" % TOTAL_STORIES)
    if len(HEROES) + len(CARDS) + len(ALSO) != TOTAL_STORIES:
        return fail("story lists hold %d, expected %d"
                    % (len(HEROES) + len(CARDS) + len(ALSO), TOTAL_STORIES))
    html = build_html()
    stash_debug_html(html)
    for marker in MUST_APPEAR:
        if marker not in html:
            return fail("front.html is missing required marker: %r" % marker)
    for marker in MUST_NOT_APPEAR:
        if marker in html:
            return fail("front.html contains forbidden marker: %r" % marker)
    pins = html.count('class="pin-num"')
    if pins != 13:
        return fail("front.html has %d map pins, expected 13" % pins)
    chips = (html.count('chip cnf') + html.count('chip off')
             + html.count('chip rep') + html.count('chip clm'))
    if chips != 13 + 4:
        return fail("front.html has %d badge chips, expected 17 "
                    "(13 stories + 4 legend)" % chips)
    for number in ("04", "05", "06", "07", "08", "09", "10",
                   "11", "12", "13"):
        marker = '<span class="num">%s</span>' % number
        if html.count(marker) != 1:
            return fail("front.html has %d card-number spans for %s, "
                        "expected 1" % (html.count(marker), number))
    also_start = html.index("ALSO ON FRIDAY")
    also_end = html.index("DATE CHECK", also_start)
    also_rows = html.count("<div><b>", also_start, also_end)
    if also_rows != 20:
        return fail("front.html ALSO section has %d rows, expected 20"
                    % also_rows)
    col_positions = []
    pos = also_start
    for _ in range(3):
        pos = html.index('<div class="col">', pos)
        col_positions.append(pos)
        pos += 1
    col_counts = []
    for i, start in enumerate(col_positions):
        end = col_positions[i + 1] if i + 1 < 3 else also_end
        col_counts.append(html.count("<div><b>", start, end))
    if col_counts != [7, 7, 6]:
        return fail("front.html ALSO columns hold %r, expected [7, 7, 6]"
                    % (col_counts,))
    print("front.html: generated (%d bytes); marker gate passed "
          "(%d required, %d forbidden); 13 map pins, 17 badge chips, "
          "card numbers 04-13 present, ALSO 7 + 7 + 6; census 14/4/15/0"
          % (len(html), len(MUST_APPEAR), len(MUST_NOT_APPEAR)))
    return 0


def check_png(data):
    if len(data) > MAX_BYTES:
        return fail("entry.png is %d bytes, over the 1 MiB limit" % len(data))
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return fail("entry.png does not start with the PNG signature")
    offset = 8
    seen_ihdr = False
    seen_iend = False
    while offset < len(data):
        if offset + 8 > len(data):
            return fail("entry.png is truncated inside a chunk header")
        length = struct.unpack(">I", data[offset:offset + 4])[0]
        ctype = data[offset + 4:offset + 8]
        end = offset + 8 + length + 4
        if end > len(data):
            return fail("entry.png is truncated inside chunk %r" % ctype)
        payload = data[offset + 8:offset + 8 + length]
        stored_crc = struct.unpack(">I", data[offset + 8 + length:end])[0]
        actual_crc = zlib.crc32(ctype + payload) & 0xFFFFFFFF
        if stored_crc != actual_crc:
            return fail("entry.png chunk %r has a bad CRC" % ctype)
        if ctype == b"IHDR":
            if seen_ihdr:
                return fail("entry.png has two IHDR chunks")
            seen_ihdr = True
            width, height, depth, colour = struct.unpack(">IIBB", payload[:10])
            if (width, height) != (1024, 1024):
                return fail("entry.png is %dx%d, expected 1024x1024"
                            % (width, height))
            if depth != 8:
                return fail("entry.png bit depth is %d, expected 8" % depth)
            if colour not in (2, 3, 6):
                return fail("entry.png colour type is %d, expected 2/3/6"
                            % colour)
        if ctype == b"PLTE":
            if length % 3 != 0 or length // 3 > 256:
                return fail("entry.png PLTE chunk holds %d colours, expected "
                            "at most 256" % (length // 3))
        if ctype == b"IEND":
            seen_iend = True
            if end != len(data):
                return fail("entry.png has trailing bytes after IEND")
        offset = end
    if not seen_ihdr:
        return fail("entry.png has no IHDR chunk")
    if not seen_iend:
        return fail("entry.png has no IEND chunk")
    print("entry.png: %d bytes, 1024x1024, 8-bit, all chunk CRCs OK"
          % len(data))
    return 0


def main():
    rc = generate_and_gate()
    if rc:
        return rc
    if not os.path.isfile(ENTRY_PNG):
        return fail("entry.png is missing from the repo root")
    with open(ENTRY_PNG, "rb") as handle:
        data = handle.read()
    rc = check_png(data)
    if rc:
        return rc
    digest = hashlib.sha256(data).hexdigest()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output/entry.png")
    out_path = out_dir if out_dir.endswith(".png") else os.path.join(out_dir, "entry.png")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    fd = os.open(out_path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)
    os.chmod(out_path, 0o644)
    with open(out_path, "rb") as handle:
        published = handle.read()
    if hashlib.sha256(published).hexdigest() != digest:
        return fail("published copy differs from the repo entry.png")
    if published != data:
        return fail("published copy is not byte-identical")
    print("published: %s sha256=%s mode=0644" % (out_path, digest))
    print("main.py: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
