#!/usr/bin/env python3
"""Count words dictated with Wispr Flow on this Mac, per month. Reads counts only, never the text.

Usage:
  python3 collect_wispr.py --since 2026-06-01 --until 2026-12-01

Wispr keeps each device's history separately. For a lifetime, all-device total, use the number
the Wispr app itself shows (Settings / your stats), and say so in the page's notes.
"""
import argparse, json, os, sqlite3

ap = argparse.ArgumentParser()
ap.add_argument('--since', required=True)
ap.add_argument('--until', required=True)
ap.add_argument('--db', default='~/Library/Application Support/Wispr Flow/flow.sqlite')
a = ap.parse_args()

db = os.path.expanduser(a.db)
con = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
rows = con.execute("""SELECT substr(timestamp,1,7), COUNT(*), COALESCE(SUM(numWords),0), COALESCE(SUM(duration),0)/60.0
                      FROM History WHERE timestamp>=? AND timestamp<? GROUP BY 1 ORDER BY 1""", (a.since, a.until)).fetchall()
apps = con.execute("""SELECT app, COALESCE(SUM(numWords),0) FROM History WHERE timestamp>=? AND timestamp<?
                      GROUP BY app ORDER BY 2 DESC LIMIT 5""", (a.since, a.until)).fetchall()
print(json.dumps({'by_month': [{'month': r[0], 'dictations': r[1], 'words': r[2], 'minutes': round(r[3], 1)} for r in rows],
                  'total_words': sum(r[2] for r in rows), 'top_apps_by_words': apps}, indent=2))
