"""python -m backend.replay match.dem.gz match.iter.json"""
import hashlib, gzip, bz2, json, os, sys, tempfile
from pathlib import Path
from collections import Counter

def ratio(a,b,scale=1):
 return round(scale*a/b,2) if b else None

def analyze(events,ends,uid,teams):
 rounds=[]
 weapons=Counter()
 for i,end in enumerate(ends):
  side=teams.get((end['tick'],uid))
  if side not in (2,3):continue
  rows=[e for e in events if i==e['total_rounds_played'] and not e['is_warmup_period']]
  kills=[e for e in rows if e['type']=='player_death' and e['attacker_team_num'] in (2,3) and e['attacker_team_num']!=e['user_team_num']]
  mine=[e for e in kills if e['attacker_steamid']==uid]
  hurt=[e for e in rows if e['type']=='player_hurt' and e['attacker_steamid']==uid and e['user_team_num']!=side]
  flash=[e for e in rows if e['type']=='player_blind' and e['attacker_steamid']==uid and e['user_steamid']!=uid]
  weapons.update(e['weapon'] for e in mine)
  trades=[(a,b) for j,a in enumerate(kills) for b in kills[j+1:] if b['user_steamid']==a['attacker_steamid'] and b['tick']-a['tick']<=320]
  k=len(mine)
  d=sum(e['type']=='player_death' and e['user_steamid']==uid for e in rows)
  a=sum(e['assister_steamid']==uid for e in kills)
  traded=any(x['user_steamid']==uid for x,y in trades)
  first=kills[0] if kills else {}
  rounds.append(dict(round=i+1,side='T' if side==2 else 'CT',K=k,D=d,A=a,damage=sum(e['dmg_health'] for e in hurt),HS=sum(e['headshot'] for e in mine),FK=int(first.get('attacker_steamid')==uid),FD=int(first.get('user_steamid')==uid),KAST=int(bool(k or a or not d or traded)),traded=int(traded),trades=len({y['tick'] for x,y in trades if y['attacker_steamid']==uid}),utility=sum(e['dmg_health'] for e in hurt if e['weapon'] in ('hegrenade','inferno','molotov')),blind=round(sum(e['blind_duration'] for e in flash if e['user_team_num']!=side),2),friendly=sum(e['user_team_num']==side for e in flash),won=int(side==end['winner'])))
 n=len(rounds)
 if not n:return None
 m={key:sum(r[key] for r in rounds) for key in rounds[0] if key not in ('round','side')}
 m.update({'K/D':ratio(m['K'],m['D']),'HS%':ratio(m['HS'],m['K'],100),'KAST%':ratio(m['KAST'],n,100),'ADR':ratio(m['damage'],n),'FD%':ratio(m['FD'],n,100),'Opening%':ratio(m['FK'],m['FK']+m['FD'],100),'Survival%':ratio(n-m['D'],n,100),'Utility/R':ratio(m['utility'],n),'Rounds':n})
 for s in ['T','CT']:
  rs=[r for r in rounds if r['side']==s]
  m[s+' ADR']=ratio(sum(r['damage'] for r in rs),len(rs))
 return dict(metrics=m,rounds=rounds,weapons=dict(weapons),win=None if m['won']*2==n else m['won']*2>n)

def parse(path):
 from demoparser2 import DemoParser
 with tempfile.TemporaryDirectory() as folder:
  target=Path(folder)/'game.dem'
  opener=gzip.open if path.endswith('.gz') else bz2.open if path.endswith('.bz2') else open
  digest=hashlib.sha256()
  with opener(path,'rb') as src,target.open('wb') as out:
   while chunk:=src.read(1024*1024):
    if not out.tell() and not chunk.startswith(b'PBDEMS2\0'):raise ValueError('CS2 only')
    if out.tell()+len(chunk)>1024**3:raise ValueError('1 GiB limit')
    digest.update(chunk);out.write(chunk)
  p=DemoParser(str(target))
  players=p.parse_player_info()
  frames=dict(p.parse_events(['player_death','player_hurt','round_end','player_blind'],player=['team_num'],other=['total_rounds_played','is_warmup_period']))
  ends=[r for r in frames.pop('round_end').sort_values('tick').to_dict('records') if not r['is_warmup_period']]
  if not ends or len(ends)>100 or len(players)>64:raise ValueError()
  events=sorted([dict(e,type=k) for k,f in frames.items() for e in f.to_dict('records')],key=lambda e:e['tick'])
  hp={}
  for e in events:
   if e['type']=='player_hurt':
    key=e['total_rounds_played'],e['user_steamid']
    e['dmg_health']=max(0,min(hp.get(key,100)-e['health'],e['dmg_health']))
    hp[key]=e['health']
  teams={(r.tick,str(r.steamid)):r.team_num for r in p.parse_ticks(['team_num'],ticks=[e['tick'] for e in ends]).itertuples()}
  result={}
  for r in players.itertuples():
   uid=str(r.steamid)
   if uid.isdecimal() and (data:=analyze(events,ends,uid,teams)):
    result[uid]=dict(name=r.name,**data)
  if not result:raise ValueError()
  return dict(version=1,id=digest.hexdigest(),map=p.parse_header()['map_name'],players=result)

if __name__=='__main__':
 if os.getenv('ITER_WORKER') and sys.platform=='linux':
  import resource
  for key,limit in [(resource.RLIMIT_CPU,120),(resource.RLIMIT_AS,int(os.environ.get('MEM_MB','4096'))*1024**2),(resource.RLIMIT_FSIZE,1024**3),(resource.RLIMIT_CORE,0)]:
   resource.setrlimit(key,(limit,limit))
 result=parse(sys.argv[1])
 Path(sys.argv[2]).write_text(json.dumps(result,allow_nan=False))
 if sys.platform=='linux':
  import resource
  print('Peak KiB',resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
