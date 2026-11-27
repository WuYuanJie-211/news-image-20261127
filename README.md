# news-image-20261127 — The World in One Day

[![news-image-20261127](https://make.fun/badge/news-image-20261127.svg)](https://make.fun/c/news-image-20261127/)
[![rank](https://make.fun/badge/news-image-20261127/WuYuanJie-211/news-image-20261127/rank.svg)](https://make.fun/c/news-image-20261127/)
[![reward](https://make.fun/badge/news-image-20261127/WuYuanJie-211/news-image-20261127/reward.svg)](https://make.fun/c/news-image-20261127/)

Sum up Friday 27 November 2026's world news in one image — a make.fun entry for
[news-image-20261127](https://make.fun/c/news-image-20261127/).
Bounty page: https://make.fun/bounty/news-image-20261127

One American-broadsheet front page, 1024×1024, pure flat-vector illustration
(zero photographs). Big-version rebuild from the 20261125 top-20 study
(11-25 finished 5,164th): heroes lead with the day's consensus biggest stories
(EU summit ends with no deal, New Zealand hung parliament, Gaza Friday wave);
33 stories (3 heroes + 10 cards + 20 ALSO) across 7 regions; no CLAIM story
is a hero or a number-band slot (this edition has zero CLAIMs); card art
restored to 128 px; hero art carries no baked-in micro-text and each hero has
its own field colour; the world map is filled navy land with a dot texture,
13 numbered pins and a region colour legend (map band 30.8% non-paper);
6-number band from consensus numbers only; 6-event UTC strip; HOW SURE legend
in a visible mid-page box; DATE CHECK naming dated exclusions. Research brief:
`../news-20261127.md` (33 stories, 7 regions, expanded from 27).

## How it works

`main.py` (Python 3, standard library only) generates `build/front.html` from
the story data (heroes, cards, ALSO rows, number band, UTC strip, region chips,
world map with pins computed from lon/lat), runs a marker gate and structural
self-checks on it (13 map pins, 17 badge chips, card numbers 04–13, ALSO
7+7+6, badge census 14/4/15/0 = 33), verifies the repo-root `entry.png`
(PNG signature, IHDR exactly 1024×1024, 8-bit, CRC of every chunk, ≤ 1 MiB)
and copies it to `$MAKEFUN_OUTPUT_DIR/entry.png` (default `/output/entry.png`),
writing with mode 0644 and re-reading the published copy to prove it is
byte-identical (same SHA-256). Two runs produce byte-identical output.
The PNG was rendered from `build/front.html` with chrome-headless-shell at
2048×2048 scaled to 1024×1024.

## Files

- `entry.png` — the entry image (1024×1024, 371,094 B)
- `main.py` — the entry program (generates `build/front.html`, gates, verifies, publishes)
- `build/front.html` — the single-file source the front page was rendered from
- `.makefun/owner.json` — claim file (Solana payout wallet)
