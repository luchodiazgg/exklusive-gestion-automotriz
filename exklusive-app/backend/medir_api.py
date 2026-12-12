"""Mide la API local en ejecución. Solo realiza consultas autenticadas."""
import json, time, statistics, getpass, urllib.request
BASE='http://127.0.0.1:8000/api'
def call(path,token=None,data=None):
    headers={'Content-Type':'application/json'}
    if token:headers['Authorization']='Bearer '+token
    with urllib.request.urlopen(urllib.request.Request(BASE+path,headers=headers,data=json.dumps(data).encode() if data is not None else None),timeout=15) as response:
        return json.load(response),response.headers.get('X-Response-Time-ms')
user=input('Usuario [admin]: ').strip() or 'admin';token=call('/login',data={'usuario':user,'clave':getpass.getpass('Contraseña: ')})[0]['token']
try:
    results=[]
    for path in ['/resumen','/ordenes?limit=20','/ordenes?placa=ABC123&exacta=true&limit=20']:
        for _ in range(5):call(path,token)
        samples=[];server=[]
        for _ in range(50):
            start=time.perf_counter();_,ms=call(path,token);samples.append((time.perf_counter()-start)*1000)
            if ms is not None:server.append(float(ms))
        results.append({'ruta':path,'solicitudes':50,'mediana_http_ms':round(statistics.median(samples),3),'p95_http_ms':round(sorted(samples)[47],3),'mediana_servidor_ms':round(statistics.median(server),3) if server else None})
    print(json.dumps(results,ensure_ascii=False,indent=2))
finally:call('/logout',token,{})
