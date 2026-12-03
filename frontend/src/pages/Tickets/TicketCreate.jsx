import { useEffect, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { useForm } from '../../hooks/useForm';
import { createTicket } from '../../api/ticketApi';
import { listAgents } from '../../api/authApi';
import { rules } from '../../utils/validators';
import { CATEGORIES, IMPACTS, SEVERITIES } from '../../utils/constants';
import { Button, Card, PageHeader } from '../../components/common/ui';
import { FormError, SelectField, TextAreaField, TextField } from '../../components/forms/FormField';
import CustomerPicker from '../../components/forms/CustomerPicker';

const SCHEMA = {
  customer: [rules.required('Please choose a customer.')],
  subject: [rules.required('Subject is required.'), rules.maxLength(200, 'Subject must be 200 characters or fewer.')],
  description: [rules.required('Description is required.'), rules.minLength(10, 'Please describe the problem in at least 10 characters.')],
  category: [rules.required('Please choose a category.'), rules.oneOf(CATEGORIES.map((c) => c.value), 'Please choose a valid category.')],
  severity: [rules.required('Please choose a severity.')],
  affected_customers: [rules.required('Enter how many customers are affected.'), rules.integerMin(1, 'Enter a whole number of at least 1.')],
};

export default function TicketCreate() {
  const { isManager } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();
  const [params] = useSearchParams();
  const [agents, setAgents] = useState([]);
  useEffect(() => { if (isManager) listAgents().then(setAgents).catch(() => {}); }, [isManager]);

  const form = useForm({
    initial: { customer: params.get('customer') || '', subject: '', description: '', category: '', severity: 'medium',
      business_impact: 'low', affected_customers: '1', assigned_to: '' },
    schema: SCHEMA,
    onSubmit: async (v) => {
      const body = { ...v, affected_customers: Number(v.affected_customers) };
      if (!isManager || !v.assigned_to) delete body.assigned_to; else body.assigned_to = Number(v.assigned_to);
      const ticket = await createTicket(body);
      toast.success(`${ticket.request_code} created with ${ticket.priority} priority.`);
      navigate(`/tickets/${ticket.id}`);
    },
  });
  const f = (name) => ({ name, value: form.values[name], onChange: form.handleChange(name), onBlur: form.handleBlur(name), error: form.errors[name] });

  return (
    <>
      <PageHeader title="New ticket" subtitle="Priority and SLA deadline are calculated automatically from what you enter."
        breadcrumbs={<div className="breadcrumbs"><Link to="/tickets">Tickets</Link> / New</div>} />
      <Card>
        <form className="stack" onSubmit={form.submit} noValidate>
          <FormError message={form.formError} />
          <div className="form-grid">
            <div className="full">
              <CustomerPicker required value={form.values.customer} error={form.errors.customer}
                onChange={(code) => form.setValue('customer', code)} />
              {!isManager && <p className="hint" style={{ marginTop: 5 }}>You can create requests for customers you already support. Ask a manager to create one for a new customer.</p>}
            </div>
            <div className="full"><TextField label="Subject" required maxLength={220} {...f('subject')} /></div>
            <div className="full"><TextAreaField label="Description" required rows={5} {...f('description')} hint="What happened, when, and what the customer already tried." /></div>
            <SelectField label="Category" required placeholder="Choose a category..." options={CATEGORIES} {...f('category')} />
            <SelectField label="Severity" required options={SEVERITIES} {...f('severity')} hint="How serious the problem is for the customer." />
            <SelectField label="Business impact" options={IMPACTS} {...f('business_impact')} hint="Effect on the customer's business." />
            <TextField label="Customers affected" required type="number" min="1" {...f('affected_customers')} hint="Use more than 1 if others reported the same problem." />
            {isManager && <SelectField label="Assign to (optional)" placeholder="Leave unassigned" {...f('assigned_to')}
              options={agents.map((a) => ({ value: String(a.id), label: a.name }))} />}
          </div>
          <div className="row" style={{ justifyContent: 'flex-end' }}>
            <Link to="/tickets" className="btn secondary">Cancel</Link>
            <Button type="submit" variant="primary" loading={form.submitting}>{form.submitting ? 'Creating...' : 'Create ticket'}</Button>
          </div>
        </form>
      </Card>
    </>
  );
}
