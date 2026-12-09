#!/usr/bin/env python3
"""Per-month commits and lines added for one or more git repos, split into writing (markdown) and code.

Usage:
  python3 collect_git.py --since 2026-06-01 --until 2026-12-01 ~/code/app ~/notes [--ref origin/main] [--prs]

- Merge commits are skipped so nothing is counted twice.
- Lockfiles, binaries and anything under --exclude prefixes are left out.
- --prs counts pull requests opened per month with the GitHub CLI (gh), if installed and logged in.
Tip: exclude bulk imports (e.g. a folder of pasted transcripts) with --exclude raw/ archive/
so the total reflects what was actually written.
"""
import argparse, collections, json, os, re, subprocess

ap = argparse.ArgumentParser()
ap.add_argument('repos', nargs='+')
ap.add_argument('--since', required=True, help='YYYY-MM-DD, inclusive')
ap.add_argument('--until', required=True, help='YYYY-MM-DD, exclusive')
ap.add_argument('--ref', default='HEAD')
ap.add_argument('--exclude', nargs='*', default=[])
ap.add_argument('--prs', action='store_true')
a = ap.parse_args()

CODE = ('.py', '.ts', '.tsx', '.js', '.jsx', '.go', '.rs', '.rb', '.java', '.kt', '.swift', '.c', '.cc', '.cpp', '.h',
        '.cs', '.php', '.sh', '.sql', '.toml', '.yml', '.yaml', '.css', '.scss', '.html', '.vue', '.svelte')
WRITING = ('.md', '.mdx', '.txt')
LOCKS = ('.lock', 'package-lock.json', 'pnpm-lock.yaml', 'yarn.lock', 'Cargo.lock', 'poetry.lock', 'uv.lock')

result = {}
for repo in a.repos:
    path = os.path.expanduser(repo)
    log = subprocess.run(['git', '-C', path, 'log', a.ref, '--no-merges', f'--since={a.since}', f'--until={a.until}',
                          '--numstat', '--format=@@%cI'], capture_output=True, text=True).stdout
    per = collections.defaultdict(collections.Counter)
    mo = None
    for line in log.splitlines():
        if line.startswith('@@'):
            mo = line[2:9]; per[mo]['commits'] += 1; continue
        parts = line.split('\t')
        if len(parts) != 3 or parts[0] == '-':
            continue
        f = parts[2]
        if '=>' in f:
            f = re.sub(r'\{.*=> (.*)\}', r'\1', f).split(' => ')[-1]
        if f.endswith(LOCKS) or any(f.startswith(x) for x in a.exclude):
            continue
        added = int(parts[0])
        if f.endswith(WRITING):
            per[mo]['writing'] += added
        elif f.endswith(CODE):
            per[mo]['code'] += added
    if a.prs:
        try:
            url = subprocess.run(['git', '-C', path, 'remote', 'get-url', 'origin'], capture_output=True, text=True).stdout.strip()
            slug = re.sub(r'(\.git)?$', '', url.split('github.com')[-1].lstrip(':/'))
            prs = json.loads(subprocess.run(['gh', 'pr', 'list', '-R', slug, '--state', 'all', '--limit', '5000',
                                             '--json', 'createdAt'], capture_output=True, text=True).stdout or '[]')
            for p in prs:
                c = p['createdAt'][:10]
                if a.since <= c < a.until:
                    per[c[:7]]['prs'] += 1
        except Exception as e:
            print(f'# PR count skipped for {repo}: {e}')
    result[repo] = {k: dict(v) for k, v in sorted(per.items())}

totals = collections.Counter()
for r in result.values():
    for v in r.values():
        totals.update(v)
print(json.dumps({'by_repo': result, 'totals': dict(totals)}, indent=2))
