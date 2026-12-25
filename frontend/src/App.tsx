import { FormEvent, useEffect, useState } from 'react'
import { Navigate, Route, Routes, useLocation, useNavigate } from 'react-router-dom'
import axios from 'axios'
import { BarChart3, Building2, ChevronRight, GraduationCap, LayoutDashboard, LogOut, Menu, Pencil, Plus, Search, UserCheck, Users, X } from 'lucide-react'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api/v1' })
api.interceptors.request.use(config => {
  const token = localStorage.getItem('campus_token')
  if (token) config.headers.Authorization = `Bearer ${token}`
  return config
})

const nav = [
  { label: 'Dashboard', path: '/', icon: LayoutDashboard },
  { label: 'Colleges', path: '/colleges', icon: Building2 },
  { label: 'Students', path: '/students', icon: Users },
  { label: 'Recruitment Drives', path: '/drives', icon: GraduationCap },
  { label: 'Applicants', path: '/applications', icon: UserCheck },
  { label: 'Online Test', path: '/online', icon: BarChart3 },
  { label: 'Technical Interview', path: '/technical', icon: UserCheck },
  { label: 'HR Interview', path: '/hr', icon: UserCheck },
  { label: 'Selected Candidates', path: '/selected', icon: ChevronRight },
  { label: 'Reports', path: '/reports', icon: BarChart3 },
  { label: 'Account Administration', path: '/admin/accounts', icon: Users, adminOnly: true },
  { label: 'Audit History', path: '/admin/audit', icon: UserCheck, adminOnly: true },
]

function Status({ value }: { value?: string }) {
  const status = value || 'PENDING'
  const color = status === 'PASSED' || status === 'SELECTED' ? 'bg-emerald-100 text-emerald-700'
    : status === 'FAILED' || status === 'REJECTED' ? 'bg-red-100 text-red-700'
    : status === 'PENDING' || status.includes('PENDING') ? 'bg-amber-100 text-amber-700'
    : 'bg-slate-100 text-slate-700'
  return <span className={`inline-flex rounded-full px-2.5 py-1 text-xs font-semibold ${color}`}>{status.replaceAll('_', ' ')}</span>
}

function Login() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const navigate = useNavigate()
  async function submit(e: FormEvent) {
    e.preventDefault(); setError('')
    try {
      const { data } = await api.post('/auth/login', { email, password })
      localStorage.setItem('campus_token', data.access_token)
      navigate('/')
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Unable to sign in')
    }
  }
  return (
    <div className="grid min-h-screen lg:grid-cols-[1.15fr_0.85fr]">
      <div className="hidden items-center justify-center bg-navy p-12 text-white lg:flex">
        <div className="max-w-lg">
          <div className="mb-8 text-3xl font-bold tracking-tight">HYUNDAI <span className="text-blue-300">CAMPUSCONNECT</span></div>
          <h1 className="text-5xl font-semibold leading-tight">Campus recruitment, managed with clarity.</h1>
          <p className="mt-5 max-w-md text-lg text-blue-100">One secure workspace for colleges, candidates, evaluations and final selections.</p>
        </div>
      </div>
      <main className="flex items-center justify-center px-6 py-12">
        <form onSubmit={submit} className="w-full max-w-md">
          <div className="mb-10 lg:hidden">
            <div className="text-xl font-bold text-navy">HYUNDAI CAMPUSCONNECT</div>
            <div className="mt-1 text-sm text-slate-500">Campus Recruitment Management System</div>
          </div>
          <h2 className="text-2xl font-bold">Welcome back</h2>
          <p className="mt-1 text-sm text-slate-500">Sign in to your recruitment workspace</p>
          {error && <div className="mt-5 rounded-lg border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">{error}</div>}
          <label className="mt-6 block text-sm font-semibold">Email address</label>
          <input className="field mt-2" type="email" value={email} onChange={e => setEmail(e.target.value)} required />
          <label className="mt-4 block text-sm font-semibold">Password</label>
          <input className="field mt-2" type="password" value={password} onChange={e => setPassword(e.target.value)} required />
          <button className="btn-primary mt-6 w-full" type="submit">Sign in</button>
        </form>
      </main>
    </div>
  )
}

function Shell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false)
  const role = useRole()
  const location = useLocation()
  const navigate = useNavigate()
  function logout() { localStorage.removeItem('campus_token'); navigate('/login') }
  return (
    <div className="min-h-screen lg:flex">
      {open && <button aria-label="Close menu" className="fixed inset-0 z-40 bg-slate-950/40 lg:hidden" onClick={() => setOpen(false)} />}
      <aside className={`fixed inset-y-0 left-0 z-50 w-[280px] bg-navy text-white transition-transform lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="flex h-[72px] items-center justify-between border-b border-white/10 px-5">
          <div><div className="text-sm font-bold tracking-wide">HYUNDAI</div><div className="text-xs text-blue-200">CAMPUSCONNECT</div></div>
          <button className="lg:hidden" onClick={() => setOpen(false)}><X size={20} /></button>
        </div>
        <nav className="space-y-1 p-3">
          {nav.filter(item => !item.adminOnly || role === 'SUPER_ADMIN').map(item => {
            const Icon = item.icon
            const active = location.pathname === item.path
            return <button key={item.path} onClick={() => { navigate(item.path); setOpen(false) }}
              className={`flex w-full items-center gap-3 rounded-lg px-3 py-3 text-sm text-left ${active ? 'bg-white text-navy' : 'text-blue-100 hover:bg-white/10'}`}>
              <Icon size={18} /><span>{item.label}</span>
            </button>
          })}
        </nav>
        <button onClick={logout} className="absolute bottom-5 left-3 flex w-[256px] items-center gap-3 rounded-lg px-3 py-3 text-sm text-blue-100 hover:bg-white/10"><LogOut size={18}/> Sign out</button>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="sticky top-0 z-30 flex h-[72px] items-center justify-between border-b border-slate-200 bg-white px-4 md:px-7">
          <button className="rounded-lg border border-slate-200 p-2 lg:hidden" onClick={() => setOpen(true)}><Menu size={20}/></button>
          <div className="hidden text-sm text-slate-500 sm:block">Recruitment workspace</div>
          <div className="flex items-center gap-3"><span className="hidden text-xs text-slate-500 sm:block">Live updates enabled</span><div className="grid h-9 w-9 place-items-center rounded-full bg-navy text-sm font-bold text-white">A</div></div>
        </header>
        <main className="p-4 md:p-7">{children}</main>
      </div>
    </div>
  )
}

function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: React.ReactNode }) {
  return <div className="mb-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between"><div><h1 className="text-2xl font-bold text-slate-900">{title}</h1>{subtitle && <p className="mt-1 text-sm text-slate-500">{subtitle}</p>}</div>{action}</div>
}

function Dashboard() {
  const [summary, setSummary] = useState<any>({})
  const [funnel, setFunnel] = useState<any[]>([])
  useEffect(() => {
    const refresh = () => {
      api.get('/dashboard/summary').then(r => setSummary(r.data))
      api.get('/dashboard/funnel').then(r => setFunnel(r.data))
    }
    refresh()
    const timer = window.setInterval(refresh, 10000)
    return () => window.clearInterval(timer)
  }, [])
  const cards = [
    ['Recruitment Drives', summary.drives], ['Colleges', summary.colleges], ['Registered Students', summary.students],
    ['Online Test Passed', summary.online_pass], ['Technical Passed', summary.technical_pass],
    ['HR Passed', summary.hr_pass], ['Selected Candidates', summary.selected], ['Rejected', summary.rejected], ['Pending Evaluations', summary.pending]
  ]
  return <><PageHeader title="Recruitment Dashboard" subtitle="Live overview of all recruitment activity"/>
    {summary.synthetic_sample_data && <div role="alert" className="mb-5 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
      <strong>Synthetic sample data.</strong> Names, applications, scores, and hiring outcomes are fictional and are not real vacancies or hiring decisions.
    </div>}
    <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
      {cards.map(([label, value]) => <div className="card p-4" key={String(label)}><div className="text-2xl font-bold text-navy">{value ?? 0}</div><div className="mt-1 text-xs font-medium text-slate-500 sm:text-sm">{label}</div></div>)}
    </div>
    <div className="mt-5 grid gap-5 xl:grid-cols-[1.5fr_1fr]">
      <div className="card p-4 md:p-5"><h2 className="font-bold">Recruitment funnel</h2><div className="mt-4 h-[280px]"><ResponsiveContainer width="100%" height="100%"><BarChart data={funnel}><CartesianGrid strokeDasharray="3 3" vertical={false}/><XAxis dataKey="name" tick={{fontSize:11}}/><YAxis/><Tooltip/><Bar dataKey="value" fill="#1d64a8" radius={[5,5,0,0]}/></BarChart></ResponsiveContainer></div></div>
      <div className="card p-4 md:p-5"><h2 className="font-bold">Live data</h2><p className="mt-3 text-sm leading-6 text-slate-600">Candidate totals and recruitment funnel are read from the database and refresh automatically. New applications must meet the selected drive’s eligibility criteria before appearing in the online test list.</p><div className="mt-4 rounded-lg bg-blue-50 p-3 text-sm text-blue-900">Workflow: eligible application → online test → technical interview → HR interview → selected.</div></div>
    </div>
  </>
}

type Field = { key: string; label: string; type?: string; required?: boolean; options?: {value: string; label: string}[]; placeholder?: string }
type Column = { key: string; label: string; sortable?: boolean; sortKey?: string }

function useRole() {
  const [role, setRole] = useState('')
  useEffect(() => { api.get('/auth/me').then(r => setRole(r.data.role)).catch(() => setRole('')) }, [])
  return role
}

function useDebouncedValue<T>(value: T, delay: number): T {
  const [debounced,setDebounced]=useState(value)
  useEffect(()=>{const timer=window.setTimeout(()=>setDebounced(value),delay);return()=>window.clearTimeout(timer)},[value,delay])
  return debounced
}

function FormDialog({ title, fields, initial, error, saving, onClose, onSave }: {
  title: string; fields: Field[]; initial?: Record<string, any>; error: string; saving: boolean;
  onClose: () => void; onSave: (values: Record<string, any>) => void
}) {
  const [values, setValues] = useState<Record<string, any>>(initial || {})
  return <div className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-950/50 p-3" onMouseDown={e => { if (e.target === e.currentTarget) onClose() }}>
    <form className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl md:p-7" onSubmit={e => { e.preventDefault(); onSave(values) }}>
      <div className="mb-5 flex items-center justify-between"><h2 className="text-xl font-bold">{title}</h2><button type="button" className="rounded-lg p-2 text-slate-500 hover:bg-slate-100" onClick={onClose}><X size={19}/></button></div>
      <div className="grid gap-4 sm:grid-cols-2">
        {fields.map(field => <label key={field.key} className={field.type === 'textarea' ? 'sm:col-span-2' : ''}>
          <span className="mb-1.5 block text-sm font-medium text-slate-700">{field.label}</span>
          {field.type === 'select' ? <select className="field" required={field.required !== false} value={values[field.key] ?? ''} onChange={e => setValues({...values, [field.key]: e.target.value})}>
            <option value="">Choose {field.label.toLowerCase()}</option>{field.options?.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
          </select> : field.type === 'textarea' ? <textarea className="field min-h-24" required={field.required !== false} placeholder={field.placeholder} value={values[field.key] ?? ''} onChange={e => setValues({...values, [field.key]: e.target.value})}/> :
          <input className="field" type={field.type || 'text'} required={field.required !== false} placeholder={field.placeholder} step={field.type === 'number' ? 'any' : undefined} value={values[field.key] ?? ''} onChange={e => setValues({...values, [field.key]: e.target.value})}/>}
        </label>)}
      </div>
      {error && <div className="mt-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      <div className="mt-6 flex justify-end gap-2"><button type="button" className="btn-secondary" onClick={onClose}>Cancel</button><button type="submit" className="btn-primary" disabled={saving}>{saving ? 'Saving…' : 'Save'}</button></div>
    </form>
  </div>
}

function CsvImportDialog({ entity, onClose, onImported }: { entity: 'colleges' | 'students'; onClose: () => void; onImported: () => void }) {
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<any>(null)
  const [outcome, setOutcome] = useState<any>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function downloadTemplate() {
    try {
      const {data} = await api.get(`/imports/templates/${entity}`, {responseType:'blob'})
      const url=URL.createObjectURL(data);const link=document.createElement('a')
      link.href=url;link.download=`${entity}-template.csv`;link.click();URL.revokeObjectURL(url)
    } catch { setError('Could not download the template') }
  }
  async function send(action: 'preview'|'commit') {
    if (!file) return
    const form=new FormData();form.append('file',file);setBusy(true);setError('')
    try {
      const {data}=await api.post(`/imports/${entity}/${action}`,form)
      if(action==='preview') setPreview(data)
      else {setOutcome(data);setPreview(data);onImported()}
    } catch(e:any) {
      const detail=e.response?.data?.detail
      setError(typeof detail==='string'?detail:'Import request failed; check the CSV format and try again')
    } finally {setBusy(false)}
  }
  return <div className="fixed inset-0 z-[70] flex items-center justify-center bg-slate-950/50 p-3">
    <div className="max-h-[92vh] w-full max-w-4xl overflow-y-auto rounded-2xl bg-white p-5 shadow-2xl md:p-7">
      <div className="flex items-center justify-between"><div><h2 className="text-xl font-bold">Import {entity}</h2><p className="mt-1 text-sm text-slate-500">Preview and fix row errors before committing valid rows.</p></div><button className="rounded-lg p-2 hover:bg-slate-100" onClick={onClose}><X size={19}/></button></div>
      <div className="my-5 flex flex-col gap-3 sm:flex-row sm:items-center"><button className="btn-secondary" onClick={downloadTemplate}>Download CSV template</button><input type="file" accept=".csv,text/csv" className="field max-w-md" onChange={e=>{setFile(e.target.files?.[0]||null);setPreview(null);setOutcome(null);setError('')}}/><button className="btn-primary" disabled={!file||busy} onClick={()=>send('preview')}>{busy?'Checking…':'Preview rows'}</button></div>
      {error&&<div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      {preview&&<><div className="mb-3 flex flex-wrap gap-3 text-sm"><span>Total: <b>{preview.total_rows}</b></span><span className="text-emerald-700">Valid: <b>{outcome?outcome.succeeded:preview.valid_rows}</b></span><span className="text-red-700">Invalid: <b>{outcome?outcome.failed:preview.invalid_rows}</b></span></div>
        <div className="max-h-[42vh] overflow-auto rounded-lg border border-slate-200"><table className="w-full min-w-[620px] text-left text-sm"><thead className="sticky top-0 bg-slate-100"><tr><th className="p-3">CSV row</th><th className="p-3">Record</th><th className="p-3">Result</th><th className="p-3">Details</th></tr></thead><tbody>
          {preview.rows.map((row:any)=><tr key={row.row_number} className="border-t border-slate-100"><td className="p-3">{row.row_number}</td><td className="max-w-sm p-3">{Object.values(row.data).filter(Boolean).join(' · ')}</td><td className="p-3"><Status value={row.imported?'IMPORTED':row.valid?'VALID':'FAILED'}/></td><td className="p-3 text-red-700">{(row.errors||[]).join('; ')||'—'}</td></tr>)}
        </tbody></table></div>
      </>}
      <div className="mt-5 flex justify-end gap-2"><button className="btn-secondary" onClick={onClose}>Close</button>{preview&&!outcome&&preview.valid_rows>0&&<button className="btn-primary" disabled={busy} onClick={()=>window.confirm(`Import ${preview.valid_rows} valid rows? Invalid rows will be included in the result report.`)&&send('commit')}>{busy?'Importing…':`Import ${preview.valid_rows} valid rows`}</button>}</div>
    </div>
  </div>
}

function PageControls({page,pageSize,total,onPage,onPageSize}: {page:number;pageSize:number;total:number;onPage:(next:number)=>void;onPageSize:(size:number)=>void}) {
  const pages=Math.max(1,Math.ceil(total/pageSize))
  return <div className="mt-4 flex flex-col gap-3 border-t border-slate-100 pt-4 text-sm sm:flex-row sm:items-center sm:justify-between">
    <span className="text-slate-500">{total===0?'0 records':`${(page-1)*pageSize+1}–${Math.min(page*pageSize,total)} of ${total}`}</span>
    <div className="flex items-center gap-2"><label className="text-slate-500">Rows <select className="rounded-md border p-1.5" value={pageSize} onChange={e=>onPageSize(Number(e.target.value))}><option>10</option><option>25</option><option>50</option><option>100</option></select></label>
      <button className="btn-secondary min-h-9 px-3 py-1" disabled={page<=1} onClick={()=>onPage(page-1)}>Previous</button><span>{page} / {pages}</span><button className="btn-secondary min-h-9 px-3 py-1" disabled={page>=pages} onClick={()=>onPage(page+1)}>Next</button></div>
  </div>
}

function CrudPage({ endpoint, title, subtitle, columns, fields, transform, createLabel, filters = [], importEntity }: {
  endpoint: string; title: string; subtitle: string; columns: Column[]; fields: Field[];
  transform?: (values: Record<string, any>) => Record<string, any>; createLabel: string;
  filters?: Field[]; importEntity?: 'colleges'|'students'
}) {
  const role = useRole()
  const canManage = role === 'SUPER_ADMIN' || role === 'RECRUITMENT_ADMIN'
  const [rows, setRows] = useState<any[]>([])
  const [search, setSearch] = useState('')
  const [dialog, setDialog] = useState<any | null>(null)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [loading,setLoading]=useState(true)
  const [page,setPage]=useState(1)
  const [pageSize,setPageSize]=useState(25)
  const [total,setTotal]=useState(0)
  const [sortBy,setSortBy]=useState('full_name')
  const [sortOrder,setSortOrder]=useState<'asc'|'desc'>('asc')
  const [filterValues,setFilterValues]=useState<Record<string,string>>({})
  const [message,setMessage]=useState('')
  const [importOpen,setImportOpen]=useState(false)
  const debouncedSearch=useDebouncedValue(search,250)
  useEffect(() => {
    let active = true
    const load = () => {
      setLoading(true)
      api.get(endpoint, {params:{search:debouncedSearch,page,page_size:pageSize,sort_by:sortBy,sort_order:sortOrder,...filterValues}})
        .then(r => { if (active) {setRows(r.data.items||r.data);setTotal(r.data.total??r.data.length)} })
        .catch(e => { if (active) setError(e.response?.data?.detail || 'Could not load records') })
        .finally(()=>{if(active)setLoading(false)})
    }
    load()
    return () => { active = false }
  }, [endpoint, debouncedSearch, refresh,page,pageSize,sortBy,sortOrder,filterValues])
  async function save(values: Record<string, any>) {
    setSaving(true); setError('')
    try {
      const cleanValues = Object.fromEntries(Object.entries(values).map(([key, value]) => [key, value === '' ? null : value]))
      const payload = transform ? transform(cleanValues) : cleanValues
      if (dialog.mode === 'edit') await api.put(`${endpoint}/${dialog.row.id}`, payload)
      else await api.post(endpoint, payload)
      setDialog(null);setMessage('Saved successfully');setRefresh(value => value + 1)
    } catch (e: any) {
      const detail = e.response?.data?.detail
      setError(typeof detail === 'string' ? detail : detail?.message || detail?.reasons?.join(', ') || 'Could not save this record')
    } finally { setSaving(false) }
  }
  const initial = dialog?.mode === 'edit' ? Object.fromEntries(fields.map(f => [f.key, dialog.row[f.key] ?? ''])) : {}
  function sort(column:Column){if(column.sortable===false)return;const key=column.sortKey||column.key;if(sortBy===key)setSortOrder(value=>value==='asc'?'desc':'asc');else{setSortBy(key);setSortOrder('asc')}setPage(1)}
  const actions=<div className="flex flex-wrap gap-2">{canManage&&importEntity&&<button className="btn-secondary" onClick={()=>setImportOpen(true)}>Import CSV</button>}{canManage&&<button className="btn-primary" onClick={() => {setError('');setMessage('');setDialog({mode:'create'})}}><Plus size={17}/>{createLabel}</button>}</div>
  return <><PageHeader title={title} subtitle={subtitle} action={actions}/>
    <div className="card p-3 md:p-5">
      <div className="mb-4 flex gap-2"><div className="relative max-w-sm flex-1"><Search className="absolute left-3 top-3 text-slate-400" size={17}/><input className="field pl-9" placeholder="Search..." value={search} onChange={e => {setSearch(e.target.value);setPage(1)}}/></div></div>
      {filters.length>0&&<div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">{filters.map(f=><label key={f.key}><span className="mb-1 block text-xs font-medium text-slate-500">{f.label}</span>{f.type==='select'?<select className="field" value={filterValues[f.key]||''} onChange={e=>{setFilterValues({...filterValues,[f.key]:e.target.value});setPage(1)}}><option value="">All</option>{f.options?.map(o=><option key={o.value} value={o.value}>{o.label}</option>)}</select>:<input className="field" type={f.type||'text'} placeholder={f.placeholder||f.label} value={filterValues[f.key]||''} onChange={e=>{setFilterValues({...filterValues,[f.key]:e.target.value});setPage(1)}}/>}</label>)}</div>}
      {message&&<div className="mb-3 rounded-lg bg-emerald-50 px-3 py-2 text-sm text-emerald-700">{message}</div>}
      {error && !dialog && <div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      <div className="table-wrap"><table className="data-table"><thead><tr>{columns.map(c => <th key={c.key}><button className="font-semibold" onClick={()=>sort(c)}>{c.label}{sortBy===(c.sortKey||c.key)?(sortOrder==='asc'?' ↑':' ↓'):''}</button></th>)}{canManage&&<th>Actions</th>}</tr></thead><tbody>{rows.map((row,i) => <tr key={row.id || i}>{columns.map(c => <td key={c.key}>{c.key === 'status' || c.key === 'application_status' ? <Status value={row[c.key]}/> : row[c.key] ?? '—'}</td>)}{canManage&&<td><button className="rounded-md p-2 text-blueaccent hover:bg-blue-50" aria-label={`Edit ${title} record`} onClick={() => {setError('');setDialog({mode:'edit',row})}}><Pencil size={16}/></button></td>}</tr>)}</tbody></table></div>
      {loading&&<div className="py-6 text-center text-sm text-slate-500">Loading records…</div>}
      {!loading&&rows.length === 0 && <div className="py-12 text-center text-sm text-slate-500">No records match these filters.</div>}
      <PageControls page={page} pageSize={pageSize} total={total} onPage={setPage} onPageSize={size=>{setPageSize(size);setPage(1)}}/>
    </div>
    {dialog && <FormDialog key={`${dialog.mode}-${dialog.row?.id || 'new'}`} title={`${dialog.mode === 'edit' ? 'Update' : 'Add'} ${title.replace(/ Management|s$/,'')}`} fields={fields} initial={initial} error={error} saving={saving} onClose={() => setDialog(null)} onSave={save}/>}
    {importOpen&&importEntity&&<CsvImportDialog entity={importEntity} onClose={()=>setImportOpen(false)} onImported={()=>{setMessage('Import completed; review row results in the dialog');setRefresh(value=>value+1)}}/>}
  </>
}

function Colleges() {
  return <CrudPage endpoint="/colleges" title="College Management" subtitle="Manage participating institutions" createLabel="Add College"
    importEntity="colleges" filters={[
      {key:'city',label:'City'}, {key:'state',label:'State'},
      {key:'status',label:'Status',type:'select',options:['ACTIVE','INACTIVE'].map(x=>({value:x,label:x}))}
    ]}
    columns={[{key:'college_code',label:'College Code'},{key:'college_name',label:'College Name'},{key:'city',label:'City'},{key:'state',label:'State'},{key:'placement_officer',label:'Placement Officer'},{key:'status',label:'Status'}]}
    fields={[
      {key:'college_code',label:'College code'}, {key:'college_name',label:'College name'},
      {key:'email',label:'College email',type:'email',required:false}, {key:'city',label:'City',required:false},
      {key:'state',label:'State',required:false}, {key:'address',label:'Address',required:false},
      {key:'placement_officer',label:'Placement officer',required:false}, {key:'contact_number',label:'Contact number',required:false}
    ]}/>
}

function Students() {
  const [colleges, setColleges] = useState<any[]>([])
  useEffect(() => { api.get('/lookups').then(r => setColleges(r.data.colleges)) }, [])
  const fields: Field[] = [
    {key:'full_name',label:'Full name'}, {key:'college_id',label:'College',type:'select',options:colleges.map(c => ({value:c.id,label:c.college_name}))},
    {key:'registration_number',label:'College registration number'}, {key:'email',label:'Email',type:'email'},
    {key:'phone',label:'Phone number',type:'tel'}, {key:'branch',label:'Branch'},
    {key:'degree',label:'Degree',placeholder:'B.Tech'}, {key:'graduation_year',label:'Graduation year',type:'number'},
    {key:'cgpa',label:'CGPA (out of 10)',type:'number'}, {key:'backlog_count',label:'Backlog count',type:'number'}
  ]
  return <CrudPage endpoint="/students" title="Student Management" subtitle="Central candidate records and profiles" createLabel="Add Student"
    importEntity="students" filters={[
      {key:'college_id',label:'College',type:'select',options:colleges.map(c=>({value:c.id,label:c.college_name}))},
      {key:'branch',label:'Branch'}, {key:'graduation_year',label:'Graduation year',type:'number'},
      {key:'stage',label:'Application stage',type:'select',options:['REGISTERED','ONLINE_TEST_PENDING','TECHNICAL_PENDING','HR_PENDING','SELECTED','REJECTED','ON_HOLD','WITHDRAWN'].map(x=>({value:x,label:x.replaceAll('_',' ')}))}
    ]}
    columns={[{key:'student_code',label:'Student ID'},{key:'full_name',label:'Full Name'},{key:'college',label:'College',sortable:false},{key:'branch',label:'Branch'},{key:'email',label:'Email'},{key:'graduation_year',label:'Graduation'}]}
    fields={fields} transform={v => ({...v, graduation_year:Number(v.graduation_year), cgpa:Number(v.cgpa), backlog_count:Number(v.backlog_count || 0)})}/>
}

function Drives() {
  const fields: Field[] = [
    {key:'drive_name',label:'Drive name'}, {key:'drive_code',label:'Drive code (auto if blank)',required:false},
    {key:'recruitment_year',label:'Recruitment year',type:'number'}, {key:'start_date',label:'Start date',type:'date'},
    {key:'end_date',label:'End date',type:'date'}, {key:'status',label:'Status',type:'select',options:['DRAFT','UPCOMING','ACTIVE','COMPLETED','CANCELLED'].map(x=>({value:x,label:x}))},
    {key:'min_cgpa',label:'Minimum CGPA',type:'number'}, {key:'max_backlogs',label:'Maximum backlogs',type:'number'},
    {key:'eligible_graduation_year',label:'Eligible graduation year (optional)',type:'number',required:false},
    {key:'eligible_branches',label:'Eligible branches (comma-separated; blank means any)',required:false},
    {key:'description',label:'Description',type:'textarea',required:false}
  ]
  return <CrudPage endpoint="/drives" title="Recruitment Drives" subtitle="Plan drives and define candidate eligibility" createLabel="Create Drive"
    filters={[
      {key:'status',label:'Status',type:'select',options:['DRAFT','UPCOMING','ACTIVE','COMPLETED','CANCELLED'].map(x=>({value:x,label:x}))},
      {key:'year',label:'Recruitment year',type:'number'}
    ]}
    columns={[{key:'drive_code',label:'Drive Code'},{key:'drive_name',label:'Drive Name'},{key:'recruitment_year',label:'Year'},{key:'start_date',label:'Start Date'},{key:'min_cgpa',label:'Min CGPA'},{key:'status',label:'Status'}]}
    fields={fields} transform={v => ({...v, recruitment_year:Number(v.recruitment_year), min_cgpa:Number(v.min_cgpa || 0), max_backlogs:Number(v.max_backlogs || 0), eligible_graduation_year:v.eligible_graduation_year ? Number(v.eligible_graduation_year) : null, eligible_branches:(v.eligible_branches || '').split(',').map((x:string)=>x.trim()).filter(Boolean)})}/>
}

function Applications() {
  const role=useRole()
  const canManage=role==='SUPER_ADMIN'||role==='RECRUITMENT_ADMIN'
  const [applications, setApplications] = useState<any[]>([])
  const [students, setStudents] = useState<any[]>([])
  const [drives, setDrives] = useState<any[]>([])
  const [colleges,setColleges]=useState<any[]>([])
  const [dialog, setDialog] = useState(false)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [refresh, setRefresh] = useState(0)
  const [search,setSearch]=useState('')
  const [filters,setFilters]=useState<Record<string,string>>({})
  const [page,setPage]=useState(1)
  const [pageSize,setPageSize]=useState(25)
  const [total,setTotal]=useState(0)
  const [sortBy,setSortBy]=useState('applied_at')
  const [sortOrder,setSortOrder]=useState<'asc'|'desc'>('desc')
  const [loading,setLoading]=useState(true)
  const debouncedSearch=useDebouncedValue(search,250)
  useEffect(() => {
    let active=true
    const load=()=>api.get('/applications',{params:{search:debouncedSearch,page,page_size:pageSize,sort_by:sortBy,sort_order:sortOrder,...filters}})
      .then(r=>{if(active){setApplications(r.data.items);setTotal(r.data.total)}})
      .catch(e=>{if(active)setError(e.response?.data?.detail||'Could not load applications')})
      .finally(()=>{if(active)setLoading(false)})
    load();return()=>{active=false}
  },[refresh,debouncedSearch,filters,page,pageSize,sortBy,sortOrder])
  useEffect(() => {
    api.get('/students',{params:{page:1,page_size:100,sort_by:'full_name'}}).then(r=>setStudents(r.data.items))
    api.get('/lookups').then(r=>{setDrives(r.data.drives.filter((d:any)=>['ACTIVE','UPCOMING'].includes(d.status)));setColleges(r.data.colleges)})
  },[])
  const fields: Field[] = [
    {key:'student_id',label:'Candidate',type:'select',options:students.map(s=>({value:s.id,label:`${s.full_name} (${s.student_code})`}))},
    {key:'drive_id',label:'Recruitment drive',type:'select',options:drives.map(d=>({value:d.id,label:`${d.drive_name} — min CGPA ${d.min_cgpa}, max backlogs ${d.max_backlogs}`}))}
  ]
  async function submit(values: Record<string,any>) {
    setSaving(true); setError('')
    try { await api.post('/applications',values); setDialog(false); setRefresh(v=>v+1) }
    catch(e:any) { const d=e.response?.data?.detail; setError(typeof d==='string'?d:d?.reasons?.join(', ')||d?.message||'Could not register candidate') }
    finally { setSaving(false) }
  }
  function setFilter(key:string,value:string){setFilters(v=>({...v,[key]:value}));setPage(1)}
  function sort(key:string){if(sortBy===key)setSortOrder(v=>v==='asc'?'desc':'asc');else{setSortBy(key);setSortOrder('asc')}}
  return <><PageHeader title="Applicants" subtitle="Track eligibility, round outcomes, current stage, and rejection reasons" action={canManage?<button className="btn-primary" onClick={()=>{setError('');setDialog(true)}}><Plus size={17}/>Register Applicant</button>:null}/>
    <div className="card p-3 md:p-5">
      <div className="mb-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
        <div className="relative"><Search className="absolute left-3 top-3 text-slate-400" size={17}/><input className="field pl-9" placeholder="Search candidates…" value={search} onChange={e=>{setSearch(e.target.value);setPage(1)}}/></div>
        <select className="field" value={filters.college_id||''} onChange={e=>setFilter('college_id',e.target.value)}><option value="">All colleges</option>{colleges.map(c=><option key={c.id} value={c.id}>{c.college_name}</option>)}</select>
        <input className="field" placeholder="Branch" value={filters.branch||''} onChange={e=>setFilter('branch',e.target.value)}/>
        <input className="field" type="number" placeholder="Graduation year" value={filters.graduation_year||''} onChange={e=>setFilter('graduation_year',e.target.value)}/>
        <select className="field" value={filters.drive_id||''} onChange={e=>setFilter('drive_id',e.target.value)}><option value="">All drives</option>{drives.map(d=><option key={d.id} value={d.id}>{d.drive_name}</option>)}</select>
        <select className="field" value={filters.stage||''} onChange={e=>setFilter('stage',e.target.value)}><option value="">All stages</option>{['ONLINE_TEST_PENDING','TECHNICAL_PENDING','HR_PENDING','SELECTED','REJECTED','ON_HOLD','WITHDRAWN'].map(x=><option key={x} value={x}>{x.replaceAll('_',' ')}</option>)}</select>
      </div>
      {error&&!dialog&&<div className="mb-3 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
      <div className="table-wrap"><table className="data-table"><thead><tr>{[
        ['application_code','Application',true],['student_name','Candidate',true],['college','College',true],['branch','Branch',true],['drive_name','Drive',true],
        ['eligibility_status','Eligibility',false],['online_status','Online',false],['technical_status','Technical',false],['hr_status','HR',false],['application_status','Current stage',true],['rejection_reason','Rejection reason',false]
      ].map(([key,label,sortable])=><th key={String(key)}><button disabled={!sortable} className={!sortable?'cursor-default':''} onClick={()=>sortable&&sort(String(key))}>{label}{sortBy===key?(sortOrder==='asc'?' ↑':' ↓'):''}</button></th>)}</tr></thead>
      <tbody>{applications.map(a=><tr key={a.id}><td>{a.application_code}</td><td>{a.student_name}<div className="text-xs text-slate-500">{a.student_code}</div></td><td>{a.college}</td><td>{a.branch}</td><td>{a.drive_name}</td><td><Status value={a.eligibility_status}/></td><td><Status value={a.online_status}/></td><td><Status value={a.technical_status}/></td><td><Status value={a.hr_status}/></td><td><Status value={a.application_status}/></td><td>{a.rejection_reason||'—'}</td></tr>)}</tbody></table></div>
      {loading&&<div className="py-5 text-center text-sm text-slate-500">Loading applications…</div>}
      {!loading&&applications.length===0&&<div className="py-12 text-center text-sm text-slate-500">No applications match these filters.</div>}
      <PageControls page={page} pageSize={pageSize} total={total} onPage={setPage} onPageSize={size=>{setPageSize(size);setPage(1)}}/>
    </div>
    {dialog&&<FormDialog title="Register applicant for a drive" fields={fields} error={error} saving={saving} onClose={()=>setDialog(false)} onSave={submit}/>}
  </>
}

function RoundPage({ endpoint, title, roundType }: { endpoint:string; title:string; roundType:string }) {
  const role=useRole()
  const canEvaluate=role==='SUPER_ADMIN'||role==='RECRUITMENT_ADMIN'||
    (roundType==='ONLINE'&&role==='ONLINE_TEST_EVALUATOR')||
    (roundType==='TECHNICAL'&&role==='TECHNICAL_INTERVIEWER')||
    (roundType==='HR'&&role==='HR_INTERVIEWER')
  const [rows,setRows]=useState<any[]>([])
  const [candidate,setCandidate]=useState<any>(null)
  const [error,setError]=useState('')
  const [saving,setSaving]=useState(false)
  const [refresh,setRefresh]=useState(0)
  const [selectedIds,setSelectedIds]=useState<string[]>([])
  const [bulkOpen,setBulkOpen]=useState(false)
  const [page,setPage]=useState(1)
  const [pageSize,setPageSize]=useState(25)
  const [total,setTotal]=useState(0)
  const [search,setSearch]=useState('')
  const [scoreRange,setScoreRange]=useState('all')
  const [scoreMin,setScoreMin]=useState('80')
  const [scoreMax,setScoreMax]=useState('100')
  const [loading,setLoading]=useState(true)
  useEffect(()=>{
    let active=true
    const params:Record<string,string|number>={page,page_size:pageSize,search}
    if(roundType==='ONLINE'&&scoreRange!=='all'){
      const bounds=scoreRange==='custom'?[scoreMin,scoreMax]:scoreRange.split('-')
      if(bounds[0]!=='')params.score_min=Number(bounds[0])
      if(bounds[1]!=='')params.score_max=Number(bounds[1])
    }
    const load=()=>api.get(endpoint,{params}).then(r=>{
      if(active){setRows(r.data.items);setTotal(r.data.total);setError('')}
    }).catch(e=>{if(active)setError(e.response?.data?.detail||'Unable to load candidates')}).finally(()=>{if(active)setLoading(false)})
    load();const timer=window.setInterval(load,15000)
    return()=>{active=false;window.clearInterval(timer)}
  },[endpoint,refresh,page,pageSize,search,roundType,scoreRange,scoreMin,scoreMax])
  function changeScoreRange(value:string){
    setScoreRange(value)
    setPage(1)
    setSelectedIds([])
  }
  const fields: Field[]=[
    {key:'result_status',label:'Result',type:'select',options:['PENDING','PASSED','FAILED','ON_HOLD','NOT_ATTENDED','WITHDRAWN'].map(x=>({value:x,label:x.replaceAll('_',' ')}))},
    {key:'score',label:'Score',type:'number',required:false},{key:'maximum_score',label:'Maximum score',type:'number',required:false},
    {key:'feedback',label:'Feedback',type:'textarea',required:false}
  ]
  async function save(values:Record<string,any>){
    setSaving(true);setError('')
    try{await api.post('/rounds/results',{application_id:candidate.id,round_type:roundType,...values,score:values.score===''?null:Number(values.score),maximum_score:values.maximum_score===''?null:Number(values.maximum_score)});setCandidate(null);setRefresh(x=>x+1)}
    catch(e:any){setError(e.response?.data?.detail||'Could not update this evaluation')}
    finally{setSaving(false)}
  }
  async function saveBulk(values:Record<string,any>){
    if(!window.confirm(`Apply ${values.result_status.replaceAll('_',' ')} to ${selectedIds.length} selected candidates?`))return
    setSaving(true);setError('')
    try{
      await api.post('/rounds/results/bulk',{application_ids:selectedIds,round_type:roundType,...values,
        score:values.score===''?null:Number(values.score),maximum_score:values.maximum_score===''?null:Number(values.maximum_score)})
      setBulkOpen(false);setSelectedIds([]);setRefresh(x=>x+1)
    }catch(e:any){setError(e.response?.data?.detail||'Bulk result update failed')}
    finally{setSaving(false)}
  }
  const isAdmin=role==='SUPER_ADMIN'||role==='RECRUITMENT_ADMIN'
  return <><PageHeader title={title} subtitle="Candidates enter the next round only after passing the previous stage"
    action={isAdmin&&selectedIds.length>0?<button className="btn-primary" onClick={()=>{setError('');setBulkOpen(true)}}>Bulk update ({selectedIds.length})</button>:null}/>
    {error&&!candidate&&<div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
    <div className="card mb-4 grid gap-3 p-3 sm:grid-cols-2 md:p-4">
      <label className="block text-sm font-medium text-slate-700">Search candidates<input className="field mt-1" value={search} onChange={e=>{setSearch(e.target.value);setPage(1);setSelectedIds([])}} placeholder="Name, student ID, or email"/></label>
      {roundType==='ONLINE'&&<div className="grid gap-2 sm:grid-cols-2">
        <label className="block text-sm font-medium text-slate-700">Online test score range (%)
          <select className="field mt-1" value={scoreRange} onChange={e=>changeScoreRange(e.target.value)}>
            <option value="all">All scores</option><option value="80-100">80–100%</option>
            <option value="75-100">75–100%</option><option value="60-100">60–100%</option>
            <option value="100-100">100% only</option><option value="custom">Custom range</option>
          </select>
        </label>
        {scoreRange==='custom'&&<div className="grid grid-cols-2 gap-2">
          <label className="block text-sm font-medium text-slate-700">Minimum %<input className="field mt-1" type="number" min="0" max="100" value={scoreMin} onChange={e=>{setScoreMin(e.target.value);setPage(1);setSelectedIds([])}}/></label>
          <label className="block text-sm font-medium text-slate-700">Maximum %<input className="field mt-1" type="number" min="0" max="100" value={scoreMax} onChange={e=>{setScoreMax(e.target.value);setPage(1);setSelectedIds([])}}/></label>
        </div>}
      </div>}
      {roundType==='ONLINE'&&scoreRange!=='all'&&<p className="text-xs text-slate-500 sm:col-span-2">Showing scored candidates whose score is within this percentage of the maximum. Use the table checkbox to select all matches on this page; move through pages to select more.</p>}
    </div>
    <div className="card p-3 md:p-5"><div className="table-wrap"><table className="data-table"><thead><tr>{canEvaluate&&isAdmin&&<th><input aria-label="Select all candidates on this page" type="checkbox" checked={rows.length>0&&rows.every(r=>selectedIds.includes(r.id))} onChange={e=>setSelectedIds(ids=>e.target.checked?Array.from(new Set([...ids,...rows.map(r=>r.id)])):ids.filter(id=>!rows.some(r=>r.id===id)))}/></th>}{['Student ID','Candidate','College','Branch','Score','Result','Action'].map(x=><th key={x}>{x}</th>)}</tr></thead>
    <tbody>{rows.map(row=><tr key={row.id}>{canEvaluate&&isAdmin&&<td><input aria-label={`Select ${row.student_name}`} type="checkbox" checked={selectedIds.includes(row.id)} onChange={e=>setSelectedIds(ids=>e.target.checked?[...ids,row.id]:ids.filter(id=>id!==row.id))}/></td>}<td>{row.student_code}</td><td>{row.student_name}</td><td>{row.college}</td><td>{row.branch}</td><td>{row.score==null?'—':`${row.score}${row.maximum_score!=null?` / ${row.maximum_score}`:''}${row.score_percentage!=null?` (${row.score_percentage}%)`:''}`}</td><td><Status value={row.status}/></td><td>{canEvaluate&&<button className="btn-secondary min-h-9 px-3 py-1.5" onClick={()=>{setError('');setCandidate(row)}}>Update result</button>}</td></tr>)}</tbody></table></div>
      {loading&&<div className="py-5 text-center text-sm text-slate-500">Loading candidates…</div>}
      {!loading&&rows.length===0&&<div className="py-12 text-center text-sm text-slate-500">No candidates are eligible for this round.</div>}
      <PageControls page={page} pageSize={pageSize} total={total} onPage={setPage} onPageSize={size=>{setPageSize(size);setPage(1)}}/>
    </div>
    {candidate&&<FormDialog key={`${candidate.id}-${candidate.status}`} title={`Evaluate ${candidate.student_name}`} fields={fields} initial={{result_status:candidate.status,score:candidate.score??'',maximum_score:candidate.maximum_score??'',feedback:candidate.feedback??''}} error={error} saving={saving} onClose={()=>setCandidate(null)} onSave={save}/>}
    {bulkOpen&&<FormDialog title={`Bulk update ${roundType.toLowerCase()} results`} fields={fields} error={error} saving={saving} onClose={()=>setBulkOpen(false)} onSave={saveBulk}/>}
  </>
}

function Selected() {
  const [rows,setRows]=useState<any[]>([])
  const [page,setPage]=useState(1)
  const [pageSize,setPageSize]=useState(25)
  const [total,setTotal]=useState(0)
  const [loading,setLoading]=useState(true)
  const [error,setError]=useState('')
  useEffect(()=>{
    let active=true
    const load=()=>api.get('/selected',{params:{page,page_size:pageSize}}).then(r=>{
      if(active){setRows(r.data.items);setTotal(r.data.total);setError('')}
    }).catch(e=>{if(active)setError(e.response?.data?.detail||'Could not load selected candidates')}).finally(()=>{if(active)setLoading(false)})
    load();const timer=window.setInterval(load,15000)
    return()=>{active=false;window.clearInterval(timer)}
  },[page,pageSize])
  async function exportCsv(){
    try{
      const {data}=await api.get('/reports/export',{params:{report_type:'selected'},responseType:'blob'})
      const url=URL.createObjectURL(data);const link=document.createElement('a');link.href=url;link.download='selected-candidates.csv';link.click();URL.revokeObjectURL(url)
    }catch(e:any){setError(e.response?.data?.detail||'Could not export selected candidates')}
  }
  return <><PageHeader title="Final Selected Candidates" subtitle="Candidates who cleared online test, technical interview, and HR" action={<button className="btn-primary" onClick={exportCsv}>Export CSV</button>}/>
    {error&&<div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
    <div className="card p-3 md:p-5"><div className="table-wrap"><table className="data-table"><thead><tr>{['Student ID','Candidate','College','Branch','Drive','Selection Date'].map(x=><th key={x}>{x}</th>)}</tr></thead><tbody>
      {rows.map(row=><tr key={row.id}><td>{row.student_code}</td><td>{row.student_name}</td><td>{row.college}</td><td>{row.branch}</td><td>{row.drive_name}</td><td>{new Date(row.selection_date).toLocaleDateString()}</td></tr>)}
    </tbody></table></div>{loading&&<div className="py-5 text-center text-sm text-slate-500">Loading selected candidates…</div>}
      {!loading&&rows.length===0&&<div className="py-12 text-center text-sm text-slate-500">No candidates selected yet.</div>}
      <PageControls page={page} pageSize={pageSize} total={total} onPage={setPage} onPageSize={size=>{setPageSize(size);setPage(1)}}/>
    </div>
  </>
}

function Reports() {
  const role=useRole()
  const [lookups,setLookups]=useState<any>({colleges:[],drives:[]})
  const [filters,setFilters]=useState<Record<string,string>>({})
  const [report,setReport]=useState<any>(null)
  const [reportType,setReportType]=useState('applications')
  const [loading,setLoading]=useState(true)
  const [error,setError]=useState('')
  const params=Object.fromEntries(Object.entries(filters).filter(([,value])=>value))
  useEffect(()=>{api.get('/lookups').then(r=>setLookups(r.data)).catch(()=>setError('Could not load report filters'))},[])
  useEffect(()=>{
    let active=true;setLoading(true)
    api.get('/reports/summary',{params}).then(r=>{if(active)setReport(r.data)}).catch(e=>{if(active)setError(e.response?.data?.detail||'Could not load report summary')}).finally(()=>{if(active)setLoading(false)})
    return()=>{active=false}
  },[JSON.stringify(params)])
  function setFilter(key:string,value:string){setFilters(v=>({...v,[key]:value}))}
  async function exportCsv(){
    try{
      const {data}=await api.get('/reports/export',{params:{...params,report_type:reportType},responseType:'blob'})
      const url=URL.createObjectURL(data);const link=document.createElement('a');link.href=url;link.download=`campusconnect-${reportType}.csv`;link.click();URL.revokeObjectURL(url)
    }catch{setError('Could not export this report')}
  }
  const isAdmin=role==='SUPER_ADMIN'||role==='RECRUITMENT_ADMIN'
  return <><PageHeader title="Reports & Analytics" subtitle="Filtered applicant totals, round pass rates, college participation, and selections"/>
    <div className="card mb-5 grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-5">
      <select className="field" value={filters.drive_id||''} onChange={e=>setFilter('drive_id',e.target.value)}><option value="">All drives</option>{lookups.drives.map((d:any)=><option key={d.id} value={d.id}>{d.drive_name}</option>)}</select>
      <select className="field" value={filters.college_id||''} onChange={e=>setFilter('college_id',e.target.value)}><option value="">All colleges</option>{lookups.colleges.map((c:any)=><option key={c.id} value={c.id}>{c.college_name}</option>)}</select>
      <input className="field" placeholder="Branch" value={filters.branch||''} onChange={e=>setFilter('branch',e.target.value)}/>
      <input className="field" type="number" placeholder="Graduation year" value={filters.graduation_year||''} onChange={e=>setFilter('graduation_year',e.target.value)}/>
      <select className="field" value={filters.stage||''} onChange={e=>setFilter('stage',e.target.value)}><option value="">All application stages</option>{['ONLINE_TEST_PENDING','TECHNICAL_PENDING','HR_PENDING','SELECTED','REJECTED','ON_HOLD','WITHDRAWN'].map(x=><option key={x} value={x}>{x.replaceAll('_',' ')}</option>)}</select>
    </div>
    {error&&<div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
    {loading&&!report?<div className="py-12 text-center text-slate-500">Loading reports…</div>:report&&<>
      <div className="mb-5 grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {([['Applicants',report.applicants],['Selected',report.selected],['Rejected',report.rejected],['Pending',report.pending],['On hold',report.on_hold],['Withdrawn',report.withdrawn]] as [string,number][]).map(([label,value])=><div className="card p-4" key={label}><div className="text-2xl font-bold text-navy">{value}</div><div className="text-sm text-slate-500">{label}</div></div>)}
      </div>
      <div className="grid gap-5 xl:grid-cols-2">
        <div className="card p-4"><h2 className="mb-3 font-bold">Round pass rates</h2><div className="table-wrap"><table className="data-table min-w-0"><thead><tr><th>Round</th><th>Passed</th><th>Failed</th><th>Pass rate</th></tr></thead><tbody>{report.rounds.map((r:any)=><tr key={r.round}><td>{r.round}</td><td>{r.passed}</td><td>{r.failed}</td><td>{r.pass_rate}%</td></tr>)}</tbody></table></div></div>
        <div className="card p-4"><h2 className="mb-3 font-bold">College participation and selections</h2><div className="table-wrap"><table className="data-table min-w-0"><thead><tr><th>College</th><th>Applicants</th><th>Selected</th></tr></thead><tbody>{report.college_participation.map((r:any)=><tr key={r.college}><td>{r.college}</td><td>{r.applicants}</td><td>{r.selected}</td></tr>)}</tbody></table></div>{report.college_participation.length===0&&<p className="py-4 text-sm text-slate-500">No matching records.</p>}</div>
      </div>
      <div className="card mt-5 flex flex-col gap-3 p-4 sm:flex-row sm:items-center"><select className="field max-w-sm" value={reportType} onChange={e=>setReportType(e.target.value)}><option value="applications">Applicant report</option><option value="selected">Final selections</option><option value="college-participation">College participation</option><option value="round-pass-rates">Round pass rates</option></select><button className="btn-primary" onClick={exportCsv}>Export filtered CSV</button>{!isAdmin&&<span className="text-xs text-slate-500">Export includes candidate names and recruitment stage, not contact details.</span>}</div>
    </>}
  </>
}

const userRoles=['SUPER_ADMIN','RECRUITMENT_ADMIN','ONLINE_TEST_EVALUATOR','TECHNICAL_INTERVIEWER','HR_INTERVIEWER','MANAGEMENT_VIEWER']

function Accounts() {
  const role=useRole()
  const [rows,setRows]=useState<any[]>([])
  const [dialog,setDialog]=useState<any>(null)
  const [error,setError]=useState('')
  const [saving,setSaving]=useState(false)
  const [refresh,setRefresh]=useState(0)
  useEffect(()=>{if(role==='SUPER_ADMIN')api.get('/users').then(r=>setRows(r.data)).catch(e=>setError(e.response?.data?.detail||'Could not load accounts'))},[role,refresh])
  const createFields:Field[]=[
    {key:'full_name',label:'Full name'},
    {key:'email',label:'Email',type:'email'},
    {key:'password',label:'Initial password (at least 8 characters)',type:'password'},
    {key:'role',label:'Role',type:'select',options:userRoles.map(x=>({value:x,label:x.replaceAll('_',' ')}))}
  ]
  async function save(values:Record<string,any>){
    setSaving(true);setError('')
    try{
      if(dialog.mode==='create')await api.post('/users',values)
      else if(dialog.mode==='edit')await api.put(`/users/${dialog.row.id}`,values)
      else await api.post(`/users/${dialog.row.id}/reset-password`,{password:values.password})
      setDialog(null);setRefresh(x=>x+1)
    }catch(e:any){setError(e.response?.data?.detail||'Could not save account changes')}
    finally{setSaving(false)}
  }
  async function changeStatus(row:any){
    const action=row.is_active?'deactivate':'reactivate'
    if(!window.confirm(`${action} ${row.email}?`))return
    try{await api.patch(`/users/${row.id}/status`,{is_active:!row.is_active});setRefresh(x=>x+1)}
    catch(e:any){setError(e.response?.data?.detail||`Could not ${action} account`)}
  }
  if(role!=='SUPER_ADMIN')return <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">Super administrator access is required.</div>
  return <><PageHeader title="Account Administration" subtitle="Create team accounts, change roles, deactivate access, and reset passwords" action={<button className="btn-primary" onClick={()=>{setError('');setDialog({mode:'create'})}}><Plus size={17}/>Create account</button>}/>
    {error&&<div className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">{error}</div>}
    <div className="card p-3 md:p-5"><div className="table-wrap"><table className="data-table"><thead><tr><th>Name</th><th>Email</th><th>Role</th><th>Access</th><th>Created</th><th>Actions</th></tr></thead><tbody>
      {rows.map(row=><tr key={row.id}><td>{row.full_name}</td><td>{row.email}</td><td>{row.role.replaceAll('_',' ')}</td><td><Status value={row.is_active?'ACTIVE':'INACTIVE'}/></td><td>{new Date(row.created_at).toLocaleDateString()}</td><td><div className="flex flex-wrap gap-1"><button className="btn-secondary min-h-8 px-2 py-1" onClick={()=>{setError('');setDialog({mode:'edit',row})}}>Edit role</button><button className="btn-secondary min-h-8 px-2 py-1" onClick={()=>{setError('');setDialog({mode:'reset',row})}}>Reset password</button><button className="btn-secondary min-h-8 px-2 py-1" onClick={()=>changeStatus(row)}>{row.is_active?'Deactivate':'Reactivate'}</button></div></td></tr>)}
    </tbody></table></div>{rows.length===0&&<p className="py-10 text-center text-sm text-slate-500">No accounts have been created.</p>}</div>
    {dialog&&<FormDialog title={dialog.mode==='create'?'Create account':dialog.mode==='edit'?'Update account role':'Reset account password'}
      fields={dialog.mode==='create'?createFields:dialog.mode==='edit'?[{key:'full_name',label:'Full name'},{key:'role',label:'Role',type:'select',options:userRoles.map(x=>({value:x,label:x.replaceAll('_',' ')}))}]:[{key:'password',label:'New password (12 characters minimum)',type:'password'}]}
      initial={dialog.mode==='edit'?{full_name:dialog.row.full_name,role:dialog.row.role}:undefined}
      error={error} saving={saving} onClose={()=>setDialog(null)} onSave={save}/>}
  </>
}

function AuditHistory() {
  const role=useRole()
  const [items,setItems]=useState<any[]>([])
  const [page,setPage]=useState(1)
  const [pageSize,setPageSize]=useState(25)
  const [total,setTotal]=useState(0)
  const [entity,setEntity]=useState('')
  const [error,setError]=useState('')
  useEffect(()=>{if(role==='SUPER_ADMIN')api.get('/audit-logs',{params:{page,page_size:pageSize,entity_type:entity}}).then(r=>{setItems(r.data.items);setTotal(r.data.total)}).catch(e=>setError(e.response?.data?.detail||'Could not load audit history'))},[role,page,pageSize,entity])
  if(role!=='SUPER_ADMIN')return <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">Super administrator access is required.</div>
  return <><PageHeader title="Audit History" subtitle="Administrative changes and evaluation updates, with actor and timestamp"/>
    <div className="card p-4"><select className="field mb-4 max-w-xs" value={entity} onChange={e=>{setEntity(e.target.value);setPage(1)}}><option value="">All record types</option>{['COLLEGE','STUDENT','DRIVE','APPLICATION','USER'].map(x=><option key={x}>{x}</option>)}</select>
      {error&&<p className="text-sm text-red-700">{error}</p>}
      <div className="table-wrap"><table className="data-table"><thead><tr><th>When</th><th>Who</th><th>Action</th><th>Record</th><th>Change summary</th></tr></thead><tbody>
        {items.map(row=><tr key={row.id}><td>{new Date(row.created_at).toLocaleString()}</td><td>{row.actor}</td><td>{row.action}</td><td>{row.entity_type} · {row.entity_id.slice(0,8)}</td><td className="max-w-sm whitespace-pre-wrap text-xs">{row.new_values||row.old_values||'—'}</td></tr>)}
      </tbody></table></div>
      {items.length===0&&<p className="py-10 text-center text-sm text-slate-500">No audited changes yet.</p>}
      <PageControls page={page} pageSize={pageSize} total={total} onPage={setPage} onPageSize={size=>{setPageSize(size);setPage(1)}}/>
    </div>
  </>
}

function Protected({ children }: { children: React.ReactNode }) {
  return localStorage.getItem('campus_token') ? <Shell>{children}</Shell> : <Navigate to="/login" replace/>
}

export default function App() {
  return <Routes>
    <Route path="/login" element={<Login/>}/>
    <Route path="/" element={<Protected><Dashboard/></Protected>}/>
    <Route path="/colleges" element={<Protected><Colleges/></Protected>}/>
    <Route path="/students" element={<Protected><Students/></Protected>}/>
    <Route path="/drives" element={<Protected><Drives/></Protected>}/>
    <Route path="/applications" element={<Protected><Applications/></Protected>}/>
    <Route path="/online" element={<Protected><RoundPage endpoint="/rounds/online" title="Online Test Management" roundType="ONLINE"/></Protected>}/>
    <Route path="/technical" element={<Protected><RoundPage endpoint="/rounds/technical" title="Technical Interview" roundType="TECHNICAL"/></Protected>}/>
    <Route path="/hr" element={<Protected><RoundPage endpoint="/rounds/hr" title="HR Interview" roundType="HR"/></Protected>}/>
    <Route path="/selected" element={<Protected><Selected/></Protected>}/>
    <Route path="/reports" element={<Protected><Reports/></Protected>}/>
    <Route path="/admin/accounts" element={<Protected><Accounts/></Protected>}/>
    <Route path="/admin/audit" element={<Protected><AuditHistory/></Protected>}/>
    <Route path="*" element={<Navigate to="/" replace/>}/>
  </Routes>
}
