import { AlertCircle } from 'lucide-react';

// Shared wrapper: label, control, hint and the inline error directly underneath.
function Field({ label, name, required, error, hint, children }) {
  return (
    <div className="field">
      <label htmlFor={`field-${name}`}>
        {label}{required && <span className="req" aria-hidden="true"> *</span>}
      </label>
      {children}
      {hint && !error && <span className="hint" id={`hint-${name}`}>{hint}</span>}
      {error && (
        <span className="error-text" id={`error-${name}`} role="alert">
          <AlertCircle size={13} /> {error}
        </span>
      )}
    </div>
  );
}

const aria = (name, error, hint) => ({
  id: `field-${name}`,
  name,
  'aria-invalid': error ? 'true' : undefined,
  'aria-describedby': error ? `error-${name}` : hint ? `hint-${name}` : undefined,
});

export function TextField({ label, name, value, onChange, onBlur, error, required, hint, type = 'text', ...rest }) {
  return (
    <Field label={label} name={name} required={required} error={error} hint={hint}>
      <input className={`input ${error ? 'invalid' : ''}`} type={type} value={value ?? ''}
        onChange={onChange} onBlur={onBlur} {...aria(name, error, hint)} {...rest} />
    </Field>
  );
}

export function TextAreaField({ label, name, value, onChange, onBlur, error, required, hint, rows = 4, ...rest }) {
  return (
    <Field label={label} name={name} required={required} error={error} hint={hint}>
      <textarea className={`input ${error ? 'invalid' : ''}`} rows={rows} value={value ?? ''}
        onChange={onChange} onBlur={onBlur} {...aria(name, error, hint)} {...rest} />
    </Field>
  );
}

export function SelectField({ label, name, value, onChange, onBlur, error, required, hint, options, placeholder, ...rest }) {
  return (
    <Field label={label} name={name} required={required} error={error} hint={hint}>
      <select className={`input ${error ? 'invalid' : ''}`} value={value ?? ''} onChange={onChange}
        onBlur={onBlur} {...aria(name, error, hint)} {...rest}>
        {placeholder !== undefined && <option value="">{placeholder}</option>}
        {options.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
      </select>
    </Field>
  );
}

export function CheckboxField({ label, name, checked, onChange, hint }) {
  return (
    <div className="checkbox">
      <input type="checkbox" id={`field-${name}`} name={name} checked={Boolean(checked)} onChange={onChange} />
      <label htmlFor={`field-${name}`}>
        <span style={{ fontWeight: 600 }}>{label}</span>
        {hint && <div className="hint">{hint}</div>}
      </label>
    </div>
  );
}

export function FormError({ message }) {
  return message ? <div className="form-error" role="alert">{message}</div> : null;
}
