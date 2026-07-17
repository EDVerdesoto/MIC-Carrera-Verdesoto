import { useState, useEffect } from 'react';
import Header from '../components/layout/Header';
import { useToast } from '../components/ui/Toast';
import { usersAPI, catalogAPI } from '../api/api';
import { Loader2 } from 'lucide-react';

export default function AdminUsersPage() {
  const toast = useToast();
  const [users, setUsers] = useState([]);
  const [assignments, setAssignments] = useState([]);
  const [stations, setStations] = useState([]);
  const [auditTypes, setAuditTypes] = useState([]);
  const [loading, setLoading] = useState(true);

  const fetchData = async () => {
    setLoading(true);
    try {
      const [usersRes, assignmentsRes, stationsRes, auditTypesRes] = await Promise.all([
        usersAPI.list(),
        catalogAPI.getAssignments(),
        catalogAPI.getStations(),
        catalogAPI.getAuditTypes()
      ]);
      setUsers(Array.isArray(usersRes.data) ? usersRes.data : usersRes.data?.users || []);
      setAssignments(assignmentsRes.data || []);
      setStations(stationsRes.data || []);
      setAuditTypes(auditTypesRes.data || []);
    } catch (err) {
      toast.error('Error al cargar datos');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const getUserAssignments = (userId) => {
    return assignments.filter(a => a.auditor_id === userId);
  };

  const getStationName = (id) => stations.find(s => s.id === id)?.name || 'Desconocida';
  const getAuditTypeName = (id) => auditTypes.find(a => a.id === id)?.name || 'Desconocido';

  return (
    <>
      <Header title="Usuarios" />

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
          <table data-testid="admin-users-table" style={{ width: '100%', borderCollapse: 'collapse', textAlign: 'left' }}>
            <thead style={{ backgroundColor: '#F8FAFC', borderBottom: '1.11px solid #E2E8F0', height: '50px' }}>
              <tr>
                <th style={{ padding: '0 16px',  color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>#</div>
                </th>
                <th style={{ padding: '0',  color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '4px' }}>Nombre</div>
                </th>
                <th style={{ padding: '0 16px',  color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', gap: '4px' }}>Rol</div>
                </th>
                <th style={{ padding: '0 16px', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', gap: '4px' }}>Auditoría</div>
                </th>
                <th style={{ padding: '0', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', gap: '4px' }}>Sucursal - Estación</div>
                </th>
                <th style={{ padding: '0', color: '#64748B', fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, textTransform: 'uppercase' }}>
                  <div style={{ display: 'flex', gap: '4px' }}>Estado</div>
                </th>
              </tr>
            </thead>
            <tbody style={{ fontFamily: 'Inter', fontSize: '14px', color: '#475569' }}>
              {users.map((user, i) => {
                const userAssignments = getUserAssignments(user.id);
                // Get unique audit types and stations for this user (only from ACTIVE assignments, or from all?)
                const activeAssignments = userAssignments.filter(a => a.status === 'ACTIVE');
                const userAuditTypes = [...new Set(activeAssignments.map(a => getAuditTypeName(a.audit_type_id)))];
                const userStations = [...new Set(activeAssignments.map(a => getStationName(a.station_id)))];
                
                let userStatus = 'N/A';
                if (userAssignments.length > 0) {
                  userStatus = activeAssignments.length > 0 ? 'ACTIVE' : 'INACTIVE';
                }

                return (
                  <tr key={user.id || i} data-testid="admin-user-row" data-user-id={user.id || ''} data-role={user.role || ''} style={{ borderTop: i > 0 ? '1.11px solid #F1F5F9' : 'none', height: '74px' }} className="hover:bg-slate-50 transition-colors group">
                    <td style={{ padding: '0 16px' }}>{i + 1}</td>

                    <td style={{ padding: '0' }}>
                      <div className="flex items-center gap-3">
                        <div className="w-8 h-8 bg-slate-200 rounded-full flex items-center justify-center flex-shrink-0">
                          <span className="text-xs font-bold text-slate-600">
                            {(user.full_name || user.email || '?')
                              .split(' ')
                              .map((n) => n[0])
                              .join('')
                              .toUpperCase()
                              .slice(0, 2)}
                          </span>
                        </div>
                        <span className="font-medium text-slate-800">
                          {user.full_name || '—'}
                        </span>
                      </div>
                    </td>

                    <td style={{ padding: '0 16px'}}>
                      <span style={{
                        color: user.role === 'admin' ? '#0284C7' : '#1E293B',
                        fontFamily: 'Inter', fontSize: '14px', fontWeight: user.role === 'admin' ? 700 : 500, display: 'inline-block'
                      }}>
                        {user.role?.toUpperCase()}
                      </span>
                    </td>

                    <td style={{ padding: '0 16px' }}>
                      {userAuditTypes.length > 0 ? (
                        <div className="flex flex-wrap gap-2">
                          {userAuditTypes.map((audit, idx) => (
                            <span key={idx} style={{
                              color: '#000000ff', fontFamily: 'Inter', fontSize: '14px', fontWeight: 400
                            }}>
                              {audit}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span style={{ color: '#94A3B8', fontStyle: 'italic' }}>Sin auditoría activa</span>
                      )}
                    </td>

                    <td style={{ padding: '0' }}>
                      {userStations.length > 0 ? (
                        <div className="flex flex-wrap gap-2">
                          {userStations.map((station, idx) => (
                            <span key={idx} style={{
                              color: '#000000ff', fontFamily: 'Inter', fontSize: '14px', fontWeight: 400
                            }}>
                              {station}
                            </span>
                          ))}
                        </div>
                      ) : (
                        <span style={{ color: '#94A3B8', fontStyle: 'italic' }}>Sin asignar</span>
                      )}
                    </td>
                    <td style={{ padding: '0'}}>
                      <span style={{
                        padding: '3px 12px', borderRadius: '9999px',
                        backgroundColor: userStatus === 'ACTIVE' ? '#D1FAE5' : userStatus === 'INACTIVE' ? '#FEE2E2' : '#F1F5F9',
                        color: userStatus === 'ACTIVE' ? '#059669' : userStatus === 'INACTIVE' ? '#DC2626' : '#64748B',
                        fontFamily: 'Inter', fontSize: '12px', fontWeight: 700, display: 'inline-block'
                      }}>
                      {userStatus}
                      </span>
                    </td>
                  </tr>
                );
              })}

              {users.length === 0 && !loading && (
                <tr>
                  <td colSpan="6" style={{ padding: '48px', textAlign: 'center', color: '#94A3B8' }}>
                    No se encontraron usuarios.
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
