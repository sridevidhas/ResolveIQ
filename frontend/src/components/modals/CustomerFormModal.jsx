import { Modal } from './Modal';
import { Button } from '../common/ui';
import { CheckboxField, FormError, TextField } from '../forms/FormField';
import { useForm } from '../../hooks/useForm';
import { createCustomer, updateCustomer } from '../../api/customerApi';
import { useToast } from '../../context/ToastContext';
import { rules } from '../../utils/validators';

const SCHEMA = {
  customer_id: [rules.required('Customer ID is required.'), rules.maxLength(20, 'Customer ID must be 20 characters or fewer.'),
    (v) => (/^[A-Za-z0-9-]*$/.test(v || '') ? null : 'Use letters, numbers and hyphens only.')],
  name: [rules.required('Customer name is required.'), rules.maxLength(120)],
  email: [rules.required('Email address is required.'), rules.email()],
  phone: [rules.phone('Please enter a valid phone number, e.g. +1 555 0100.')],
  company: [rules.maxLength(120)],
  account_details: [rules.maxLength(200)],
};

// Create or edit a customer (managers and admins only; the API enforces this too).
export default function CustomerFormModal({ customer, onClose, onSaved }) {
  const toast = useToast();
  const editing = Boolean(customer);
  const form = useForm({
    initial: {
      customer_id: customer?.customer_id || '', name: customer?.name || '', email: customer?.email || '',
      phone: customer?.phone || '', company: customer?.company || '', account_details: customer?.account_details || '',
      restrict_external_ai: customer?.restrict_external_ai || false,
    },
    schema: editing ? { ...SCHEMA, customer_id: [] } : SCHEMA,
    onSubmit: async (v) => {
      const body = { ...v };
      if (editing) delete body.customer_id;
      const saved = editing ? await updateCustomer(customer.id, body) : await createCustomer(body);
      toast.success(`Customer ${saved.customer_id} ${editing ? 'updated' : 'created'}.`);
      onSaved(saved);
    },
  });
  const f = (name) => ({ name, value: form.values[name], onChange: form.handleChange(name), onBlur: form.handleBlur(name), error: form.errors[name] });

  return (
    <Modal title={editing ? `Edit ${customer.customer_id}` : 'New customer'} onClose={onClose} wide
      footer={<><Button onClick={onClose} disabled={form.submitting}>Cancel</Button>
        <Button variant="primary" loading={form.submitting} onClick={form.submit}>{editing ? 'Save changes' : 'Create customer'}</Button></>}>
      <form className="stack" onSubmit={form.submit} noValidate>
        <FormError message={form.formError} />
        <div className="form-grid">
          <TextField label="Customer ID" required disabled={editing} placeholder="e.g. C125" {...f('customer_id')} hint={editing ? 'The ID cannot be changed.' : 'Unique ID shown to employees.'} />
          <TextField label="Customer name" required {...f('name')} />
          <TextField label="Email address" required type="email" {...f('email')} />
          <TextField label="Phone" type="tel" {...f('phone')} />
          <TextField label="Company" {...f('company')} />
          <TextField label="Account details" {...f('account_details')} placeholder="e.g. Enterprise plan" />
          <div className="full">
            <CheckboxField label="Restrict external AI processing" name="restrict_external_ai"
              checked={form.values.restrict_external_ai} onChange={form.handleChange('restrict_external_ai')}
              hint="When on, this customer's data is never sent to an external AI service. The Copilot still answers from the database." />
          </div>
        </div>
      </form>
    </Modal>
  );
}
