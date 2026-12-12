import base64, tempfile, unittest
from pathlib import Path
from fastapi.testclient import TestClient
import main
class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.old=main.DB;main.DB=str(Path(self.tmp.name)/'test.db');self.c=TestClient(main.app);self.c.__enter__();self.c.headers.update(self.login('admin','DemoAdmin2026!'))
    def tearDown(self):
        self.c.__exit__(None,None,None);main.DB=self.old;self.tmp.cleanup()
    def login(self,user,pw):
        r=self.c.post('/api/login',json={'usuario':user,'clave':pw});self.assertEqual(r.status_code,200);return {'Authorization':'Bearer '+r.json()['token']}
    def create(self):
        r=self.c.post('/api/clientes',json={'nombre':'Cliente demo','documento':'DEMO-1'});self.assertEqual(r.status_code,201);cid=r.json()['id']
        r=self.c.post('/api/vehiculos',json={'placa':'abc123','cliente_id':cid,'marca':'Audi','modelo':'A6','vin':'WAUZZZ4G0EN000001'});self.assertEqual(r.status_code,201);vid=r.json()['id']
        r=self.c.post('/api/tecnicos',json={'nombre':'Técnico demo','especialidad':'Frenos'});self.assertEqual(r.status_code,201);tid=r.json()['id']
        r=self.c.post('/api/ordenes',json={'vehiculo_id':vid,'servicio':'Revisión de frenos','tecnico_id':tid});self.assertEqual(r.status_code,201);return r.json()['id'],vid,cid,tid
    def test_flujo_y_persistencia(self):
        oid,vid,cid,tid=self.create();self.assertEqual(self.c.get('/api/ordenes?placa=ABC').json()['total'],1)
        self.assertEqual(self.c.patch(f'/api/ordenes/{oid}',json={'estado':'Listo'}).status_code,200)
        main.init();r=self.c.get(f'/api/ordenes/{oid}').json();self.assertEqual(r['estado'],'Listo');self.assertEqual(len(r['historial']),2)
        self.assertEqual(self.c.get('/api/ordenes',params={'vehiculo_id':vid}).json()['total'],1)
        self.assertEqual(self.c.get('/api/resumen').json()['estados']['Listo'],1)
    def test_validacion(self):
        oid,vid,cid,tid=self.create();self.assertEqual(self.c.post('/api/ordenes',json={}).status_code,422)
        self.assertEqual(self.c.get('/api/ordenes/999').status_code,404)
        self.assertEqual(self.c.patch(f'/api/ordenes/{oid}',json={'estado':'Otro'}).status_code,422)
        self.assertEqual(self.c.post('/api/vehiculos',json={'placa':'ABC123','cliente_id':cid,'marca':'Audi','modelo':'A6'}).status_code,409)
        self.assertEqual(self.c.post('/api/ordenes',json={'vehiculo_id':999,'servicio':'Revisión'}).status_code,404)
    def test_permisos(self):
        oid,vid,cid,tid=self.create();h=self.login('tecnico','DemoTecnico2026!');self.assertEqual(self.c.post('/api/clientes',json={'nombre':'Otro'},headers=h).status_code,403)
        self.assertEqual(self.c.put(f'/api/ordenes/{oid}/detalle',json={'diagnostico':'Pastillas gastadas','tecnico_id':None},headers=h).status_code,200)
        self.assertEqual(self.c.get(f'/api/ordenes/{oid}').json()['tecnico_id'],tid)
        self.assertEqual(self.c.get('/api/reportes/ordenes.csv',headers=h).status_code,403)
        self.assertEqual(self.c.get('/api/resumen',headers={'Authorization':'Bearer invalido'}).status_code,401)
    def test_foto_y_reporte(self):
        oid,*_=self.create();png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jRZkAAAAASUVORK5CYII='
        r=self.c.post(f'/api/ordenes/{oid}/evidencias',json={'nombre':'demo.png','mime':'image/png','contenido':png});self.assertEqual(r.status_code,201)
        self.assertEqual(self.c.get('/api/evidencias/'+str(r.json()['id'])).content,base64.b64decode(png))
        self.assertEqual(self.c.post(f'/api/ordenes/{oid}/evidencias',json={'nombre':'mal.png','mime':'image/png','contenido':'YWJj'}).status_code,400)
        self.assertIn('ABC123',self.c.get('/api/reportes/ordenes.csv').text)
    def test_edicion_y_busqueda(self):
        oid,vid,cid,tid=self.create();self.assertEqual(self.c.put(f'/api/clientes/{cid}',json={'nombre':'Cliente actualizado'}).status_code,200)
        self.assertEqual(self.c.get('/api/vehiculos?q=WAUZZZ').json()[0]['id'],vid)
        self.assertEqual(self.c.get('/api/ordenes?limit=1').json()['total'],1)
        self.assertEqual(self.c.get('/docs').status_code,200);self.assertIn('/api/ordenes',self.c.get('/openapi.json').json()['paths'])
    def test_migracion(self):
        with main.db() as c:c.execute("INSERT INTO ordenes(placa,cliente,vehiculo,servicio,estado) VALUES ('OLD123','Cliente anterior','BMW X3','Frenos','Listo')")
        main.init();r=self.c.get('/api/ordenes?placa=OLD123').json()['items'][0];self.assertIsNotNone(r['vehiculo_id']);self.assertEqual(r['estado'],'Listo')
    def test_sesion(self):
        self.assertEqual(self.c.post('/api/login',json={'usuario':'admin','clave':'incorrecta'}).status_code,401)
        self.assertEqual(self.c.post('/api/logout').status_code,200);self.assertEqual(self.c.get('/api/me').status_code,401)
if __name__=='__main__':unittest.main(verbosity=2)
