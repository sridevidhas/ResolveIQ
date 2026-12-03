import { useRef, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { AlertTriangle, CheckCircle2, Lightbulb, RefreshCw, RotateCcw, ShieldAlert, UserPlus } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { useFetch } from '../../hooks/useFetch';
import { useForm } from '../../hooks/useForm';
import { addNote, getHistory, getInsights, getTicket, overridePriority, reopenTicket, setStatus } from '../../api/ticketApi';
import { Button, Card, EmptyState, ErrorState, PageHeader, Skeleton, SkeletonRows } from '../../components/common/ui';
import { PriorityBadge, SlaBadge, StatusBadge } from '../../components/common/Badges';
import { ConfirmDialog, Modal } from '../../components/modals/Modal';
import AssignModal from '../../components/modals/AssignModal';
import { FormError, SelectField, TextAreaField } from '../../components/forms/FormField';
import { rules } from '../../utils/validators';
import { PRIORITIES, STATUSES } from '../../utils/constants';
import { categoryLabel, formatDateTime, priorityLabel, statusLabel, timeAgo } from '../../utils/format';
import { describeActivity } from '../../utils/activity';

// Small modal wrapper around useForm, used by resolve / reopen / priority override.
function FormModal({ title, submitLabel, form, onClose, children, danger }) {
  return (
    <Modal title={title} onClose={onClose}
      footer={<><Button onClick={onClose} disabled={form.submitting}>Cancel</Button>
        <Button variant={danger ? 'danger' : 'primary'} loading={form.submitting} onClick={form.submit}>{submitLabel}</Button></>}>
      <form className="stack" onSubmit={form.submit} noValidate>
        <FormError message={form.formError} />
        {children}
      </form>
    </Modal>
  );
}

function ResolveModal({ ticket, onClose, onDone }) {
  const toast = useToast();
  const form = useForm({
    initial: { resolution: ticket.resolution || '' },
    schema: { resolution: [rules.required('Please describe how the request was resolved.'), rules.minLength(5, 'Resolution must be at least 5 characters.')] },
    onSubmit: async (v) => { await setStatus(ticket.id, 'resolved', v.resolution.trim()); toast.success(`${ticket.request_code} marked as resolved.`); onDone(); },
  });
  return (
    <FormModal title="Resolve request" submitLabel="Resolve request" form={form} onClose={onClose}>
      <TextAreaField label="Resolution details" name="resolution" required rows={5} value={form.values.resolution}
        onChange={form.handleChange('resolution')} onBlur={form.handleBlur('resolution')} error={form.errors.resolution}
        hint="This is saved on the ticket and shown in the customer's history." />
    </FormModal>
  );
}

function ReopenModal({ ticket, onClose, onDone }) {
  const toast = useToast();
  const form = useForm({
    initial: { reason: '' },
    schema: { reason: [rules.required('Please give a reason for reopening.')] },
    onSubmit: async (v) => { await reopenTicket(ticket.id, v.reason.trim()); toast.success(`${ticket.request_code} reopened with a fresh SLA clock.`); onDone(); },
  });
  return (
    <FormModal title="Reopen request" submitLabel="Reopen request" form={form} onClose={onClose}>
      <TextAreaField label="Reason for reopening" name="reason" required value={form.values.reason}
        onChange={form.handleChange('reason')} onBlur={form.handleBlur('reason')} error={form.errors.reason} />
      <p className="muted">Reopening restarts the SLA clock and records who reopened it and why.</p>
    </FormModal>
  );
}

function PriorityModal({ ticket, preset, onClose, onDone }) {
  const toast = useToast();
  const form = useForm({
    initial: { priority: preset || '', reason: '' },
    schema: {
      priority: [rules.required('Please choose a priority.'), rules.oneOf(PRIORITIES.map((p) => p.value))],
      reason: [rules.required('A reason is required for a manual priority change.')],
    },
    onSubmit: async (v) => { await overridePriority(ticket.id, v.priority, v.reason.trim()); toast.success(`Priority set to ${priorityLabel(v.priority)}.`); onDone(); },
  });
  return (
    <FormModal title={preset ? 'Escalate request' : 'Override priority'} submitLabel="Confirm change" form={form} onClose={onClose}>
      <div className="callout">The automatic priority is <strong>{priorityLabel(ticket.priority)}</strong>. A manual change stops automatic recalculation for this ticket and is recorded in the audit history.</div>
      <SelectField label="New priority" name="priority" required placeholder="Choose a priority..." options={PRIORITIES}
        value={form.values.priority} onChange={form.handleChange('priority')} onBlur={form.handleBlur('priority')} error={form.errors.priority} />
      <TextAreaField label="Reason" name="reason" required rows={3} value={form.values.reason}
        onChange={form.handleChange('reason')} onBlur={form.handleBlur('reason')} error={form.errors.reason} />
    </FormModal>
  );
}

function NoteForm({ ticket, onDone, inputRef }) {
  const toast = useToast();
  const form = useForm({
    initial: { text: '' },
    schema: { text: [rules.required('A note cannot be empty.')] },
    onSubmit: async (v) => { await addNote(ticket.id, v.text.trim()); toast.success('Note added.'); form.reset({ text: '' }); onDone(); },
  });
  return (
    <form onSubmit={form.submit} noValidate className="stack" style={{ marginBottom: 18 }}>
      <FormError message={form.formError} />
      <div className="field">
        <label htmlFor="field-text">Add an internal note</label>
        <textarea ref={inputRef} id="field-text" name="text" rows={3} className={`input ${form.errors.text ? 'invalid' : ''}`}
          placeholder="Only employees can see notes." value={form.values.text} onChange={form.handleChange('text')} onBlur={form.handleBlur('text')}
          aria-invalid={form.errors.text ? 'true' : undefined} aria-describedby={form.errors.text ? 'error-text' : undefined} />
        {form.errors.text && <span className="error-text" id="error-text" role="alert">{form.errors.text}</span>}
      </div>
      <div><Button type="submit" variant="primary" size="sm" loading={form.submitting}>Add note</Button></div>
    </form>
  );
}

function RelatedList({ rows, empty }) {
  if (!rows?.length) return <p className="muted">{empty}</p>;
  return (
    <div className="stack" style={{ gap: 0 }}>
      {rows.map((r) => (
        <Link key={r.ticket.id} to={`/tickets/${r.ticket.id}`} className="attention-item" style={{ color: 'inherit', textDecoration: 'none', padding: '10px 0' }}>
          <div className="grow">
            <div><span className="mono muted">{r.ticket.request_code}</span> <span className="cell-title">{r.ticket.subject}</span></div>
            <div className="muted" style={{ fontSize: 12.5 }}>{r.ticket.customer_id} {r.ticket.customer_name}{r.same_customer ? ' · same customer' : ''}</div>
          </div>
          <StatusBadge status={r.ticket.status} />
          <span className="badge b-low" title="Text similarity (TF-IDF cosine)">{Math.round(r.similarity * 100)}% similar</span>
        </Link>
      ))}
    </div>
  );
}

export default function TicketDetail() {
  const { id } = useParams();
  const { isManager } = useAuth();
  const toast = useToast();
  const ticketState = useFetch(() => getTicket(id), [id]);
  const history = useFetch(() => getHistory(id), [id]);
  const insights = useFetch(() => getInsights(id), [id]);
  const [modal, setModal] = useState(null);       // 'resolve' | 'reopen' | 'priority' | 'escalate' | 'assign' | 'close'
  const [nextStatus, setNextStatus] = useState('');
  const [busy, setBusy] = useState(false);
  const noteRef = useRef(null);
  const relatedRef = useRef(null);
  const timelineRef = useRef(null);

  const t = ticketState.data;
  const refresh = () => { ticketState.reload(); history.reload(); insights.reload(); };
  const done = () => { setModal(null); setNextStatus(''); refresh(); };
  const scrollTo = (ref) => ref.current?.scrollIntoView({ behavior: 'smooth', block: 'center' });

  if (ticketState.loading && !t) return <div className="stack"><Skeleton height={60} /><SkeletonRows rows={6} height={60} /></div>;
  if (ticketState.error && !t) {
    return <ErrorState message={ticketState.error.includes('not found') ? 'This ticket does not exist or you are not allowed to view it.' : ticketState.error} onRetry={ticketState.reload} />;
  }

  const open = ['new', 'open', 'in_progress', 'waiting_customer'].includes(t.status);
  const statusOptions = STATUSES.filter((s) => ['new', 'open', 'in_progress', 'waiting_customer'].includes(s.value) && s.value !== t.status);

  const applyStatus = async () => {
    if (!nextStatus || busy) return;
    setBusy(true);
    try { await setStatus(t.id, nextStatus); toast.success(`Status changed to ${statusLabel(nextStatus)}.`); done(); }
    catch (err) { toast.error(err.response?.data?.detail?.[0] || err.response?.data?.detail || 'Could not change the status.'); }
    finally { setBusy(false); }
  };
  const closeTicket = async () => {
    setBusy(true);
    try { await setStatus(t.id, 'closed'); toast.success('Request closed.'); done(); }
    catch { toast.error('Could not close the request.'); setModal(null); }
    finally { setBusy(false); }
  };

  const nextActions = insights.data?.next_actions || [];
  const actionButton = (a) => {
    switch (a.code) {
      case 'assign': return isManager ? <Button size="sm" variant="primary" onClick={() => setModal('assign')}><UserPlus size={14} /> Review & assign</Button> : <span className="muted">Ask a manager to assign this.</span>;
      case 'escalate': return isManager ? <Button size="sm" variant="danger" onClick={() => setModal('escalate')}><ShieldAlert size={14} /> Escalate...</Button> : <span className="muted">A manager can escalate this.</span>;
      case 'follow_up': return <Button size="sm" onClick={() => { noteRef.current?.focus(); scrollTo(noteRef); }}>Add follow-up note</Button>;
      case 'review_related': return <Button size="sm" onClick={() => scrollTo(relatedRef)}>See related tickets</Button>;
      case 'review_history': return <Button size="sm" onClick={() => scrollTo(timelineRef)}>See history</Button>;
      case 'close': return <Button size="sm" variant="primary" onClick={() => setModal('close')}>Close request...</Button>;
      default: return null;
    }
  };

  return (
    <>
      <PageHeader
        breadcrumbs={<div className="breadcrumbs"><Link to="/tickets">Tickets</Link> / {t.request_code}</div>}
        title={t.subject}
        subtitle={<span className="row wrap" style={{ marginTop: 6 }}><span className="mono">{t.request_code}</span><PriorityBadge priority={t.priority} /><StatusBadge status={t.status} /><SlaBadge sla={t.sla} />{t.reopen_count > 0 && <span className="badge b-high">Reopened {t.reopen_count}x</span>}</span>}
        actions={<Button onClick={refresh}><RefreshCw size={14} /> Refresh</Button>} />

      <div className="grid main-side">
        <div className="stack">
          <Card title="Description"><p style={{ whiteSpace: 'pre-wrap' }}>{t.description}</p>
            {t.resolution && <div className="callout" style={{ marginTop: 12 }}><strong>Resolution:</strong> {t.resolution}{t.resolved_at && <div className="muted" style={{ fontSize: 12 }}>Resolved {formatDateTime(t.resolved_at)}</div>}</div>}
          </Card>

          <Card title="Why this priority?" actions={<PriorityBadge priority={t.priority} />}>
            {t.priority_overridden && <div className="callout amber" style={{ marginBottom: 10 }}>This priority was set manually and will not be recalculated automatically.</div>}
            <ul className="reasons">{t.priority_reasons.map((r, i) => <li key={i}>{r}</li>)}</ul>
            {!t.priority_overridden && <p className="muted" style={{ marginTop: 10 }}>Calculated by fixed rules (severity, business impact, customers affected, waiting time and SLA). Score {t.priority_score}. No AI is involved.</p>}
          </Card>

          <div ref={timelineRef}>
            <Card title="Internal notes & activity">
              <NoteForm ticket={t} onDone={() => history.reload()} inputRef={noteRef} />
              {history.loading && !history.data && <SkeletonRows rows={3} />}
              {history.error && <ErrorState message={history.error} onRetry={history.reload} />}
              {history.data && (history.data.length === 0 ? <p className="muted">No activity yet.</p> :
                <ol className="timeline">
                  {history.data.map((h) => (
                    <li key={h.id}>
                      <div><strong>{h.actor_name}</strong> <span className="muted">· {describeActivity(h)}</span></div>
                      {h.action === 'note_added' && <div className="note">{h.details.text}</div>}
                      <div className="when" title={formatDateTime(h.created_at)}>{timeAgo(h.created_at)} · {formatDateTime(h.created_at)}</div>
                    </li>
                  ))}
                </ol>)}
            </Card>
          </div>

          <div ref={relatedRef} className="stack">
            <Card title="Possible duplicates">
              {insights.loading && !insights.data ? <SkeletonRows rows={2} /> : insights.error ? <ErrorState message={insights.error} onRetry={insights.reload} /> :
                <RelatedList rows={insights.data?.duplicates} empty="No likely duplicates among the unresolved requests you can see." />}
              <p className="hint" style={{ marginTop: 8 }}>Same customer, same category, very similar wording. Review them yourself: tickets are never merged or deleted automatically.</p>
            </Card>
            <Card title="Related requests from similar wording">
              {insights.loading && !insights.data ? <SkeletonRows rows={2} /> : insights.error ? null :
                <RelatedList rows={insights.data?.related} empty="No similar unresolved requests found." />}
              <p className="hint" style={{ marginTop: 8 }}>Similar text does not prove a shared root cause.</p>
            </Card>
          </div>
        </div>

        <div className="stack">
          <Card title="SLA">
            <div className="row spread"><SlaBadge sla={t.sla} /><span className="muted">{t.sla.state.replace('_', ' ')}</span></div>
            <dl className="kv" style={{ marginTop: 12 }}>
              <dt>Deadline</dt><dd>{formatDateTime(t.sla_deadline)}</dd>
              <dt>Created</dt><dd>{formatDateTime(t.created_at)}</dd>
              <dt>Updated</dt><dd>{timeAgo(t.updated_at)}</dd>
            </dl>
            {t.sla.state === 'breached' && <div className="callout coral" style={{ marginTop: 12 }}><AlertTriangle size={14} style={{ verticalAlign: -2 }} /> The SLA deadline has passed.</div>}
            <p className="hint" style={{ marginTop: 8 }}>Time shown as of the last refresh.</p>
          </Card>

          <Card title="Details">
            <dl className="kv">
              <dt>Customer</dt><dd><Link to={`/customers/${t.customer_pk}`}>{t.customer_id} · {t.customer_name}</Link></dd>
              <dt>Category</dt><dd>{categoryLabel(t.category)}</dd>
              <dt>Severity</dt><dd style={{ textTransform: 'capitalize' }}>{t.severity}</dd>
              <dt>Impact</dt><dd style={{ textTransform: 'capitalize' }}>{t.business_impact}</dd>
              <dt>Affected</dt><dd>{t.affected_customers} customer(s)</dd>
              <dt>Assigned to</dt><dd>{t.assigned_to_name || <span className="badge b-critical">Unassigned</span>}</dd>
            </dl>
          </Card>

          <Card title="Actions">
            <div className="stack">
              {open && (
                <>
                  <div className="row">
                    <select className="input" aria-label="New status" value={nextStatus} onChange={(e) => setNextStatus(e.target.value)}>
                      <option value="">Change status...</option>
                      {statusOptions.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
                    </select>
                    <Button variant="primary" disabled={!nextStatus} loading={busy} onClick={applyStatus}>Apply</Button>
                  </div>
                  <Button variant="primary" onClick={() => setModal('resolve')}><CheckCircle2 size={15} /> Resolve request...</Button>
                </>
              )}
              {t.status === 'resolved' && <Button variant="primary" onClick={() => setModal('close')}>Close request...</Button>}
              {!open && <Button onClick={() => setModal('reopen')}><RotateCcw size={15} /> Reopen request...</Button>}
              {isManager && <Button onClick={() => setModal('assign')}><UserPlus size={15} /> {t.assigned_to_name ? 'Reassign...' : 'Assign...'}</Button>}
              {isManager && open && <Button onClick={() => setModal('priority')}><ShieldAlert size={15} /> Override priority...</Button>}
              {!isManager && <p className="hint">Assigning and priority changes are done by managers.</p>}
            </div>
          </Card>

          <Card title="Recommended next actions" actions={<Lightbulb size={16} color="#7c3aed" />}>
            {insights.loading && !insights.data ? <SkeletonRows rows={2} /> : insights.error ? <ErrorState message={insights.error} onRetry={insights.reload} /> :
              nextActions.length === 0 ? <EmptyState title="Nothing to suggest" message="No rule matched this request right now." /> :
                <div className="stack">
                  {nextActions.map((a) => (
                    <div key={a.code} className="callout violet">
                      <strong>{a.label}</strong>
                      <div style={{ margin: '3px 0 8px' }}>{a.reason}</div>
                      {actionButton(a)}
                    </div>
                  ))}
                  <p className="hint">Suggestions come from fixed rules on this ticket's data. Nothing changes until you confirm.</p>
                </div>}
          </Card>
        </div>
      </div>

      {modal === 'resolve' && <ResolveModal ticket={t} onClose={() => setModal(null)} onDone={done} />}
      {modal === 'reopen' && <ReopenModal ticket={t} onClose={() => setModal(null)} onDone={done} />}
      {modal === 'priority' && <PriorityModal ticket={t} onClose={() => setModal(null)} onDone={done} />}
      {modal === 'escalate' && <PriorityModal ticket={t} preset="critical" onClose={() => setModal(null)} onDone={done} />}
      {modal === 'assign' && <AssignModal ticket={t} onClose={() => setModal(null)} onDone={done} />}
      {modal === 'close' && <ConfirmDialog title="Close this request?" confirmLabel="Close request" loading={busy}
        message="Closed requests can only be reopened with a reason. Close it once the customer has confirmed the fix."
        onConfirm={closeTicket} onCancel={() => setModal(null)} />}
    </>
  );
}
