import { useState } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Brain, Check, Eye, EyeOff, Radar, ShieldCheck } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useForm } from '../../hooks/useForm';
import { rules } from '../../utils/validators';
import { TextField, FormError } from '../../components/forms/FormField';
import { Button } from '../../components/common/ui';

const SCHEMA = {
  email: [rules.required('Email address is required.'), rules.email()],
  password: [rules.required('Password is required.')],
};

export default function Login() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [show, setShow] = useState(false);

  const form = useForm({
    initial: { email: '', password: '' },
    schema: SCHEMA,
    onSubmit: async (v) => {
      try {
        await login(v.email.trim(), v.password);
      } catch (err) {
        if (err.response?.status === 401) {
          throw { response: { data: { detail: 'Incorrect email or password. Please try again.' } } };
        }
        throw err;
      }
      navigate(location.state?.from || '/', { replace: true });
    },
  });

  if (user) return <Navigate to="/" replace />;

  return (
    <div className="login">
      <div className="login-art">
        <div className="brand" style={{ padding: 0 }}>
          <div className="brand-mark"><Check size={20} color="#fff" strokeWidth={3} /></div>
          <div className="brand-name" style={{ fontSize: 22 }}>Resolve<span>IQ</span></div>
        </div>
        <div>
          <h2>Intelligent Support. Faster Resolution.</h2>
          <p>See what needs attention first, understand every customer's history, and spot problems affecting many customers before they grow.</p>
          <div className="login-points">
            <div><Radar size={18} color="#93c5fd" /> SLA Risk Radar with explainable priorities</div>
            <div><Brain size={18} color="#c4b5fd" /> Recurring-issue detection across your real ticket data</div>
            <div><ShieldCheck size={18} color="#93c5fd" /> Role-based access enforced on the server</div>
          </div>
        </div>
        <div className="muted" style={{ color: '#8da2d4', fontSize: 12 }}>Prototype build. Demo data is fictional.</div>
      </div>

      <div className="login-form-wrap">
        <form className="login-form stack" onSubmit={form.submit} noValidate>
          <div>
            <h1 style={{ fontSize: 24 }}>Welcome back</h1>
            <p className="muted">Sign in to your support workspace.</p>
          </div>
          <FormError message={form.formError} />
          <TextField label="Email address" name="email" type="email" autoComplete="username" required
            value={form.values.email} onChange={form.handleChange('email')} onBlur={form.handleBlur('email')}
            error={form.errors.email} placeholder="you@company.com" />
          <div className="field">
            <label htmlFor="field-password">Password<span className="req" aria-hidden="true"> *</span></label>
            <div style={{ position: 'relative' }}>
              <input id="field-password" name="password" type={show ? 'text' : 'password'} autoComplete="current-password"
                className={`input ${form.errors.password ? 'invalid' : ''}`} style={{ paddingRight: 42 }}
                value={form.values.password} onChange={form.handleChange('password')} onBlur={form.handleBlur('password')}
                aria-invalid={form.errors.password ? 'true' : undefined} aria-describedby={form.errors.password ? 'error-password' : undefined} />
              <button type="button" className="icon-btn" style={{ position: 'absolute', right: 3, top: 3, width: 32, height: 32, border: 0, background: 'transparent' }}
                onClick={() => setShow((s) => !s)} aria-label={show ? 'Hide password' : 'Show password'}>
                {show ? <EyeOff size={16} /> : <Eye size={16} />}
              </button>
            </div>
            {form.errors.password && <span className="error-text" id="error-password" role="alert">{form.errors.password}</span>}
          </div>
          <Button type="submit" variant="primary" loading={form.submitting} style={{ height: 42 }}>
            {form.submitting ? 'Signing in...' : 'Sign in'}
          </Button>
        </form>
      </div>
    </div>
  );
}
