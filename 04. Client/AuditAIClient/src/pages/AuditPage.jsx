import { useState, useEffect } from 'react';
import Header from '../components/layout/Header';
import { useToast } from '../components/ui/Toast';
import { catalogAPI } from '../api/api';
import { Loader2 } from 'lucide-react';

export default function AuditPage() {
  const toast = useToast();

  const [assignments, setAssignments] = useState([]);
  const [stations, setStations] = useState([]);
  const [auditTypes, setAuditTypes] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [stationsRes, auditTypesRes, assignmentsRes] = await Promise.all([
        catalogAPI.getStations(),
        catalogAPI.getAuditTypes(),
        catalogAPI.getAssignments()
      ]);
      setStations(stationsRes.data || []);
      setAuditTypes(auditTypesRes.data || []);
      setAssignments(assignmentsRes.data || []);
    } catch (err) {
      toast.error('Error al cargar datos de asignaciones');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const getStationName = (id) => stations.find(s => s.id === id)?.name || 'Desconocida';
  const getAuditType = (id) => auditTypes.find(a => a.id === id) || {};

  const activeAssignments = assignments.filter(a => a.status === 'ACTIVE');
  
  // Deduplicate by station_id and audit_type_id to only show available audits per station
  const uniqueAssignments = [];
  const seen = new Set();
  
  for (const a of activeAssignments) {
    const key = `${a.station_id}-${a.audit_type_id}`;
    if (!seen.has(key)) {
      seen.add(key);
      uniqueAssignments.push(a);
    }
  }

  return (
    <>
      <Header title="Auditorías Disponibles" />

      {/* Data Table Area */}
      <div style={{ flex: 1, overflow: 'auto', padding: '32px 32px 36px 32px', position: 'relative' }}>
        {loading && (
          <div className="absolute inset-0 bg-white/50 backdrop-blur-sm flex items-center justify-center z-10">
            <Loader2 className="w-8 h-8 animate-spin text-orange-500" />
          </div>
        )}

        <div style={{
          backgroundColor: '#FFFFFF',
          border: '1px solid #E2E8F0',
          boxShadow: '0px 1px 2px 0px rgba(0, 0, 0, 0.05)',
          borderRadius: '12px',
          overflow: 'hidden'
        }}>
          <table data-testid="admin-audits-table" style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead style={{ backgroundColor: '#F8FAFC', borderBottom: '1.11px solid #E2E8F0', height: '50px' }}>
              <tr>
                <th style={{ padding: '0 16px', width: '120px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>ID Asignación</div>
                </th>
                <th style={{ padding: '0 16px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Estación</div>
                </th>
                <th style={{ padding: '0 16px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Tipo Auditoría</div>
                </th>
                <th style={{ padding: '0 16px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Descripción</div>
                </th>
                <th style={{ padding: '0 16px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Metodologías</div>
                </th>
              </tr>
            </thead>
            <tbody style={{ fontFamily: 'Inter', fontSize: '14px', color: '#475569' }}>
              {uniqueAssignments.map((assignment, i) => {
                const audit = getAuditType(assignment.audit_type_id);
                return (
                  <tr key={assignment.id || i} data-testid="admin-audit-row" data-assignment-id={assignment.id || ''} data-station-id={assignment.station_id || ''} data-audit-type-id={assignment.audit_type_id || ''} style={{ borderTop: i > 0 ? '1.11px solid #F1F5F9' : 'none' }} className="hover:bg-slate-50 transition-colors group">
                    <td style={{ padding: '12px 16px', verticalAlign: 'top', whiteSpace: 'normal', wordBreak: 'break-word' }}>#{assignment.id}</td>

                    <td style={{ padding: '12px 16px', verticalAlign: 'top', whiteSpace: 'normal', wordBreak: 'break-word' }}>
                      <span className="font-medium text-slate-800">
                        {getStationName(assignment.station_id)}
                      </span>
                    </td>

                    <td style={{ padding: '12px 16px', verticalAlign: 'top', whiteSpace: 'normal', wordBreak: 'break-word' }}>{audit.name || 'Desconocido'}</td>

                    <td style={{ padding: '12px 16px', verticalAlign: 'top', whiteSpace: 'normal', wordBreak: 'break-word' }}>
                      <p className="text-sm text-slate-500 whitespace-normal break-words" title={audit.description || 'Sin descripción'}>
                        {audit.description || <span className="italic text-slate-400">Sin descripción</span>}
                      </p>
                    </td>

                    <td style={{ padding: '12px 16px', verticalAlign: 'top', whiteSpace: 'normal', wordBreak: 'break-word' }}>
                      <p className="text-sm text-slate-500 whitespace-normal break-words" title={audit.methodology || 'Sin metodología'}>
                        {audit.methodology || <span className="italic text-slate-400">Sin metodología</span>}
                      </p>
                    </td>
                  </tr>
                );
              })}

              {uniqueAssignments.length === 0 && !loading && (
                <tr>
                  <td colSpan="5" style={{ padding: '48px', textAlign: 'center', color: '#94A3B8' }}>
                    No se encontraron asignaciones activas.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}


