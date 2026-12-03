import { AlertTriangle, Inbox, RefreshCw } from 'lucide-react';

export function Button({ variant = 'secondary', size, loading, children, className = '', type = 'button', disabled, ...rest }) {
  return (
    <button type={type} className={`btn ${variant} ${size || ''} ${className}`} disabled={disabled || loading} {...rest}>
      {loading && <span className="spinner" aria-hidden="true" />}
      {children}
    </button>
  );
}

export function Card({ title, actions, children, flush, className = '', ...rest }) {
  return (
    <section className={`card ${flush ? 'flush' : ''} ${className}`} {...rest}>
      {(title || actions) && (
        <div className="card-head">
          <h3>{title}</h3>
          {actions && <div className="row">{actions}</div>}
        </div>
      )}
      <div className="card-body">{children}</div>
    </section>
  );
}

export function StatCard({ label, value, sub, tone = 'teal', onClick, loading }) {
  const Tag = onClick ? 'button' : 'div';
  return (
    <Tag className={`card stat ${tone} ${onClick ? 'clickable' : ''}`} onClick={onClick}
      style={onClick ? { textAlign: 'left', font: 'inherit', color: 'inherit' } : undefined}>
      <span className="label">{label}</span>
      {loading ? <span className="skeleton" style={{ height: 30, width: 60, marginTop: 4 }} /> : <span className="value">{value ?? '-'}</span>}
      {sub && <span className="sub">{sub}</span>}
    </Tag>
  );
}

export function PageHeader({ title, subtitle, actions, breadcrumbs }) {
  return (
    <div className="page-head">
      <div>
        {breadcrumbs}
        <h1>{title}</h1>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {actions && <div className="row wrap">{actions}</div>}
    </div>
  );
}

export function Spinner({ large }) {
  return <span className={`spinner ${large ? 'lg' : ''}`} role="status" aria-label="Loading" />;
}

export function Skeleton({ height = 16, width = '100%', style }) {
  return <div className="skeleton" style={{ height, width, ...style }} />;
}

export function SkeletonRows({ rows = 5, height = 38 }) {
  return (
    <div className="stack" style={{ padding: 16 }} aria-busy="true" aria-label="Loading">
      {Array.from({ length: rows }).map((_, i) => <Skeleton key={i} height={height} />)}
    </div>
  );
}

export function PageLoading() {
  return <div className="empty" role="status"><Spinner large /><p style={{ marginTop: 10 }}>Loading...</p></div>;
}

export function EmptyState({ title, message, action, icon: Icon = Inbox }) {
  return (
    <div className="empty">
      <div className="icon"><Icon size={24} /></div>
      <h4>{title}</h4>
      {message && <p>{message}</p>}
      {action && <div style={{ marginTop: 14 }}>{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }) {
  return (
    <div className="state-error" role="alert">
      <AlertTriangle className="icon" size={30} />
      <h4 style={{ margin: '8px 0 4px' }}>Something went wrong</h4>
      <p className="muted" style={{ maxWidth: 420, margin: '0 auto' }}>{message}</p>
      {onRetry && <Button className="mt" onClick={onRetry}><RefreshCw size={14} /> Try again</Button>}
    </div>
  );
}

// Decides what to render for a fetch: skeleton, error with retry, or the content.
export function Async({ state, children, skeleton }) {
  if (state.loading && !state.data) return skeleton || <SkeletonRows />;
  if (state.error && !state.data) return <ErrorState message={state.error} onRetry={state.reload} />;
  return children(state.data);
}
