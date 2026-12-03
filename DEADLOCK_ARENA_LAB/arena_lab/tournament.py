#!/usr/bin/env python3
"""All-agent, all-seat tournament runner for the local DEADLOCK approximation."""
from __future__ import annotations
import argparse, csv, hashlib, itertools, json, os, py_compile, random, sys, time
from collections import defaultdict, Counter
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from engine import Arena, ArenaError
from runner import BUILTIN, play_match
from analyze import diagnose, TAG_HELP

ROOT = HERE.parent

def sha256(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''): h.update(b)
    return h.hexdigest()

def discover_agents(folder):
    found=[]
    for d in sorted(Path(folder).iterdir()):
        if not d.is_dir() or d.name.startswith('.'): continue
        manifest=d/'agent.json'
        entry=None
        if manifest.exists():
            try: entry=d/json.loads(manifest.read_text()).get('entrypoint','')
            except Exception: continue
        else:
            candidates=sorted(d.glob('*.py'))
            if candidates: entry=candidates[0]
            else:
                candidates=[p for p in d.iterdir() if p.is_file() and os.access(p,os.X_OK)]
                if candidates: entry=candidates[0]
        if entry:
            p=Path(entry)
            if not p.is_absolute(): p=d/p
            if p.is_file(): found.append({'id':d.name,'path':str(p.resolve()),'sha256':sha256(p)})
    return found

def discover_arenas(folder):
    out=[]
    for p in sorted(Path(folder).glob('*.json')):
        data=json.loads(p.read_text(encoding='utf-8')); data.setdefault('name',p.stem)
        a=Arena(data,source=str(p)); out.append((data,p,sha256(p)))
    if not out: raise SystemExit(f'No valid arena JSON files found in {folder}')
    return out

def eligibility(agents):
    rows=[]
    for a in agents:
        p=Path(a['path']); checks=[]
        checks.append(('entrypoint_exists',p.is_file()))
        if p.suffix=='.py':
            try: py_compile.compile(str(p),doraise=True); syntax=True
            except Exception: syntax=False
            checks.append(('python_syntax',syntax))
        else:
            checks.append(('executable',os.access(p,os.X_OK)))
        rows.append({'agent':a['id'],'checks':dict(checks),'status':'ELIGIBLE' if all(v for _,v in checks) else 'REJECTED','sha256':a['sha256']})
    return rows

def build_schedule(agents, mode="exhaustive"):
    """Return ordered 4-agent lineups.

    exhaustive: every ordered 4-permutation (nP4).
    rotate: every 4-agent subset, with four cyclic seat rotations (4*C(n,4)).
    """
    if len(agents) < 4:
        raise ValueError("build_schedule requires at least four agents")
    if mode == "exhaustive":
        return list(itertools.permutations(agents, 4))
    if mode == "rotate":
        out = []
        for group in itertools.combinations(agents, 4):
            for offset in range(4):
                out.append(group[offset:] + group[:offset])
        return out
    raise ValueError(f"Unknown schedule mode: {mode}")


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--agents',default=str(ROOT/'agents'))
    ap.add_argument('--arenas',default=str(ROOT/'arenas'))
    ap.add_argument('--fill',default='starter',help='baseline used to fill seats when fewer than four agents exist')
    ap.add_argument('--seed',type=int,default=1); ap.add_argument('--repetitions',type=int,default=1)
    ap.add_argument('--timeout-ms',type=int,default=1000); ap.add_argument('--startup-ms',type=int,default=5000)
    ap.add_argument('--jobs',type=int,default=max(1,min(4,(os.cpu_count() or 2)//2)))
    ap.add_argument('--limit',type=int,default=0,help='optional cap for very large tournaments; 0 means all')
    ap.add_argument('--schedule',choices=['exhaustive','rotate'],default='exhaustive',help='exhaustive tests all ordered 4-agent lineups; rotate tests four seat rotations per 4-agent subset')
    ap.add_argument('--out',default='')
    args=ap.parse_args()
    agents=discover_agents(args.agents)
    if not agents: raise SystemExit(f'No agents found in {args.agents}. Each agent needs a folder containing agent.py or agent.json.')
    checks=eligibility(agents); eligible=[a for a in agents if next(x for x in checks if x['agent']==a['id'])['status']=='ELIGIBLE']
    arenas=discover_arenas(args.arenas)
    if len(eligible)<4:
        if args.fill not in BUILTIN: raise SystemExit(f'Need at least 4 eligible agents or built-in filler: {list(BUILTIN)}')
        filler={'id':f'BASELINE:{args.fill}','path':str(BUILTIN[args.fill]),'sha256':sha256(BUILTIN[args.fill]),'baseline':True}
        lineup=eligible+[filler]*(4-len(eligible))
        assignments=[tuple(lineup)]
    else:
        assignments=build_schedule(eligible, args.schedule)
    out=Path(args.out or (ROOT/'results'/time.strftime('%Y%m%d-%H%M%S'))); out.mkdir(parents=True,exist_ok=True)
    (out/'eligibility.json').write_text(json.dumps(checks,indent=2))
    specs=[]; idx=0
    for rep in range(args.repetitions):
      for ai,(arena,apath,ahash) in enumerate(arenas):
       for perm in assignments:
        if args.limit and len(specs)>=args.limit: break
        specs.append({'arena':arena,'agents':[(a['path'],a['id']) for a in perm], 'seed':args.seed+rep*100000+ai*1000+idx,
          'match_id':f'm{idx:06d}','timeout_ms':args.timeout_ms,'startup_ms':args.startup_ms,'log_dir':str(out/'logs'),'hero_seat':0,
          'arena_hash':ahash,'agent_hashes':{a['id']:a['sha256'] for a in perm}}); idx+=1
       if args.limit and len(specs)>=args.limit: break
      if args.limit and len(specs)>=args.limit: break
    print(f'Eligible agents: {len(eligible)} | arenas: {len(arenas)} | schedule: {args.schedule} | lineups per arena/repetition: {len(assignments)} | scheduled matches: {len(specs)}')
    results=[]; failures=[]
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
      futures={pool.submit(play_match,s):s for s in specs}
      for n,f in enumerate(as_completed(futures),1):
       s=futures[f]
       try:
        r=f.result(); r['arena_sha256']=s['arena_hash']; r['agent_sha256']=s['agent_hashes']; results.append(r)
        if any(t['startup_failed'] or t['problems'] for t in r['teams']): r['validity']='INVALID_AGENT_PROTOCOL_OR_RUNTIME'
        else: r['validity']='SIMULATED_MATCH_COMPLETED'
        print(f"[{n}/{len(specs)}] {r['match_id']} {r['arena']} | "+' '.join(f"{t['label']}={t['place']}" for t in r['teams']))
       except Exception as e:
        failures.append({'match_id':s['match_id'],'error':f'{type(e).__name__}: {e}'})
        print(f"[{n}/{len(specs)}] {s['match_id']} FAILED: {e}")
    (out/'matches.json').write_text(json.dumps(results,indent=2))
    (out/'failed_matches.json').write_text(json.dumps(failures,indent=2))
    valid=[r for r in results if r.get('validity')=='SIMULATED_MATCH_COMPLETED']
    agg=defaultdict(lambda:defaultdict(list)); weak=defaultdict(Counter); evidence=defaultdict(list)
    for r in results:
      for seat,t in enumerate(r['teams']):
       name=t['label']; agg[name]['matches'].append(1); agg[name]['places'].append(t['place']); agg[name]['points'].append(t['tournament_points']); agg[name]['relay'].append(t['relay_points']); agg[name]['deaths'].append(t['player_deaths']); agg[name]['valid'].append(1 if r.get('validity')=='SIMULATED_MATCH_COMPLETED' else 0)
       clone=dict(r); clone['hero_seat']=seat
       for tag,detail,tick in diagnose(clone):
        weak[name][tag]+=1
        if len(evidence[name+'|'+tag])<5: evidence[name+'|'+tag].append({'match_id':r['match_id'],'tick':tick,'detail':detail,'arena':r['arena']})
    board=[]
    for name,d in agg.items():
      avg=lambda k: round(sum(d[k])/len(d[k]),3) if d[k] else None
      board.append({'agent':name,'matches':len(d['places']),'avg_place':avg('places'),'avg_tournament_points':avg('points'),'avg_relay_points':avg('relay'),'avg_deaths':avg('deaths'),'valid_match_rate':avg('valid')})
    board.sort(key=lambda x:(-x['avg_tournament_points'],x['avg_place']))
    weaknesses={n:[{'tag':tag,'count':count,'meaning':TAG_HELP.get(tag,'See raw match stats'),'evidence':evidence[n+'|'+tag]} for tag,count in c.most_common()] for n,c in weak.items()}
    (out/'leaderboard.json').write_text(json.dumps({'score_type':'LOCAL_SIMULATOR_NOT_OFFICIAL','schedule':args.schedule,'eligible_agents':len(eligible),'arenas':len(arenas),'repetitions':args.repetitions,'lineups_per_arena_repetition':len(assignments),'scheduled_matches':len(specs),'completed_matches':len(results),'valid_matches':len(valid),'failed_runs':len(failures),'agents':board},indent=2))
    (out/'weaknesses.json').write_text(json.dumps({'score_type':'LOCAL_SIMULATOR_NOT_OFFICIAL','agents':weaknesses},indent=2))
    with open(out/'matches.csv','w',newline='') as f:
      w=csv.writer(f); w.writerow(['match_id','arena','validity','seat','agent','place','tournament_points','relay_points','deaths'])
      for r in results:
       for t in r['teams']: w.writerow([r['match_id'],r['arena'],r.get('validity'),t['seat'],t['label'],t['place'],t['tournament_points'],t['relay_points'],t['player_deaths']])
    lines=['# DEADLOCK Arena Lab Tournament Report','','**Score type: LOCAL SIMULATOR — NOT OFFICIAL COMPETITION SCORING**','',f"Schedule: {args.schedule} | Eligible agents: {len(eligible)} | Arenas: {len(arenas)} | Lineups per arena/repetition: {len(assignments)}", f"Scheduled: {len(specs)} | Completed: {len(results)} | Valid: {len(valid)} | Failed harness runs: {len(failures)}",'', '## Leaderboard','', '| Agent | Matches | Avg place | Avg points | Avg relay | Valid rate |','|---|---:|---:|---:|---:|---:|']
    for b in board: lines.append(f"| {b['agent']} | {b['matches']} | {b['avg_place']} | {b['avg_tournament_points']} | {b['avg_relay_points']} | {b['valid_match_rate']} |")
    lines += ['', '## Weakness counts']
    for n,tags in weaknesses.items():
      lines += ['',f'### {n}']
      lines += [f"- **{x['tag']}**: {x['count']} — {x['meaning']}" for x in tags]
    lines += ['', '## Files','- `matches.json`: complete raw match records and replays','- `matches.csv`: per-seat results','- `leaderboard.json`: aggregate scores','- `weaknesses.json`: diagnostic tags with match/tick evidence','- `eligibility.json`: static eligibility checks','- `failed_matches.json`: harness failures','- `logs/`: agent stderr logs','']
    (out/'report.md').write_text('\n'.join(lines))
    print('\nLeaderboard:')
    for b in board: print(f"{b['agent']:<22} matches={b['matches']:<5} avg_place={b['avg_place']} avg_points={b['avg_tournament_points']} valid={b['valid_match_rate']}")
    print(f'\nReports written to: {out.resolve()}')

if __name__=='__main__': main()
