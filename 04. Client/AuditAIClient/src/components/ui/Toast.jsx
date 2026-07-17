import { useState, createContext, useContext, useCallback } from 'react';

const ToastContext = createContext(null);

/**
 * Toast — Notification system for API state feedback.
 */
export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const addToast = useCallback((message, type = 'info', duration = 4000, action = null) => {
    const id = Date.now() + Math.random();
    setToasts((prev) => [...prev, { id, message, type, action }]);
    if (duration !== null) {
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, duration);
    }
    return id;
  }, []);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const success = useCallback((msg) => addToast(msg, 'success'), [addToast]);
  const error = useCallback((msg) => addToast(msg, 'error'), [addToast]);
  const info = useCallback((msg) => addToast(msg, 'info'), [addToast]);

  return (
    <ToastContext.Provider value={{ addToast, removeToast, success, error, info }}>
      {children}
      {/* Toast container */}
      <div className="fixed bottom-5 right-5 z-[100] flex flex-col gap-4 max-w-md">
        {toasts.map((toast) => (
          <ToastItem
            key={toast.id}
            toast={toast}
            onClose={() =>
              setToasts((prev) => prev.filter((t) => t.id !== toast.id))
            }
          />
        ))}
      </div>
    </ToastContext.Provider>
  );
}

function ToastItem({ toast, onClose }) {
  const textColors = {
    success: '#059669', // Tailwind emerald-600
    error: '#DC2626',   // Tailwind red-600
    info: '#475569',    // Tailwind slate-600
  };

  const icons = {
    success: (
      <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
      </svg>
    ),
    error: (
      <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
      </svg>
    ),
    info: (
      <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M13 16h-1v-4h-1m1-4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
      </svg>
    ),
  };

  return (
    <div
      data-testid={`toast-${toast.type || 'info'}`}
      className="flex items-center gap-4 px-5 py-4 animate-slide-in"
      style={{
        backgroundColor: '#FFFFFF',
        border: '1px solid #E2E8F0',
        boxShadow: '0px 4px 6px -1px rgba(0, 0, 0, 0.1), 0px 2px 4px -1px rgba(0, 0, 0, 0.06)',
        borderRadius: '12px',
        color: textColors[toast.type] || textColors.info,
        fontFamily: 'Inter',
        minWidth: '320px'
      }}
    >
      <div style={{ flexShrink: 0 }}>
        {icons[toast.type]}
      </div>
      <span className="text-base font-medium flex-1" data-testid="toast-message">{toast.message}</span>
      {toast.action && (
        <button
          type="button"
          onClick={() => {
            onClose();
            toast.action.onClick?.();
          }}
          style={{
            border: 'none',
            backgroundColor: 'transparent',
            color: textColors[toast.type] || textColors.info,
            cursor: 'pointer',
            fontFamily: 'Inter',
            fontSize: '13px',
            fontWeight: 700,
            padding: '4px 0',
            whiteSpace: 'nowrap'
          }}
        >
          {toast.action.label}
        </button>
      )}
      <button
        type="button"
        onClick={onClose}
        aria-label="Cerrar notificación"
        style={{
          border: 'none',
          backgroundColor: 'transparent',
          color: '#94A3B8',
          cursor: 'pointer',
          fontSize: '18px',
          lineHeight: 1,
          padding: '2px'
        }}
      >
        ×
      </button>
    </div>
  );
}

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used within <ToastProvider>');
  return ctx;
}
