# AuditAI Performance con Locust

Suite de rendimiento no destructiva para AuditAI. Ejecuta un flujo API con Locust:

1. Login con auditor.
2. Listado de auditorias.
3. Detalle de una auditoria incidente.
4. Preview de exportacion.

## Requisitos

- Python 3.12 o superior.
- Frontend/backend locales levantados igual que en Selenium.

## Instalacion

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

## Ejecucion

```powershell
.\.venv\Scripts\python.exe .\run_performance.py
```

Puedes ajustar carga sin editar archivos:

```powershell
.\.venv\Scripts\python.exe .\run_performance.py --users 10 --spawn-rate 2 --run-time 1m
```

Los resultados quedan en `reports/<timestamp>/`.
