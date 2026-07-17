import { NavLink, useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import gritseeLogoSrc from '../../assets/gritsee_logo.png';

/**
 * Sidebar — Figma-faithful left navigation.
 * Width: 256px, border-right #E2E8F0, shadow-card.
 * Logo area: padding 24px 32px 24px 24px, gap 12px.
 * Nav links: 48px tall, border-radius 12px, active=orange bg.
 * User area: border-top, avatar circle 32px.
 */

const navLinks = [
  {
    to: '/',
    label: 'Dashboard',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2V6zM14 6a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2V6zM4 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2H6a2 2 0 01-2-2v-2zM14 16a2 2 0 012-2h2a2 2 0 012 2v2a2 2 0 01-2 2h-2a2 2 0 01-2-2v-2z" />
      </svg>
    ),
    roles: ['admin', 'auditor'],
  },
  {
    to: '/admin/users',
    label: 'Usuarios',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 4.354a4 4 0 110 5.292M15 21H3v-1a6 6 0 0112 0v1zm0 0h6v-1a6 6 0 00-9-5.197m13.5-9a2.5 2.5 0 11-5 0 2.5 2.5 0 015 0z" />
      </svg>
    ),
    roles: ['admin'],
  },
  {
    to: '/admin/assign',
    label: 'Auditorías',
    icon: (
      <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 5H7a2 2 0 00-2 2v12a2 2 0 002 2h10a2 2 0 002-2V7a2 2 0 00-2-2h-2M9 5a2 2 0 002 2h2a2 2 0 002-2M9 5a2 2 0 012-2h2a2 2 0 012 2m-6 9l2 2 4-4" />
      </svg>
    ),
    roles: ['admin'],
  },
];

export default function Sidebar() {
  const { user, logout, isAdmin } = useAuth();
  const navigate = useNavigate();

  const filteredLinks = navLinks.filter(
    (link) => link.roles.includes(user?.role) || isAdmin
  );

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const initials = user?.full_name
    ? user.full_name
        .split(' ')
        .map((n) => n[0])
        .join('')
        .toUpperCase()
        .slice(0, 2)
    : user?.email?.slice(0, 2).toUpperCase() || 'U';

  return (
    <aside
      className="h-screen bg-white flex flex-col justify-between flex-shrink-0"
      style={{
        width: '256px',
        minWidth: '256px',
        borderRight: '1px solid #E2E8F0',
        boxShadow: '0px 1px 2px rgba(0, 0, 0, 0.05)',
      }}
    >
      {/* Logo area — Figma: padding 24px 32px 24px 24px, gap 12px, h=92px */}
      <div
        className="flex items-center"
        style={{ padding: '24px 32px 24px 24px', gap: '12px' }}
      >
        <img
          src={gritseeLogoSrc}
          alt="Gritsee"
          style={{ width: '117px', height: '44px', objectFit: 'contain' }}
        />
        <span
          style={{
            fontFamily: 'Inter',
            fontSize: '16px',
            fontWeight: 700,
            color: '#0F172A',
            lineHeight: '28px',
          }}
        >
          Audit AI
        </span>
      </div>

      {/* Navigation — Figma: links at px-16, gap with top=10px */}
      <nav className="flex-1" style={{ paddingTop: '10px' }}>
        <ul className="flex flex-col gap-1" style={{ padding: '0 16px' }}>
          {filteredLinks.map((link) => (
            <li key={link.to}>
              <NavLink
                to={link.to}
                data-testid={`nav-${link.label.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, '-')}`}
                end={link.to === '/'}
                className={({ isActive }) =>
                  `flex items-center transition-all duration-200 ${
                    isActive
                      ? 'text-warning'
                      : 'text-slate-600 hover:bg-slate-50 hover:text-slate-800'
                  }`
                }
                style={({ isActive }) => ({
                  gap: '12px',
                  padding: '12px 16px',
                  borderRadius: '12px',
                  height: '48px',
                  fontSize: '16px',
                  fontWeight: 500,
                  fontFamily: 'Inter',
                  lineHeight: '24px',
                  ...(isActive
                    ? { backgroundColor: 'rgba(245, 158, 11, 0.1)', color: '#EA580C' }
                    : {}),
                })}
              >
                {link.icon}
                {link.label}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      {/* User profile area — Figma: border-top #E2E8F0, h=69px, padding 16px */}
      <div
        style={{
          borderTop: '1px solid #E2E8F0',
          padding: '17px 16px',
        }}
      >
        <div className="flex items-center" style={{ gap: '12px' }}>
          {/* Avatar circle */}
          <div
            className="flex items-center justify-center flex-shrink-0"
            style={{
              width: '32px',
              height: '32px',
              borderRadius: '9999px',
              backgroundColor: '#E2E8F0',
            }}
          >
            <span
              style={{
                fontFamily: 'Inter',
                fontSize: '12px',
                fontWeight: 700,
                color: '#475569',
                textAlign: 'center',
                lineHeight: '16px',
              }}
            >
              {initials}
            </span>
          </div>
          {/* User info */}
          <div className="flex-1 min-w-0">
            <p
              className="truncate"
              style={{
                fontFamily: 'Inter',
                fontSize: '14px',
                fontWeight: 500,
                color: '#0F172A',
                lineHeight: '20px',
              }}
            >
              {user?.full_name || user?.email || 'Usuario'}
            </p>
            <p
              className="truncate"
              style={{
                fontFamily: 'Inter',
                fontSize: '12px',
                color: '#64748B',
                lineHeight: '16px',
              }}
            >
              {user?.role || 'auditor'}
            </p>
          </div>
          {/* Logout */}
          <button
            onClick={handleLogout}
            data-testid="logout-button"
            className="p-1.5 rounded-md hover:bg-slate-100 text-slate-400 hover:text-danger transition-colors"
            title="Cerrar sesión"
          >
            <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M17 16l4-4m0 0l-4-4m4 4H7m6 4v1a3 3 0 01-3 3H6a3 3 0 01-3-3V7a3 3 0 013-3h4a3 3 0 013 3v1" />
            </svg>
          </button>
        </div>
      </div>
    </aside>
  );
}
