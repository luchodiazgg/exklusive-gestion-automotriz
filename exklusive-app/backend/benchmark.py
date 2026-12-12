"""Comparación reproducible sobre una BD temporal, nunca sobre datos del taller."""
import sqlite3, tempfile, time, statistics, json
from pathlib import Path

def main():
    with tempfile.TemporaryDirectory() as tmp:
        c=sqlite3.connect(Path(tmp)/'benchmark.db');c.execute('CREATE TABLE ordenes(id INTEGER PRIMARY KEY, placa TEXT, estado TEXT)');c.executemany('INSERT INTO ordenes(placa,estado) VALUES (?,?)',((f'DEM{i:06d}','Recibido') for i in range(50000)));c.commit()
        q='SELECT * FROM ordenes WHERE placa=?';p=('DEM045000',)
        def measure():
            plan=c.execute('EXPLAIN QUERY PLAN '+q,p).fetchall();samples=[]
            for _ in range(10):c.execute(q,p).fetchall()
            for _ in range(200):
                start=time.perf_counter_ns();assert len(c.execute(q,p).fetchall())==1;samples.append((time.perf_counter_ns()-start)/1e6)
            return {'mediana_ms':round(statistics.median(samples),5),'p95_ms':round(sorted(samples)[189],5),'plan':[x[-1] for x in plan]}
        before=measure();c.execute('CREATE INDEX idx_orden_placa ON ordenes(placa)');after=measure();c.close()
        result={'filas_sinteticas':50000,'repeticiones_por_escenario':200,'sin_indice':before,'con_indice':after,'nota':'Consulta SQLite por placa exacta; no mide red ni interfaz. Los resultados dependen del equipo.'};print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
