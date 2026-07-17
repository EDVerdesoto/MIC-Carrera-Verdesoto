/**
 * Button — Pixel-perfect variants matching Figma design system.
 * 
 * Variants: primary | outline | dark | ghost | danger
 * Sizes: sm (32px) | md (36px) | lg (48px)
 */
export default function Button({
  children,
  variant = 'primary',
  size = 'md',
  className = '',
  disabled = false,
  loading = false,
  type = 'button',
  onClick,
  style = {},
  ...props
}) {
  const baseClasses =
    'inline-flex items-center justify-center font-semibold transition-all duration-200 cursor-pointer select-none focus:outline-none focus:ring-2 focus:ring-offset-2 disabled:opacity-50 disabled:cursor-not-allowed';

  // We use inline styles for the exact dimensions to guarantee they don't break
  const sizeStyles = {
    sm: { height: '32px', padding: '0 12px', fontSize: '12px', borderRadius: '8px' },
    md: { height: '36px', padding: '0 24px', fontSize: '14px', borderRadius: '8px' },
    lg: { height: '48px', padding: '0 32px', fontSize: '16px', borderRadius: '10px' },
  };

  const variantClasses = {
    primary:
      'bg-primary text-white hover:bg-primary-dark focus:ring-primary shadow-button',
    outline:
      'bg-white text-primary border-[1.5px] border-primary hover:bg-primary/5 focus:ring-primary shadow-button',
    dark:
      'bg-slate-800 text-white hover:bg-slate-950 focus:ring-slate-800',
    ghost:
      'bg-slate-100 text-slate-600 hover:bg-slate-200 focus:ring-slate-300',
    danger:
      'bg-danger text-white hover:bg-danger-deep focus:ring-danger',
  };

  const currentSizeStyle = sizeStyles[size] || sizeStyles.md;

  return (
    <button
      type={type}
      className={`${baseClasses} ${variantClasses[variant] || variantClasses.primary} ${className}`}
      disabled={disabled || loading}
      onClick={onClick}
      style={{
        ...currentSizeStyle,
        fontFamily: 'Inter',
        ...style,
      }}
      {...props}
    >
      {loading && (
        <svg
          className="animate-spin -ml-1 mr-2 h-4 w-4"
          fill="none"
          viewBox="0 0 24 24"
        >
          <circle
            className="opacity-25"
            cx="12"
            cy="12"
            r="10"
            stroke="currentColor"
            strokeWidth="4"
          />
          <path
            className="opacity-75"
            fill="currentColor"
            d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4z"
          />
        </svg>
      )}
      {children}
    </button>
  );
}
