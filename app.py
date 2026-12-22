import ctypes, os, secrets, sqlite3, subprocess, threading, time
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory
ROOT=Path(__file__).resolve().parent
LIB=ROOT/'game.so'
if not LIB.exists(): subprocess.run(['gcc','-shared','-fPIC','-O2',str(ROOT/'game.c'),'-o',str(LIB)],check=True)
engine=ctypes.CDLL(str(LIB));engine.check_guess.argtypes=(ctypes.c_int,ctypes.c_int);engine.check_guess.restype=ctypes.c_int
app=Flask(__name__); DB=os.getenv('DB_PATH',str(ROOT/'championship.db')); ADMIN_KEY=os.getenv('ADMIN_KEY','change-this-admin-password'); lock=threading.RLock()
def conn():
 d=sqlite3.connect(DB,timeout=30);d.row_factory=sqlite3.Row;return d
def init():
 with conn() as d:
  d.execute('CREATE TABLE IF NOT EXISTS event(id INTEGER PRIMARY KEY CHECK(id=1), round INTEGER, start REAL, secret INTEGER, status TEXT)')
  d.execute('CREATE TABLE IF NOT EXISTS players(token TEXT PRIMARY KEY, name TEXT UNIQUE COLLATE NOCASE, joined REAL)')
  d.execute('CREATE TABLE IF NOT EXISTS guesses(token TEXT, round INTEGER, chance INTEGER, number INTEGER, PRIMARY KEY(token,round,chance))')
  d.execute('INSERT OR IGNORE INTO event VALUES(1,0,0,0,\'lobby\')')
init()
def state(d):return d.execute('SELECT * FROM event WHERE id=1').fetchone()
def phase(s):
 if s['status']=='playing' and time.time()>=s['start']+50:return 'results'
 return s['status']
def score(gs,secret):
 if not gs:return 0,False,101
 hit=next((c for c,n in gs if n==secret),None)
 dist=min(abs(n-secret) for c,n in gs)
 return (120-20*hit if hit else max(0,10-dist),bool(hit),dist)
def standings(d,s):
 players=d.execute('SELECT * FROM players').fetchall();out=[]
 for p in players:
  total=0;roundscore=0;hit=False;distance=101
  for rnd in range(1,s['round']+1):
   row=d.execute('SELECT secret FROM rounds WHERE number=?',(rnd,)).fetchone()
   if row is None:continue
   gs=[(g['chance'],g['number']) for g in d.execute('SELECT chance,number FROM guesses WHERE token=? AND round=? ORDER BY chance',(p['token'],rnd))]
   pts,exact,dist=score(gs,row['secret']);total+=pts
   if rnd==s['round']:roundscore=pts;hit=exact;distance=dist
  out.append(dict(name=p['name'],total=total,round_score=roundscore,exact=hit,distance=distance))
 out.sort(key=lambda p:(-p['total'],-p['round_score'],p['name'].lower()))
 return out
with conn() as d:d.execute('CREATE TABLE IF NOT EXISTS rounds(number INTEGER PRIMARY KEY,secret INTEGER)')
@app.get('/')
def home():return send_from_directory(ROOT/'static','index.html')
@app.get('/board')
def board():return send_from_directory(ROOT/'static','board.html')
@app.get('/api/state')
def get_state():
 with conn() as d:
  s=state(d);p=phase(s);now=time.time();elapsed=max(0,now-s['start']) if s['round'] else 0
  return jsonify(round=s['round'],phase=p,seconds_left=max(0,50-elapsed) if p=='playing' else 0,chance=min(5,int(elapsed//10)+1) if p=='playing' else 0,players=d.execute('SELECT COUNT(*) FROM players').fetchone()[0],top=standings(d,s)[:5] if p in ('results','finished') else [],server_time=now,start=s['start'])
@app.post('/api/join')
def join():
 name=str((request.get_json(silent=True) or {}).get('name','')).strip()[:30]
 if len(name)<2:return jsonify(error='Name must have at least 2 characters.'),400
 with lock,conn() as d:
  if state(d)['round']>0:return jsonify(error='Registration is closed. Join before Round 1.'),403
  if d.execute('SELECT 1 FROM players WHERE name=?',(name,)).fetchone():return jsonify(error='Name already taken.'),409
  token=secrets.token_urlsafe(24);d.execute('INSERT INTO players VALUES(?,?,?)',(token,name,time.time()))
  return jsonify(token=token,name=name)
@app.get('/api/me')
def me():
 token=request.args.get('token','')
 with conn() as d:
  p=d.execute('SELECT name FROM players WHERE token=?',(token,)).fetchone()
  if not p:return jsonify(error='Invalid player session.'),404
  s=state(d);gs=[dict(g) for g in d.execute('SELECT chance,number FROM guesses WHERE token=? AND round=? ORDER BY chance',(token,s['round']))]
  return jsonify(name=p['name'],guesses=gs)
@app.post('/api/guess')
def guess():
 data=request.get_json(silent=True) or {};n=data.get('guess');token=str(data.get('token',''))
 if type(n)!=int or n<1 or n>100:return jsonify(error='Enter a whole number between 1 and 100.'),400
 with lock,conn() as d:
  s=state(d)
  if phase(s)!='playing':return jsonify(error='No active guessing window.'),403
  if not d.execute('SELECT 1 FROM players WHERE token=?',(token,)).fetchone():return jsonify(error='Not registered.'),403
  elapsed=time.time()-s['start'];chance=int(elapsed//10)+1
  if elapsed<0 or chance>5:return jsonify(error='Chance expired.'),403
  gs=d.execute('SELECT number FROM guesses WHERE token=? AND round=?',(token,s['round'])).fetchall()
  if any(g['number']==s['secret'] for g in gs):return jsonify(error='You already guessed correctly.'),403
  try:d.execute('INSERT INTO guesses VALUES(?,?,?,?)',(token,s['round'],chance,n))
  except sqlite3.IntegrityError:return jsonify(error='You already used this chance.'),409
  result=engine.check_guess(s['secret'],n)
  return jsonify(result='Correct!' if result==0 else 'Too low!' if result<0 else 'Too high!',chance=chance)
@app.post('/api/admin')
def admin():
 data=request.get_json(silent=True) or {}
 if not secrets.compare_digest(str(data.get('key','')),ADMIN_KEY):return jsonify(error='Wrong admin password.'),403
 action=data.get('action')
 with lock,conn() as d:
  s=state(d);p=phase(s)
  if action=='next':
   if s['round']>=4:return jsonify(error='All 4 rounds completed.'),400
   if p not in ('lobby','results'):return jsonify(error='Wait for the current round to finish.'),400
   rnd=s['round']+1;secret=secrets.randbelow(100)+1
   d.execute('INSERT INTO rounds VALUES(?,?)',(rnd,secret));d.execute('UPDATE event SET round=?,start=?,secret=?,status=? WHERE id=1',(rnd,time.time()+5,secret,'playing'))
  elif action=='finish':
   if s['round']!=4 or p!='results':return jsonify(error='Finish only after Round 4.'),400
   d.execute("UPDATE event SET status='finished' WHERE id=1")
  else:return jsonify(error='Unknown action.'),400
  return jsonify(ok=True)
if __name__=='__main__':app.run(host='0.0.0.0',port=int(os.getenv('PORT','5000')))
