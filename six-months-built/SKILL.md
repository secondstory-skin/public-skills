---
name: six-months-built
description: Build a year-in-review style recap of someone's AI-assisted work, as a grid of bold story cards (a web page) plus a 9:16 story video with progress bars, ready to post. Use when someone asks for their "Wrapped", a recap of what they built with Claude or AI, a usage or productivity retrospective, or a shareable "look how much we shipped" post. Pulls real numbers from Claude Code logs, git history and (optionally) voice-dictation and call-recording data.
---

# Six Months Built

Turns a person's real work data into eight shareable cards and one vertical video:

1. Intro: from X tokens in the first month to Y in the last
2. Tokens put to work: big number plus month bars
3. The climb: cumulative share of tokens and lines by month, with an optional milestone marker
4. Lines added: writing vs code
5. Top 5 tools (optional)
6. Calls recorded (optional)
7. Words dictated, shown as a bookshelf where book heights match word counts (optional)
8. That's a wrap

Files in this skill:
- `scripts/collect_claude.py`: monthly tokens, model mix, tools, sessions, streaks, peak hour from `~/.claude/projects`
- `scripts/collect_git.py`: monthly commits and lines added (writing vs code) per repo, PRs via `gh`
- `scripts/collect_wispr.py`: words dictated per month from Wispr Flow's local database (counts only)
- `template.html`: the data-driven page (dark ground, contour artwork, Unbounded + Schibsted Grotesk)
- `scripts/build.py`: data.json → page, 1080×1920 frames and `story.mp4`
- `data.example.json`: the shape of the data, with sample numbers

## Workflow

### 1. Agree the window and the sources
Ask once, with sensible defaults: the date range (default: the last six full calendar months, ending at the last full month), which git repos count, which machines ran Claude Code, and whether they use voice dictation or a call recorder. Don't wait on optional sources: leave those cards out if there's no data.

### 2. Collect
Run each collector and keep the JSON:

```bash
python3 scripts/collect_claude.py --since 2026-06 --until 2026-11 --tz -5
python3 scripts/collect_git.py ~/code/app ~/notes --since 2026-06-01 --until 2026-12-01 --prs --exclude raw/ archive/
python3 scripts/collect_wispr.py --since 2026-06-01 --until 2026-12-01
```

- Run `collect_claude.py` on every machine that used Claude Code (over SSH if needed) and add the months together.
- Claude Code deletes old logs after about 30 days by default (`cleanupPeriodDays`), so early months may be partial. Say so; don't invent.
- Call counts: count files in the folder where recordings or transcripts land, per month.

### 3. Choose the honest numbers
- **Tokens:** use `tokens_billed` (output + input + cache writes). `cache_reads` are context re-read on every turn and can be 20 to 50 times bigger; including them makes one heavy month dwarf everything else. Tell the user which you used.
- **Lines:** exclude lockfiles, generated files and bulk imports (pasted transcripts, archives), or one import will swamp the chart.
- **Tools:** `top_tools_named` maps raw tool calls to names people recognise (Git + GitHub, Python, Google Chrome, Node.js...). Let the user merge or rename, and add apps they used outside Claude with their own numbers.
- **Dictation:** voice apps often count per device; the app's own lifetime total may be bigger than the local database. Use the number the user confirms and say in the notes where it came from.
- Show the user the numbers in a short table before building. Every number on the page must trace to a source or to the user's own words.

### 4. Write data.json
Copy `data.example.json` and fill it in. Copy is the user's to approve: offer a headline for the climb card ("More than half the tokens landed in November"), the lines sentence and the wrap line, and keep them short. For the bookshelf, pick 3 to 6 well-known books near the user's word count plus one giant for scale. Approximate word counts:

| Book | Words |
|---|---|
| The Hobbit | 95K |
| Dune | 188K |
| The Fellowship of the Ring | 188K |
| Harry Potter and the Goblet of Fire | 191K |
| Harry Potter and the Deathly Hallows | 198K |
| Moby-Dick | 209K |
| Mistborn: The Final Empire | 213K |
| A Game of Thrones | 293K |
| The Way of Kings | 384K |
| The Lord of the Rings (all three) | 455K to 481K |
| War and Peace | 587K |
| The Bible (King James) | 783K |

### 5. Build and check
```bash
python3 scripts/build.py data.json --out out/              # page
python3 scripts/build.py data.json --out out/ --video      # + frames + story.mp4 (10 s per story)
python3 scripts/build.py data.json --out out/ --video --hold 10 --first-hold 5
```
Needs Chrome or Chromium; `--video` also needs ffmpeg, Pillow and numpy. Render with a network connection so the fonts load.

Look at the output before handing it over: open `out/index.html`, look at a few `out/frames/card*.png`, and pull a frame or two from the video (`ffmpeg -ss 25 -i out/story.mp4 -frames:v 1 check.png`). Fix any number that overflows its card (shorten it, e.g. 707K) and any label that collides with a line.

### 6. Deliver
Give the user `out/story.mp4` (1080×1920, 30 fps, silent; fine for X, Threads, Instagram and LinkedIn) and `out/index.html`. If they'll post it as an Instagram Story, warn that the bottom ~250 px sits under Instagram's reply bar.

## Keep it honest
This is a brag post, so it will be screenshotted and questioned. Only show numbers you can trace. Put what is and isn't counted in the page's notes (machines, date range, cache reads, excluded folders). If the user wants a marketing flourish, such as a milestone label on the climb chart, it's their call, but don't make up statistics for them.
