import os, sqlite3
from contextlib import closing
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles
from pathlib import Path

app=FastAPI(title='Exklusive | API de taller',version='1.0.0')
DB=os.environ.get('EXKLUSIVE_DB',str(Path(__file__).with_name('taller.db')))
Estado=Literal['Recibido','Diagnóstico','En reparación','Listo','Entregado']
class Orden(BaseModel):
    placa:str=Field(min_length=5,max_length=8,pattern=r'^[A-Za-z0-9]+$')
    cliente:str=Field(min_length=2,max_length=80)
    vehiculo:str=Field(min_length=2,max_length=80)
    servicio:str=Field(min_length=3,max_length=200)
    estado:Estado='Recibido'
class Cambio(BaseModel):
    estado:Estado

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    c.execute('CREATE TABLE IF NOT EXISTS ordenes (id INTEGER PRIMARY KEY, placa TEXT NOT NULL, cliente TEXT NOT NULL, vehiculo TEXT NOT NULL, servicio TEXT NOT NULL, estado TEXT NOT NULL)')
    return c
@app.get('/api/ordenes')
def listar(placa:str=''):
    with closing(db()) as c:
        return [dict(r) for r in c.execute('SELECT * FROM ordenes WHERE placa LIKE ? ORDER BY id DESC',('%'+placa.upper()+'%',))]
@app.post('/api/ordenes',status_code=201)
def crear(o:Orden):
    with closing(db()) as c, c:
        cur=c.execute('INSERT INTO ordenes (placa,cliente,vehiculo,servicio,estado) VALUES (?,?,?,?,?)',(o.placa.upper(),o.cliente,o.vehiculo,o.servicio,o.estado))
        return dict(c.execute('SELECT * FROM ordenes WHERE id=?',(cur.lastrowid,)).fetchone())
@app.get('/api/ordenes/{id}')
def consultar(id:int):
    with closing(db()) as c:
        r=c.execute('SELECT * FROM ordenes WHERE id=?',(id,)).fetchone()
        if not r: raise HTTPException(404,'Orden no encontrada')
        return dict(r)
@app.patch('/api/ordenes/{id}')
def actualizar(id:int,cambio:Cambio):
    with closing(db()) as c,c:
        cur=c.execute('UPDATE ordenes SET estado=? WHERE id=?',(cambio.estado,id))
        if not cur.rowcount: raise HTTPException(404,'Orden no encontrada')
    return consultar(id)
# Publicar únicamente en entorno local de demostración.
dist=Path(__file__).resolve().parents[1]/'frontend'/'dist'
if dist.exists(): app.mount('/',StaticFiles(directory=dist,html=True),name='frontend')
