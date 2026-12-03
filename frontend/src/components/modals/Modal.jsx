import { useEffect, useRef } from 'react';
import { X } from 'lucide-react';
import { Button } from '../common/ui';

export function Modal({ title, onClose, children, footer, wide }) {
  const ref = useRef(null);
  const previouslyFocused = useRef(document.activeElement);

  useEffect(() => {
    const first = ref.current?.querySelector('input, select, textarea, button:not([data-close])');
    (first || ref.current)?.focus();
    const onKey = (e) => {
      if (e.key === 'Escape') onClose();
      if (e.key === 'Tab') {   // keep keyboard focus inside the dialog
        const nodes = ref.current.querySelectorAll('a[href], button:not(:disabled), input, select, textarea');
        if (!nodes.length) return;
        const [firstNode, lastNode] = [nodes[0], nodes[nodes.length - 1]];
        if (e.shiftKey && document.activeElement === firstNode) { e.preventDefault(); lastNode.focus(); }
        else if (!e.shiftKey && document.activeElement === lastNode) { e.preventDefault(); firstNode.focus(); }
      }
    };
    document.addEventListener('keydown', onKey);
    const restore = previouslyFocused.current;
    return () => { document.removeEventListener('keydown', onKey); restore?.focus?.(); };
  }, [onClose]);

  return (
    <div className="modal-scrim" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className={`modal ${wide ? 'wide' : ''}`} role="dialog" aria-modal="true" aria-label={title} ref={ref} tabIndex={-1}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="icon-btn" data-close onClick={onClose} aria-label="Close dialog"><X size={16} /></button>
        </div>
        <div className="modal-body">{children}</div>
        {footer && <div className="modal-foot">{footer}</div>}
      </div>
    </div>
  );
}

export function ConfirmDialog({ title, message, confirmLabel = 'Confirm', danger, loading, onConfirm, onCancel }) {
  return (
    <Modal title={title} onClose={onCancel}
      footer={<>
        <Button onClick={onCancel} disabled={loading}>Cancel</Button>
        <Button variant={danger ? 'danger' : 'primary'} loading={loading} onClick={onConfirm}>{confirmLabel}</Button>
      </>}>
      <div>{message}</div>
    </Modal>
  );
}
