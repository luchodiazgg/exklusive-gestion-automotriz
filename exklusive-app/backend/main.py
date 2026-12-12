import os, sqlite3, hashlib, secrets, hmac, base64, binascii, csv, io, time
from contextlib import contextmanager
from pathlib import Path
from typing import Literal
from fastapi import FastAPI, HTTPException, Depends, Header, Query, Response, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field, ConfigDict

app=FastAPI(title='Exklusive | API de taller',version='2.0.0')
DB=os.environ.get('EXKLUSIVE_DB',str(Path(__file__).with_name('taller.db')))
Estado=Literal['Recibido','Diagnóstico','En reparación','Listo','Entregado']
Role=Literal['admin','recepcion','tecnico']

def password_hash(password, salt=None):
    salt=salt or secrets.token_hex(16)
    return salt+':'+hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),310000).hex()

def verify(password, encoded):
    return hmac.compare_digest(password_hash(password,encoded.split(':')[0]),encoded)

@contextmanager
def db():
    c=sqlite3.connect(DB,timeout=10); c.row_factory=sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    try:
        with c: yield c
    finally: c.close()

def init():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS clientes(id INTEGER PRIMARY KEY,nombre TEXT NOT NULL,documento TEXT UNIQUE,telefono TEXT NOT NULL DEFAULT '',correo TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS vehiculos(id INTEGER PRIMARY KEY,placa TEXT UNIQUE NOT NULL,cliente_id INTEGER REFERENCES clientes(id),marca TEXT NOT NULL,modelo TEXT NOT NULL,anio INTEGER,kilometraje INTEGER DEFAULT 0,vin TEXT UNIQUE);
        CREATE TABLE IF NOT EXISTS tecnicos(id INTEGER PRIMARY KEY,nombre TEXT NOT NULL UNIQUE,especialidad TEXT NOT NULL DEFAULT '');
        CREATE TABLE IF NOT EXISTS ordenes(id INTEGER PRIMARY KEY,placa TEXT NOT NULL,cliente TEXT NOT NULL,vehiculo TEXT NOT NULL,servicio TEXT NOT NULL,estado TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS historial(id INTEGER PRIMARY KEY,orden_id INTEGER NOT NULL REFERENCES ordenes(id),estado TEXT NOT NULL,fecha TEXT DEFAULT CURRENT_TIMESTAMP,usuario TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS evidencias(id INTEGER PRIMARY KEY,orden_id INTEGER NOT NULL REFERENCES ordenes(id),nombre TEXT NOT NULL,mime TEXT NOT NULL,contenido BLOB NOT NULL,fecha TEXT DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS usuarios(id INTEGER PRIMARY KEY,usuario TEXT UNIQUE NOT NULL,clave TEXT NOT NULL,rol TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sesiones(token TEXT PRIMARY KEY,usuario_id INTEGER REFERENCES usuarios(id),vence REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS idx_orden_placa ON ordenes(placa);
        CREATE INDEX IF NOT EXISTS idx_orden_estado ON ordenes(estado);
        CREATE INDEX IF NOT EXISTS idx_historial_orden ON historial(orden_id);
        CREATE INDEX IF NOT EXISTS idx_evidencia_orden ON evidencias(orden_id);
        ''')
        cols={r['name'] for r in c.execute('PRAGMA table_info(ordenes)')}
        for name,kind in [('vehiculo_id','INTEGER REFERENCES vehiculos(id)'),('tecnico_id','INTEGER REFERENCES tecnicos(id)'),('diagnostico',"TEXT NOT NULL DEFAULT ''"),('observaciones',"TEXT NOT NULL DEFAULT ''"),('fecha','TEXT')]:
            if name not in cols:c.execute(f'ALTER TABLE ordenes ADD COLUMN {name} {kind}')
        c.execute("UPDATE ordenes SET fecha=CURRENT_TIMESTAMP WHERE fecha IS NULL")
        c.execute('CREATE INDEX IF NOT EXISTS idx_orden_vehiculo ON ordenes(vehiculo_id)')
        for r in c.execute('SELECT * FROM ordenes WHERE vehiculo_id IS NULL').fetchall():
            v=c.execute('SELECT id FROM vehiculos WHERE placa=?',(r['placa'],)).fetchone()
            if not v:
                cl=c.execute('INSERT INTO clientes(nombre) VALUES (?)',(r['cliente'],)).lastrowid
                v_id=c.execute('INSERT INTO vehiculos(placa,cliente_id,marca,modelo) VALUES (?,?,?,?)',(r['placa'],cl,r['vehiculo'], 'Sin especificar')).lastrowid
            else:v_id=v['id']
            c.execute('UPDATE ordenes SET vehiculo_id=? WHERE id=?',(v_id,r['id']))
            c.execute('INSERT INTO historial(orden_id,estado,usuario) VALUES (?,?,?)',(r['id'],r['estado'],'migración'))
        if not c.execute('SELECT 1 FROM usuarios LIMIT 1').fetchone():
            for user,role,pw in [('admin','admin',os.environ.get('EXKLUSIVE_ADMIN_PASSWORD','DemoAdmin2026!')),('recepcion','recepcion',os.environ.get('EXKLUSIVE_RECEPCION_PASSWORD','DemoRecepcion2026!')),('tecnico','tecnico',os.environ.get('EXKLUSIVE_TECNICO_PASSWORD','DemoTecnico2026!'))]:
                c.execute('INSERT INTO usuarios(usuario,clave,rol) VALUES (?,?,?)',(user,password_hash(pw),role))

@app.on_event('startup')
def startup():init()
@app.middleware('http')
async def timing(request:Request,call_next):
    start=time.perf_counter(); response=await call_next(request); response.headers['X-Response-Time-ms']=f'{(time.perf_counter()-start)*1000:.3f}';return response
@app.exception_handler(sqlite3.IntegrityError)
async def conflict(request,exc):return JSONResponse(status_code=409,content={'detail':'Registro duplicado o relación no válida.'})

class Login(BaseModel):
    usuario:str=Field(min_length=1,max_length=80)
    clave:str=Field(min_length=1,max_length=200)
@app.post('/api/login')
def login(data:Login):
    with db() as c:
        u=c.execute('SELECT * FROM usuarios WHERE usuario=?',(data.usuario,)).fetchone()
        if not u or not verify(data.clave,u['clave']):raise HTTPException(401,'Credenciales incorrectas')
        token=secrets.token_urlsafe(32); digest=hashlib.sha256(token.encode()).hexdigest()
        c.execute('DELETE FROM sesiones WHERE vence<=?',(time.time(),));c.execute('INSERT INTO sesiones VALUES (?,?,?)',(digest,u['id'],time.time()+28800))
        return {'token':token,'usuario':u['usuario'],'rol':u['rol']}
bearer=HTTPBearer(auto_error=False)
def auth(credentials:HTTPAuthorizationCredentials|None=Depends(bearer)):
    if not credentials:raise HTTPException(401,'Inicie sesión')
    token=hashlib.sha256(credentials.credentials.encode()).hexdigest()
    with db() as c:
        u=c.execute('SELECT u.id,u.usuario,u.rol FROM usuarios u JOIN sesiones s ON s.usuario_id=u.id WHERE s.token=? AND s.vence>?',(token,time.time())).fetchone()
        if not u:raise HTTPException(401,'Sesión inválida o vencida')
        return dict(u)
def roles(*allowed):
    def check(u=Depends(auth)):
        if u['rol'] not in allowed:raise HTTPException(403,'No tiene permisos para esta acción')
        return u
    return check
write=roles('admin','recepcion'); technical=roles('admin','tecnico'); admin=roles('admin')
@app.post('/api/logout')
def logout(authorization:str=Header(default=''),u=Depends(auth)):
    with db() as c:c.execute('DELETE FROM sesiones WHERE token=?',(hashlib.sha256(authorization[7:].encode()).hexdigest(),))
    return {'ok':True}
@app.get('/api/me')
def me(u=Depends(auth)):return u

class Cliente(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    nombre:str=Field(min_length=2,max_length=100)
    documento:str|None=Field(default=None,max_length=30)
    telefono:str=Field(default='',max_length=30)
    correo:str=Field(default='',max_length=120)
class Vehiculo(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    placa:str=Field(min_length=5,max_length=8,pattern=r'^[A-Za-z0-9]+$')
    cliente_id:int
    marca:str=Field(min_length=1,max_length=50)
    modelo:str=Field(min_length=1,max_length=60)
    anio:int|None=Field(default=None,ge=1900,le=2100)
    kilometraje:int=Field(default=0,ge=0,le=10000000)
    vin:str|None=Field(default=None,pattern=r'^[A-HJ-NPR-Za-hj-npr-z0-9]{17}$')
class Tecnico(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    nombre:str=Field(min_length=2,max_length=100)
    especialidad:str=Field(default='',max_length=100)
class Orden(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    vehiculo_id:int
    servicio:str=Field(min_length=3,max_length=200)
    tecnico_id:int|None=None
    diagnostico:str=Field(default='',max_length=2000)
    observaciones:str=Field(default='',max_length=2000)
class Cambio(BaseModel):
    estado:Estado
class Detalle(BaseModel):
    tecnico_id:int|None=None
    diagnostico:str=Field(default='',max_length=2000)
    observaciones:str=Field(default='',max_length=2000)
class Foto(BaseModel):
    nombre:str=Field(min_length=1,max_length=120)
    mime:Literal['image/jpeg','image/png','image/webp']
    contenido:str=Field(max_length=4200000)

def one(c,table,id):
    row=c.execute(f'SELECT * FROM {table} WHERE id=?',(id,)).fetchone()
    if not row:raise HTTPException(404,'Registro no encontrado')
    return dict(row)
def list_rows(table):
    with db() as c:return [dict(r) for r in c.execute(f'SELECT * FROM {table} ORDER BY id DESC')]
def save(table,data,id=None):
    with db() as c:
        keys=list(data); vals=list(data.values())
        if id is None:id=c.execute(f'INSERT INTO {table} ({",".join(keys)}) VALUES ({",".join("?" for _ in keys)})',vals).lastrowid
        else:
            one(c,table,id);c.execute(f'UPDATE {table} SET '+','.join(k+'=?' for k in keys)+' WHERE id=?',vals+[id])
        return one(c,table,id)
@app.get('/api/clientes')
def clientes(u=Depends(auth)):return list_rows('clientes')
@app.post('/api/clientes',status_code=201)
def crear_cliente(x:Cliente,u=Depends(write)):return save('clientes',{**x.model_dump(),'documento':x.documento or None})
@app.put('/api/clientes/{id}')
def editar_cliente(id:int,x:Cliente,u=Depends(write)):return save('clientes',{**x.model_dump(),'documento':x.documento or None},id)
@app.get('/api/vehiculos')
def vehiculos(q:str='',u=Depends(auth)):
    with db() as c:return [dict(r) for r in c.execute('SELECT v.*, c.nombre cliente FROM vehiculos v LEFT JOIN clientes c ON c.id=v.cliente_id WHERE v.placa LIKE ? OR v.vin LIKE ? ORDER BY v.id DESC',('%'+q.upper()+'%','%'+q.upper()+'%'))]
@app.post('/api/vehiculos',status_code=201)
def crear_vehiculo(x:Vehiculo,u=Depends(write)):return save('vehiculos',{**x.model_dump(),'placa':x.placa.upper(),'vin':x.vin.upper() if x.vin else None})
@app.put('/api/vehiculos/{id}')
def editar_vehiculo(id:int,x:Vehiculo,u=Depends(write)):return save('vehiculos',{**x.model_dump(),'placa':x.placa.upper(),'vin':x.vin.upper() if x.vin else None},id)
@app.get('/api/tecnicos')
def tecnicos(u=Depends(auth)):return list_rows('tecnicos')
@app.post('/api/tecnicos',status_code=201)
def crear_tecnico(x:Tecnico,u=Depends(admin)):return save('tecnicos',x.model_dump())
@app.put('/api/tecnicos/{id}')
def editar_tecnico(id:int,x:Tecnico,u=Depends(admin)):return save('tecnicos',x.model_dump(),id)
@app.get('/api/ordenes')
def listar(placa:str='',exacta:bool=False,estado:Estado|None=None,vehiculo_id:int|None=None,limit:int=Query(50,ge=1,le=200),offset:int=Query(0,ge=0),u=Depends(auth)):
    filters=[]; args=[]
    if placa:
        filters.append('o.placa=?' if exacta else 'o.placa LIKE ?');args.append(placa.upper() if exacta else placa.upper()+'%')
    if estado:filters.append('o.estado=?');args.append(estado)
    if vehiculo_id:filters.append('o.vehiculo_id=?');args.append(vehiculo_id)
    where=' WHERE '+' AND '.join(filters) if filters else ''
    with db() as c:
        total=c.execute('SELECT COUNT(*) FROM ordenes o'+where,args).fetchone()[0]
        rows=c.execute('SELECT o.*,t.nombre tecnico FROM ordenes o LEFT JOIN tecnicos t ON o.tecnico_id=t.id'+where+' ORDER BY o.id DESC LIMIT ? OFFSET ?',args+[limit,offset]).fetchall()
        return {'items':[dict(r) for r in rows],'total':total}
@app.post('/api/ordenes',status_code=201)
def crear(x:Orden,u=Depends(write)):
    with db() as c:
        v=one(c,'vehiculos',x.vehiculo_id); cl=one(c,'clientes',v['cliente_id'])
        if x.tecnico_id:one(c,'tecnicos',x.tecnico_id)
        id=c.execute('INSERT INTO ordenes(placa,cliente,vehiculo,servicio,estado,vehiculo_id,tecnico_id,diagnostico,observaciones,fecha) VALUES (?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP)',(v['placa'],cl['nombre'],(v['marca']+' '+v['modelo']).strip(),x.servicio,'Recibido',x.vehiculo_id,x.tecnico_id,x.diagnostico,x.observaciones)).lastrowid
        c.execute('INSERT INTO historial(orden_id,estado,usuario) VALUES (?,?,?)',(id,'Recibido',u['usuario']));return one(c,'ordenes',id)
@app.get('/api/ordenes/{id}')
def consultar(id:int,u=Depends(auth)):
    with db() as c:
        r=one(c,'ordenes',id);r['historial']=[dict(x) for x in c.execute('SELECT * FROM historial WHERE orden_id=? ORDER BY id DESC',(id,))];r['evidencias']=[dict(x) for x in c.execute('SELECT id,nombre,mime,fecha FROM evidencias WHERE orden_id=? ORDER BY id DESC',(id,))];return r
@app.patch('/api/ordenes/{id}')
def actualizar(id:int,x:Cambio,u=Depends(roles('admin','tecnico','recepcion'))):
    if u['rol']=='recepcion' and x.estado not in ('Recibido','Entregado'):raise HTTPException(403,'Recepción solo registra ingresos o entregas')
    with db() as c:
        old=one(c,'ordenes',id)
        if old['estado']!=x.estado:
            c.execute('UPDATE ordenes SET estado=? WHERE id=?',(x.estado,id));c.execute('INSERT INTO historial(orden_id,estado,usuario) VALUES (?,?,?)',(id,x.estado,u['usuario']))
        return one(c,'ordenes',id)
@app.put('/api/ordenes/{id}/detalle')
def detalle(id:int,x:Detalle,u=Depends(technical)):
    if u['rol']=='tecnico':
        with db() as c:x.tecnico_id=one(c,'ordenes',id)['tecnico_id']
    return save('ordenes',x.model_dump(),id)
@app.post('/api/ordenes/{id}/evidencias',status_code=201)
def foto(id:int,x:Foto,u=Depends(auth)):
    try:b=base64.b64decode(x.contenido,validate=True)
    except (ValueError,binascii.Error):raise HTTPException(400,'Imagen inválida')
    valid={'image/jpeg':b.startswith(b'\xff\xd8\xff'),'image/png':b.startswith(b'\x89PNG\r\n\x1a\n'),'image/webp':b[:4]==b'RIFF' and b[8:12]==b'WEBP'}
    if not valid[x.mime] or len(b)>3*1024*1024:raise HTTPException(400,'Formato inválido o imagen mayor de 3 MB')
    with db() as c:
        one(c,'ordenes',id);eid=c.execute('INSERT INTO evidencias(orden_id,nombre,mime,contenido) VALUES (?,?,?,?)',(id,x.nombre,x.mime,b)).lastrowid;return {'id':eid,'nombre':x.nombre}
@app.get('/api/evidencias/{id}')
def ver_foto(id:int,u=Depends(auth)):
    with db() as c:r=one(c,'evidencias',id);return Response(r['contenido'],media_type=r['mime'],headers={'X-Content-Type-Options':'nosniff'})
@app.get('/api/resumen')
def resumen(u=Depends(auth)):
    with db() as c:
        estados={r['estado']:r['n'] for r in c.execute('SELECT estado,count(*) n FROM ordenes GROUP BY estado')}
        return {'total':sum(estados.values()),'estados':estados,'clientes':c.execute('SELECT count(*) FROM clientes').fetchone()[0],'vehiculos':c.execute('SELECT count(*) FROM vehiculos').fetchone()[0],'recientes':[dict(r) for r in c.execute('SELECT * FROM ordenes ORDER BY id DESC LIMIT 5')]}
@app.get('/api/reportes/ordenes.csv')
def reporte(u=Depends(admin)):
    output=io.StringIO();w=csv.writer(output);w.writerow(['Orden','Placa','Cliente','Vehículo','Servicio','Estado','Fecha'])
    def safe(x):return "'"+x if isinstance(x,str) and x.startswith(('=','+','-','@','\t','\r')) else x
    with db() as c:
        for r in c.execute('SELECT id,placa,cliente,vehiculo,servicio,estado,fecha FROM ordenes ORDER BY id DESC'):w.writerow([safe(x) for x in r])
    return Response('\ufeff'+output.getvalue(),media_type='text/csv',headers={'Content-Disposition':'attachment; filename=ordenes.csv'})
dist=Path(__file__).resolve().parents[1]/'frontend'/'dist'
if dist.is_dir():app.mount('/',StaticFiles(directory=dist,html=True),name='frontend')
