// Reusable client-side validation. The Django API stays authoritative:
// anything it rejects is mapped back onto the matching field by mapApiErrors().
const isBlank = (v) => String(v ?? '').trim() === '';

export const rules = {
  required: (message = 'This field is required.') => (v) => (isBlank(v) ? message : null),
  email: (message = 'Please enter a valid email address.') => (v) =>
    isBlank(v) || /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(String(v).trim()) ? null : message,
  // Optional phone: digits with spaces, dashes, brackets and a leading +, 7-20 digits.
  phone: (message = 'Please enter a valid phone number.') => (v) => {
    if (isBlank(v)) return null;
    const digits = String(v).replace(/\D/g, '');
    return /^[+\d][\d\s().-]*$/.test(String(v).trim()) && digits.length >= 7 && digits.length <= 15 ? null : message;
  },
  minLength: (n, message) => (v) =>
    isBlank(v) || String(v).trim().length >= n ? null : message || `Must be at least ${n} characters.`,
  maxLength: (n, message) => (v) =>
    String(v ?? '').length <= n ? null : message || `Must be at most ${n} characters.`,
  integerMin: (n, message) => (v) =>
    isBlank(v) || (Number.isInteger(Number(v)) && Number(v) >= n) ? null : message || `Enter a whole number of at least ${n}.`,
  oneOf: (allowed, message = 'Please choose a valid option.') => (v) =>
    allowed.includes(v) ? null : message,
};

// schema: { fieldName: [rule, rule, ...] }  ->  { fieldName: 'first error message' }
export function validate(values, schema) {
  const errors = {};
  for (const [field, fieldRules] of Object.entries(schema)) {
    for (const rule of fieldRules) {
      const message = rule(values[field], values);
      if (message) {
        errors[field] = message;
        break;
      }
    }
  }
  return errors;
}

// Turns an Axios error from DRF into { fields: {name: message}, form: message }.
export function mapApiErrors(error) {
  const data = error?.response?.data;
  const fields = {};
  let form = '';
  if (data && typeof data === 'object' && !Array.isArray(data)) {
    for (const [key, value] of Object.entries(data)) {
      const message = Array.isArray(value) ? value.join(' ') : typeof value === 'string' ? value : null;
      if (!message) continue;
      if (key === 'detail' || key === 'non_field_errors') form = message;
      else fields[key] = message;
    }
  }
  if (!form && !Object.keys(fields).length) form = errorMessage(error);
  return { fields, form };
}

export function errorMessage(error) {
  if (!error?.response) return 'Cannot reach the server. Check that the backend is running and try again.';
  const { status, data } = error.response;
  if (status === 403) return data?.detail || 'You do not have permission to do that.';
  if (status === 404) return 'That record was not found or you do not have access to it.';
  if (status >= 500) return 'The server had a problem. Please try again.';
  if (typeof data?.detail === 'string') return data.detail;
  return 'The request could not be completed.';
}
