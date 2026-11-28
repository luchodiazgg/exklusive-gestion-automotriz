# Exklusive SAS – Actividad 4
Prototipo académico local de órdenes de servicio. No usar datos reales: no implementa autenticación ni autorización. Los datos de cliente y vehículo se almacenan en cada orden; los módulos independientes de clientes, VIN, historial completo y fotografías quedan para una siguiente etapa.

## Ejecutar en Windows
En una terminal, desde la carpeta del proyecto:
```powershell
cd backend
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m uvicorn main:app --host 127.0.0.1 --port 8000
```
En otra terminal:
```powershell
cd frontend
npm install
npm run dev
```
Abrir http://localhost:5173 y http://127.0.0.1:8000/docs (Swagger usa recursos CDN). Registrar una orden de ejemplo. La base SQLite se crea automáticamente.

## Pruebas y compilación
Desde backend: `.venv\Scripts\python -m unittest -v test_api`.
Desde frontend: `npm run build`. Reiniciar Uvicorn después de compilar; abrir http://127.0.0.1:8000 para servir la interfaz compilada. HashRouter evita problemas de rutas al recargar. Para producción faltan autenticación, autorización, HTTPS, protección de datos, auditoría y pruebas de integración.

## GitHub
Crear un repositorio vacío (preferiblemente privado), desde la raíz ejecutar `git init`, `git add .`, `git commit -m "Actividad 4 Exklusive"`, `git branch -M main`, `git remote add origin URL_DEL_REPOSITORIO`, `git push -u origin main`. La URL debe reemplazarse por la real. El Word está en docs/. No se publicó automáticamente.
