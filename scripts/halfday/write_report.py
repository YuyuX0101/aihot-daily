#!/usr/bin/env python3
"""Short result report; verbose only on failure."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib_common import load_json, workdir_from_env

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('--failed', action='store_true'); ap.add_argument('--error', default=''); args=ap.parse_args()
    w=workdir_from_env()
    meta=load_json(w/'run_meta.json') or {}
    append=load_json(w/'append_result.json') or {}
    pipeline=load_json(w/'pipeline-run.json') or {}
    verify=load_json(w/'live-verify.json') or {}
    cands=load_json(w/'candidates.json') or {}
    ed=meta.get('edition_date') or ''
    counts=append.get('counts') or {}
    b_add=(counts.get('builder') or {}).get('added',0); d_add=(counts.get('deals') or {}).get('added',0)
    daily_n=None
    try:
        daily=load_json(Path('/workspace/aihot-daily-prod/data/feeds')/(ed+'-daily-from-api.json')) or {}
        if daily.get('items') is not None:
            daily_n=len(daily.get('items') or [])
        else:
            # raw API wrapper: schemaVersion + report
            report=daily.get('report') or {}
            n=0
            for sec in report.get('sections') or []:
                n += len(sec.get('items') or [])
            daily_n=n
    except Exception:
        pass
    lines=['# aihot '+ed+' '+str(meta.get('slot',''))+' 结果','',
      '- 窗口：'+str(meta.get('window_start'))+' 至 '+str(meta.get('window_end')),
      '- 候选：builder '+str((cands.get('stats') or {}).get('builder_kept'))+' / deals '+str((cands.get('stats') or {}).get('deals_kept'))+'（已按时间与去重过滤）',
      '- 新增：官方日报 '+(str(daily_n) if daily_n is not None else '—')+' 条；builder +'+str(b_add)+'；羊毛 +'+str(d_add),
      '- 构建：ok='+str(pipeline.get('ok'))+' dry_run='+str(pipeline.get('dry_run')),
      '- 线上：all_ok='+str(verify.get('all_ok'))+' checked='+str(verify.get('checked_at_beijing') or ''),
      '- 期次：https://aihot.travisyy.top/e/'+ed+'.html']
    if args.failed or args.error or pipeline.get('ok') is False or verify.get('all_ok') is False:
        lines += ['','## 失败详情','- error: '+str(args.error or pipeline.get('error') or verify),'']
        for name in ('pipeline-run.err','live-verify.json','append_result.json'):
            p=w/name
            if p.exists():
                lines.append('### '+name); lines.append('```'); lines.append(p.read_text(encoding='utf-8', errors='ignore')[:4000]); lines.append('```')
    text='\n'.join(lines)+'\n'
    (w/'research-report.md').write_text(text, encoding='utf-8')
    print(text); return 0

if __name__ == '__main__':
    raise SystemExit(main())
