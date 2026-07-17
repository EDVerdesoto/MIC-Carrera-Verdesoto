/**
 * Badge — Status pill matching Figma designs exactly.
 * * Status variants: normal | incident | error | no_video | pending | reviewed
 * All pills are 22px tall with border-radius 9999px.
 */
const variants = {
  normal: {
    bg: 'bg-green-100',
    text: 'text-green-700',
  },
  incident: {
    bg: 'bg-red-100',
    text: 'text-red-700',
  },
  error: {
    bg: 'bg-orange-100',
    text: 'text-orange-700',
  },
  no_video: {
    bg: 'bg-blue-100',
    text: 'text-blue-700',
  },
  // Estados para la columna de "Revisión"
  pending: {
    bg: 'bg-slate-100',
    text: 'text-slate-500',
  },
  reviewed: {
    bg: 'bg-blue-50',
    text: 'text-blue-500',
  },
};

const labelMap = {
  normal: 'NORMAL',
  incident: 'INCIDENT',
  error: 'ERROR',
  no_video: 'NO VIDEO',
  pending: 'PENDIENTE',
  reviewed: 'REVISADO',
};

export default function Badge({ status, label, className = '' }) {
  // Convertimos a minúsculas para buscar en nuestro diccionario, si no existe o es null, default a pending
  const key = status?.toLowerCase?.() || 'pending';
  const variant = variants[key] || variants.pending;

  return (
    <span
      className={`inline-flex items-center justify-center px-2 rounded-full text-xs font-bold leading-4 ${variant.bg} ${variant.text} ${className}`}
      style={{ height: '22px' }}
    >
      {label || labelMap[key] || status?.toUpperCase?.()}
    </span>
  );
}

/**
 * DefectBadge — Red rectangular badge for defect names in table rows.
 * Figma: bg #FEE2E2, border #FECACA, text #DC2626, 10px/700, radius 4px
 */
export function DefectBadge({ name }) {
  return (
    <span className="inline-flex items-center px-2 py-0.5 bg-red-50 border border-red-200 rounded-sm text-[10px] font-bold text-red-500 leading-5">
      {name}
    </span>
  );
}

/**
 * IngredientBadge — Used in audit review modal.
 * Shows ingredient name + PASS/FAIL toggle tag.
 * Figma: border radius 10px, shadow, PASS=#2E8C72, FAIL=#C02F4F
 */
export function IngredientBadge({ name, passed, onToggle }) {
  const borderColor = passed ? '#2E8C72' : '#C02F4F';
  const tagBg = passed ? '#2E8C72' : '#C02F4F';
  const nameColor = passed ? '#2E8C72' : '#C02F4F';

  return (
    <div
      className="flex items-center justify-between w-full overflow-hidden cursor-pointer select-none"
      style={{
        border: `1px solid ${borderColor}`,
        borderRadius: '10px',
        boxShadow: '0px 2px 1px rgba(0, 0, 0, 0.05)',
        height: '31px',
        background: '#FFFFFF',
      }}
      onClick={onToggle}
    >
      <span
        className="px-6 text-base font-semibold"
        style={{ color: nameColor }}
      >
        {name}
      </span>
      <div
        className="flex items-center justify-center h-full"
        style={{
          background: tagBg,
          minWidth: '85px',
        }}
      >
        <span className="text-white text-base font-semibold">
          {passed ? 'PASS' : 'FAIL'}
        </span>
      </div>
    </div>
  );
}