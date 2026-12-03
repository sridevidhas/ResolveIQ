import { useEffect, useState } from 'react';
import { Lightbulb } from 'lucide-react';
import { Modal } from './Modal';
import { Button, Spinner } from '../common/ui';
import { SelectField, FormError } from '../forms/FormField';
import { assignTicket, recommendAgent } from '../../api/ticketApi';
import { listAgents } from '../../api/authApi';
import { useToast } from '../../context/ToastContext';
import { mapApiErrors } from '../../utils/validators';

// Manager approval step for (re)assignment. Recommendations are suggestions only:
// nothing is assigned until the manager presses the button.
export default function AssignModal({ ticket, onClose, onDone, initialAgent }) {
  const toast = useToast();
  const [agents, setAgents] = useState([]);
  const [recs, setRecs] = useState(null);
  const [agent, setAgent] = useState(initialAgent ? String(initialAgent) : '');
  const [error, setError] = useState('');
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    listAgents().then(setAgents).catch(() => setFormError('Could not load the list of agents.'));
    recommendAgent(ticket.id).then(setRecs).catch(() => setRecs([]));
  }, [ticket.id]);

  const submit = async (e) => {
    e?.preventDefault();
    if (saving) return;
    if (!agent) { setError('Please choose an agent.'); return; }
    setError(''); setFormError(''); setSaving(true);
    try {
      await assignTicket(ticket.id, Number(agent));
      toast.success(`${ticket.request_code} assigned.`);
      onDone();
    } catch (err) {
      const { fields, form } = mapApiErrors(err);
      setError(fields.assignee || ''); setFormError(form);
    } finally { setSaving(false); }
  };

  return (
    <Modal title={`Assign ${ticket.request_code}`} onClose={onClose}
      footer={<><Button onClick={onClose} disabled={saving}>Cancel</Button><Button variant="primary" loading={saving} onClick={submit}>Approve assignment</Button></>}>
      <form className="stack" onSubmit={submit} noValidate>
        <FormError message={formError} />
        <div className="callout violet">
          <div className="row" style={{ marginBottom: 6 }}><Lightbulb size={15} /><strong>Suggested agents</strong></div>
          {recs === null && <Spinner />}
          {recs?.length === 0 && 'No suggestions available.'}
          {recs?.map((r) => (
            <div key={r.agent_id} className="row spread" style={{ padding: '3px 0' }}>
              <span><strong>{r.name}</strong><span className="muted"> · {r.reason}</span></span>
              <button type="button" className="link-btn" onClick={() => { setAgent(String(r.agent_id)); setError(''); }}>Select</button>
            </div>
          ))}
          <div style={{ fontSize: 12, marginTop: 6 }}>Based on current workload and past requests in this category. You decide.</div>
        </div>
        <SelectField label="Assign to" name="assignee" required value={agent} placeholder="Choose an agent..."
          onChange={(e) => { setAgent(e.target.value); setError(''); }} error={error}
          options={agents.map((a) => ({ value: String(a.id), label: a.name }))} />
        {ticket.assigned_to_name && <p className="muted">Currently assigned to {ticket.assigned_to_name}.</p>}
      </form>
    </Modal>
  );
}
