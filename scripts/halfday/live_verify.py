#!/usr/bin/env python3
"""Live-verify today only."""
from __future__ import annotations

import argparse, html as H, json, re, sys, time, urllib.request
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import REPO, SITE, edition_date_today, load_json, now_cst, save_json, workdir_from_env

def get(path):
    url = SITE + path + ('&' if '?' in path else '?') + 'cb=' + str(int(time.time()))
    req = urllib.request.Request(url, headers={'Cache-Control':'no-cache','User-Agent':'Mozilla/5.0 aihot-halfday-verify'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, r.read().decode('utf-8','ignore')
    except Exception as e:
        return getattr(e,'code',None), str(e)

def bare_z(p):
    return bool(re.search(r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?Z', p) or re.search(r'\d{2}:\d{2}(:\d{2})?Z\b', p))

def present(page, title):
    name = title.split('：')[0]
    return name in page or H.escape(name) in page or title[:20] in page or H.escape(title[:20]) in page

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--edition-date', default='')
    ap.add_argument('--wait-seconds', type=int, default=180)
    ap.add_argument('--poll', type=int, default=20)
    args = ap.parse_args()
    w = workdir_from_env()
    ed = args.edition_date or (w/'edition_date.txt').read_text().strip() or edition_date_today()
    local_ed_path = REPO/'e'/(ed+'.html')
    edition = load_json(REPO/'data'/'editions'/(ed+'.json')) or {}
    channels = edition.get('channels') or {}
    local_ed = local_ed_path.read_text(encoding='utf-8') if local_ed_path.exists() else ''
    local_snap = (REPO/'data'/'home_snapshot.json').read_text(encoding='utf-8') if (REPO/'data'/'home_snapshot.json').exists() else ''
    local_days = (REPO/'days.json').read_text(encoding='utf-8') if (REPO/'days.json').exists() else ''
    deadline = time.time() + args.wait_seconds
    last = {}
    while True:
        st, page = get('/e/'+ed+'.html')
        st2, snapraw = get('/data/home_snapshot.json')
        st3, daysraw = get('/days.json')
        st4, root = get('/')
        try: snap = json.loads(snapraw)
        except Exception: snap = {}
        builders = (channels.get('builder') or {}).get('items') or []
        dailies = (channels.get('daily') or {}).get('items') or []
        deals = (channels.get('deals') or {}).get('items') or []
        res = {
          'checked_at_beijing': now_cst().strftime('%Y-%m-%d %H:%M:%S') + ' 北京时间',
          'edition_date': ed,
          'edition': {'status': st,
            'builders_ok': all(present(page,i['title']) for i in builders) if builders else True,
            'daily_ok': all(present(page,i['title']) for i in dailies) if dailies else True,
            'deals_ok': all(present(page,i['title']) for i in deals) if deals else True,
            'builder_count': len(builders), 'daily_count': len(dailies), 'deals_count': len(deals),
            'same_as_local': bool(local_ed) and page==local_ed,
            'github_pages_default': 'yuyux0101.github.io/aihot-daily' in page,
            'bare_z': bare_z(page) if st==200 else None},
          'snapshot': {'status': st2, 'edition_date': snap.get('edition_date'), 'counts': snap.get('counts'), 'same_as_local': bool(local_snap) and snapraw==local_snap},
          'days': {'status': st3, 'has_edition': ed in daysraw, 'same_as_local': bool(local_days) and daysraw==local_days},
          'root': {'status': st4, 'github_pages_default': 'yuyux0101.github.io/aihot-daily' in root, 'bare_z': bare_z(root) if st4==200 else None},
        }
        ok = (st==200 and res['edition']['builders_ok'] and res['edition']['daily_ok'] and res['edition']['deals_ok'] and not res['edition']['github_pages_default'] and not res['edition']['bare_z'] and snap.get('edition_date')==ed and st3==200 and ed in daysraw)
        res['all_ok']=ok; last=res; save_json(w/'live-verify.json', res)
        if ok or time.time()>=deadline: break
        time.sleep(args.poll)
    print(json.dumps(last, ensure_ascii=False, indent=2))
    return 0 if last.get('all_ok') else 1

if __name__ == '__main__':
    raise SystemExit(main())
