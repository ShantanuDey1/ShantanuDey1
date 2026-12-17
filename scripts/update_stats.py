#!/usr/bin/env python3
"""Regenerate stats + streak SVGs from live GitHub contribution data."""
import json, os, re, urllib.request
from datetime import date, timedelta

USER = 'ShantanuDey1'
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(ROOT, 'assets')

DARK = dict(bg='#0d1117', ink='#e6edf3', muted='#8b949e',
            levels=['#1d242e', '#0e4429', '#006d32', '#26a641', '#39d353'], accent='#39d353', line='#21262d')
LIGHT = dict(bg='#ffffff', ink='#1f2328', muted='#59636e',
             levels=['#ebedf0', '#9be9a8', '#40c463', '#30a14e', '#216e39'], accent='#216e39', line='#d1d9e0')
FONT = "font-family='Segoe UI,Helvetica,Arial,sans-serif'"
MONO = "font-family='SFMono-Regular,Consolas,Liberation Mono,monospace'"

def fetch_counts():
    token = os.environ.get('GITHUB_TOKEN', '')
    if token:
        try:
            return fetch_counts_graphql(token)
        except Exception:
            pass
    return fetch_counts_html()

def fetch_counts_graphql(token):
    query = """query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            weeks { contributionDays { date contributionCount } }
          }
        }
      }
    }"""
    payload = json.dumps({'query': query, 'variables': {'login': USER}}).encode()
    req = urllib.request.Request('https://api.github.com/graphql', data=payload,
                                 headers={'Authorization': f'Bearer {token}',
                                          'Content-Type': 'application/json',
                                          'User-Agent': 'Mozilla/5.0'})
    data = json.load(urllib.request.urlopen(req))
    weeks = data['data']['user']['contributionsCollection']['contributionCalendar']['weeks']
    counts = {}
    for w in weeks:
        for d in w['contributionDays']:
            counts[d['date']] = d['contributionCount']
    if not counts:
        raise ValueError('empty calendar')
    return counts

def fetch_counts_html():
    req = urllib.request.Request(f'https://github.com/users/{USER}/contributions',
                                 headers={'User-Agent': 'Mozilla/5.0'})
    h = urllib.request.urlopen(req).read().decode('utf-8', 'replace')
    cells = {}
    for m in re.finditer(r'<td[^>]*>', h):
        tag = m.group(0)
        d = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        i = re.search(r'id="contribution-day-component-(\d+)-(\d+)"', tag)
        if d and i:
            cells[f"{i.group(1)}-{i.group(2)}"] = d.group(1)
    counts = {}
    for m in re.finditer(r'for="contribution-day-component-(\d+)-(\d+)"[^>]*>([^<]+)<', h):
        key = f"{m.group(1)}-{m.group(2)}"
        if key in cells:
            n = re.match(r'(\d+) contribution', m.group(3).strip())
            counts[cells[key]] = int(n.group(1)) if n else 0
    return counts

def pd(s):
    y, m, dd = map(int, s.split('-')); return date(y, m, dd)

def streaks(counts):
    dates = sorted(counts)
    best = cur = 0; prev = None
    for d in dates:
        if counts[d] > 0:
            cur = cur + 1 if prev and (pd(d) - prev).days == 1 else 1
            best = max(best, cur)
        else:
            cur = 0
        prev = pd(d)
    curstreak = 0
    for d in reversed(dates):
        if counts[d] > 0: curstreak += 1
        elif d == dates[-1]: continue
        else: break
    return best, curstreak

def heading(x, y, p, text, sub=''):
    s = f"<rect x='{x}' y='{y-11}' width='10' height='10' rx='2' fill='{p['accent']}'/>"
    s += f"<text x='{x+18}' y='{y}' {FONT} font-size='17' font-weight='700' fill='{p['ink']}'>{text}</text>"
    if sub:
        s += f"<text x='{x+18+len(text)*10+12}' y='{y}' {MONO} font-size='12' fill='{p['muted']}'>{sub}</text>"
    return s

def stats_svg(p, counts, best, curstreak, repos):
    total = sum(counts.values()); active = sum(1 for v in counts.values() if v > 0)
    W, H = 880, 250
    s = f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}' role='img'>\n<rect width='{W}' height='{H}' fill='{p['bg']}'/>\n"
    s += heading(28, 38, p, 'stats', 'real numbers, updated daily')
    bars = [('Contributions', total), ('Active days', active), ('Longest streak', best), ('Public repos', repos)]
    maxv = max(v for _, v in bars) or 1
    bx, by, bw = 28, 66, 430
    for i, (label, v) in enumerate(bars):
        y = by + i * 44
        s += f"<text x='{bx}' y='{y+14}' {FONT} font-size='13' fill='{p['muted']}'>{label}</text>"
        s += f"<text x='{bx+bw+52}' y='{y+14}' {MONO} font-size='14' font-weight='700' fill='{p['ink']}'>{v}</text>"
        nblocks = max(1, round(v / maxv * 26))
        for b in range(nblocks):
            lvl = 2 + (b % 3); begin = 0.1 + i * 0.15 + b * 0.02
            s += (f"<rect x='{bx+118+b*13}' y='{y}' width='10' height='16' rx='2' fill='{p['levels'][lvl]}' opacity='0'>"
                  f"<animate attributeName='opacity' values='0;1;1;0' keyTimes='0;0.12;0.88;1' begin='{begin:.2f}s' dur='9s' repeatCount='indefinite'/></rect>")
    rx = 560
    s += f"<text x='{rx}' y='{by+4}' {FONT} font-size='13' fill='{p['muted']}'>Current streak</text>"
    s += f"<text x='{rx}' y='{by+44}' {FONT} font-size='34' font-weight='700' fill='{p['accent']}'>{curstreak} day{'s' if curstreak != 1 else ''}</text>"
    s += f"<text x='{rx}' y='{by+84}' {FONT} font-size='13' fill='{p['muted']}'>Longest streak</text>"
    s += f"<text x='{rx}' y='{by+124}' {FONT} font-size='34' font-weight='700' fill='{p['ink']}'>{best} days</text>"
    s += f"<text x='{rx}' y='{by+160}' {FONT} font-size='12.5' fill='{p['muted']}'>Counting every commit, no padding.</text>"
    return s + "</svg>"

def streak_svg(p, counts):
    dates = sorted(counts)
    start = pd(dates[0]); end = pd(dates[-1])
    start = start - timedelta(days=(start.weekday() + 1) % 7)
    weeks = (end - start).days // 7 + 1
    cell, gap = 11, 2.6
    W = 880; gx, gy = 52, 84
    H = gy + 7 * (cell + gap) + 44
    s = f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}' role='img'>\n<rect width='{W}' height='{H}' fill='{p['bg']}'/>\n"
    s += heading(28, 38, p, 'streak', 'contribution graph')
    months = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec']
    seen = set()
    for wi in range(weeks):
        d0 = start + timedelta(days=wi * 7)
        if d0.month not in seen and d0.day <= 7:
            seen.add(d0.month)
            s += f"<text x='{gx+wi*(cell+gap):.0f}' y='{gy-8}' {FONT} font-size='11' fill='{p['muted']}'>{months[d0.month-1]}</text>"
    for i, lbl in [(1, 'Mon'), (3, 'Wed'), (5, 'Fri')]:
        s += f"<text x='{gx-8}' y='{gy+i*(cell+gap)+10:.0f}' text-anchor='end' {FONT} font-size='10.5' fill='{p['muted']}'>{lbl}</text>"
    for wi in range(weeks):
        for di in range(7):
            d = start + timedelta(days=wi * 7 + di)
            if d > end: continue
            c = counts.get(d.isoformat(), 0)
            lvl = 0 if c == 0 else 1 if c <= 2 else 2 if c <= 5 else 3 if c <= 9 else 4
            begin = wi * 0.012
            s += (f"<rect x='{gx+wi*(cell+gap):.1f}' y='{gy+di*(cell+gap):.1f}' width='{cell}' height='{cell}' rx='2' "
                  f"fill='{p['levels'][lvl]}' opacity='0'><animate attributeName='opacity' values='0;1;1;0' keyTimes='0;0.12;0.88;1' begin='{begin:.2f}s' dur='9s' repeatCount='indefinite'/></rect>")
    total = sum(counts.values())
    s += f"<text x='{gx}' y='{H-14}' {FONT} font-size='12.5' fill='{p['muted']}'>{total} contributions in the last year</text>"
    return s + "</svg>"


def fetch_languages():
    import urllib.request, json as _json
    token = os.environ.get('GITHUB_TOKEN', '')
    headers = {'User-Agent': 'Mozilla/5.0'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    def get(url):
        req = urllib.request.Request(url, headers=headers)
        return _json.load(urllib.request.urlopen(req))
    repos = get(f'https://api.github.com/users/{USER}/repos?per_page=100&type=owner')
    totals = {}
    for r in repos:
        if r.get('fork'):
            continue
        try:
            langs = get(r['languages_url'])
        except Exception:
            continue
        for k, v in langs.items():
            totals[k] = totals.get(k, 0) + v
    total = sum(totals.values()) or 1
    colors = {'TypeScript': '#3178c6', 'JavaScript': '#f7df1e', 'HTML': '#e34c26', 'CSS': '#1572b6',
              'C': '#a8b9cc', 'Python': '#3776ab', 'Markdown': '#8b949e'}
    out = sorted(totals.items(), key=lambda kv: -kv[1])[:5]
    return [(k, v / total * 100, colors.get(k, '#39d353')) for k, v in out]

def languages_svg(p, langs):
    squares = []
    for label, pct, color in langs:
        squares += [(label, color)] * round(pct)
    while len(squares) > 100:
        squares.pop()
    while len(squares) < 100 and langs:
        squares.append((langs[0][0], langs[0][2]))
    W = 880
    cell, gap = 15, 3
    gx, gy = 28, 66
    H = gy + 10 * (cell + gap) + 30
    s = f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' viewBox='0 0 {W} {H}' role='img'>\n<rect width='{W}' height='{H}' fill='{p['bg']}'/>\n"
    s += heading(28, 38, p, 'languages', '100 squares, each one is 1% of my code')
    for i, (label, color) in enumerate(squares):
        r, c = divmod(i, 10)
        x = gx + c * (cell + gap); y = gy + r * (cell + gap)
        begin = 0.08 + i * 0.012
        s += (f"<rect x='{x}' y='{y}' width='{cell}' height='{cell}' rx='3' fill='{color}' opacity='0'>"
              f"<animate attributeName='opacity' values='0;1;1;0' keyTimes='0;0.12;0.88;1' begin='{begin:.2f}s' dur='9s' repeatCount='indefinite'/></rect>")
    lx = gx + 10 * (cell + gap) + 40
    for i, (label, pct, color) in enumerate(langs):
        y = gy + 20 + i * 44
        s += f"<rect x='{lx}' y='{y-12}' width='14' height='14' rx='3' fill='{color}'/>"
        s += f"<text x='{lx+24}' y='{y}' {FONT} font-size='16' fill='{p['ink']}'>{label}</text>"
        s += f"<text x='{lx+24}' y='{y+20}' {MONO} font-size='13' fill='{p['muted']}'>{pct:.2f}%</text>"
    return s + "</svg>"

def main():
    counts = fetch_counts()
    if not counts:
        raise SystemExit('no contribution data parsed')
    best, curstreak = streaks(counts)
    repos = 4
    try:
        req = urllib.request.Request(f'https://api.github.com/users/{USER}',
                                     headers={'User-Agent': 'Mozilla/5.0'})
        repos = json.load(urllib.request.urlopen(req)).get('public_repos', repos)
    except Exception:
        pass
    try:
        langs = fetch_languages()
    except Exception:
        langs = []
    for p, suf in [(DARK, ''), (LIGHT, '-light')]:
        open(os.path.join(ASSETS, f'stats{suf}.svg'), 'w').write(stats_svg(p, counts, best, curstreak, repos))
        open(os.path.join(ASSETS, f'streak{suf}.svg'), 'w').write(streak_svg(p, counts))
        if langs:
            open(os.path.join(ASSETS, f'languages{suf}.svg'), 'w').write(languages_svg(p, langs))
    print('updated', sum(counts.values()), 'contributions')

if __name__ == '__main__':
    main()
