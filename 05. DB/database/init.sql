-- ==========================================
-- 1. EXTENSIONES Y CONFIGURACIÓN INICIAL
-- ==========================================
ALTER DATABASE postgres SET timezone TO 'America/Guayaquil';

-- ==========================================
-- 2. TABLAS DE CATÁLOGO Y PERFILES
-- ==========================================

CREATE TABLE public.profiles (
  id uuid NOT NULL PRIMARY KEY,
  full_name text,
  role character varying DEFAULT 'auditor' CHECK (role IN ('admin', 'auditor')),
  updated_at timestamptz DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE public.inspection_status (
  id character varying PRIMARY KEY,
  name character varying NOT NULL,
  description text
);

CREATE TABLE public.food_category (
  id SERIAL PRIMARY KEY,
  name character varying NOT NULL UNIQUE,
  min_threshold double precision DEFAULT 60.0,
  created_at timestamptz DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE public.audit_type (
  id SERIAL PRIMARY KEY,
  name character varying NOT NULL UNIQUE,
  description text,
  methodology text,
  samples_per_slot integer DEFAULT 1,
  is_active boolean DEFAULT true
);

CREATE TABLE public.station (
  id SERIAL PRIMARY KEY,
  name character varying NOT NULL,
  company character varying,
  gritsee_station_name character varying NOT NULL,
  gritsee_location_id character varying NOT NULL
);

-- ==========================================
-- 3. LÓGICA COLABORATIVA Y PERMISOS
-- ==========================================

CREATE TABLE public.station_audit_assignment (
  id SERIAL PRIMARY KEY,
  station_id integer REFERENCES public.station(id) ON DELETE CASCADE,
  audit_type_id integer REFERENCES public.audit_type(id) ON DELETE CASCADE,
  auditor_id uuid REFERENCES public.profiles(id),
  base_video_url text,
  status character varying DEFAULT 'ACTIVE',
  CONSTRAINT unique_auditor_per_config UNIQUE (station_id, audit_type_id, auditor_id)
);

CREATE INDEX ix_assignment_auditor_status_config
  ON public.station_audit_assignment (auditor_id, status, station_id, audit_type_id);

CREATE TABLE public.audit_schedule (
  id SERIAL PRIMARY KEY,
  station_id integer REFERENCES public.station(id) ON DELETE CASCADE,
  audit_type_id integer REFERENCES public.audit_type(id) ON DELETE CASCADE,
  scheduled_hour integer NOT NULL,
  is_active boolean NOT NULL DEFAULT true,
  CONSTRAINT uq_audit_schedule_slot UNIQUE (station_id, audit_type_id, scheduled_hour)
);

CREATE INDEX ix_audit_schedule_active_config
  ON public.audit_schedule (is_active, station_id, audit_type_id, scheduled_hour);

-- ==========================================
-- 4. INSPECCIONES Y DETALLES
-- ==========================================

CREATE TABLE public.inspection (
  id SERIAL PRIMARY KEY,
  station_id integer REFERENCES public.station(id) ON DELETE CASCADE,
  audit_type_id integer REFERENCES public.audit_type(id) ON DELETE CASCADE,
  inspection_date date NOT NULL,
  schedule_id integer REFERENCES public.audit_schedule(id) ON DELETE SET NULL,
  status_id character varying DEFAULT 'NORMAL' REFERENCES public.inspection_status(id),
  video_minute double precision NOT NULL,
  screenshot_url text NOT NULL,
  model_version character varying DEFAULT 'AuditAI-v1.2',
  created_at timestamptz DEFAULT CURRENT_TIMESTAMP,

  correction_status character varying DEFAULT 'PENDING' REFERENCES public.inspection_status(id),
  corrected_by uuid REFERENCES public.profiles(id) ON DELETE SET NULL,
  corrected_at timestamptz,
  correction_notes text,
  CONSTRAINT uq_inspection_audit_slot UNIQUE (station_id, audit_type_id, inspection_date, schedule_id)
);

CREATE TABLE public.inspection_details (
  id SERIAL PRIMARY KEY,
  inspection_id integer REFERENCES public.inspection(id) ON DELETE CASCADE,
  category_id integer REFERENCES public.food_category(id) ON DELETE CASCADE,
  ai_percentage double precision,
  ai_status character varying,
  confidence_yolo double precision,
  bbox_xmin integer,
  bbox_ymin integer,
  bbox_xmax integer,
  bbox_ymax integer,
  is_corrected boolean DEFAULT false
);

CREATE INDEX ix_inspection_date_id
  ON public.inspection (inspection_date, id);
CREATE INDEX ix_inspection_status_date
  ON public.inspection (status_id, inspection_date);
CREATE INDEX ix_inspection_correction_date
  ON public.inspection (correction_status, inspection_date);
CREATE INDEX ix_inspection_details_inspection_status
  ON public.inspection_details (inspection_id, ai_status);

-- ==========================================
-- 5. FUNCIONES Y TRIGGERS (REGLAS DE NEGOCIO)
-- ==========================================

-- 1. Función que inserta url base del video por defecto de estación y tipo de auditoría (New Hope - Assembly / Front Line Ingredient Levels)
CREATE OR REPLACE FUNCTION set_default_video_url()
RETURNS TRIGGER AS $$
BEGIN
    -- Regla para Estación 1 / Audit 1
    IF NEW.station_id = 1 AND NEW.audit_type_id = 1 THEN
        NEW.base_video_url := 'https://d3mlc6zhj1dazo.cloudfront.net/jm-thomasdevine-new-hope/Station5/';
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- 2. Trigger que se dispara antes de insertar una nueva asignación de estación y tipo de auditoría
CREATE TRIGGER trigger_assign_video_url
BEFORE INSERT ON station_audit_assignment
FOR EACH ROW
EXECUTE FUNCTION set_default_video_url();


-- 3. Función que inserta el perfil capturando la metadata de Supabase Auth
CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS TRIGGER AS $$
BEGIN
  INSERT INTO public.profiles (id, full_name, role)
  VALUES (
    NEW.id, 
    COALESCE(NEW.raw_user_meta_data->>'full_name', 'Nuevo Usuario'), 
    COALESCE(NEW.raw_app_metadata->>'role', 'auditor')
  );
  RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- 4. Trigger que se dispara después de que Supabase Auth crea un usuario
CREATE OR REPLACE TRIGGER on_auth_user_created
  AFTER INSERT ON auth.users
  FOR EACH ROW EXECUTE FUNCTION public.handle_new_user();
