# EXKLUSIVE | Gestión automotriz 2.0

Proyecto académico de Desarrollo de Aplicaciones Web — Luis Felipe Díaz Acosta.
Aplicación local React + React Router + Axios + Context API/useReducer + FastAPI + SQLite. Datos de demostración únicamente.

## Actualización desde 1.0 (Windows)
1. Detén Vite y FastAPI (Ctrl+C). Conserva una copia de la carpeta anterior, especialmente `backend/taller.db`. No borres esa base. Si quieres empezar limpio, usa una carpeta independiente.
2. Copia el contenido de esta carpeta `exklusive-app` sobre la carpeta `exklusive-app` de tu repositorio. Sustituye los archivos de código y README. El ZIP no contiene bases de datos ni dependencias instaladas. Si existe un `frontend/dist` antiguo, puedes eliminarlo (es salida de compilación, no datos).
3. Ejecuta `iniciar-exklusive.bat` con doble clic. Se abrirán dos ventanas. Requiere Python 3.10+ y Node 22 con npm ya instalados. La primera instalación puede requerir acceso a PyPI y npm.
4. Cuando ambas ventanas muestren servidores activos, abre http://127.0.0.1:5173. Swagger: http://127.0.0.1:8000/docs.

Alternativa manual: desde `backend`, `python -m venv .venv`, `.venv\Scripts\python.exe -m pip install -r requirements.txt`, `.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000`. En otra terminal desde `frontend`, `npm ci`, `npm run build`, `npm run dev`.

## Acceso de demostración (solo localhost)
| Usuario | Contraseña inicial | Rol |
|---|---|---|
| admin | DemoAdmin2026! | Gestión completa, técnicos, asignación y reportes |
| recepcion | DemoRecepcion2026! | Clientes, vehículos, órdenes, ingreso/entrega y fotos |
| tecnico | DemoTecnico2026! | Consulta, diagnóstico, estados y fotos |

Las contraseñas se almacenan con PBKDF2 y sal aleatoria; los tokens se almacenan como hashes con vencimiento de ocho horas. Los permisos de escritura se verifican en la API. Todos los roles pueden consultar los registros de demostración. No es un sistema listo para producción: no incluye recuperación de contraseña, limitación de intentos, HTTPS ni separación de expedientes por técnico. Las claves públicas de demo no deben usarse en producción. Para una BD nueva se pueden definir `EXKLUSIVE_ADMIN_PASSWORD`, `EXKLUSIVE_RECEPCION_PASSWORD`, `EXKLUSIVE_TECNICO_PASSWORD` antes del primer arranque; no cambian cuentas existentes.

## Flujo de demostración
1. Inicia sesión como admin.
2. En Clientes, registra `Cliente demo`, documento `DEMO-001` (no usar datos reales).
3. En Vehículos, vincula al cliente: placa `XYZ987`, Audi A6, año 2014, kilometraje 120000. VIN opcional.
4. En Técnicos registra `Técnico demo`, especialidad `Mecánica`.
5. En Nuevo ingreso selecciona vehículo, técnico y servicio `Mantenimiento preventivo`.
6. Abre la orden, actualiza diagnóstico y observaciones, cambia el estado y verifica el historial. Adjunta una fotografía de prueba que tengas permiso de usar (JPG, PNG o WebP, máximo 3 MB).
7. Busca por placa o VIN desde Vehículos, abre Historial. En Órdenes usa filtro por placa exacta o estado y paginación. En Reportes exporta CSV.
8. Reinicia FastAPI y comprueba que la información sigue disponible. Los datos y fotos se almacenan en SQLite. Para respaldo: desde backend, `.venv\Scripts\python.exe backup.py`.
9. Swagger: ejecuta POST /api/login con las credenciales demo, copia `token` y usa Authorize (sin añadir la palabra Bearer). Prueba GET /api/ordenes/999999 para 404 y POST /api/ordenes con `{}` para 422. Prueba una placa duplicada para 409 y un usuario técnico intentando crear cliente para 403.

## Pruebas y rendimiento
Desde `backend` ejecuta `.venv\Scripts\python.exe -m unittest -v test_api`. Las pruebas usan bases temporales y no modifican taller.db. Ejecuta `.venv\Scripts\python.exe benchmark.py` para comparar búsquedas exactas con y sin índice en 50.000 registros sintéticos. Ejecuta `.venv\Scripts\python.exe medir_api.py` mientras FastAPI esté activo para medir 50 solicitudes por ruta y obtener mediana y p95. Esta última prueba es de lectura, no carga concurrente. Los resultados incluidos en docs corresponden al entorno de preparación, no al computador del estudiante.

## Cambios técnicos y compatibilidad
- Tablas relacionadas: clientes, vehículos, técnicos, órdenes, historial, evidencias, usuarios y sesiones.
- Migración automática de órdenes v1 sin borrar sus datos. Los nombres y vehículos antiguos se conservan como texto histórico; la migración crea referencias iniciales y no reconstruye datos desconocidos como VIN, año ni fechas históricas. Las fechas faltantes se inicializan al migrar.
- Endpoints `/api/ordenes` v2 requieren autenticación y devuelven `{items,total}`. El alta requiere `vehiculo_id`. No se debe usar el frontend v1 con la API v2.
- Índices por placa, estado, vehículo e historial; la búsqueda exacta usa el índice de placa y el listado limita el tamaño de página. El benchmark compara solo búsquedas exactas SQL, no toda la aplicación.
- Validaciones de Pydantic, conflictos de unicidad 409, registros inexistentes 404, permisos 403 y sesiones inválidas 401.
- `docs/pruebas-v2.txt` y `docs/rendimiento-v2.json` contienen resultados reales. Los documentos antiguos de la actividad 4 se conservaron como antecedentes; no representan toda la versión 2.
- El frontend pasó verificación sintáctica JSX, pero la compilación Vite y el flujo de navegador de la versión 2 aún deben validarse en Windows. El entorno de preparación no pudo resolver el registro npm ni dispone de dependencias nativas Linux compatibles.

## Publicación de código en GitHub
Desde el repositorio raíz, `git status`, revisa los cambios, `git add exklusive-app`, `git diff --cached --stat`, `git commit -m "Exklusive v2: módulos, seguridad y rendimiento"`, `git push origin main`. Antes de subir, verifica que no se incluyan bases, respaldos, datos reales, tokens ni `.env`. Si alguna base de datos ya estaba versionada, `.gitignore` no la desversiona; revisa `git ls-files '*.db'` y retira los archivos privados del seguimiento. El workflow anterior de capturas debe adaptarse a la autenticación y a la API v2 antes de volver a ejecutarlo; no es requerido para la demostración local.
