import { useEffect, useState } from 'react';
import { AlertCircle, X } from 'lucide-react';
import { listCustomers } from '../../api/customerApi';

// Type-ahead customer chooser. It asks the API (which only returns customers the user
// may see) instead of loading every customer into the browser. Value = customer ID code.
export default function CustomerPicker({ value, onChange, error, label = 'Customer', required }) {
  const [term, setTerm] = useState('');
  const [options, setOptions] = useState([]);
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    if (!open) return undefined;
    const timer = setTimeout(() => {
      listCustomers({ search: term }).then((d) => setOptions(d.results)).catch(() => setOptions([]));
    }, 250);
    return () => clearTimeout(timer);
  }, [term, open]);

  useEffect(() => { if (!value) setSelected(null); }, [value]);

  const choose = (c) => { setSelected(c); onChange(c.customer_id); setOpen(false); setTerm(''); };

  return (
    <div className="field" style={{ position: 'relative' }}>
      <label htmlFor="field-customer">{label}{required && <span className="req" aria-hidden="true"> *</span>}</label>
      {selected ? (
        <div className="input row spread" style={{ height: 38 }}>
          <span><strong>{selected.customer_id}</strong> {selected.name}{selected.company ? <span className="muted"> · {selected.company}</span> : null}</span>
          <button type="button" className="icon-btn" style={{ width: 24, height: 24, border: 0 }} aria-label="Clear customer"
            onClick={() => { setSelected(null); onChange(''); }}><X size={14} /></button>
        </div>
      ) : (
        <input id="field-customer" name="customer" className={`input ${error ? 'invalid' : ''}`} type="text" autoComplete="off"
          placeholder="Search by name, company or ID (e.g. C101)" value={term}
          aria-invalid={error ? 'true' : undefined} aria-describedby={error ? 'error-customer' : undefined}
          onChange={(e) => { setTerm(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)}
          onBlur={() => setTimeout(() => setOpen(false), 150)} />
      )}
      {open && !selected && (
        <div className="menu-panel" style={{ left: 0, right: 0, top: 66, maxHeight: 240, overflowY: 'auto' }} role="listbox">
          {options.length === 0 && <div className="muted" style={{ padding: 10 }}>No matching customers you can access.</div>}
          {options.map((c) => (
            <button key={c.id} type="button" className="menu-item" role="option" onMouseDown={() => choose(c)}>
              <strong>{c.customer_id}</strong> {c.name} <span className="muted">{c.company}</span>
            </button>
          ))}
        </div>
      )}
      {error && <span className="error-text" id="error-customer" role="alert"><AlertCircle size={13} /> {error}</span>}
    </div>
  );
}
