/**
 * Card — White container with Figma shadow and border.
 */
export default function Card({ children, className = '', padding = true, ...props }) {
  return (
    <div
      className={`bg-white border border-slate-200 shadow-card rounded-2xl ${
        padding ? 'p-6' : ''
      } ${className}`}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({ children, className = '' }) {
  return (
    <div
      className={`pb-4 mb-4 border-b border-slate-200 ${className}`}
    >
      {children}
    </div>
  );
}

export function CardTitle({ children, className = '' }) {
  return (
    <h3
      className={`text-base font-semibold text-slate-700 ${className}`}
    >
      {children}
    </h3>
  );
}
