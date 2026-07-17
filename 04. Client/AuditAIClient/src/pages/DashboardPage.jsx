import { useState, useEffect, useCallback, useMemo, useRef } from 'react';
import Header from '../components/layout/Header';
import { auditAPI, catalogAPI } from '../api/api';
import Flatpickr from 'react-flatpickr';
import { Spanish } from 'flatpickr/dist/l10n/es.js';
import 'flatpickr/dist/flatpickr.css';
import { useToast } from '../components/ui/Toast';
import { Calendar, Loader2, X, Sparkles, Save, ImageOff, LayoutGrid, Pencil, ChevronLeft, ChevronRight, Zap, Trash2 } from 'lucide-react';
import Modal from '../components/ui/Modal';
import AuditorExecutePage from './AuditorExecutePage';
import { useAuth } from '../context/AuthContext';

const formatFilterDate = (date) => {
  const year = date.getFullYear();
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};

const buildAuditFilterPayload = (currentFilters) => ({
  ...(currentFilters.locacion && { station_id: parseInt(currentFilters.locacion) }),
  ...(currentFilters.fechas[0] && { start_date: formatFilterDate(currentFilters.fechas[0]) }),
  ...(currentFilters.fechas[0] && {
    end_date: formatFilterDate(currentFilters.fechas[1] || currentFilters.fechas[0]),
  }),
  ...(currentFilters.estado && { status: currentFilters.estado }),
  ...(currentFilters.revision && { correction_status: currentFilters.revision }),
});

const AUTOMATIC_PROCESSING_POLL_MS = 15000;
const FILTER_DEBOUNCE_MS = 250;

const formatAutomaticAuditDate = (isoDate) => {
  const [, month, day] = String(isoDate || '').split('-');
  return day && month ? `${day}/${month}` : isoDate;
};

export default function DashboardPage() {
  const toast = useToast();
  const { user } = useAuth();
  const [inspections, setInspections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [stations, setStations] = useState([]);
  const [totalItems, setTotalItems] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [statistics, setStatistics] = useState({
    total: 0,
    by_status: { NORMAL: 0, INCIDENT: 0, ERROR: 0, NO_VIDEO: 0 },
    by_correction_status: { PENDING: 0, CHECKED: 0, CORRECTED: 0 },
  });
  const [showExecuteModal, setShowExecuteModal] = useState(false);
  const [showExportModal, setShowExportModal] = useState(false);
  const [showClearSamplesModal, setShowClearSamplesModal] = useState(false);
  const [exportPreview, setExportPreview] = useState([]);
  const [loadingExportPreview, setLoadingExportPreview] = useState(false);
  const [exportingExcel, setExportingExcel] = useState(false);
  const [clearingSamples, setClearingSamples] = useState(false);

  // Pagination
  const [currentPage, setCurrentPage] = useState(1);
  const [itemsPerPage, setItemsPerPage] = useState(10);
  const [sortConfig, setSortConfig] = useState({ key: 'datetime', direction: 'desc' });

  // Filters
  const [filters, setFilters] = useState({
    locacion: '',
    estado: '',
    revision: '',
    fechas: []
  });

  const datePickerRef = useRef(null);
  const toastRef = useRef(toast);

  const requestIdRef = useRef(0);

  const fetchCatalogs = useCallback(async () => {
    try {
      const res = await catalogAPI.getStations();
      setStations(res.data || []);
    } catch (error) {
      console.error('Failed to load stations', error);
    }
  }, []);

  const fetchInspections = useCallback(async ({ signal, showLoading = true } = {}) => {
    const requestId = ++requestIdRef.current;
    if (showLoading) setLoading(true);
    try {
      const params = {
        ...buildAuditFilterPayload(filters),
        page: currentPage,
        page_size: itemsPerPage,
        sort_by: sortConfig.key || 'datetime',
        sort_direction: sortConfig.direction || 'desc',
      };

      const response = await auditAPI.page(params, { signal });
      if (requestId !== requestIdRef.current) return;

      const data = response.data || {};
      setInspections(data.items || []);
      setTotalItems(data.total || 0);
      setTotalPages(data.total_pages || 1);
      setStatistics(data.statistics || {
        total: 0,
        by_status: { NORMAL: 0, INCIDENT: 0, ERROR: 0, NO_VIDEO: 0 },
        by_correction_status: { PENDING: 0, CHECKED: 0, CORRECTED: 0 },
      });
      if ((data.total_pages || 1) < currentPage) {
        setCurrentPage(data.total_pages || 1);
      }
    } catch (error) {
      if (error?.code === 'ERR_CANCELED') return;
      console.error("Error fetching historial:", error);
      toastRef.current.error('Error al cargar las auditorías');
    } finally {
      if (requestId === requestIdRef.current) setLoading(false);
    }
  }, [currentPage, filters, itemsPerPage, sortConfig]);

  useEffect(() => {
    fetchCatalogs();
  }, [fetchCatalogs]);

  useEffect(() => {
    const controller = new AbortController();
    const timeoutId = window.setTimeout(
      () => fetchInspections({ signal: controller.signal }),
      FILTER_DEBOUNCE_MS,
    );
    return () => {
      window.clearTimeout(timeoutId);
      controller.abort();
    };
  }, [fetchInspections]);

  const fetchInspectionsRef = useRef(fetchInspections);

  useEffect(() => {
    fetchInspectionsRef.current = fetchInspections;
    toastRef.current = toast;
  }, [fetchInspections, toast]);

  useEffect(() => {
    if (!user?.id) return undefined;

    let active = true;
    const storageKey = `audit-auto-processing-events:${user.id}`;
    let seenEventIds = new Set();

    try {
      seenEventIds = new Set(JSON.parse(localStorage.getItem(storageKey) || '[]'));
    } catch {
      localStorage.removeItem(storageKey);
    }

    const pollAutomaticProcessing = async () => {
      if (document.hidden) return;
      try {
        const response = await auditAPI.automaticProcessingStatus();
        if (!active) return;

        const unseenEvents = (response.data?.events || [])
          .filter((event) => event?.id && !seenEventIds.has(event.id))
          .sort((a, b) => String(a.inspection_date).localeCompare(String(b.inspection_date)));

        if (unseenEvents.length === 0) return;

        unseenEvents.forEach((event) => {
          seenEventIds.add(event.id);
          toastRef.current.success(
            `Auditor\u00eda del d\u00eda ${formatAutomaticAuditDate(event.inspection_date)} realizada`
          );
        });

        localStorage.setItem(
          storageKey,
          JSON.stringify(Array.from(seenEventIds).slice(-100))
        );
        await fetchInspectionsRef.current({ showLoading: false });
      } catch (error) {
        console.debug('Automatic audit status is temporarily unavailable', error);
      }
    };

    const initialPollId = window.setTimeout(pollAutomaticProcessing, 750);
    const intervalId = window.setInterval(
      pollAutomaticProcessing,
      AUTOMATIC_PROCESSING_POLL_MS
    );

    return () => {
      active = false;
      window.clearTimeout(initialPollId);
      window.clearInterval(intervalId);
    };
  }, [user?.id]);

  const handleFilterChange = (field, value) => {
    setFilters((current) => ({ ...current, [field]: value }));
    setCurrentPage(1);
  };

  const handleDateChange = (dates) => {
    setFilters((current) => ({ ...current, fechas: dates }));
    setCurrentPage(1);
  };

  const openExportModal = async () => {
    setShowExportModal(true);
    setLoadingExportPreview(true);
    setExportPreview([]);
    try {
      const response = await auditAPI.exportPreview(buildAuditFilterPayload(filters));
      setExportPreview(response.data);
    } catch (error) {
      console.error('Error loading Excel preview:', error);
      toast.error('No se pudo cargar la previsualización del reporte');
    } finally {
      setLoadingExportPreview(false);
    }
  };

  const handleExportExcel = async () => {
    setExportingExcel(true);
    try {
      const response = await auditAPI.exportExcel(buildAuditFilterPayload(filters));
      const disposition = response.headers['content-disposition'] || '';
      const filenameMatch = disposition.match(/filename="?([^";]+)"?/i);
      const filename = filenameMatch?.[1] || 'reporte_incidentes.xlsx';
      const downloadUrl = window.URL.createObjectURL(response.data);
      const link = document.createElement('a');
      link.href = downloadUrl;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(downloadUrl);
      toast.success('Reporte Excel exportado correctamente');
      setShowExportModal(false);
    } catch (error) {
      console.error('Error exporting Excel:', error);
      toast.error('No se pudo exportar el reporte Excel');
    } finally {
      setExportingExcel(false);
    }
  };

  const handleClearSamples = async () => {
    setClearingSamples(true);
    try {
      const response = await auditAPI.clearSamples();
      const deletedInspections = response.data?.deleted_inspections ?? 0;
      const deletedDetails = response.data?.deleted_inspection_details ?? 0;
      toast.success(`Muestras limpiadas: ${deletedInspections} inspecciones y ${deletedDetails} detalles`);
      setShowClearSamplesModal(false);
      setInspections([]);
      setTotalItems(0);
      setTotalPages(1);
      setStatistics({
        total: 0,
        by_status: { NORMAL: 0, INCIDENT: 0, ERROR: 0, NO_VIDEO: 0 },
        by_correction_status: { PENDING: 0, CHECKED: 0, CORRECTED: 0 },
      });
      setCurrentPage(1);
    } catch (error) {
      console.error('Error clearing audit samples:', error);
      toast.error('No se pudieron limpiar las muestras');
    } finally {
      setClearingSamples(false);
    }
  };

  const requestSort = (key) => {
    let direction = 'desc';
    if (sortConfig && sortConfig.key === key && sortConfig.direction === 'desc') {
      direction = 'asc';
    } else if (sortConfig && sortConfig.key === key && sortConfig.direction === 'asc') {
      direction = null;
      key = null;
    }
    setSortConfig({ key, direction });
    setCurrentPage(1);
  };

  const filteredAndSortedInspections = inspections;
  const hasMorePages = currentPage < totalPages;
  const paginatedInspections = inspections;
  const visiblePageNumbers = useMemo(() => {
    const start = Math.max(1, Math.min(currentPage - 1, totalPages - 2));
    return Array.from({ length: Math.min(3, totalPages) }, (_, index) => start + index);
  }, [currentPage, totalPages]);

  const [viewingImage, setViewingImage] = useState(null);
  const [editingInspection, setEditingInspection] = useState(null);
  const [reviewDetails, setReviewDetails] = useState(null);
  const [loadingDetails, setLoadingDetails] = useState(false);
  const [comment, setComment] = useState('');
  const videoRef = useRef(null);
  const processingToastIdsRef = useRef(new Map());
  const originalReviewDetailsRef = useRef(null);
  const [newSecond, setNewSecond] = useState(null);
  const [videoChanged, setVideoChanged] = useState(false);

  const openImageModal = (insp) => {
    if (!insp.screenshot_url) return;
    setViewingImage(insp);
  };

  const openEditModal = async (insp) => {
    setEditingInspection(insp);
    setComment(insp.correction_status === 'CORRECTED' ? '' : '');
    setNewSecond(null);
    setVideoChanged(false);
    setLoadingDetails(true);
    setReviewDetails(null);
    originalReviewDetailsRef.current = null;
    try {
      const res = await auditAPI.getDetails(insp.inspection_id);
      setReviewDetails(res.data);
      originalReviewDetailsRef.current = JSON.parse(JSON.stringify(res.data));
    } catch (error) {
      toast.error('Error al cargar detalles de la auditoría');
      setEditingInspection(null);
    } finally {
      setLoadingDetails(false);
    }
  };

  const toggleIngredientStatus = (detailId) => {
    if (!reviewDetails) return;
    const newTrays = reviewDetails.trays.map((tray) => {
      if (tray.detail_id === detailId) {
        return { ...tray, status: tray.status === 'PASS' ? 'FAIL' : 'PASS' };
      }
      return tray;
    });
    setReviewDetails({ ...reviewDetails, trays: newTrays });
  };

  const getShortReviewError = (error) => {
    const detail = error?.response?.data?.detail;
    if (typeof detail === 'string') return detail;
    if (detail?.detail) return detail.detail;
    if (error?.message) return error.message;
    return 'No se pudo conectar con el servidor';
  };

  const replaceInspection = (inspection) => {
    setInspections(prev => prev.map(insp =>
      insp.inspection_id === inspection.inspection_id ? inspection : insp
    ));
  };

  const buildOptimisticInspection = (inspection, correctionStatus, details = reviewDetails) => {
    const failTrays = details?.trays?.filter((tray) => tray.status === 'FAIL') || [];
    const statusPatch = correctionStatus === 'CORRECTED'
      ? {
          status: failTrays.length > 0 ? 'INCIDENT' : 'NORMAL',
          detected_defects: failTrays.map((tray) => tray.category_name),
        }
      : {};

    return {
      ...inspection,
      ...statusPatch,
      correction_status: correctionStatus,
      corrected_by_name: user?.full_name || user?.email || 'Usuario',
      corrected_at: new Date().toISOString(),
    };
  };

  const reviewHasChanges = (payload, details = reviewDetails) => {
    const originalTrays = new Map(
      (originalReviewDetailsRef.current?.trays || []).map((tray) => [tray.detail_id, tray.status])
    );

    const traysChanged = (details?.trays || []).some(
      (tray) => originalTrays.get(tray.detail_id) !== tray.status
    );

    return Boolean(payload.correction_notes) || payload.new_second !== null || traysChanged;
  };

  const processReviewInBackground = ({ previousInspection, optimisticInspection, payload }) => {
    replaceInspection(optimisticInspection);

    const existingToastId = processingToastIdsRef.current.get(previousInspection.inspection_id);
    if (existingToastId) {
      toast.removeToast(existingToastId);
    }

    const toastId = toast.addToast('Procesando revisión...', 'info', null);
    processingToastIdsRef.current.set(previousInspection.inspection_id, toastId);

    auditAPI.correct(previousInspection.inspection_id, payload)
      .then(() => {
        const currentToastId = processingToastIdsRef.current.get(previousInspection.inspection_id);
        if (currentToastId) {
          toast.removeToast(currentToastId);
          processingToastIdsRef.current.delete(previousInspection.inspection_id);
        }
      })
      .catch((error) => {
        const currentToastId = processingToastIdsRef.current.get(previousInspection.inspection_id);
        if (currentToastId) {
          toast.removeToast(currentToastId);
          processingToastIdsRef.current.delete(previousInspection.inspection_id);
        }

        replaceInspection(previousInspection);
        toast.addToast(
          `Fallo en la revisión por: ${getShortReviewError(error)}`,
          'error',
          null,
          {
            label: 'Reintentar la revisión',
            onClick: () => processReviewInBackground({ previousInspection, optimisticInspection, payload })
          }
        );
      });
  };

  const queueReviewAsChecked = (inspectionToReview) => {
    if (!inspectionToReview) return;

    const alreadyReviewed =
      inspectionToReview.correction_status === 'CORRECTED' ||
      (
        inspectionToReview.correction_status === 'CHECKED' &&
        inspectionToReview.corrected_by_name &&
        inspectionToReview.corrected_at
      );

    if (alreadyReviewed) return;

    const payload = {
      correction_notes: null,
      new_second: null,
      trays: [],
    };

    processReviewInBackground({
      previousInspection: inspectionToReview,
      optimisticInspection: buildOptimisticInspection(inspectionToReview, 'CHECKED'),
      payload,
    });
  };

  const moveToInspection = (targetInspection) => {
    if (!targetInspection || !editingInspection) return;

    queueReviewAsChecked(editingInspection);
    openEditModal(targetInspection);
  };

  const handlePrev = () => {
    const currentIndex = filteredAndSortedInspections.findIndex(i => i.inspection_id === editingInspection.inspection_id);
    if (currentIndex > 0) {
      moveToInspection(filteredAndSortedInspections[currentIndex - 1]);
    }
  };

  const handleNext = () => {
    const currentIndex = filteredAndSortedInspections.findIndex(i => i.inspection_id === editingInspection.inspection_id);
    if (currentIndex >= 0 && currentIndex < filteredAndSortedInspections.length - 1) {
      moveToInspection(filteredAndSortedInspections[currentIndex + 1]);
    }
  };

  const handleCancelAndReview = () => {
    if (!editingInspection) return;

    queueReviewAsChecked(editingInspection);
    setEditingInspection(null);
  };

  const handleSaveReview = () => {
    if (!reviewDetails || !editingInspection) return;

    if (editingInspection && editingInspection.correction_status === 'CORRECTED') {
      setEditingInspection(null);
      return;
    }

    const payload = {
      correction_notes: comment,
      new_second: videoChanged && videoRef.current ? videoRef.current.currentTime : null,
      trays: reviewDetails.trays.map((t) => ({
        detail_id: t.detail_id,
        new_status: t.status,
      })),
    };
    const correctionStatus = reviewHasChanges(payload) ? 'CORRECTED' : 'CHECKED';

    processReviewInBackground({
      previousInspection: editingInspection,
      optimisticInspection: buildOptimisticInspection(editingInspection, correctionStatus),
      payload,
    });

    setEditingInspection(null);
  };

  const calculatedHasFailures = reviewDetails?.trays.some(t => t.status === 'FAIL');
  const formatDateOnly = (dateStr) => {
    if (!dateStr) return 'N/A';
    try {
      const parts = dateStr.split('-');
      if (parts.length === 3) {
        return `${parts[1]}-${parts[2]}`; // MM-DD
      }
      return dateStr;
    } catch {
      return dateStr;
    }
  };

  const formatHour = (inspectionOrScheduleId) => {
    if (inspectionOrScheduleId && typeof inspectionOrScheduleId === 'object') {
      if (inspectionOrScheduleId.scheduled_hour !== null && inspectionOrScheduleId.scheduled_hour !== undefined) {
        return `${String(inspectionOrScheduleId.scheduled_hour).padStart(2, '0')}:00`;
      }
      inspectionOrScheduleId = inspectionOrScheduleId.schedule_id;
    }

    const mapping = {
      1: "10:00",
      2: "12:00",
      3: "14:00",
      4: "16:00",
      5: "18:00",
      6: "20:00"
    };
    return mapping[inspectionOrScheduleId] || 'N/A';
  };

  return (
    <>
      <Header title="Explorador de Datos">
        {user?.role === 'admin' && (
          <button data-testid="dashboard-clear-samples-button" onClick={() => setShowClearSamplesModal(true)} style={{
            backgroundColor: '#FEF2F2',
            borderRadius: '8px',
            padding: '7px 11px 8px 12px',
            display: 'flex',
            gap: '8px',
            alignItems: 'center',
            color: '#B91C1C',
            fontFamily: 'Inter',
            fontSize: '12px',
            fontWeight: 600,
            border: '1px solid #FECACA',
            cursor: 'pointer'
          }}>
            <Trash2 size={16} />
            Limpiar muestras
          </button>
        )}
        <button data-testid="dashboard-export-button" onClick={openExportModal} style={{
          backgroundColor: '#F1F5F9',
          borderRadius: '8px',
          padding: '7px 11px 8px 12px',
          display: 'flex',
          gap: '8px',
          alignItems: 'center',
          color: '#475569',
          fontFamily: 'Inter',
          fontSize: '12px',
          fontWeight: 500,
          border: 'none',
          cursor: 'pointer'
        }}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
            <polyline points="7 10 12 15 17 10" />
            <line x1="12" y1="15" x2="12" y2="3" />
          </svg>
          Exportar Excel
        </button>
        <button data-testid="dashboard-open-manual-audit-button" onClick={() => setShowExecuteModal(true)} style={{
            display: 'flex',
            gap: '8px',
            alignItems: 'center',
            backgroundColor: '#0F172A',
            color: '#FFFFFF',
            padding: '8px 16px',
            borderRadius: '8px',
            fontFamily: 'Inter',
            fontSize: '12px',
            fontWeight: 600,
            border: 'none',
            cursor: 'pointer'
          }}>
            <Zap size={16} />
            Ejecutar Auditoría
          </button>
      </Header>

      <div className="flex-1 flex flex-col relative overflow-hidden h-full">
        {/* Top Filter Bar */}
        <div style={{
          backgroundColor: '#FFFFFF',
          borderBottom: '1px solid #E2E8F0',
          boxShadow: '0px 1px 2px 0px rgba(0, 0, 0, 0.05)',
          display: 'flex',
          gap: '16px',
          alignItems: 'flex-end',
          padding: '15px 32px 17px',
          height: '92px',
          flexShrink: 0
        }}>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', width: '224px' }}>
            <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Rango de Fechas</label>
            <div className="relative group">
              <Calendar className="absolute left-3 top-2.5 text-slate-400 w-4 h-4 z-10" />

              <Flatpickr
                data-testid="filter-date-range"
                ref={datePickerRef}
                options={{
                  mode: "range",
                  locale: Spanish,
                  dateFormat: "Y-m-d",
                  closeOnSelect: false
                }}
                value={filters.fechas}
                onChange={handleDateChange}
                placeholder="Seleccionar..."
                style={{
                  width: '100%',
                  padding: '9px 32px 9px 36px',
                  backgroundColor: '#F8FAFC',
                  border: '1px solid #CBD5E1',
                  borderRadius: '8px',
                  fontFamily: 'Inter',
                  fontSize: '14px',
                  color: '#1E293B',
                  outline: 'none',
                  cursor: 'pointer'
                }}
              />

              {filters.fechas && filters.fechas.length > 0 && (
                <button
                  type="button"
                  onClick={() => {
                    if (datePickerRef.current && datePickerRef.current.flatpickr) {
                      datePickerRef.current.flatpickr.clear();
                    }
                    handleDateChange([]);
                  }}
                  className="absolute right-3 top-2.5 text-slate-400 hover:text-red-500 transition-colors z-10"
                  aria-label="Borrar fechas"
                >
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                    <line x1="18" y1="6" x2="6" y2="18"></line>
                    <line x1="6" y1="6" x2="18" y2="18"></line>
                  </svg>
                </button>
              )}
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', width: '190px' }}>
            <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Sucursal</label>
            <select
              data-testid="filter-station"
              value={filters.locacion}
              onChange={(e) => handleFilterChange('locacion', e.target.value)}
              style={{
                width: '100%', padding: '9px 12px',
                backgroundColor: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: '8px',
                fontFamily: 'Inter', fontSize: '14px', color: '#1E293B', outline: 'none'
              }}>
              <option value="">Todas</option>
              {stations.map(s => (
                <option key={s.id} value={s.id.toString()}>{s.name}</option>
              ))}
            </select>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', width: '160px' }}>
            <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Estado</label>
            <select
              data-testid="filter-status"
              value={filters.estado}
              onChange={(e) => handleFilterChange('estado', e.target.value)}
              style={{
                width: '100%', padding: '9px 12px',
                backgroundColor: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: '8px',
                fontFamily: 'Inter', fontSize: '14px', color: '#1E293B', outline: 'none'
              }}>
              <option value="">Todos</option>
              <option value="INCIDENT">INCIDENT</option>
              <option value="NORMAL">NORMAL</option>
              <option value="ERROR">ERROR</option>
              <option value="NO_VIDEO">NO_VIDEO</option>
            </select>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', width: '160px' }}>
            <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Revisión</label>
            <select
              data-testid="filter-correction-status"
              value={filters.revision}
              onChange={(e) => handleFilterChange('revision', e.target.value)}
              style={{
                width: '100%', padding: '9px 12px',
                backgroundColor: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: '8px',
                fontFamily: 'Inter', fontSize: '14px', color: '#1E293B', outline: 'none'
              }}>
              <option value="">Todos</option>
              <option value="PENDING">PENDIENTE</option>
              <option value="CHECKED">REVISADO</option>
              <option value="CORRECTED">EDITADO</option>
            </select>
          </div>

          <div style={{ flex: 1, display: 'flex', justifyContent: 'flex-end', gap: '16px', alignItems: 'flex-end' }}>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', width: '80px' }}>
              <label style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>Mostrar</label>
              <select
                data-testid="items-per-page"
                value={itemsPerPage}
                onChange={(e) => { setItemsPerPage(Number(e.target.value)); setCurrentPage(1); }}
                style={{
                  width: '3rem', padding: '2px 5px',
                  backgroundColor: '#F8FAFC', border: '1px solid #CBD5E1', borderRadius: '8px',
                  fontFamily: 'Inter', fontSize: '14px', color: '#1E293B', outline: 'none', cursor: 'pointer'
                }}>
                <option value={5}>5</option>
                <option value={10}>10</option>
                <option value={15}>15</option>
                <option value={20}>20</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
              </select>
            </div>
          </div>
        </div>

        {/* Data Table Area */}
        <div style={{ flex: 1, overflow: 'auto', padding: '32px 32px 36px 32px' }}>
          <div style={{
            backgroundColor: '#FFFFFF',
            border: '1px solid #E2E8F0',
            boxShadow: '0px 1px 2px 0px rgba(0, 0, 0, 0.05)',
            borderRadius: '12px',
            overflow: 'hidden',
            position: 'relative'
          }}>
            {loading && (
              <div
                data-testid="audit-table-loading-overlay"
                className="absolute inset-0 bg-white/50 backdrop-blur-sm flex items-center justify-center z-10"
              >
                <Loader2 className="w-8 h-8 animate-spin text-orange-500" />
              </div>
            )}

            <table data-testid="audit-table" style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
              <thead style={{ backgroundColor: '#F8FAFC', borderBottom: '1.11px solid #E2E8F0', height: '50px' }}>
                <tr>
                  <th onClick={() => requestSort('datetime')} style={{ cursor: 'pointer', padding: '0 16px', width: '305px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }} className="hover:bg-slate-100 transition-colors">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>FECHA / HORA {sortConfig.key === 'datetime' ? (sortConfig.direction === 'asc' ? '↑' : '↓') : ''}</div>
                  </th>
                  <th onClick={() => requestSort('station_name')} style={{ cursor: 'pointer', padding: '0 16px', width: '256px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }} className="hover:bg-slate-100 transition-colors">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Sucursal {sortConfig.key === 'station_name' ? (sortConfig.direction === 'asc' ? '↑' : '↓') : ''}</div>
                  </th>
                  <th onClick={() => requestSort('defects')} style={{ cursor: 'pointer', padding: '0 16px', width: '402px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }} className="hover:bg-slate-100 transition-colors">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Defectos Detectados {sortConfig.key === 'defects' ? (sortConfig.direction === 'asc' ? '↑' : '↓') : ''}</div>
                  </th>
                  <th onClick={() => requestSort('status')} style={{ cursor: 'pointer', padding: '0 16px', width: '150px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }} className="hover:bg-slate-100 transition-colors">
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '4px' }}>Estado {sortConfig.key === 'status' ? (sortConfig.direction === 'asc' ? '↑' : '↓') : ''}</div>
                  </th>
                  <th onClick={() => requestSort('correction_status')} style={{ cursor: 'pointer', padding: '0 16px', width: '150px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }} className="hover:bg-slate-100 transition-colors">
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '4px' }}>Revisión {sortConfig.key === 'correction_status' ? (sortConfig.direction === 'asc' ? '↑' : '↓') : ''}</div>
                  </th>
                  <th onClick={() => requestSort('corrected_by_name')} style={{ cursor: 'pointer', padding: '0 16px', width: '200px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }} className="hover:bg-slate-100 transition-colors">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Corregido Por {sortConfig.key === 'corrected_by_name' ? (sortConfig.direction === 'asc' ? '↑' : '↓') : ''}</div>
                  </th>
                  <th onClick={() => requestSort('corrected_at')} style={{ cursor: 'pointer', padding: '0 16px', width: '150px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }} className="hover:bg-slate-100 transition-colors">
                    <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Fecha Corrección {sortConfig.key === 'corrected_at' ? (sortConfig.direction === 'asc' ? '↑' : '↓') : ''}</div>
                  </th>
                  <th style={{ padding: '0 16px', width: '100px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase', textAlign: 'right', paddingRight: '45px' }}>Acción</th>
                </tr>
              </thead>
              <tbody style={{ fontFamily: 'Inter', fontSize: '14px', color: '#475569' }}>
                {paginatedInspections.map((insp, i) => (
                  <tr key={insp.inspection_id} data-testid="audit-row" data-inspection-id={insp.inspection_id} data-status={insp.status || ''} data-correction-status={insp.correction_status || ''} data-station-name={insp.station_name || ''} data-inspection-date={insp.inspection_date || ''} data-schedule-id={insp.schedule_id || ''} data-scheduled-hour={insp.scheduled_hour ?? ''} style={{ borderTop: i > 0 ? '1.11px solid #F1F5F9' : 'none', height: '74px' }} className="hover:bg-slate-50 transition-colors group">
                    <td data-testid="audit-row-date-time" style={{ padding: '0 16px' }}>
                      {formatDateOnly(insp.inspection_date)} / {formatHour(insp)}
                    </td>

                    <td data-testid="audit-row-station" style={{ padding: '0 16px' }}>{insp.station_name || 'N/A'}</td>

                    <td data-testid="audit-row-defects" style={{ padding: '0 16px' }}>
                      <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                        {insp.detected_defects?.length > 0 ? (
                          insp.detected_defects.map(d => (
                            <span key={d} data-testid="audit-row-defect" style={{
                              padding: '2px 8px', borderRadius: '4px',
                              backgroundColor: '#FEE2E2', border: '1px solid #FECACA',
                              color: '#DC2626', fontFamily: 'Inter', fontSize: '10px', fontWeight: 700
                            }}>
                              {d}
                            </span>
                          ))
                        ) : (
                          <span style={{ color: '#94A3B8', fontFamily: 'Inter', fontSize: '12px', fontStyle: 'italic' }}>Ninguno</span>
                        )}
                      </div>
                    </td>

                    <td data-testid="audit-row-status" style={{ padding: '0 16px', textAlign: 'center' }}>
                      <span style={{
                        padding: '3px 12px', borderRadius: '9999px',
                        backgroundColor:
                          insp.status === 'NORMAL' ? '#D1FAE5' :
                            insp.status === 'INCIDENT' ? '#FEE2E2' :
                              insp.status === 'ERROR' ? '#FFEDD5' :
                                insp.status === 'NO_VIDEO' ? '#DBEAFE' : '#F1F5F9',
                        color:
                          insp.status === 'NORMAL' ? '#059669' :
                            insp.status === 'INCIDENT' ? '#DC2626' :
                              insp.status === 'ERROR' ? '#C2410C' :
                                insp.status === 'NO_VIDEO' ? '#2563EB' : '#475569',
                        fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, display: 'inline-block'
                      }}>
                        {insp.status || 'N/A'}
                      </span>
                    </td>

                    <td data-testid="audit-row-correction-status" style={{ padding: '0 16px', textAlign: 'center' }}>
                      <span style={{
                        padding: '3px 12px', borderRadius: '9999px',
                        backgroundColor: insp.correction_status === 'CORRECTED' ? '#D1FAE5' :
                          insp.correction_status === 'CHECKED' ? '#DBEAFE' : '#D8D8D8',
                        color: insp.correction_status === 'CORRECTED' ? '#059669' :
                          insp.correction_status === 'CHECKED' ? '#2563EB' : '#727272',
                        fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, display: 'inline-block'
                      }}>
                        {insp.correction_status === 'CORRECTED' ? 'EDITADO' :
                          insp.correction_status === 'CHECKED' ? 'REVISADO' : 'PENDIENTE'}
                      </span>
                    </td>

                    <td data-testid="audit-row-corrected-by" style={{ padding: '0 16px' }}>
                      <span style={{ color: '#475569', fontWeight: 500 }}>
                        {insp.corrected_by_name || '-'}
                      </span>
                    </td>

                    <td data-testid="audit-row-corrected-at" style={{ padding: '0 16px' }}>
                      <span style={{ color: '#64748B' }}>
                        {insp.corrected_at ? new Date(insp.corrected_at).toLocaleString('es-EC', { dateStyle: 'short', timeStyle: 'short' }) : '-'}
                      </span>
                    </td>

                    <td style={{ padding: '0 16px', textAlign: 'right', paddingRight: '45px' }}>
                      <button data-testid="audit-row-review-button" onClick={() => openEditModal(insp)} className="text-slate-400 hover:text-orange-600 transition-colors" title="Corregir IA" style={{ display: 'inline-flex', padding: '4px' }}>
                        <Pencil className="w-4 h-4" />
                      </button>
                    </td>
                  </tr>
                ))}

                {paginatedInspections.length === 0 && !loading && (
                  <tr>
                    <td data-testid="audit-empty-state" colSpan="8" style={{ padding: '48px', textAlign: 'center', color: '#94A3B8' }}>
                      No se encontraron inspecciones con estos filtros.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Pagination */}
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '24px' }}>
            <span data-testid="pagination-summary" style={{ color: '#64748B', fontFamily: 'Inter', fontSize: '12px' }}>
              Mostrando {totalItems === 0 ? 0 : (currentPage - 1) * itemsPerPage + 1}-{Math.min(currentPage * itemsPerPage, totalItems)} de {totalItems} resultados
              {' · '}INCIDENT: {statistics.by_status?.INCIDENT || 0}
              {' · '}ERROR: {statistics.by_status?.ERROR || 0}
              {' · '}NO_VIDEO: {statistics.by_status?.NO_VIDEO || 0}
            </span>
            <div style={{ display: 'flex', gap: '8px' }}>
              <button
                data-testid="pagination-prev"
                onClick={() => currentPage > 1 && setCurrentPage(currentPage - 1)}
                disabled={currentPage === 1}
                style={{
                  padding: '5px 13px', border: '1px solid #CBD5E1', borderRadius: '4px',
                  backgroundColor: 'transparent', color: '#64748B', fontFamily: 'Inter', fontSize: '12px',
                  cursor: currentPage === 1 ? 'not-allowed' : 'pointer', opacity: currentPage === 1 ? 0.5 : 1
                }}
              >Anterior</button>

              {visiblePageNumbers.map((pageNum) => {
                const isActive = pageNum === currentPage;
                return (
                  <button
                    key={pageNum}
                    onClick={() => setCurrentPage(pageNum)}
                    style={{
                      width: '32px', height: '26px', border: '1px solid #CBD5E1', borderRadius: '4px',
                      backgroundColor: isActive ? '#1E293B' : 'transparent',
                      color: isActive ? '#FFFFFF' : '#64748B', fontFamily: 'Inter', fontSize: '12px',
                      cursor: 'pointer'
                    }}
                  >{pageNum}</button>
                );
              })}

              <button
                data-testid="pagination-next"
                onClick={() => setCurrentPage(currentPage + 1)}
                disabled={!hasMorePages}
                style={{
                  padding: '5px 13px', border: '1px solid #CBD5E1', borderRadius: '4px',
                  backgroundColor: 'transparent', color: '#64748B', fontFamily: 'Inter', fontSize: '12px',
                  cursor: !hasMorePages ? 'not-allowed' : 'pointer', opacity: !hasMorePages ? 0.5 : 1
                }}
              >Siguiente</button>
            </div>
          </div>
        </div>

        {/* MODAL: Ver Imagen Grande */}
        {viewingImage && (
          <div className="fixed inset-0 bg-black/80 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-in fade-in" onClick={() => setViewingImage(null)}>
            <div className="relative max-w-4xl max-h-[90vh]" onClick={e => e.stopPropagation()}>
              <button onClick={() => setViewingImage(null)} className="absolute -top-10 right-0 text-white/70 hover:text-white transition-colors">
                <X className="w-8 h-8" />
              </button>
              <ProtectedImage
                src={viewingImage.screenshot_url}
                alt="Fullscreen"
                className="max-w-full max-h-[85vh] object-contain rounded-lg shadow-2xl"
              />
              <div className="absolute bottom-4 left-4 bg-black/60 text-white px-4 py-2 rounded-lg text-sm backdrop-blur-md">
                <span className="font-mono font-bold">#INSP{viewingImage.inspection_id}</span>
                <span className="mx-2">•</span>
                <span>{viewingImage.station_name}</span>
                <span className="mx-2">•</span>
                <span className={
                  viewingImage.status === 'NORMAL' ? 'text-emerald-400' :
                    viewingImage.status === 'INCIDENT' ? 'text-red-400' :
                      viewingImage.status === 'ERROR' ? 'text-orange-400' :
                        viewingImage.status === 'NO_VIDEO' ? 'text-blue-400' : 'text-slate-400'
                }>
                  {viewingImage.status || 'N/A'}
                </span>
              </div>
            </div>
          </div>
        )}

        {/* MODAL: Edición de Inspección */}
        {editingInspection && (() => {
          const currentIndex = filteredAndSortedInspections.findIndex(i => i.inspection_id === editingInspection.inspection_id);
          const hasPrev = currentIndex > 0;
          const hasNext = currentIndex >= 0 && currentIndex < filteredAndSortedInspections.length - 1;
          const prevHour = hasPrev ? formatHour(filteredAndSortedInspections[currentIndex - 1]) : '';
          const nextHour = hasNext ? formatHour(filteredAndSortedInspections[currentIndex + 1]) : '';

          return (
            <div className="fixed inset-0 bg-slate-900/50 backdrop-blur-sm z-50 flex items-center justify-center p-4 animate-in fade-in" data-testid="review-modal">

              <div className="flex items-center justify-center w-full max-w-[1050px] gap-6" onClick={e => e.stopPropagation()}>
                {/* Left Arrow */}
                <button
                  data-testid="review-prev-button"
                  onClick={(e) => { e.stopPropagation(); handlePrev(); }}
                  disabled={!hasPrev}
                  title={hasPrev ? `Ir a auditoría de las ${prevHour}` : ''}
                  className="p-3 rounded-full bg-white/10 hover:bg-white/20 text-white disabled:opacity-30 transition-all z-[60]"
                >
                  <ChevronLeft className="w-15 h-15" />
                </button>

                <div className="bg-white w-full max-w-[900px] h-full max-h-[700px] rounded-[16px] shadow-2xl flex flex-col animate-in zoom-in-95 duration-200 overflow-hidden">

                  {/* Header */}
                  <div className="px-8 py-5 border-b border-slate-200">
                    <h2 className="text-[18px] font-bold text-[#334155]" style={{ padding: '10px 0px 10px 30px' }}>
                      Revision de Auditoría {formatDateOnly(editingInspection.inspection_date)} a las {formatHour(editingInspection)}
                    </h2>
                  </div>

                  {/* Body */}
                  <div className="p-8 flex flex-col gap-4 " style={{ padding: '10px 20px 10px 20px' }}>

                    {/* Top Row: Video & Ingredients */}
                    <div className="flex gap-12">
                      {/* Left: Video Box */}
                      <div className="flex-1 flex flex-col gap-3">
                        <div className="flex-1 border border-slate-200 rounded-[12px] bg-black flex items-center justify-center overflow-hidden relative min-h-[300px]" style={{ boxShadow: '0px 2px 1px rgba(0, 0, 0, 0.05)' }}>
                          {reviewDetails?.video_url && reviewDetails.video_url !== 'N/A' ? (
                            <video
                              data-testid="review-video"
                              ref={videoRef}
                              src={reviewDetails.video_url}
                              controls
                              crossOrigin="anonymous"
                              className="w-full h-full object-contain"
                              onTimeUpdate={() => videoRef.current && setNewSecond(videoRef.current.currentTime)}
                              onPlay={() => setVideoChanged(true)}
                              onSeeked={() => setVideoChanged(true)}
                            />
                          ) : (
                            <div className="bg-white w-full h-full flex items-center justify-center" data-testid="review-no-video">
                              {loadingDetails ? <Loader2 className="w-12 h-12 animate-spin text-slate-300" /> : <ImageOff className="w-12 h-12 text-slate-300" />}
                            </div>
                          )}
                        </div>
                      </div>

                      {/* Right: Ingredients List */}
                      <div className="w-[15rem] flex flex-col gap-2">
                        {loadingDetails ? (
                          <div className="flex justify-center">
                            <Loader2 className="w-8 h-8 animate-spin text-[#2B798A]" />
                          </div>
                        ) : reviewDetails?.trays.map((tray) => {
                          const isPass = tray.status === 'PASS';
                          const colorHex = isPass ? '#2A8E71' : '#C32644';
                          return (
                            <button
                              data-testid="ingredient-toggle"
                              data-detail-id={tray.detail_id}
                              data-category-name={tray.category_name}
                              data-status={tray.status}
                              key={tray.detail_id}
                              onClick={() => toggleIngredientStatus(tray.detail_id)}
                              className="w-full flex rounded-full overflow-hidden border items-stretch transition-transform active:scale-95"
                              style={{ borderColor: colorHex, borderWidth: '1.5px', boxShadow: '0px 2px 1px rgba(0, 0, 0, 0.1)' }}
                            >
                              <div className="flex-1 bg-white font-semibold text-[16px] flex items-center justify-start" style={{ color: colorHex, padding: '3px 0px 3px 20px' }}>
                                {tray.category_name.charAt(0).toUpperCase() + tray.category_name.slice(1).toLowerCase()}
                              </div>
                              <div className="w-[110px] py-3 px-4 font-bold text-white text-[20px] flex items-center justify-center" style={{ backgroundColor: colorHex }}>
                                {isPass ? 'PASS' : 'FAIL'}
                              </div>
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    {/* Bottom: Comment Textarea */}
                    <div className="flex flex-col gap-3 mt-4">
                      <label className="text-[16px] font-medium text-[#475569]">
                        Comentario (Opcional)
                      </label>
                      <textarea
                        data-testid="review-comment"
                        value={comment}
                        onChange={(e) => setComment(e.target.value)}
                        placeholder="Escriba su comentario aquí"
                        style={{ boxShadow: '0px 2px 1px rgba(0, 0, 0, 0.05)', padding: '10px 20px' }}
                        className="w-full h-[140px] p-5 bg-white border border-slate-200 rounded-[12px] text-[16px] text-[#475569] focus:ring-2 focus:ring-[#2B798A] outline-none transition-all resize-none"
                      />
                    </div>

                    {/* Footer Actions */}
                    <div className="flex justify-end gap-6 mt-6" >
                      <button
                        data-testid="review-back-button"
                        onClick={handleCancelAndReview}
                        className="rounded-[12px] border-2 font-bold text-[16px] transition-colors hover:bg-slate-50 tracking-wide"
                        style={{ borderColor: '#2B798A', color: '#2B798A', padding: '7px', minWidth: '160px', boxShadow: '1px 2px 1px rgba(0, 0, 0, 0.15)', cursor: 'pointer' }}
                      >
                        REGRESAR
                      </button>
                      <button
                        data-testid="review-save-button"
                        onClick={handleSaveReview}
                        disabled={loadingDetails}
                        className="rounded-[12px] font-bold text-[16px] text-white transition-colors hover:opacity-90 flex items-center justify-center gap-2 tracking-wide"
                        style={{ backgroundColor: '#2B798A', minWidth: '160px', boxShadow: '1px 2px 1px rgba(0, 0, 0, 0.15)' }}
                      >
                        GUARDAR
                      </button>
                    </div>
                  </div>
                </div>

                {/* Right Arrow */}
                <button
                  data-testid="review-next-button"
                  onClick={(e) => { e.stopPropagation(); handleNext(); }}
                  disabled={!hasNext}
                  title={hasNext ? `Ir a auditoría de las ${nextHour}` : ''}
                  className="p-3 rounded-full bg-white/10 hover:bg-white/20 text-white disabled:opacity-30 transition-all z-[60]"
                >
                  <ChevronRight className="w-15 h-15" />
                </button>
              </div>
            </div>
          );
        })()}
      </div>

      <style dangerouslySetInnerHTML={{
        __html: `
        .animate-in { animation: fadeIn 0.2s ease-out; }
        .zoom-in-95 { animation: zoomIn 0.2s ease-out; }
        @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
        @keyframes zoomIn { from { opacity: 0; transform: scale(0.95); } to { opacity: 1; transform: scale(1); } }
      `}} />

      <Modal
        isOpen={showClearSamplesModal}
        onClose={() => !clearingSamples && setShowClearSamplesModal(false)}
        title="Limpiar muestras"
        maxWidth="520px"
        footer={(
          <div className="flex justify-end gap-4 w-full">
            <button
              data-testid="clear-samples-cancel-button"
              onClick={() => setShowClearSamplesModal(false)}
              disabled={clearingSamples}
              className="font-bold transition-colors hover:bg-slate-50"
              style={{ border: '1px solid #CBD5E1', borderRadius: '8px', color: '#475569', padding: '10px 16px', minWidth: '120px', cursor: clearingSamples ? 'not-allowed' : 'pointer' }}
            >
              CANCELAR
            </button>
            <button
              data-testid="clear-samples-confirm-button"
              onClick={handleClearSamples}
              disabled={clearingSamples}
              className="font-bold text-white transition-colors hover:opacity-90 flex items-center justify-center gap-2"
              style={{ backgroundColor: '#B91C1C', borderRadius: '8px', padding: '10px 16px', minWidth: '160px', cursor: clearingSamples ? 'not-allowed' : 'pointer' }}
            >
              {clearingSamples ? (
                <>
                  <Loader2 size={16} className="animate-spin" />
                  LIMPIANDO...
                </>
              ) : 'LIMPIAR'}
            </button>
          </div>
        )}
      >
        <div style={{
          padding: '14px 16px',
          backgroundColor: '#FEF2F2',
          border: '1px solid #FECACA',
          borderRadius: '8px',
          color: '#7F1D1D',
          fontSize: '14px',
          lineHeight: '20px',
          fontWeight: 500
        }}>
          Se eliminarán todas las filas de inspection e inspection_details y los nuevos IDs volverán a iniciar desde 1.
        </div>
      </Modal>

      <Modal
        isOpen={showExportModal}
        onClose={() => !exportingExcel && setShowExportModal(false)}
        title="Exportar reporte Excel"
        maxWidth="980px"
        footer={(
          <>
          <div className="flex justify-end gap-6 mt-6" >
            <button
              data-testid="export-modal-secondary-button"
              onClick={() => setShowExportModal(false)}
              disabled={exportingExcel}
              className="rounded-[12px] border-2 font-bold text-[16px] transition-colors hover:bg-slate-50 tracking-wide"
              style={{ borderColor: '#2B798A', color: '#2B798A', padding: '7px', minWidth: '160px', boxShadow: '1px 2px 1px rgba(0, 0, 0, 0.15)', cursor: 'pointer' }}
            >
              CANCELAR
            </button>
            <button
              data-testid="export-download-button"
              onClick={handleExportExcel}
              disabled={exportingExcel}
              className="rounded-[12px] font-bold text-[16px] text-white transition-colors hover:opacity-90 flex items-center justify-center gap-2 tracking-wide"
              style={{ backgroundColor: '#2B798A', minWidth: '160px', boxShadow: '1px 2px 1px rgba(0, 0, 0, 0.15)' }}
            >
              {exportingExcel ? 'EXPORTANDO...' : 'DESCARGAR'}
            </button>
            </div>
          </>
        )}
      >
        <div style={{
          padding: '14px 16px', marginBottom: '18px', backgroundColor: '#F8FAFC',
          border: '1px solid #E2E8F0', borderRadius: '12px'
        }}>
          <p style={{ margin: 0, fontSize: '14px', fontWeight: 700, color: '#334155', lineHeight: '20px' }}>
            Previsualización del archivo a exportar
          </p>
          <p style={{ margin: '4px 0 0', fontSize: '13px', fontWeight: 500, color: '#64748B', lineHeight: '20px' }}>
            El reporte se generará con todos los registros que cumplan los filtros aplicados actualmente.
          </p>
        </div>

        <h3 style={{
          margin: '0 0 12px', fontSize: '12px', fontWeight: 700, color: '#64748B',
          lineHeight: '16px', textTransform: 'uppercase', letterSpacing: '0.025em'
        }}>
          Vista previa — hasta 25 registros
        </h3>

        <div style={{
          width: '100%', maxHeight: '340px', overflow: 'auto', backgroundColor: '#FFFFFF',
          border: '1px solid #E2E8F0', borderRadius: '12px'
        }}>
          <table data-testid="export-preview-table" style={{ width: '100%', minWidth: '860px', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead>
              <tr style={{ backgroundColor: '#F8FAFC' }}>
                {['Estado de incidente', 'Tipo de incidente', 'Captura del incidente', 'Observación', 'Analista'].map((header) => (
                  <th key={header} style={{
                    position: 'sticky', top: 0, zIndex: 1, backgroundColor: '#F8FAFC',
                    padding: '14px 16px', borderBottom: '1px solid #E2E8F0',
                    fontSize: '12px', fontWeight: 700, color: '#64748B',
                    lineHeight: '16px', textTransform: 'uppercase', whiteSpace: 'nowrap'
                  }}>
                    {header}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {loadingExportPreview ? (
                <tr>
                  <td colSpan={5} style={{ padding: '42px', textAlign: 'center', color: '#64748B' }}>
                    <Loader2 className="w-6 h-6 animate-spin mx-auto mb-2 text-orange-500" />
                    Cargando registros...
                  </td>
                </tr>
              ) : exportPreview.length === 0 ? (
                <tr>
                  <td colSpan={5} style={{ padding: '42px', textAlign: 'center', color: '#94A3B8' }}>
                    No hay registros que cumplan los filtros actuales.
                  </td>
                </tr>
              ) : exportPreview.map((row, index) => (
                <tr key={`${row.capture_url}-${index}`} data-testid="export-preview-row" data-incident-status={row.incident_status} data-incident-type={row.incident_type} data-capture-url={row.capture_url} data-observation={row.observation} data-analyst={row.analyst}>
                  <td data-testid="export-preview-incident-status" style={{ padding: '16px', borderBottom: '1px solid #F1F5F9', color: '#334155', whiteSpace: 'nowrap' }}>
                    {row.incident_status}
                  </td>
                  <td data-testid="export-preview-incident-type" style={{ padding: '16px', borderBottom: '1px solid #F1F5F9', color: '#334155', whiteSpace: 'nowrap' }}>
                    {row.incident_type}
                  </td>
                  <td data-testid="export-preview-capture-url" style={{ padding: '16px', borderBottom: '1px solid #F1F5F9' }}>
                    {row.capture_url ? (
                      <a
                        href={row.capture_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        title={row.capture_url}
                        style={{
                          display: 'block', maxWidth: '260px', overflow: 'hidden',
                          color: '#334155', textOverflow: 'ellipsis', whiteSpace: 'nowrap',
                          textDecoration: 'underline', textUnderlineOffset: '3px'
                        }}
                      >
                        {row.capture_url}
                      </a>
                    ) : <span style={{ color: '#94A3B8' }}>—</span>}
                  </td>
                  <td data-testid="export-preview-observation" style={{ padding: '16px', borderBottom: '1px solid #F1F5F9', color: '#334155' }}>
                    {row.observation || <span style={{ color: '#94A3B8' }}>—</span>}
                  </td>
                  <td data-testid="export-preview-analyst" style={{ padding: '16px', borderBottom: '1px solid #F1F5F9', color: '#334155', whiteSpace: 'nowrap' }}>
                    {row.analyst || <span style={{ color: '#94A3B8' }}>—</span>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Modal>

      {/* Auditor Execute Modal */}
      {showExecuteModal && (
        <Modal
          isOpen={showExecuteModal}
          onClose={() => setShowExecuteModal(false)}
          title="Ejecutar Modelo"
          maxWidth="600px"
        >
          <AuditorExecutePage 
            isModal={true} 
            onClose={(success) => {
              setShowExecuteModal(false);
              if (success === true) {
                fetchInspections();
              }
            }} 
          />
        </Modal>
      )}
    </>
  );
}
