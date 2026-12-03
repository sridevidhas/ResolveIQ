import { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { Plus, Search } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useFetch } from '../../hooks/useFetch';
import { listCustomers } from '../../api/customerApi';
import { Button, Card, EmptyState, ErrorState, PageHeader, SkeletonRows } from '../../components/common/ui';
import Pagination from '../../components/tables/Pagination';
import CustomerFormModal from '../../components/modals/CustomerFormModal';
import { formatDate } from '../../utils/format';

export default function CustomerList() {
  const { isManager } = useAuth();
  const navigate = useNavigate();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState('');
  const [debounced, setDebounced] = useState('');
  const [openOnly, setOpenOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [creating, setCreating] = useState(isManager && params.get('new') === '1');

  useEffect(() => { const t = setTimeout(() => { setDebounced(search.trim()); setPage(1); }, 350); return () => clearTimeout(t); }, [search]);
  useEffect(() => { if (params.get('new') === '1' && isManager) setCreating(true); }, [params, isManager]);

  const state = useFetch(() => listCustomers({ search: debounced, page, ordering: openOnly ? '-open_tickets' : 'customer_id' }), [debounced, page, openOnly]);
  const closeModal = () => { setCreating(false); if (params.get('new')) setParams({}, { replace: true }); };
  const rows = state.data?.results || [];
  const shown = openOnly ? rows.filter((c) => c.open_tickets > 0) : rows;

  return (
    <>
      <PageHeader title="Customers" subtitle={isManager ? 'All customer accounts.' : 'Customers you currently support.'}
        actions={isManager && <Button variant="primary" onClick={() => setCreating(true)}><Plus size={15} /> New customer</Button>} />
      <Card flush>
        <div className="toolbar">
          <div className="search" style={{ maxWidth: 340 }}>
            <Search size={15} />
            <input placeholder="Search name, ID, email, company..." aria-label="Search customers" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <label className="row" style={{ gap: 6 }}>
            <input type="checkbox" checked={openOnly} onChange={(e) => { setOpenOnly(e.target.checked); setPage(1); }} style={{ accentColor: 'var(--teal)' }} />
            Only customers with open tickets
          </label>
        </div>
        {state.loading && !state.data && <SkeletonRows rows={8} />}
        {state.error && !state.data && <ErrorState message={state.error} onRetry={state.reload} />}
        {state.data && (shown.length === 0
          ? <EmptyState title="No customers found" message={debounced ? `Nothing matches "${debounced}".` : 'There are no customers you can access yet.'} />
          : <div style={{ opacity: state.loading ? 0.6 : 1 }}>
            <div className="table-wrap">
              <table className="table">
                <thead><tr><th>Customer</th><th>ID</th><th>Email</th><th>Company</th><th>Open tickets</th><th>Customer since</th></tr></thead>
                <tbody>
                  {shown.map((c) => (
                    <tr key={c.id} className="clickable" onClick={() => navigate(`/customers/${c.id}`)}>
                      <td><span className="cell-title">{c.name}</span>{c.restrict_external_ai && <span className="badge b-ai" style={{ marginLeft: 8 }} title="External AI processing is restricted for this customer">AI restricted</span>}</td>
                      <td className="mono">{c.customer_id}</td>
                      <td>{c.email || <span className="muted">-</span>}</td>
                      <td>{c.company || <span className="muted">-</span>}</td>
                      <td>{c.open_tickets > 0 ? <span className={`badge ${c.open_tickets >= 2 ? 'b-high' : 'b-open'}`}>{c.open_tickets}</span> : <span className="muted">0</span>}</td>
                      <td className="muted">{formatDate(c.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <Pagination page={page} count={state.data.count} onPage={setPage} />
          </div>)}
      </Card>
      {creating && <CustomerFormModal onClose={closeModal} onSaved={(c) => { closeModal(); navigate(`/customers/${c.id}`); }} />}
    </>
  );
}
