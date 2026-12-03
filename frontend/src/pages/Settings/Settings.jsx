import { useState } from 'react';
import { LogOut, Plus } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { useFetch } from '../../hooks/useFetch';
import { useForm } from '../../hooks/useForm';
import { copilotStatus } from '../../api/assistantApi';
import { createSlaPolicy, createUser, listSlaPolicies, listUsers, updateSlaPolicy } from '../../api/authApi';
import { Async, Button, Card, PageHeader, SkeletonRows } from '../../components/common/ui';
import { Modal } from '../../components/modals/Modal';
import { FormError, SelectField, TextField } from '../../components/forms/FormField';
import { PRIORITIES, ROLE_LABELS } from '../../utils/constants';
import { priorityLabel } from '../../utils/format';
import { rules } from '../../utils/validators';

const USER_SCHEMA = {
  username: [rules.required('Username is required.'), rules.minLength(3, 'Username must be at least 3 characters.'),
    (v) => (/^[\w.@+-]*$/.test(v || '') ? null : 'Use letters, numbers and . @ + - _ only.')],
  email: [rules.required('Email address is required.'), rules.email()],
  first_name: [rules.required('First name is required.')],
  last_name: [rules.required('Last name is required.')],
  role: [rules.required('Please choose a role.')],
  password: [rules.required('Password is required.'), rules.minLength(8, 'Password must be at least 8 characters.')],
};

function UserModal({ onClose, onSaved }) {
  const toast = useToast();
  const form = useForm({
    initial: { username: '', email: '', first_name: '', last_name: '', role: 'agent', password: '' },
    schema: USER_SCHEMA,
    onSubmit: async (v) => { const u = await createUser(v); toast.success(`User ${u.username} created.`); onSaved(); },
  });
  const f = (name) => ({ name, value: form.values[name], onChange: form.handleChange(name), onBlur: form.handleBlur(name), error: form.errors[name] });
  return (
    <Modal title="New user" onClose={onClose} wide
      footer={<><Button onClick={onClose} disabled={form.submitting}>Cancel</Button><Button variant="primary" loading={form.submitting} onClick={form.submit}>Create user</Button></>}>
      <form className="stack" onSubmit={form.submit} noValidate>
        <FormError message={form.formError} />
        <div className="form-grid">
          <TextField label="First name" required {...f('first_name')} />
          <TextField label="Last name" required {...f('last_name')} />
          <TextField label="Username" required {...f('username')} />
          <TextField label="Email address" required type="email" {...f('email')} hint="Used to sign in." />
          <SelectField label="Role" required options={Object.entries(ROLE_LABELS).map(([value, label]) => ({ value, label }))} {...f('role')} />
          <TextField label="Temporary password" required type="password" autoComplete="new-password" {...f('password')} />
        </div>
      </form>
    </Modal>
  );
}

function SlaRow({ policy, onSaved }) {
  const toast = useToast();
  const [hours, setHours] = useState(String(policy.hours));
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);
  const save = async () => {
    if (!/^\d+$/.test(hours) || Number(hours) < 1) { setError('Enter a whole number of hours (1 or more).'); return; }
    setError(''); setSaving(true);
    try { await updateSlaPolicy(policy.id, { hours: Number(hours) }); toast.success(`${priorityLabel(policy.priority)} SLA is now ${hours}h.`); onSaved(); }
    catch { setError('Could not save.'); } finally { setSaving(false); }
  };
  return (
    <tr><td><span className={`badge b-${policy.priority}`}>{priorityLabel(policy.priority)}</span></td>
      <td><div className="row"><input className={`input ${error ? 'invalid' : ''}`} style={{ width: 90 }} type="text" inputMode="numeric" aria-label={`${policy.priority} SLA hours`}
        value={hours} onChange={(e) => { setHours(e.target.value); setError(''); }} /> <span className="muted">hours</span>
        <Button size="sm" loading={saving} disabled={hours === String(policy.hours)} onClick={save}>Save</Button></div>
        {error && <span className="error-text" role="alert">{error}</span>}</td></tr>
  );
}

function AdminPanels() {
  const toast = useToast();
  const users = useFetch(() => listUsers());
  const slas = useFetch(listSlaPolicies);
  const [creating, setCreating] = useState(false);
  const missing = PRIORITIES.filter((p) => !(slas.data || []).some((s) => s.priority === p.value));
  const addDefault = async (p) => {
    const defaults = { critical: 2, high: 8, medium: 24, low: 48 };
    try { await createSlaPolicy({ priority: p, hours: defaults[p] }); slas.reload(); } catch { toast.error('Could not add the policy.'); }
  };
  return (
    <>
      <Card title="SLA targets (admin)" className="mt">
        <Async state={slas} skeleton={<SkeletonRows rows={3} />}>
          {(rows) => <>
            <table className="table"><thead><tr><th>Priority</th><th>Target resolution time</th></tr></thead>
              <tbody>{rows.map((p) => <SlaRow key={p.id} policy={p} onSaved={slas.reload} />)}</tbody></table>
            {missing.length > 0 && <div className="row wrap mt"><span className="muted">Using built-in defaults for:</span>
              {missing.map((p) => <Button key={p.value} size="sm" onClick={() => addDefault(p.value)}>Customise {p.label}</Button>)}</div>}
            <p className="hint" style={{ marginTop: 8 }}>New targets apply to tickets created or reopened from now on. Existing deadlines are not changed.</p>
          </>}
        </Async>
      </Card>
      <Card title="Users (admin)" className="mt" flush actions={<Button size="sm" variant="primary" onClick={() => setCreating(true)}><Plus size={14} /> New user</Button>}>
        <Async state={users} skeleton={<SkeletonRows rows={4} />}>
          {(d) => <div className="table-wrap"><table className="table">
            <thead><tr><th>Name</th><th>Username</th><th>Email</th><th>Role</th><th>Status</th></tr></thead>
            <tbody>{d.results.map((u) => (
              <tr key={u.id}><td>{`${u.first_name} ${u.last_name}`.trim() || '-'}</td><td className="mono">{u.username}</td><td>{u.email}</td>
                <td>{ROLE_LABELS[u.role]}</td><td><span className={`badge ${u.is_active ? 'b-resolved' : 'b-closed'}`}>{u.is_active ? 'Active' : 'Inactive'}</span></td></tr>))}</tbody>
          </table></div>}
        </Async>
      </Card>
      {creating && <UserModal onClose={() => setCreating(false)} onSaved={() => { setCreating(false); users.reload(); }} />}
    </>
  );
}

export default function Settings() {
  const { user, logout, isAdmin } = useAuth();
  const navigate = useNavigate();
  const status = useFetch(copilotStatus);
  return (
    <>
      <PageHeader title="Profile & Settings" />
      <div className="grid cols-2">
        <Card title="Your profile">
          <dl className="kv">
            <dt>Name</dt><dd>{user.name}</dd>
            <dt>Username</dt><dd className="mono">{user.username}</dd>
            <dt>Role</dt><dd>{ROLE_LABELS[user.role]}</dd>
          </dl>
          <div className="mt"><Button onClick={() => { logout(); navigate('/login'); }}><LogOut size={14} /> Log out</Button></div>
        </Card>
        <Card title="AI & privacy">
          <dl className="kv">
            <dt>External AI</dt>
            <dd>{status.loading ? 'Checking...' : status.data?.external_ai_enabled ? <span className="badge b-ai">On (customer summaries only)</span> : <span className="badge b-low">Off</span>}</dd>
          </dl>
          <ul className="reasons" style={{ marginTop: 12 }}>
            <li>External AI is disabled in this demo. All analysis runs on your own database.</li>
            <li>Customers marked "AI restricted" are never sent to an external AI.</li>
            <li>Emails and phone numbers are masked, and customers are referred to by ID only.</li>
          </ul>
          <p className="hint" style={{ marginTop: 8 }}>The AI provider's retention and training policies have not been verified.</p>
        </Card>
      </div>
      {isAdmin && <AdminPanels />}
    </>
  );
}
