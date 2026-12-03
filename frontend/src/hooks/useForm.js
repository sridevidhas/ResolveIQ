import { useCallback, useRef, useState } from 'react';
import { mapApiErrors, validate } from '../utils/validators';

/**
 * Form state + validation used by every form in the app.
 *  - validates a field on blur, and on submit
 *  - clears a field's error as soon as the value becomes valid
 *  - keeps the user's input when the API call fails
 *  - maps Django validation errors onto the right fields
 *  - ignores a second submit while one is in flight
 */
export function useForm({ initial, schema, onSubmit }) {
  const [values, setValues] = useState(initial);
  const [errors, setErrors] = useState({});
  const [formError, setFormError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const inFlight = useRef(false);

  const checkField = useCallback((name, nextValues) => {
    const fieldSchema = schema[name] ? { [name]: schema[name] } : null;
    if (!fieldSchema) return;
    const result = validate(nextValues, fieldSchema);
    setErrors((prev) => {
      const next = { ...prev };
      if (result[name]) next[name] = result[name]; else delete next[name];
      return next;
    });
  }, [schema]);

  const setValue = useCallback((name, value) => {
    setValues((prev) => {
      const next = { ...prev, [name]: value };
      // Only re-check fields that are already showing an error, so typing is not noisy.
      setErrors((errs) => {
        if (!errs[name]) return errs;
        const result = validate(next, { [name]: schema[name] || [] });
        const copy = { ...errs };
        if (result[name]) copy[name] = result[name]; else delete copy[name];
        return copy;
      });
      return next;
    });
  }, [schema]);

  const handleChange = (name) => (e) => {
    const t = e.target;
    setValue(name, t.type === 'checkbox' ? t.checked : t.value);
  };
  const handleBlur = (name) => () => checkField(name, values);

  const reset = useCallback((next = initial) => {
    setValues(next); setErrors({}); setFormError('');
  }, [initial]);

  const submit = async (e) => {
    e?.preventDefault();
    if (inFlight.current) return;
    setFormError('');
    const found = validate(values, schema);
    setErrors(found);
    const firstInvalid = Object.keys(found)[0];
    if (firstInvalid) {
      document.getElementById(`field-${firstInvalid}`)?.focus();
      return;
    }
    inFlight.current = true;
    setSubmitting(true);
    try {
      await onSubmit(values);
    } catch (err) {
      const { fields, form } = mapApiErrors(err);
      setErrors((prev) => ({ ...prev, ...fields }));
      setFormError(form);
      const first = Object.keys(fields)[0];
      if (first) document.getElementById(`field-${first}`)?.focus();
    } finally {
      inFlight.current = false;
      setSubmitting(false);
    }
  };

  return { values, errors, formError, submitting, setValue, setValues, setFormError, handleChange, handleBlur, submit, reset };
}
