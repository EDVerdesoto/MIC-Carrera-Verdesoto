/**
 * Select — Styled dropdown matching Figma design exactly.
 * Figma: label is 12px/700 #64748B. Select is 35px high, 8px radius, #F8FAFC bg, #CBD5E1 border.
 */
export default function Select({
  label,
  id,
  options = [],
  error,
  className = '',
  placeholder = 'Seleccionar...',
  ...props
}) {
  return (
    <div className={`flex flex-col gap-1 ${className}`}>
      {label && (
        <label
          htmlFor={id}
          style={{
            fontFamily: 'Inter',
            fontSize: '12px',
            fontWeight: 700,
            color: '#64748B',
            lineHeight: '16px',
            marginBottom: '4px'
          }}
        >
          {label}
        </label>
      )}
      <div className="relative">
        <select
          id={id}
          style={{
            height: '35px',
            borderRadius: '8px',
            backgroundColor: '#F8FAFC',
            border: `1px solid ${error ? '#DC2626' : '#CBD5E1'}`,
            padding: '0 32px 0 12px',
            fontFamily: 'Inter',
            fontSize: '14px',
            color: '#1E293B',
            outline: 'none',
            appearance: 'none',
          }}
          className={`w-full transition-all cursor-pointer focus:ring-2 focus:ring-primary/30 focus:border-primary`}
          {...props}
        >
          {placeholder && (
            <option value="">{placeholder}</option>
          )}
          {options.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
        {/* Chevron icon */}
        <svg
          className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 text-slate-400 pointer-events-none"
          fill="none"
          stroke="currentColor"
          viewBox="0 0 24 24"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeWidth={2}
            d="M19 9l-7 7-7-7"
          />
        </svg>
      </div>
      {error && (
        <span className="text-xs text-danger mt-0.5">{error}</span>
      )}
    </div>
  );
}
