import { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { BookOpen, Pencil, Plus, Search, Trash2 } from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { useFetch } from '../../hooks/useFetch';
import { useForm } from '../../hooks/useForm';
import { createArticle, deleteArticle, getArticle, listArticles, updateArticle } from '../../api/knowledgeApi';
import { Button, Card, EmptyState, ErrorState, PageHeader, SkeletonRows } from '../../components/common/ui';
import Pagination from '../../components/tables/Pagination';
import { ConfirmDialog, Modal } from '../../components/modals/Modal';
import { FormError, SelectField, TextAreaField, TextField } from '../../components/forms/FormField';
import { CATEGORIES } from '../../utils/constants';
import { categoryLabel, formatDate } from '../../utils/format';
import { rules } from '../../utils/validators';

const SCHEMA = {
  title: [rules.required('Title is required.'), rules.maxLength(200, 'Title must be 200 characters or fewer.')],
  category: [rules.required('Please choose a category.')],
  content: [rules.required('Content is required.'), rules.minLength(10, 'Please write at least 10 characters.')],
  tags: [rules.maxLength(200, 'Tags must be 200 characters or fewer.')],
};

function ArticleForm({ article, onClose, onSaved }) {
  const toast = useToast();
  const form = useForm({
    initial: { title: article?.title || '', category: article?.category || 'general', content: article?.content || '', tags: article?.tags || '' },
    schema: SCHEMA,
    onSubmit: async (v) => {
      const saved = article ? await updateArticle(article.id, v) : await createArticle(v);
      toast.success(article ? 'Article updated.' : 'Article added.');
      onSaved(saved);
    },
  });
  const f = (name) => ({ name, value: form.values[name], onChange: form.handleChange(name), onBlur: form.handleBlur(name), error: form.errors[name] });
  return (
    <Modal title={article ? 'Edit article' : 'New article'} onClose={onClose} wide
      footer={<><Button onClick={onClose} disabled={form.submitting}>Cancel</Button><Button variant="primary" loading={form.submitting} onClick={form.submit}>{article ? 'Save changes' : 'Add article'}</Button></>}>
      <form className="stack" onSubmit={form.submit} noValidate>
        <FormError message={form.formError} />
        <TextField label="Title" required {...f('title')} />
        <div className="form-grid">
          <SelectField label="Category" required options={CATEGORIES} {...f('category')} />
          <TextField label="Tags" {...f('tags')} hint="Comma separated, e.g. payment, refund" />
        </div>
        <TextAreaField label="Content" required rows={9} {...f('content')} hint="Troubleshooting steps or the answer to a common question." />
      </form>
    </Modal>
  );
}

export default function KnowledgeBase() {
  const { isManager } = useAuth();
  const toast = useToast();
  const [params, setParams] = useSearchParams();
  const [search, setSearch] = useState('');
  const [debounced, setDebounced] = useState('');
  const [category, setCategory] = useState('');
  const [page, setPage] = useState(1);
  const [viewing, setViewing] = useState(null);
  const [formFor, setFormFor] = useState(params.get('new') === '1' ? 'new' : null);   // 'new' | article
  const [deleting, setDeleting] = useState(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => { const t = setTimeout(() => { setDebounced(search.trim()); setPage(1); }, 350); return () => clearTimeout(t); }, [search]);
  const state = useFetch(() => listArticles({ search: debounced, category, page }), [debounced, category, page]);

  // /knowledge?article=ID opens that article (links from search and the Copilot).
  const articleId = params.get('article');
  useEffect(() => { if (articleId) getArticle(articleId).then(setViewing).catch(() => toast.error('That article could not be loaded.')); }, [articleId]);   // eslint-disable-line react-hooks/exhaustive-deps
  const clearParams = () => { if (params.toString()) setParams({}, { replace: true }); };

  const confirmDelete = async () => {
    setBusy(true);
    try { await deleteArticle(deleting.id); toast.success('Article deleted.'); setDeleting(null); setViewing(null); clearParams(); state.reload(); }
    catch { toast.error('Could not delete the article.'); }
    finally { setBusy(false); }
  };

  return (
    <>
      <PageHeader title="Knowledge Base" subtitle="Troubleshooting guides and answers for common issues."
        actions={<Button variant="primary" onClick={() => setFormFor('new')}><Plus size={15} /> New article</Button>} />
      <Card flush>
        <div className="toolbar">
          <div className="search" style={{ maxWidth: 340 }}>
            <Search size={15} />
            <input placeholder="Search articles..." aria-label="Search articles" value={search} onChange={(e) => setSearch(e.target.value)} />
          </div>
          <select className="input" style={{ width: 'auto' }} aria-label="Filter by category" value={category} onChange={(e) => { setCategory(e.target.value); setPage(1); }}>
            <option value="">All categories</option>
            {CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
        </div>
        {state.loading && !state.data && <SkeletonRows rows={5} />}
        {state.error && !state.data && <ErrorState message={state.error} onRetry={state.reload} />}
        {state.data && (state.data.results.length === 0
          ? <EmptyState icon={BookOpen} title="No articles found" message={debounced || category ? 'Try a different search or category.' : 'Add the first article to help your team.'}
              action={<Button variant="primary" onClick={() => setFormFor('new')}>New article</Button>} />
          : <>
            <div className="grid cols-3" style={{ padding: 16, opacity: state.loading ? 0.6 : 1 }}>
              {state.data.results.map((a) => (
                <button key={a.id} className="card" onClick={() => setViewing(a)} style={{ textAlign: 'left', padding: 16, cursor: 'pointer', font: 'inherit' }}>
                  <span className="badge b-open">{categoryLabel(a.category)}</span>
                  <h4 style={{ margin: '8px 0 4px' }}>{a.title}</h4>
                  <p className="muted" style={{ display: '-webkit-box', WebkitLineClamp: 3, WebkitBoxOrient: 'vertical', overflow: 'hidden' }}>{a.content}</p>
                  <div className="muted" style={{ fontSize: 12, marginTop: 8 }}>Updated {formatDate(a.updated_at)}{a.created_by_name ? ` · ${a.created_by_name}` : ''}</div>
                </button>
              ))}
            </div>
            <Pagination page={page} count={state.data.count} onPage={setPage} />
          </>)}
      </Card>

      {viewing && !formFor && (
        <Modal title={viewing.title} wide onClose={() => { setViewing(null); clearParams(); }}
          footer={<>
            {isManager && <Button variant="danger" onClick={() => setDeleting(viewing)}><Trash2 size={14} /> Delete</Button>}
            <Button onClick={() => setFormFor(viewing)}><Pencil size={14} /> Edit</Button>
          </>}>
          <div className="row wrap" style={{ marginBottom: 12 }}>
            <span className="badge b-open">{categoryLabel(viewing.category)}</span>
            {viewing.tags && viewing.tags.split(',').map((t) => <span key={t} className="badge b-low">{t.trim()}</span>)}
          </div>
          <p style={{ whiteSpace: 'pre-wrap' }}>{viewing.content}</p>
          <p className="muted" style={{ marginTop: 14, fontSize: 12.5 }}>Last updated {formatDate(viewing.updated_at)}{viewing.created_by_name ? ` · added by ${viewing.created_by_name}` : ''}</p>
        </Modal>
      )}
      {formFor && <ArticleForm article={formFor === 'new' ? null : formFor} onClose={() => { setFormFor(null); clearParams(); }}
        onSaved={(a) => { setFormFor(null); setViewing(a); clearParams(); state.reload(); }} />}
      {deleting && <ConfirmDialog danger title="Delete this article?" confirmLabel="Delete" loading={busy}
        message={<>"{deleting.title}" will be permanently deleted. This cannot be undone.</>} onConfirm={confirmDelete} onCancel={() => setDeleting(null)} />}
    </>
  );
}
