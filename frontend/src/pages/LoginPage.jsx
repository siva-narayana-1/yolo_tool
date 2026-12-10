import { useState } from 'react';
import {
  User, Mail, Lock, Eye, EyeOff, ArrowRight, AlertCircle, CheckCircle2,
  Sparkles, FileText, Users, ShieldCheck, ArrowUpFromLine,
} from 'lucide-react';
import './LoginPage.css';

const API_URL = (import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000') + '/api';

const EMPTY_REGISTER = { fullName: '', username: '', email: '', password: '', confirmPassword: '' };

function passwordStrength(pw) {
  if (!pw) return { score: 0, label: '' };
  let score = 0;
  if (pw.length >= 8) score++;
  if (pw.length >= 12) score++;
  if (/[A-Z]/.test(pw) && /[a-z]/.test(pw)) score++;
  if (/\d/.test(pw) && /[^A-Za-z0-9]/.test(pw)) score++;
  return { score: Math.max(1, score), label: ['Too weak', 'Weak', 'Fair', 'Good', 'Strong'][score] };
}

function BrandLockup({ compact = false }) {
  return (
    <div className={`brand-lockup ${compact ? 'compact' : ''}`}>
      <img src="/logo-mark.png" alt="" className="brand-mark" />
      <div className="brand-text">
        <span className="brand-name">Assimilate <em>Vision</em></span>
        <span className="brand-tag">Image Annotation Tool</span>
      </div>
    </div>
  );
}

function Field({ id, icon: Icon, label, hint, children, trailing }) {
  return (
    <div className="auth-field">
      <label htmlFor={id} className="auth-label">{label}</label>
      <div className="auth-input-wrap">
        <Icon size={17} className="auth-input-icon" aria-hidden="true" />
        {children}
        {trailing}
      </div>
      {hint}
    </div>
  );
}

const TREE = [[44, 96], [70, 72], [104, 78], [120, 104], [110, 134], [74, 142], [48, 128]];
const CAR = [
  [148, 214], [150, 198], [164, 189], [192, 183], [212, 166], [236, 159], [272, 159], [294, 167],
  [314, 183], [332, 190], [338, 206], [334, 220], [316, 224], [194, 226], [160, 224],
];
const toPoints = (pts) => pts.map(p => p.join(',')).join(' ');

function ProductPreview() {
  return (
    <div className="preview" aria-hidden="true">
      <div className="preview-bar">
        <span className="dot" /><span className="dot" /><span className="dot" />
        <span className="preview-file">street_0142.jpg</span>
        <span className="preview-badge"><Sparkles size={12} /> SAM2</span>
      </div>
      <svg viewBox="0 0 480 270" className="preview-svg" preserveAspectRatio="xMidYMid slice">
        <defs>
          <linearGradient id="pv-sky" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#1b2a4a" />
            <stop offset="1" stopColor="#2c3b57" />
          </linearGradient>
          <linearGradient id="pv-road" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0" stopColor="#2a3346" />
            <stop offset="1" stopColor="#161c28" />
          </linearGradient>
        </defs>
        <rect width="480" height="270" fill="url(#pv-sky)" />
        <path d="M0 150 L0 92 L28 92 L28 70 L52 70 L52 104 L80 104 L80 54 L104 54 L104 98 L130 98 L130 120 L170 120 L170 80 L196 80 L196 112 L232 112 L232 66 L250 50 L268 66 L268 118 L300 118 L300 88 L330 88 L330 110 L370 110 L370 74 L398 74 L398 104 L436 104 L436 84 L480 84 L480 150 Z" fill="#141d30" opacity="0.9" />
        <rect y="150" width="480" height="120" fill="url(#pv-road)" />
        <path d="M60 270 L210 160 M420 270 L270 160" stroke="#3a4560" strokeWidth="2" />
        <path d="M240 168 L240 184 M240 200 L240 220 M240 238 L240 266" stroke="#55607a" strokeWidth="3" />

        <polygon className="pv-poly purple" points={toPoints(TREE)} />

        <circle cx="190" cy="224" r="13" fill="#0a0e17" />
        <circle cx="304" cy="224" r="13" fill="#0a0e17" />
        <path d="M222 170 L240 164 L262 164 L262 182 L214 182 Z M268 164 L288 170 L302 182 L268 182 Z" fill="#0d1b38" />
        <polygon className="pv-poly blue" points={toPoints(CAR)} />
        {/* pedestrian, traced live */}
        <polygon className="pv-poly green tracing" points="384,128 396,120 406,130 404,150 414,176 410,214 422,240 410,244 396,214 386,244 372,240 382,206 378,170 372,150" />

        <rect x="364" y="112" width="68" height="140" className="pv-box" />

        {[...TREE, ...CAR].map(([x, y]) => (
          <circle key={`${x}-${y}`} cx={x} cy={y} r="3.2" className="pv-vertex" />
        ))}
        <circle cx="396" cy="168" r="6" className="pv-click" />

        <g className="pv-tag" transform="translate(212 134)">
          <rect width="74" height="18" rx="4" fill="#2563eb" />
          <text x="8" y="12.5">Car · 0.98</text>
        </g>
        <g className="pv-tag" transform="translate(44 52)">
          <rect width="72" height="18" rx="4" fill="#9333ea" />
          <text x="8" y="12.5">Tree · 0.96</text>
        </g>
      </svg>
    </div>
  );
}

const LoginPage = ({ onLogin }) => {
  const [mode, setMode] = useState('login');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [capsLock, setCapsLock] = useState(false);
  const [loginForm, setLoginForm] = useState({ username: '', password: '' });
  const [registerForm, setRegisterForm] = useState(EMPTY_REGISTER);

  const switchMode = (next) => {
    setMode(next);
    setError('');
    setSuccess('');
    setShowPassword(false);
  };

  const trackCaps = (e) => setCapsLock(e.getModifierState?.('CapsLock') ?? false);

  const friendlyError = (err) =>
    err.message === 'Failed to fetch' ? 'Cannot reach the server. Check that the backend is running.' : err.message;

  const postJson = async (path, body) => {
    const response = await fetch(`${API_URL}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
      throw new Error(detail || 'Request failed');
    }
    return data;
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await postJson('/auth/login', {
        username: loginForm.username.trim(),
        password: loginForm.password,
      });
      localStorage.setItem('sessionToken', data.session_token);
      localStorage.setItem('userId', data.user_id);
      localStorage.setItem('username', data.username);
      onLogin({ token: data.session_token, userId: data.user_id, username: data.username });
    } catch (err) {
      setError(friendlyError(err));
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError('');
    if (registerForm.password.length < 8) {
      setError('Password must be at least 8 characters.');
      return;
    }
    if (registerForm.password !== registerForm.confirmPassword) {
      setError('Passwords do not match.');
      return;
    }
    setLoading(true);
    try {
      await postJson('/auth/register', {
        username: registerForm.username.trim(),
        email: registerForm.email.trim(),
        password: registerForm.password,
        full_name: registerForm.fullName.trim(),
      });
      setLoginForm({ username: registerForm.username.trim(), password: '' });
      setRegisterForm(EMPTY_REGISTER);
      switchMode('login');
      setSuccess('Account created. Sign in to get started.');
    } catch (err) {
      setError(friendlyError(err));
    } finally {
      setLoading(false);
    }
  };

  const passwordToggle = (
    <button
      type="button"
      className="auth-eye"
      onClick={() => setShowPassword(v => !v)}
      aria-label={showPassword ? 'Hide password' : 'Show password'}
    >
      {showPassword ? <EyeOff size={17} /> : <Eye size={17} />}
    </button>
  );

  const capsHint = capsLock ? (
    <span className="auth-hint warn"><ArrowUpFromLine size={13} /> Caps Lock is on</span>
  ) : null;

  const reg = (key) => ({
    id: `reg-${key}`,
    value: registerForm[key],
    onChange: (e) => setRegisterForm({ ...registerForm, [key]: e.target.value }),
    disabled: loading,
  });

  const strength = passwordStrength(registerForm.password);
  const confirmMismatch =
    registerForm.confirmPassword.length > 0 && registerForm.confirmPassword !== registerForm.password;

  return (
    <div className="auth-screen">
      <aside className="auth-hero">
        <BrandLockup />

        <div className="hero-body">
          <span className="hero-eyebrow"><Sparkles size={13} /> AI-assisted segmentation</span>
          <h1>Label images at the speed of <span className="grad">a click.</span></h1>
          <p className="hero-lead">
            Draw a box or tap a point, and SAM2 traces the object for you.
            Refine with a click, export clean YOLO polygons.
          </p>

          <ProductPreview />

          <ul className="hero-features">
            <li><Sparkles size={16} /><span><strong>SAM2 masks</strong>Box & point prompts</span></li>
            <li><FileText size={16} /><span><strong>YOLO export</strong>Normalized polygons</span></li>
            <li><Users size={16} /><span><strong>Team ready</strong>Per-user sessions</span></li>
          </ul>
        </div>

        <footer className="hero-foot">© {new Date().getFullYear()} Assimilate Vision</footer>
      </aside>

      <main className="auth-panel">
        <div className="auth-card">
          <div className="auth-mobile-brand"><BrandLockup compact /></div>

          <header className="auth-head">
            <h2>{mode === 'login' ? 'Welcome back' : 'Create your account'}</h2>
            <p>{mode === 'login' ? 'Sign in to continue annotating.' : 'Set up your workspace in under a minute.'}</p>
          </header>

          <div className="auth-tabs" role="tablist" data-active={mode}>
            <span className="auth-tab-thumb" aria-hidden="true" />
            <button type="button" role="tab" aria-selected={mode === 'login'}
              className={`auth-tab ${mode === 'login' ? 'active' : ''}`} onClick={() => switchMode('login')}>
              Sign in
            </button>
            <button type="button" role="tab" aria-selected={mode === 'register'}
              className={`auth-tab ${mode === 'register' ? 'active' : ''}`} onClick={() => switchMode('register')}>
              Create account
            </button>
          </div>

          {error && <div className="auth-alert error" role="alert"><AlertCircle size={17} /><span>{error}</span></div>}
          {success && <div className="auth-alert success" role="status"><CheckCircle2 size={17} /><span>{success}</span></div>}

          {mode === 'login' ? (
            <form onSubmit={handleLogin} className="auth-form" noValidate={false}>
              <Field id="login-user" icon={User} label="Username or email">
                <input
                  id="login-user"
                  type="text"
                  autoComplete="username"
                  placeholder="you@company.com"
                  value={loginForm.username}
                  onChange={(e) => setLoginForm({ ...loginForm, username: e.target.value })}
                  required
                  disabled={loading}
                  autoFocus
                />
              </Field>
              <Field id="login-pass" icon={Lock} label="Password" trailing={passwordToggle} hint={capsHint}>
                <input
                  id="login-pass"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  placeholder="Enter your password"
                  value={loginForm.password}
                  onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                  onKeyUp={trackCaps}
                  onKeyDown={trackCaps}
                  required
                  disabled={loading}
                />
              </Field>
              <button type="submit" className="auth-submit" disabled={loading}>
                {loading ? <><span className="auth-spinner" /> Signing in…</> : <>Sign in <ArrowRight size={17} /></>}
              </button>
            </form>
          ) : (
            <form onSubmit={handleRegister} className="auth-form">
              <Field id="reg-fullName" icon={User} label="Full name">
                <input type="text" autoComplete="name" placeholder="Jane Doe" {...reg('fullName')} />
              </Field>
              <div className="auth-row">
                <Field id="reg-username" icon={User} label="Username">
                  <input type="text" autoComplete="username" placeholder="jane" minLength={3} required {...reg('username')} />
                </Field>
                <Field id="reg-email" icon={Mail} label="Email">
                  <input type="email" autoComplete="email" placeholder="jane@company.com" required {...reg('email')} />
                </Field>
              </div>
              <Field
                id="reg-password"
                icon={Lock}
                label="Password"
                trailing={passwordToggle}
                hint={
                  <>
                    {registerForm.password && (
                      <div className={`strength s${strength.score}`}>
                        <div className="strength-bars"><i /><i /><i /><i /></div>
                        <span>{strength.label}</span>
                      </div>
                    )}
                    {capsHint}
                  </>
                }
              >
                <input type={showPassword ? 'text' : 'password'} autoComplete="new-password"
                  placeholder="At least 8 characters" required onKeyUp={trackCaps} {...reg('password')} />
              </Field>
              <Field
                id="reg-confirmPassword"
                icon={Lock}
                label="Confirm password"
                hint={confirmMismatch ? <span className="auth-hint error">Passwords don’t match</span> : null}
              >
                <input type={showPassword ? 'text' : 'password'} autoComplete="new-password"
                  placeholder="Repeat your password" required
                  aria-invalid={confirmMismatch} {...reg('confirmPassword')} />
              </Field>
              <button type="submit" className="auth-submit" disabled={loading}>
                {loading ? <><span className="auth-spinner" /> Creating account…</> : <>Create account <ArrowRight size={17} /></>}
              </button>
            </form>
          )}

          <p className="auth-secure"><ShieldCheck size={14} /> Passwords are salted and hashed. Sessions expire after 24 hours.</p>
        </div>
      </main>
    </div>
  );
};

export default LoginPage;
