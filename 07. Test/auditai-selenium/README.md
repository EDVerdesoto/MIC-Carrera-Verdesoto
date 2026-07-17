# AuditAI Selenium E2E

Suite end to end para AuditAI con Python, Selenium WebDriver, pytest, pytest-html, python-dotenv y openpyxl.

## Proyecto inspeccionado

- Frontend: React + Vite en `04. Client/AuditAIClient`.
- Comando frontend: `npm.cmd run dev`.
- URL frontend: `http://localhost:5173`.
- Backend: FastAPI en `03. Server/AuditAIServer`.
- Comando backend: `python -m uvicorn app.main:app --reload`.
- Proxy Vite: `/api` hacia `http://127.0.0.1:8000`.
- Rutas frontend reales:
  - `/login`
  - `/`
  - `/auditor/execute`
  - `/admin/users`
  - `/admin/assign`
- Autenticacion: el frontend guarda `auth_token` y `auth_user` en `localStorage`; el backend valida JWT de Supabase.
- Servicios requeridos: base de datos configurada por `DATABASE_URL`, Supabase Auth, Gritsee para video y API local FastAPI.

## Estructura

```text
auditai-selenium/
  config/settings.py
  pages/base_page.py
  pages/locators.py
  pages/login_page.py
  pages/dashboard_page.py
  pages/review_page.py
  pages/manual_audit_page.py
  pages/admin_page.py
  tests/test_cp01_login_access.py
  tests/test_cp02_daily_samples.py
  tests/test_cp03_incident.py
  tests/test_cp04_no_video.py
  tests/test_cp05_filters.py
  tests/test_cp06_video.py
  tests/test_cp07_review.py
  tests/test_cp08_correction.py
  tests/test_cp09_export.py
  tests/test_cp10_manual_audit.py
  utils/downloads.py
  utils/evidence.py
  reports/
  downloads/
  conftest.py
  pytest.ini
  requirements.txt
  .env.example
```

## Preparacion

```powershell
cd "C:\Users\Soto\Videos\MIC-Carrera-Verdesoto\07. Test\auditai-selenium"
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Edita `.env` con credenciales y datos deterministas. El archivo `.env` no se versiona.

## Levantar AuditAI

Backend:

```powershell
cd "C:\Users\Soto\Videos\MIC-Carrera-Verdesoto\03. Server\AuditAIServer"
python -m uvicorn app.main:app --reload
```

Frontend:

```powershell
cd "C:\Users\Soto\Videos\MIC-Carrera-Verdesoto\04. Client\AuditAIClient"
npm.cmd install
npm.cmd run dev
```

## Ejecutar pruebas

Toda la suite:

```powershell
cd "C:\Users\Soto\Videos\MIC-Carrera-Verdesoto\07. Test\auditai-selenium"
.\.venv\Scripts\python.exe -m pytest
```

Un CP especifico:

```powershell
.\.venv\Scripts\python.exe -m pytest -m cp01
.\.venv\Scripts\python.exe -m pytest -m cp05
.\.venv\Scripts\python.exe -m pytest -m "cp01 or cp03"
```

Modo headless:

```env
HEADLESS=true
```

Reporte HTML:

```text
reports/reporte_e2e.html
```

Capturas de fallos:

```text
reports/screenshots/
```

Descargas controladas:

```text
downloads/
```

## Datos de prueba requeridos

Configura estos valores para que CP02-CP10 no dependan de estado aleatorio:

- `TEST_DATE`: dia con seis reportes.
- `TEST_LOCATION`: sucursal, por defecto `New Hope JM TD`.
- `TEST_WEEK_START` y `TEST_WEEK_END`: rango semanal exportable/filtrable.
- `TEST_INCIDENT_INSPECTION_ID`: reporte `INCIDENT`.
- `TEST_INCIDENT_FAIL_INGREDIENT`: ingrediente `FAIL` del incidente.
- `TEST_NO_VIDEO_INSPECTION_ID`: reporte `NO_VIDEO`.
- `TEST_REVIEW_INSPECTION_ID`: reporte pendiente para marcar como revisado.
- `TEST_CORRECTION_INSPECTION_ID`: reporte para corregir falso positivo.
- `TEST_VIDEO_INSPECTION_ID` y `TEST_VIDEO_EXPECTED_SECOND`: video con segundo conocido.
- `TEST_AUDIT_TYPE`, `TEST_MANUAL_DATE`, `TEST_MANUAL_HOUR`: franja disponible para ejecucion manual.

La preparacion puede hacerse con fixtures de base de datos, datos de un entorno de pruebas o llamadas controladas a los endpoints existentes. La suite no elige arbitrariamente el primer registro para casos destructivos.

## data-testid agregados

- Login: `login-page`, `login-email`, `login-password`, `login-submit`, `login-error-message`.
- Layout: `page-title`, `nav-dashboard`, `nav-usuarios`, `nav-auditorias`, `logout-button`.
- Dashboard: `dashboard-export-button`, `dashboard-open-manual-audit-button`, `filter-date-range`, `filter-station`, `filter-status`, `items-per-page`, `audit-table`, `audit-row`, celdas de fila y `audit-row-review-button`.
- Revision: `review-modal`, `review-video`, `review-no-video`, `ingredient-toggle`, `review-comment`, `review-back-button`, `review-save-button`.
- Exportacion: `export-preview-table`, `export-preview-row`, `export-modal-primary-button`, `export-modal-secondary-button`.
- Ejecucion manual: `manual-audit-station`, `manual-audit-type`, `manual-audit-date`, `manual-audit-hour`, `manual-audit-run-button`, `manual-audit-processing`.
- Admin: `admin-users-table`, `admin-user-row`, `admin-audits-table`, `admin-audit-row`.

## Limitaciones conocidas

- La UI actual no tiene filtro visible para `correction_status`, aunque el backend lo soporta.
- El modal de exportacion renderiza botones conectados a handlers de revision (`REGRESAR` / `GUARDAR`) en lugar de exponer un boton de descarga; CP09 lo reporta como fallo funcional cuando se ejecuta con datos.
- Los CP destructivos modifican reportes reales; deben usar datos independientes o restaurarse luego desde fixtures/seed.
