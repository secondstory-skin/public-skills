#!/usr/bin/env python3
"""Tally Claude Code usage from local session logs (~/.claude/projects/**/*.jsonl).

Prints JSON with, per month:
  tokens_billed   output + input + cache writes (the honest "work" number)
  cache_reads     context re-read from cache on every turn (huge; usually leave out)
plus model mix, top tools, sessions, active days, longest streak, peak hour, busiest weekday.

Usage:
  python3 collect_claude.py --since 2026-06 --until 2026-11 [--tz -5] [--projects ~/.claude/projects]

Run it on every machine you use Claude Code on and add the results together.
Claude Code deletes old logs after ~30 days unless cleanupPeriodDays is raised in
~/.claude/settings.json, so older months may be missing or partial.
"""
import argparse, collections, datetime, glob, json, os, re

ap = argparse.ArgumentParser()
ap.add_argument('--since', required=True, help='first month, YYYY-MM')
ap.add_argument('--until', required=True, help='last month, YYYY-MM (inclusive)')
ap.add_argument('--tz', type=float, default=0, help='UTC offset in hours for habit stats, e.g. -5')
ap.add_argument('--projects', default='~/.claude/projects')
a = ap.parse_args()

TZ = datetime.timezone(datetime.timedelta(hours=a.tz))
seen = set()
months = collections.defaultdict(collections.Counter)
models = collections.Counter()
tools = collections.Counter()
programs = collections.Counter()
hours, days, dow = collections.Counter(), collections.Counter(), collections.Counter()
sessions = set()

PROGRAM_NAMES = {'git': 'Git + GitHub', 'gh': 'Git + GitHub', 'python': 'Python', 'python3': 'Python',
                 'node': 'Node.js', 'npm': 'Node.js', 'npx': 'Node.js', 'pnpm': 'Node.js', 'bun': 'Bun',
                 'docker': 'Docker', 'cargo': 'Rust', 'go': 'Go', 'ffmpeg': 'FFmpeg', 'psql': 'Postgres',
                 'sqlite3': 'SQLite', 'curl': 'curl', 'ssh': 'SSH', 'pytest': 'Python', 'ruff': 'Python', 'uv': 'Python'}
MCP_NAMES = {'claude-in-chrome': 'Google Chrome', 'Claude_Browser': 'Google Chrome', 'google-workspace': 'Google Chrome',
             'slack': 'Slack', 'notion': 'Notion', 'linear': 'Linear', 'github': 'Git + GitHub', 'figma': 'Figma'}

def month_ok(ts):
    return a.since <= ts[:7] <= a.until

for f in glob.glob(os.path.expanduser(a.projects) + '/**/*.jsonl', recursive=True):
    for line in open(f, errors='ignore'):
        try:
            d = json.loads(line)
        except Exception:
            continue
        ts = d.get('timestamp') or ''
        if not month_ok(ts):
            continue
        m = d.get('message') or {}
        if not isinstance(m, dict):
            continue
        if d.get('type') == 'user' and isinstance(m.get('content'), str) and not d.get('isSidechain'):
            try:
                lt = datetime.datetime.fromisoformat(ts.replace('Z', '+00:00')).astimezone(TZ)
                hours[lt.hour] += 1; days[lt.date().isoformat()] += 1; dow[lt.strftime('%a')] += 1
            except Exception:
                pass
            sessions.add(d.get('sessionId'))
        if d.get('type') != 'assistant':
            continue
        u = m.get('usage')
        key = (m.get('id'), d.get('requestId'))
        if u and key not in seen:
            seen.add(key)
            c = months[ts[:7]]
            c['input'] += u.get('input_tokens', 0)
            c['output'] += u.get('output_tokens', 0)
            c['cache_writes'] += u.get('cache_creation_input_tokens', 0)
            c['cache_reads'] += u.get('cache_read_input_tokens', 0)
            mod = str(m.get('model'))
            if 'synthetic' not in mod:
                models[mod] += u.get('output_tokens', 0)
        for blk in m.get('content') or []:
            if not isinstance(blk, dict) or blk.get('type') != 'tool_use' or blk.get('id') in seen:
                continue
            seen.add(blk.get('id'))
            name = blk.get('name', '')
            tools[name] += 1
            if name.startswith('mcp__'):
                server = name.split('__')[1]
                if server in MCP_NAMES:
                    programs[MCP_NAMES[server]] += 1
            if name == 'Bash':
                cmd = str((blk.get('input') or {}).get('command', ''))
                for part in re.split(r'&&|\|\||;|\|', cmd):
                    w = part.strip().split()
                    while w and '=' in w[0] and not w[0].startswith('-'):
                        w = w[1:]
                    if w:
                        p = os.path.basename(w[0].strip('"\''))
                        if p in PROGRAM_NAMES:
                            programs[PROGRAM_NAMES[p]] += 1

ds = sorted(datetime.date.fromisoformat(x) for x in days)
streak = best = 1 if ds else 0
for x, y in zip(ds, ds[1:]):
    streak = streak + 1 if (y - x).days == 1 else 1
    best = max(best, streak)

out = {
    'months': {k: {'tokens_billed': v['input'] + v['output'] + v['cache_writes'], 'cache_reads': v['cache_reads'],
                   'output': v['output']} for k, v in sorted(months.items())},
    'model_share_by_output': models.most_common(8),
    'top_tools_named': programs.most_common(10),
    'raw_tool_calls': tools.most_common(15),
    'sessions': len(sessions),
    'active_days': len(days),
    'longest_streak_days': best,
    'busiest_day': days.most_common(1),
    'peak_hour': hours.most_common(1),
    'busiest_weekday': dow.most_common(1),
}
print(json.dumps(out, indent=2))
