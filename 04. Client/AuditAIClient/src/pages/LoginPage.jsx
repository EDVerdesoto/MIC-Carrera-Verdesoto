import { useState } from 'react';
import { useNavigate, Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import Input from '../components/ui/Input';
import Button from '../components/ui/Button';

/**
 * LoginPage — Matches Figma Admin / Login empty containers.
 * Uses exact background #444444 from Figma.
 */
export default function LoginPage() {
  const { login, isAuthenticated } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  // If already authenticated, redirect to dashboard
  if (isAuthenticated) return <Navigate to="/" replace />;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!email || !password) {
      setError('Por favor completa todos los campos');
      return;
    }

    setLoading(true);
    try {
      await login(email, password);
      navigate('/');
    } catch (err) {
      const detail = err.response?.data?.detail;
      let errorMsg = 'Credenciales inválidas. Intenta de nuevo.';
      if (typeof detail === 'string') {
        // Traducir mensaje en inglés típico de FastAPI
        if (detail === "Incorrect username or password") {
          errorMsg = "Usuario o contraseña incorrectos.";
        } else {
          errorMsg = detail;
        }
      } else if (Array.isArray(detail) && detail.length > 0 && detail[0].msg) {
        errorMsg = detail[0].msg;
      }

      setError(errorMsg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      data-testid="login-page"
      className="min-h-screen flex items-center justify-center p-4 bg-slate-100"
      style={{ backgroundColor: '#5aa5b9ff' }} // Matches Figma container bg
    >
      <div className="relative w-full max-w-md animate-fade-in">
        {/* Login Card */}
        <div
          className="bg-white rounded-2xl flex flex-col border border-slate-200"
          style={{
            padding: '40px',
            boxShadow: '0 10px 25px -5px rgba(0, 0, 0, 0.05), 0 8px 10px -6px rgba(0, 0, 0, 0.01)',
          }}
        >
          {/* Logo */}
          <div className="flex flex-col items-center mb-8">
            <div
              className="w-30 h-30 flex items-center justify-center mb-4 rounded-xl"

            >
              <img src="https://auth-cognito.gritsee.com/2veh087inmarr31aumrh991fpi/20210203042613/assets/images/image.jpg" alt="Logo" />
            </div>
            <h1
              style={{
                fontFamily: 'Inter',
                fontSize: '24px',
                fontWeight: 700,
                color: '#1E293B',
              }}
            >
              Audit AI
            </h1>
            <p className="text-sm text-slate-500 mt-1 font-medium" style={{ paddingBottom: '10px' }}>
              Sistema de Auditoría Inteligente
            </p>
          </div>

          {/* Error message */}
          {error && (
            <div className="bg-danger-light text-sm text-danger font-medium animate-fade-in text-center" style={{ marginBottom: '5px', padding: '5px' }}>
              <span data-testid="login-error-message">{error}</span>
            </div>
          )}

          {/* Form */}
          <form onSubmit={handleSubmit} className="flex flex-col gap-5">
            <Input
              id="login-email"
              data-testid="login-email"
              label="Correo electrónico"
              type="email"
              placeholder="usuario@empresa.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              autoComplete="email"
            />

            <Input
              id="login-password"
              data-testid="login-password"
              label="Contraseña"
              type="password"
              placeholder="••••••••"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
            />

            <Button
              type="submit"
              data-testid="login-submit"
              variant="primary"
              size="lg"
              loading={loading}
              className="w-full mt-4 justify-center gap-2"
              style={{
                backgroundColor: '#2E788C',
                borderColor: '#2E788C',
                height: '48px',
                fontSize: '16px',
                borderRadius: '10px'
              }}
            >
              Iniciar Sesión
            </Button>
          </form>
        </div>

        {/* Footer */}
        <p className="text-center text-xs text-slate-700 mt-6 font-medium" style={{ color: 'white', padding: '10px' }}>
          © {new Date().getFullYear()} Audit AI
        </p>
      </div>
    </div>
  );
}
