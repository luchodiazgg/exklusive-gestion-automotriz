import os,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
with tempfile.TemporaryDirectory() as unused: pass
from main import app
import main
class ApiTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();main.DB=str(Path(self.tmp.name)/'test.db');self.c=TestClient(app)
    def tearDown(self): self.c.close();self.tmp.cleanup()
    def test_flujo(self):
        self.assertEqual(self.c.get('/api/ordenes').json(),[])
        r=self.c.post('/api/ordenes',json={'placa':'abc123','cliente':'Cliente demo','vehiculo':'Audi A4','servicio':'Revisión'});self.assertEqual(r.status_code,201);id=r.json()['id'];self.assertEqual(r.json()['placa'],'ABC123')
        self.assertEqual(len(self.c.get('/api/ordenes?placa=ABC').json()),1)
        self.assertEqual(self.c.get(f'/api/ordenes/{id}').status_code,200)
        self.assertEqual(self.c.patch(f'/api/ordenes/{id}',json={'estado':'Listo'}).json()['estado'],'Listo')
    def test_validacion(self):
        self.assertEqual(self.c.post('/api/ordenes',json={}).status_code,422)
        self.assertEqual(self.c.get('/api/ordenes/999').status_code,404)
        self.assertEqual(self.c.patch('/api/ordenes/999',json={'estado':'Listo'}).status_code,404)
        self.assertEqual(self.c.patch('/api/ordenes/1',json={'estado':'Otro'}).status_code,422)
    def test_openapi(self):
        self.assertIn('/api/ordenes',self.c.get('/openapi.json').json()['paths']);self.assertEqual(self.c.get('/docs').status_code,200)
if __name__=='__main__': unittest.main()
