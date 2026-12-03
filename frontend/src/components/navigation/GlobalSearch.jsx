import { useEffect, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BookOpen, Search, Ticket, User } from 'lucide-react';
import { globalSearch } from '../../api/assistantApi';
import { statusLabel } from '../../utils/format';

// Searches tickets, customers and articles through the backend (/api/search/),
// which only returns records the logged-in user may see.
export default function GlobalSearch() {
  const [q, setQ] = useState('');
  const [results, setResults] = useState(null);
  const [loading, setLoading] = useState(false);
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const box = useRef(null);

  useEffect(() => {
    if (q.trim().length < 2) { setResults(null); return undefined; }
    setLoading(true);
    const timer = setTimeout(() => {
      globalSearch(q.trim()).then(setResults).catch(() => setResults({ tickets: [], customers: [], articles: [], failed: true })).finally(() => setLoading(false));
    }, 300);
    return () => clearTimeout(timer);
  }, [q]);

  useEffect(() => {
    const onDown = (e) => { if (box.current && !box.current.contains(e.target)) setOpen(false); };
    document.addEventListener('mousedown', onDown);
    return () => document.removeEventListener('mousedown', onDown);
  }, []);

  const go = (path) => { setOpen(false); setQ(''); setResults(null); navigate(path); };
  const empty = results && !results.tickets.length && !results.customers.length && !results.articles.length;

  return (
    <div className="search" ref={box}>
      <Search size={16} aria-hidden="true" />
      <input value={q} placeholder="Search tickets, customers, articles..." aria-label="Global search"
        onChange={(e) => { setQ(e.target.value); setOpen(true); }} onFocus={() => setOpen(true)}
        onKeyDown={(e) => e.key === 'Escape' && setOpen(false)} />
      {open && q.trim().length >= 2 && (
        <div className="search-results" role="listbox">
          {loading && !results && <div className="muted" style={{ padding: 12 }}>Searching...</div>}
          {results?.failed && <div className="muted" style={{ padding: 12 }}>Search is unavailable right now.</div>}
          {empty && !results.failed && <div className="muted" style={{ padding: 12 }}>No results for "{q.trim()}".</div>}
          {results?.tickets.length > 0 && <div className="search-group">Tickets</div>}
          {results?.tickets.map((t) => (
            <div key={`t${t.id}`} className="search-item" role="option" tabIndex={0} onClick={() => go(`/tickets/${t.id}`)}
              onKeyDown={(e) => e.key === 'Enter' && go(`/tickets/${t.id}`)}>
              <Ticket size={15} className="muted" />
              <div className="grow"><strong>{t.request_code}</strong> {t.subject}<div className="muted" style={{ fontSize: 12 }}>{t.customer_id} · {statusLabel(t.status)}</div></div>
            </div>
          ))}
          {results?.customers.length > 0 && <div className="search-group">Customers</div>}
          {results?.customers.map((c) => (
            <div key={`c${c.id}`} className="search-item" role="option" tabIndex={0} onClick={() => go(`/customers/${c.id}`)}
              onKeyDown={(e) => e.key === 'Enter' && go(`/customers/${c.id}`)}>
              <User size={15} className="muted" />
              <div className="grow"><strong>{c.name}</strong> <span className="muted">{c.customer_id}</span><div className="muted" style={{ fontSize: 12 }}>{c.company}</div></div>
            </div>
          ))}
          {results?.articles.length > 0 && <div className="search-group">Knowledge base</div>}
          {results?.articles.map((a) => (
            <div key={`a${a.id}`} className="search-item" role="option" tabIndex={0} onClick={() => go(`/knowledge?article=${a.id}`)}
              onKeyDown={(e) => e.key === 'Enter' && go(`/knowledge?article=${a.id}`)}>
              <BookOpen size={15} className="muted" />
              <div className="grow">{a.title}</div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
