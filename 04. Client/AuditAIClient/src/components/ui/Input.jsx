import { useState } from 'react';

export default function Input({
  label,
  id,
  error,
  className = '',
  type = 'text',
  placeholder,
  ...props
}) {
  const [showPassword, setShowPassword] = useState(false);
  const isPasswordInput = type === 'password';
  const currentType = isPasswordInput && showPassword ? 'text' : type;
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
      {/* Estructura del Input */}
      <div className="relative w-full">
        <input
          id={id}
          type={currentType}
          placeholder={placeholder}
          style={{
            height: '35px',
            borderRadius: '8px',
            backgroundColor: '#F8FAFC',
            border: `1px solid ${error ? '#DC2626' : '#CBD5E1'}`,
            padding: isPasswordInput ? '0 40px 0 12px' : '0 12px',
            fontFamily: 'Inter',
            fontSize: '14px',
            color: '#1E293B',
            outline: 'none',
          }}
          className={`w-full placeholder:text-slate-400 transition-all focus:ring-2 focus:ring-primary/30 focus:border-primary`}
          {...props}
        />

        {/* boton para mostrar y ocultar la contraseña */}
        {isPasswordInput && (
          <button
            type="button"
            onClick={() => setShowPassword(!showPassword)}
            className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600 focus:outline-none"
            aria-label={showPassword ? "Ocultar contraseña" : "Mostrar contraseña"}
          >
            {showPassword ? (
              // Ojo abierto
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor" className="w-4 h-4">
                <path strokeLinecap="round" strokeLinejoin="round" d="M2.036 12.322a1.012 1.012 0 010-.639C3.423 7.51 7.36 4.5 12 4.5c4.638 0 8.573 3.007 9.963 7.178.07.207.07.431 0 .639C20.577 16.49 16.64 19.5 12 19.5c-4.638 0-8.573-3.007-9.963-7.178z" />
                <path strokeLinecap="round" strokeLinejoin="round" d="M15 12a3 3 0 11-6 0 3 3 0 016 0z" />
              </svg>
            ) : (
              // Ojo Cerrado
              <svg xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24" strokeWidth={1.5} stroke="currentColor" className="w-4 h-4">
                <path strokeLinecap="round" strokeLinejoin="round" d="M3.98 8.223A10.477 10.477 0 001.934 12C3.226 16.338 7.244 19.5 12 19.5c.993 0 1.953-.138 2.863-.395M6.228 6.228A10.45 10.45 0 0112 4.5c4.756 0 8.773 3.162 10.065 7.498a10.523 10.523 0 01-4.293 5.774M6.228 6.228L3 3m3.228 3.228l3.65 3.65m7.894 7.894L21 21m-3.228-3.228l-3.65-3.65m0 0a3 3 0 10-4.243-4.243m4.242 4.242L9.88 9.88" />
              </svg>
            )}
          </button>
        )}
      </div>

      {error && (
        <span className="text-xs text-danger mt-0.5">{error}</span>
      )}
    </div>
  );
}