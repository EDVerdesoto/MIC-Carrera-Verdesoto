-- 1. Ingredientes (Food Categories)
INSERT INTO public.food_category (name, min_threshold) VALUES 
('bacon', 50.0), ('jalapeno', 50.0), ('ketchup', 40.0),
('lettuce', 60.0), ('mayo', 45.0), ('onion', 60.0),
('pepper', 50.0), ('pickles', 50.0), ('tomato', 50.0)
ON CONFLICT (name) DO NOTHING;

-- 2. Tipo de Auditoría
INSERT INTO public.audit_type (name, description, methodology, samples_per_slot, weekly_total_samples)
VALUES (
    'Front Line Ingredient Levels', 
    'Los niveles de ingredientes están almacenados y listos en primera línea.', 
    'Se debe tomar 1 muestra pasando una hora. El registro comienza desde los streams de las 10:00 a.m. Hasta los streams de las 8:00 p.m.
    Se debe verificar que las bandejas estén siempre llenas hasta el borde. Se asigna un 1 si la bandeja está llena de producto, un 2 si tiene poco producto y un 0 si está vacía. En la observación se debe registrar el tipo de alimento involucrado en el incidente.', 
    1, 
    42
) ON CONFLICT DO NOTHING;

-- 3. Estación de Trabajo
INSERT INTO public.station (name, company, gritsee_station_name, gritsee_location_id)
VALUES (
    'New Hope - Assembly', 
    'Jersey Mikes - TD', 
    'Assembly', 
    '91036973c47c34cd8f8752ea'
)
ON CONFLICT DO NOTHING;

-- 4. Horarios de muestra (10:00 a 20:00 cada 2 horas).
-- La hora 13:00 es solo el disparador del scheduler, no una muestra.
INSERT INTO public.audit_schedule (station_id, audit_type_id, scheduled_hour, is_active) VALUES
(1, 1, 10, true), (1, 1, 12, true), (1, 1, 14, true),
(1, 1, 16, true), (1, 1, 18, true), (1, 1, 20, true)
ON CONFLICT DO NOTHING;

-- 2. Insertar los estados iniciales
INSERT INTO public.inspection_status (id, name, description) VALUES
('NORMAL', 'NORMAL', 'La auditoría se completó sin incidentes detectados.'),
('INCIDENT', 'INCIDENTE', 'Se detectó al menos un incumplimiento en las bandejas o fallo técnico.'),
('NO_VIDEO', 'SIN VIDEO', 'No se encontró el archivo de video en el servidor de Gritsee.'),
('PENDING', 'PENDIENTE', 'La auditoría está a la espera de ser validada por un revisor humano.'),
('CORRECTED', 'EDITADO', 'Un revisor ha modificado o validado manualmente los resultados de la IA.'),
('CHECKED', 'REVISADO', 'Un revisor ha aprobado la auditoría, no ha realizado cambios.'),
('ERROR', 'OBSTRUIDO', 'La estación no pudo ser auditada por obstrucción o fallo de detección.');

