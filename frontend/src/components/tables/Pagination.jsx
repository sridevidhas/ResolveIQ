import { ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from '../common/ui';

// Works with DRF's PageNumberPagination (count + page size 20).
export default function Pagination({ page, count, pageSize = 20, onPage }) {
  const pages = Math.max(1, Math.ceil(count / pageSize));
  const from = count === 0 ? 0 : (page - 1) * pageSize + 1;
  const to = Math.min(page * pageSize, count);
  return (
    <div className="pagination">
      <span>{count === 0 ? 'No results' : `Showing ${from}-${to} of ${count}`}</span>
      <div className="row">
        <Button size="sm" disabled={page <= 1} onClick={() => onPage(page - 1)} aria-label="Previous page"><ChevronLeft size={14} /> Prev</Button>
        <span>Page {page} of {pages}</span>
        <Button size="sm" disabled={page >= pages} onClick={() => onPage(page + 1)} aria-label="Next page">Next <ChevronRight size={14} /></Button>
      </div>
    </div>
  );
}
