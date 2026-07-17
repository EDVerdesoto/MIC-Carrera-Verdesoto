import { useState, useEffect, useMemo } from 'react';
import Header from '../components/layout/Header';
import { useToast } from '../components/ui/Toast';
import { catalogAPI, auditAPI } from '../api/api';
import { Loader2, Play, Sparkles } from 'lucide-react';
import Button from '../components/ui/Button';

const formatInputDate = (date) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};

const formatHourLabel = (hour) => `${String(hour).padStart(2, '0')}:00`;

const isFutureSlot = (dateValue, hour) => {
  if (!dateValue || hour === undefined || hour === null) return false;
  const slotDate = new Date(`${dateValue}T${String(hour).padStart(2, '0')}:00:00`);
  return slotDate > new Date();
};

export default function AuditorExecutePage({ isModal = false, onClose }) {
  const toast = useToast();
  const today = useMemo(() => formatInputDate(new Date()), []);

  const [stations, setStations] = useState([]);
  const [auditTypes, setAuditTypes] = useState([]);
  const [schedules, setSchedules] = useState([]);
  const [occupiedSlots, setOccupiedSlots] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingSchedules, setLoadingSchedules] = useState(false);
  const [loadingSlots, setLoadingSlots] = useState(false);
  const [executing, setExecuting] = useState(false);

  const [selectedStation, setSelectedStation] = useState('');
  const [selectedAuditType, setSelectedAuditType] = useState('');
  const [selectedDate, setSelectedDate] = useState(() => formatInputDate(new Date()));
  const [selectedHour, setSelectedHour] = useState('');

  useEffect(() => {
    const fetchData = async () => {
      try {
        const [stationsRes, auditTypesRes] = await Promise.all([
          catalogAPI.getStations(),
          catalogAPI.getAuditTypes()
        ]);
        setStations(stationsRes.data || []);
        setAuditTypes(auditTypesRes.data || []);
      } catch (err) {
        toast.error('Error al cargar catálogos');
        console.error(err);
      } finally {
        setLoading(false);
      }
    };
    fetchData();
  }, [toast]);

  useEffect(() => {
    const fetchSchedules = async () => {
      setSchedules([]);
      setSelectedHour('');
      if (!selectedStation || !selectedAuditType) return;

      setLoadingSchedules(true);
      try {
        const response = await catalogAPI.getSchedules(selectedStation, selectedAuditType);
        const sortedSchedules = [...(response.data || [])].sort((a, b) => a.scheduled_hour - b.scheduled_hour);
        setSchedules(sortedSchedules);
      } catch (err) {
        toast.error('Error al cargar horarios');
        console.error(err);
      } finally {
        setLoadingSchedules(false);
      }
    };

    fetchSchedules();
  }, [selectedStation, selectedAuditType, toast]);

  useEffect(() => {
    const fetchOccupiedSlots = async () => {
      setOccupiedSlots([]);
      if (!selectedStation || !selectedAuditType || !selectedDate) return;

      setLoadingSlots(true);
      try {
        const response = await auditAPI.slots(selectedStation, selectedAuditType, selectedDate);
        setOccupiedSlots(response.data || []);
      } catch (err) {
        toast.error('Error al validar horarios ejecutados');
        console.error(err);
      } finally {
        setLoadingSlots(false);
      }
    };

    fetchOccupiedSlots();
  }, [selectedStation, selectedAuditType, selectedDate, toast]);

  const slotByHour = useMemo(
    () => new Map(
      occupiedSlots
        .filter(slot => slot.scheduled_hour !== null && slot.scheduled_hour !== undefined)
        .map(slot => [slot.scheduled_hour, slot])
    ),
    [occupiedSlots]
  );

  const hourOptions = useMemo(() => {
    return schedules.map(schedule => {
      const hour = schedule.scheduled_hour;
      const existingSlot = slotByHour.get(hour);
      const isRetryable = ['ERROR', 'NO_VIDEO'].includes(existingSlot?.status);
      const isFuture = isFutureSlot(selectedDate, hour);
      return {
        ...schedule,
        existingStatus: existingSlot?.status || null,
        disabled: isFuture || !isRetryable,
        reason: isFuture
          ? 'futura'
          : isRetryable
            ? `reintento ${existingSlot.status}`
            : existingSlot
              ? `bloqueada (${existingSlot.status})`
              : 'solo día completo',
      };
    });
  }, [schedules, slotByHour, selectedDate]);

  const retryableHourOptions = useMemo(
    () => hourOptions.filter(option => !option.disabled),
    [hourOptions]
  );

  const availableFullDaySchedules = useMemo(
    () => schedules.filter(schedule => !isFutureSlot(selectedDate, schedule.scheduled_hour)),
    [schedules, selectedDate]
  );

  const canExecuteFullDay = occupiedSlots.length === 0 && availableFullDaySchedules.length > 0;

  const selectedHourOption = useMemo(
    () => hourOptions.find(option => String(option.scheduled_hour) === selectedHour),
    [hourOptions, selectedHour]
  );

  const validateBase = () => {
    if (!selectedStation || !selectedAuditType || !selectedDate) {
      toast.error('Por favor, selecciona la estación, el tipo de auditoría y la fecha');
      return false;
    }
    if (selectedDate > today) {
      toast.error('No se puede ejecutar una auditoria en una fecha futura');
      return false;
    }
    return true;
  };

  const handleExecuteHour = async () => {
    if (!validateBase()) return;
    if (!selectedHour || selectedHourOption?.disabled) {
      toast.error('Selecciona una muestra con estado ERROR o NO_VIDEO para reintentar');
      return;
    }
    
    setExecuting(true);
    try {
      const hourInt = selectedHour ? parseInt(selectedHour, 10) : undefined;
      await auditAPI.executeHour(selectedStation, selectedAuditType, selectedDate, hourInt);
      toast.success('Auditoría ejecutada correctamente');
      if (onClose) onClose(true);
    } catch (err) {
      toast.error(err?.response?.data?.detail || 'Error al ejecutar la auditoría');
      console.error(err);
    } finally {
      setExecuting(false);
    }
  };

  const handleExecuteFullDay = async () => {
    if (!validateBase()) return;
    if (!canExecuteFullDay) {
      toast.error(
        occupiedSlots.length > 0
          ? 'El día ya tiene muestras; solo puedes reintentar horas con ERROR o NO_VIDEO'
          : 'No hay horarios disponibles para la fecha seleccionada'
      );
      return;
    }

    setExecuting(true);
    try {
      await auditAPI.executeFullDay(selectedStation, selectedAuditType, selectedDate);
      toast.success('Auditoría de día completo ejecutada correctamente');
      if (onClose) onClose(true);
    } catch (err) {
      toast.error(err?.response?.data?.detail || 'Error al ejecutar auditoría de día completo');
      console.error(err);
    } finally {
      setExecuting(false);
    }
  };

  const handleDateChange = (value) => {
    if (value > today) {
      setSelectedDate(today);
      toast.error('Las fechas futuras estan deshabilitadas');
      return;
    }
    setSelectedDate(value);
  };

  const isBusyValidating = loadingSchedules || loadingSlots;
  const canExecute = Boolean(
    !executing &&
    !isBusyValidating &&
    selectedStation &&
    selectedAuditType &&
    selectedDate &&
    selectedDate <= today &&
    (selectedHour ? !selectedHourOption?.disabled : canExecuteFullDay)
  );

  if (loading) {
    return (
      <div className="flex items-center justify-center h-full">
        <Loader2 className="w-8 h-8 animate-spin text-orange-500" />
      </div>
    );
  }

  return (
    <>
      {!isModal && <Header title="Ejecutar Auditoría" />}

      <div style={{ flex: 1, overflow: 'auto', position: 'relative' }}>
        {executing && (
          <div data-testid="manual-audit-processing" className="absolute inset-0 z-50 flex flex-col items-center justify-center bg-slate-900/80 rounded-lg text-white" style={{ minHeight: '300px' }}>
            <Sparkles className="w-12 h-12 mb-4 text-orange-500 animate-pulse" />
            <h3 className="text-xl font-bold mb-2">Ejecutando Modelo</h3>
            <p className="text-sm text-slate-300">Por favor espere, procesando inteligencia artificial...</p>
          </div>
        )}
        <div style={{
          backgroundColor: '#FFFFFF',
          border: isModal ? 'none' : '1px solid #E2E8F0',
          boxShadow: isModal ? 'none' : '0px 1px 2px 0px rgba(0, 0, 0, 0.05)',
          borderRadius: '12px',
          padding: isModal ? '8px' : '24px',
          maxWidth: '10000px',
        }}>
          {!isModal && (
            <h2 style={{ fontFamily: 'Inter', fontSize: '18px', fontWeight: 700, color: '#1E293B', marginBottom: '24px' }}>
              Configurar Ejecución
            </h2>
          )}

          <div className="flex flex-col gap-6 mb-8">
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Estación</label>
              <select
                data-testid="manual-audit-station"
                style={{
                  width: '100%', padding: '9px 12px',
                  backgroundColor: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: '8px',
                  fontFamily: 'Inter', fontSize: '14px', color: '#1E293B', outline: 'none'
                }}
                value={selectedStation}
                onChange={(e) => setSelectedStation(e.target.value)}
              >
                <option value="">Seleccione una estación...</option>
                {stations.map(st => (
                  <option key={st.id} value={st.id}>{st.name}</option>
                ))}
              </select>
              {!loadingSchedules && selectedStation && selectedAuditType && schedules.length === 0 && (
                <span style={{ color: '#B45309', fontFamily: 'Inter', fontSize: '12px', fontWeight: 600 }}>
                  No hay horarios configurados para esta estacion y tipo.
                </span>
              )}
              {!loadingSlots && selectedDate && occupiedSlots.length > 0 && retryableHourOptions.length === 0 && (
                <span style={{ color: '#B45309', fontFamily: 'Inter', fontSize: '12px', fontWeight: 600 }}>
                  El día completo está bloqueado y no existen muestras ERROR o NO_VIDEO para reintentar.
                </span>
              )}
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Tipo de Auditoría</label>
              <select
                data-testid="manual-audit-type"
                style={{
                  width: '100%', padding: '9px 12px',
                  backgroundColor: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: '8px',
                  fontFamily: 'Inter', fontSize: '14px', color: '#1E293B', outline: 'none'
                }}
                value={selectedAuditType}
                onChange={(e) => setSelectedAuditType(e.target.value)}
              >
                <option value="">Seleccione un tipo de auditoría...</option>
                {auditTypes.map(at => (
                  <option key={at.id} value={at.id}>{at.name}</option>
                ))}
              </select>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Fecha</label>
              <input
                data-testid="manual-audit-date"
                type="date"
                style={{
                  width: '100%', padding: '9px 12px',
                  backgroundColor: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: '8px',
                  fontFamily: 'Inter', fontSize: '14px', color: '#1E293B', outline: 'none'
                }}
                value={selectedDate}
                max={today}
                onChange={(e) => handleDateChange(e.target.value)}
              />
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
              <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Hora (solo reintentos ERROR / NO_VIDEO)</label>
              <select
                data-testid="manual-audit-hour"
                style={{
                  width: '100%', padding: '9px 12px',
                  backgroundColor: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: '8px',
                  fontFamily: 'Inter', fontSize: '14px', color: '#1E293B', outline: 'none'
                }}
                value={selectedHour}
                onChange={(e) => setSelectedHour(e.target.value)}
              >
                <option value="">Día completo</option>
                {hourOptions.map(option => (
                  <option
                    key={option.id}
                    value={option.scheduled_hour}
                    disabled={option.disabled}
                  >
                    {formatHourLabel(option.scheduled_hour)}{option.reason ? ` - ${option.reason}` : ''}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="flex" style={{ paddingTop: '16px' }}>
            <Button
              data-testid="manual-audit-run-button"
              onClick={() => selectedHour ? handleExecuteHour() : handleExecuteFullDay()}
              disabled={!canExecute}
              className="flex items-center gap-2 justify-center"
              style={{
                backgroundColor: '#2E788C', color: '#FFFFFF', padding: '10px 16px', borderRadius: '8px',
                fontFamily: 'Inter', fontSize: '14px', fontWeight: 600, border: 'none', cursor: canExecute ? 'pointer' : 'not-allowed', width: '100%',
                opacity: canExecute ? 1 : 0.55
              }}
            >
              {executing || isBusyValidating ? <Loader2 className="w-4 h-4 animate-spin" /> : <Play className="w-4 h-4" />}
              Ejecutar
            </Button>
          </div>
        </div>
      </div>
    </>
  );
}
