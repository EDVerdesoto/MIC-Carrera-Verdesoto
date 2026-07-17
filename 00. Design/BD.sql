-- WARNING: This schema is for context only and is not meant to be run.
-- Table order and constraints may not be valid for execution.

CREATE TABLE public.food_category (
  name character varying NOT NULL UNIQUE,
  id integer NOT NULL DEFAULT nextval('food_category_id_seq'::regclass),
  min_threshold double precision DEFAULT 60.0,
  created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT food_category_pkey PRIMARY KEY (id)
);
CREATE TABLE public.profiles (
  id uuid NOT NULL,
  full_name text,
  updated_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
  role character varying DEFAULT 'auditor'::character varying CHECK (role::text = ANY (ARRAY['admin'::character varying, 'auditor'::character varying]::text[])),
  CONSTRAINT profiles_pkey PRIMARY KEY (id),
  CONSTRAINT profiles_id_fkey FOREIGN KEY (id) REFERENCES auth.users(id)
);
CREATE TABLE public.inspection (
  inspection_date date,
  schedule_id integer,
  status_id character varying DEFAULT 'NORMAL'::character varying CHECK (status_id::text = ANY (ARRAY['NORMAL'::character varying, 'INCIDENT'::character varying, 'ERROR'::character varying, 'NO_VIDEO'::character varying]::text[])),
  correction_status character varying DEFAULT 'PENDING'::character varying CHECK (correction_status::text = ANY (ARRAY['PENDING'::character varying, 'CORRECTED'::character varying, 'CHECKED'::character varying]::text[])),
  corrected_at timestamp with time zone,
  correction_notes text,
  corrected_by uuid,
  station_id integer,
  audit_type_id integer,
  created_at timestamp with time zone DEFAULT CURRENT_TIMESTAMP,
  video_minute double precision NOT NULL,
  screenshot_url text NOT NULL,
  id integer NOT NULL DEFAULT nextval('inspection_id_seq'::regclass),
  model_version character varying DEFAULT 'AuditAI-v1.0'::character varying,
  CONSTRAINT inspection_pkey PRIMARY KEY (id),
  CONSTRAINT inspection_schedule_id_fkey FOREIGN KEY (schedule_id) REFERENCES public.audit_schedule(id),
  CONSTRAINT fk_inspection_status FOREIGN KEY (status_id) REFERENCES public.inspection_status(id),
  CONSTRAINT inspection_correction_status_fkey FOREIGN KEY (correction_status) REFERENCES public.inspection_status(id),
  CONSTRAINT inspection_station_id_fkey FOREIGN KEY (station_id) REFERENCES public.station(id),
  CONSTRAINT inspection_audit_type_id_fkey FOREIGN KEY (audit_type_id) REFERENCES public.audit_type(id)
);
CREATE TABLE public.inspection_details (
  inspection_id integer,
  category_id integer,
  ai_percentage double precision,
  ai_status character varying,
  confidence_yolo double precision,
  bbox_xmin integer,
  bbox_ymin integer,
  bbox_xmax integer,
  bbox_ymax integer,
  id integer NOT NULL DEFAULT nextval('inspection_details_id_seq'::regclass),
  is_corrected boolean DEFAULT false,
  CONSTRAINT inspection_details_pkey PRIMARY KEY (id),
  CONSTRAINT inspection_details_inspection_id_fkey FOREIGN KEY (inspection_id) REFERENCES public.inspection(id),
  CONSTRAINT inspection_details_category_id_fkey FOREIGN KEY (category_id) REFERENCES public.food_category(id)
);
CREATE TABLE public.audit_type (
  name character varying NOT NULL UNIQUE,
  description text,
  methodology text,
  weekly_total_samples integer,
  id integer NOT NULL DEFAULT nextval('audit_type_id_seq'::regclass),
  samples_per_slot integer DEFAULT 1,
  is_active boolean DEFAULT true,
  CONSTRAINT audit_type_pkey PRIMARY KEY (id)
);
CREATE TABLE public.station (
  name character varying NOT NULL,
  company character varying,
  gritsee_station_name character varying NOT NULL,
  id integer NOT NULL DEFAULT nextval('station_id_seq'::regclass),
  gritsee_location_id character varying,
  CONSTRAINT station_pkey PRIMARY KEY (id)
);
CREATE TABLE public.station_audit_assignment (
  station_id integer,
  audit_type_id integer,
  auditor_id uuid,
  base_video_url text,
  id integer NOT NULL DEFAULT nextval('station_audit_assignment_id_seq'::regclass),
  status character varying DEFAULT 'ACTIVE'::character varying,
  CONSTRAINT station_audit_assignment_pkey PRIMARY KEY (id),
  CONSTRAINT station_audit_assignment_station_id_fkey FOREIGN KEY (station_id) REFERENCES public.station(id),
  CONSTRAINT station_audit_assignment_audit_type_id_fkey FOREIGN KEY (audit_type_id) REFERENCES public.audit_type(id),
  CONSTRAINT station_audit_assignment_auditor_id_fkey FOREIGN KEY (auditor_id) REFERENCES public.profiles(id)
);
CREATE TABLE public.audit_schedule (
  station_id integer,
  audit_type_id integer,
  scheduled_hour integer NOT NULL,
  id integer NOT NULL DEFAULT nextval('audit_schedule_id_seq'::regclass),
  CONSTRAINT audit_schedule_pkey PRIMARY KEY (id),
  CONSTRAINT audit_schedule_station_id_fkey FOREIGN KEY (station_id) REFERENCES public.station(id),
  CONSTRAINT audit_schedule_audit_type_id_fkey FOREIGN KEY (audit_type_id) REFERENCES public.audit_type(id)
);
CREATE TABLE public.inspection_status (
  id character varying NOT NULL,
  name character varying NOT NULL,
  description text,
  CONSTRAINT inspection_status_pkey PRIMARY KEY (id)
);