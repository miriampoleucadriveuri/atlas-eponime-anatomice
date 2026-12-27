import os,json,sqlite3,secrets,datetime
from functools import wraps
from pathlib import Path
from flask import Flask,request,jsonify,session,render_template,send_from_directory
from werkzeug.security import generate_password_hash,check_password_hash
from werkzeug.utils import secure_filename

BASE=Path(__file__).resolve().parent
DB=Path(os.environ.get('DB_PATH',str(BASE/'atlas.db')))
UPLOAD=Path(os.environ.get('UPLOAD_DIR',str(BASE/'uploads')))
UPLOAD.mkdir(parents=True,exist_ok=True);DB.parent.mkdir(parents=True,exist_ok=True)
app=Flask(__name__);app.secret_key=os.environ.get('SECRET_KEY',secrets.token_hex(32));app.config.update(MAX_CONTENT_LENGTH=6*1024*1024,SESSION_COOKIE_HTTPONLY=True,SESSION_COOKIE_SAMESITE='Lax',SESSION_COOKIE_SECURE=os.environ.get('HTTPS','0')=='1')
def conn():
 c=sqlite3.connect(DB);c.row_factory=sqlite3.Row;c.execute('PRAGMA foreign_keys=ON');return c
def init():
 with conn() as c:
  c.executescript('''CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,name TEXT NOT NULL,role TEXT NOT NULL DEFAULT 'reader',password_hash TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE IF NOT EXISTS entries(id INTEGER PRIMARY KEY AUTOINCREMENT,title TEXT NOT NULL,person TEXT DEFAULT '',modern TEXT DEFAULT '',category TEXT DEFAULT '',description TEXT DEFAULT '',source TEXT DEFAULT '',page TEXT DEFAULT '',excerpt TEXT DEFAULT '',status TEXT DEFAULT 'De verificat',image TEXT DEFAULT '',updated_by TEXT,updated TEXT DEFAULT CURRENT_TIMESTAMP);CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY AUTOINCREMENT,user_id TEXT,name TEXT,action TEXT,entry_id INTEGER,details TEXT,at TEXT DEFAULT CURRENT_TIMESTAMP);''')
  if c.execute('SELECT COUNT(*) FROM entries').fetchone()[0]==0:
   for e in json.loads((BASE/'seed.json').read_text()):
    c.execute('INSERT INTO entries(title,person,modern,category,description,source,page,excerpt,status) VALUES(?,?,?,?,?,?,?,?,?)',tuple(str(e.get(k,'') or '') for k in ['title','person','modern','category','description','source','page','excerpt','status']))
init()
def user():
 uid=session.get('uid')
 if not uid:return None
 with conn() as c:return c.execute('SELECT id,name,role FROM users WHERE id=?',(uid,)).fetchone()
def log(c,u,action,eid=None,details=''):
 c.execute('INSERT INTO activity(user_id,name,action,entry_id,details) VALUES(?,?,?,?,?)',(u['id'],u['name'],action,eid,details[:1000]))
def json_user(u):return dict(u) if u else None
def require(role):
 def dec(fn):
  @wraps(fn)
  def wrapper(*a,**kw):
   u=user()
   if not u or (role=='editor' and u['role'] not in ('editor','admin')) or (role=='admin' and u['role']!='admin'):return jsonify(error='Nu ai permisiunea necesară.'),403
   return fn(*a,**kw)
  return wrapper
 return dec
@app.get('/')
def home():return render_template('index.html')
@app.get('/api/me')
def me():
 with conn() as c:setup=c.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0]==0
 return jsonify(user=json_user(user()),setup=setup)
@app.post('/api/setup')
def setup():
 d=request.get_json(silent=True) or {};name=str(d.get('name','')).strip();pw=str(d.get('password',''));token=str(d.get('token',''))
 if len(name)<2 or len(pw)<10 or token!=os.environ.get('ADMIN_SETUP_TOKEN','') or not os.environ.get('ADMIN_SETUP_TOKEN'):return jsonify(error='Nume, parolă de minimum 10 caractere și codul de instalare sunt obligatorii.'),400
 with conn() as c:
  if c.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():return jsonify(error='Administratorul există deja.'),409
  uid=secrets.token_urlsafe(24);c.execute('INSERT INTO users(id,name,role,password_hash) VALUES(?,?,?,?)',(uid,name,'admin',generate_password_hash(pw)));session['uid']=uid
 return jsonify(ok=True)
@app.post('/api/login')
def login():
 d=request.get_json(silent=True) or {}
 with conn() as c:admins=c.execute("SELECT * FROM users WHERE role='admin'").fetchall()
 for a in admins:
  if a['name'].casefold()==str(d.get('name','')).strip().casefold() and check_password_hash(a['password_hash'],str(d.get('password',''))):session.clear();session['uid']=a['id'];return jsonify(ok=True)
 return jsonify(error='Nume sau parolă incorectă.'),401
@app.post('/api/join')
def join():
 name=str((request.get_json(silent=True) or {}).get('name','')).strip()
 if len(name)<2 or len(name)>70:return jsonify(error='Introdu numele (2-70 caractere).'),400
 uid=secrets.token_urlsafe(24)
 with conn() as c:c.execute('INSERT INTO users(id,name) VALUES(?,?)',(uid,name))
 session.clear();session['uid']=uid;return jsonify(ok=True)
@app.post('/api/logout')
def logout():session.clear();return jsonify(ok=True)
@app.get('/api/entries')
def entries():
 with conn() as c:return jsonify([dict(x) for x in c.execute('SELECT * FROM entries ORDER BY id DESC')])
FIELDS=['title','person','modern','category','description','source','page','excerpt','status']
@app.post('/api/entries')
@require('editor')
def create():
 d=request.get_json(silent=True) or {};u=user();title=str(d.get('title','')).strip()
 if not 2<=len(title)<=200:return jsonify(error='Titlul trebuie să aibă 2-200 caractere.'),400
 vals=[str(d.get(k,'') or '')[:3000] for k in FIELDS];vals[0]=title
 with conn() as c:
  cur=c.execute('INSERT INTO entries('+','.join(FIELDS)+',updated_by) VALUES('+','.join(['?']*10)+')',(*vals,u['name']));log(c,u,'adăugat',cur.lastrowid,title)
 return jsonify(id=cur.lastrowid)
@app.put('/api/entries/<int:eid>')
@require('editor')
def update(eid):
 d=request.get_json(silent=True) or {};u=user();title=str(d.get('title','')).strip()
 if not 2<=len(title)<=200:return jsonify(error='Titlu invalid.'),400
 vals=[str(d.get(k,'') or '')[:3000] for k in FIELDS];vals[0]=title
 with conn() as c:
  old=c.execute('SELECT * FROM entries WHERE id=?',(eid,)).fetchone()
  if not old:return jsonify(error='Nu există.'),404
  c.execute('UPDATE entries SET '+','.join(k+'=?' for k in FIELDS)+',updated_by=?,updated=CURRENT_TIMESTAMP WHERE id=?',(*vals,u['name'],eid));log(c,u,'modificat',eid,json.dumps({k:[old[k],vals[i]] for i,k in enumerate(FIELDS) if old[k]!=vals[i]},ensure_ascii=False))
 return jsonify(ok=True)
@app.delete('/api/entries/<int:eid>')
@require('admin')
def delete(eid):
 u=user()
 with conn() as c:c.execute('DELETE FROM entries WHERE id=?',(eid,));log(c,u,'șters',eid)
 return jsonify(ok=True)
@app.post('/api/entries/<int:eid>/image')
@require('editor')
def image(eid):
 f=request.files.get('image');u=user()
 if not f or f.mimetype not in ('image/png','image/jpeg','image/webp'):return jsonify(error='Acceptăm doar PNG, JPG sau WebP.'),400
 import PIL.Image
 from io import BytesIO
 try:
  im=PIL.Image.open(BytesIO(f.read()));im.verify();f.seek(0);im=PIL.Image.open(BytesIO(f.read()));im.thumbnail((1400,1400));im=im.convert('RGB');name=secrets.token_hex(16)+'.jpg';im.save(UPLOAD/name,'JPEG',quality=80)
 except Exception:return jsonify(error='Imagine invalidă.'),400
 with conn() as c:
  old=c.execute('SELECT image FROM entries WHERE id=?',(eid,)).fetchone()
  if not old:return jsonify(error='Fișă inexistentă.'),404
  c.execute('UPDATE entries SET image=?,updated_by=?,updated=CURRENT_TIMESTAMP WHERE id=?',(name,u['name'],eid));log(c,u,'imagine adăugată',eid)
 return jsonify(image='/images/'+name)
@app.get('/images/<path:name>')
def images(name):return send_from_directory(UPLOAD,name)
@app.get('/api/users')
@require('admin')
def users():
 with conn() as c:return jsonify([dict(x) for x in c.execute('SELECT id,name,role,created FROM users ORDER BY created DESC')])
@app.put('/api/users/<uid>/role')
@require('admin')
def role(uid):
 r=(request.get_json(silent=True) or {}).get('role');u=user()
 if r not in ('reader','editor') or uid==u['id']:return jsonify(error='Rol invalid.'),400
 with conn() as c:
  target=c.execute('SELECT name,role FROM users WHERE id=?',(uid,)).fetchone()
  if not target or target['role']=='admin':return jsonify(error='Profil invalid.'),404
  c.execute('UPDATE users SET role=? WHERE id=?',(r,uid));log(c,u,'permisiune schimbată',None,target['name']+' → '+r)
 return jsonify(ok=True)
@app.get('/api/activity')
@require('admin')
def activity():
 with conn() as c:return jsonify([dict(x) for x in c.execute('SELECT * FROM activity ORDER BY id DESC LIMIT 300')])
@app.get('/api/export')
@require('admin')
def export():
 with conn() as c:return jsonify([dict(x) for x in c.execute('SELECT * FROM entries')])
if __name__=='__main__':app.run(debug=False,port=int(os.environ.get('PORT','8000')))
