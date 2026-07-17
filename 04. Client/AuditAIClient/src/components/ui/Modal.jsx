import { useEffect } from 'react';

/**
 * Modal — Overlay dialog matching Figma audit review popup exactly.
 * Figma: white bg, rounded 12px, shadow, title="Revision de Auditoría"
 */
export default function Modal({
  isOpen,
  onClose,
  title,
  children,
  footer,
  maxWidth = '920px',
}) {
  // Close on Escape key
  useEffect(() => {
    const handleEsc = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    if (isOpen) document.addEventListener('keydown', handleEsc);
    return () => document.removeEventListener('keydown', handleEsc);
  }, [isOpen, onClose]);

  // Prevent body scroll when modal is open
  useEffect(() => {
    if (isOpen) {
      document.body.style.overflow = 'hidden';
    } else {
      document.body.style.overflow = '';
    }
    return () => {
      document.body.style.overflow = '';
    };
  }, [isOpen]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/40 backdrop-blur-sm animate-fade-in"
        onClick={onClose}
      />

      {/* Dialog */}
      <div
        className="relative bg-white animate-scale-in flex flex-col"
        data-testid={title ? `modal-${title.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, '-')}` : 'modal-dialog'}
        style={{
          width: '100%',
          maxWidth: maxWidth,
          maxHeight: '90vh',
          borderRadius: '12px',
          boxShadow: '0 25px 50px -12px rgba(0, 0, 0, 0.25)',
        }}
      >
        {/* Header — Figma: "Revision de Auditoría" 18px bold, padding 20px 24px */}
        {title && (
          <div
            className="flex items-center justify-between"
            style={{
              padding: '20px 28px 12px 28px',
            }}
          >
            <h2
              data-testid="modal-title"
              style={{
                fontFamily: 'Inter',
                fontSize: '18px',
                fontWeight: 700,
                color: '#1E293B',
                lineHeight: '28px',
              }}
            >
              {title}
            </h2>
            <button
              onClick={onClose}
              data-testid="modal-close-button"
              className="p-1 rounded-md hover:bg-slate-100 transition-colors text-slate-400 hover:text-slate-600"
            >
              <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              </svg>
            </button>
          </div>
        )}

        {/* Body */}
        <div className="overflow-y-auto flex-1" style={{ padding: '8px 28px 16px 28px' }}>
          {children}
        </div>

        {/* Footer — Figma: CANCELAR + GUARDAR buttons centered */}
        {footer && (
          <div
            className="flex items-center justify-center"
            style={{ padding: '12px 28px 24px 28px', gap: '20px' }}
          >
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
