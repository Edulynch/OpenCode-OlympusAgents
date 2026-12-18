import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight,
  Check,
  ChevronDown,
  CircleAlert,
  Copy,
  Ellipsis,
  Layers,
  Monitor,
  Moon,
  Plus,
  RefreshCw,
  RotateCcw,
  Save,
  Scale,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  Users,
  X,
  Zap,
} from 'lucide-react'
import { activeName, agents, differences, displayModel, roles, rpc, sandbox, StudioError } from './api'
import type { Catalog, Library, Pair, Release, Role, Team } from './api'
import { initialLanguage, messages, rememberLanguage } from './i18n'
import type { Language, TextKey } from './i18n'
import logo from '../logo.svg'
import './style.css'

type Dialog = 'new' | 'copy' | 'edit' | 'delete' | 'apply' | 'discard' | 'update' | 'restore' | 'reload'
const message = (e: unknown): TextKey => e instanceof StudioError ? e.key : 'connectionError'

const themes = [
  ['system', Monitor],
  ['light', Sun],
  ['dark', Moon],
] as const
type Theme = (typeof themes)[number][0]
const themeKey = 'olympus-studio-theme'

function initialTheme(): Theme {
  try {
    const saved = localStorage.getItem(themeKey)
    if (saved === 'dark' || saved === 'light') return saved
  } catch {
    // Storage may be disabled in the browser.
  }
  return 'system'
}

const startupTheme = initialTheme()
document.documentElement.dataset.theme = startupTheme

function ThemePicker({ language }: { language: Language }) {
  const t = messages[language]
  const [theme, setTheme] = useState(startupTheme)
  function choose(value: Theme) {
    document.documentElement.dataset.theme = value
    setTheme(value)
    try {
      localStorage.setItem(themeKey, value)
    } catch {
      // Keep the choice for the current view.
    }
  }
  return (
    <div className="themes" role="group" aria-label={t.theme}>
      {themes.map(([value, Icon]) => (
        <button key={value} type="button" title={t[value]} aria-label={t[value]}
          aria-pressed={theme === value} onClick={() => choose(value)}>
          <Icon aria-hidden="true" />
        </button>
      ))}
    </div>
  )
}

function App() {
  const [language, setLanguage] = useState(initialLanguage)
  const t = messages[language]
  const title = (name: string) => name === 'Current' ? t.current : name
  useEffect(() => {
    document.documentElement.lang = language
  }, [language])
  const picker = (
    <div className="themes languages" role="group" aria-label={t.language}>
      {(['en', 'es'] as const).map(code => {
        const label = code === 'en' ? 'English' : 'Español'
        return (
          <button key={code} type="button" lang={code} title={label} aria-label={label}
            aria-pressed={language === code} onClick={() => {
              setLanguage(code)
              rememberLanguage(code)
            }}>
            {code.toUpperCase()}
          </button>
        )
      })}
    </div>
  )
  const [closed, setClosed] = useState(false)
  const [state, setState] = useState<Library>()
  const [catalog, setCatalog] = useState<Catalog>()
  const [release, setRelease] = useState<Release>()
  const [checking, setChecking] = useState(false)
  const [selection, setSelection] = useState('Current')
  const [draft, setDraft] = useState<Team>()
  const [undo, setUndo] = useState<Team>()
  const [dialog, setDialog] = useState<Dialog>()
  const [name, setName] = useState('')
  const [next, setNext] = useState('')
  const [busy, setBusy] = useState<TextKey | ''>('')
  const [error, setError] = useState<TextKey | ''>('')
  const [notice, setNotice] = useState<TextKey | ''>('')
  const [unknown, setUnknown] = useState<string[]>([])
  const modal = useRef<HTMLDialogElement>(null)
  const library: Record<string, Team> | undefined = state && {
    ...state.templates,
    ...state.saved,
    Current: state.current,
  }
  const active = state && activeName(state)
  const saved = !!state && Object.hasOwn(state.saved, selection)
  const dirty = !!(library && draft && differences(library[selection], draft).length)
  const target = dialog === 'restore' ? undo : draft
  const changes = target && state ? differences(state.current, target) : []
  const available = release?.status === 'available'

  function open(kind?: Dialog) {
    setError('')
    setDialog(kind)
    if (kind === 'edit') setName(selection)
    else if (kind === 'copy') setName(title(selection) + ' ' + t.copySuffix)
    else setName('')
  }
  useEffect(() => {
    if (dialog) modal.current?.showModal()
    else modal.current?.close()
  }, [dialog])
  async function task(label: TextKey, fn: () => Promise<void>) {
    setError('')
    setNotice('')
    setBusy(label)
    try {
      await fn()
    } catch (e) {
      setError(message(e))
    } finally {
      setBusy('')
    }
  }
  function select(item: string, data = state!) {
    setSelection(item)
    setDraft({ ...data.templates, ...data.saved, Current: data.current }[item])
    open()
  }
  function choose(item: string) {
    if (item === selection) return
    if (dirty) {
      setNext(item)
      open('discard')
    } else select(item)
  }
  async function check() {
    setChecking(true)
    try {
      setRelease(await rpc<Release>('check'))
    } catch {
      setRelease(undefined)
    } finally {
      setChecking(false)
    }
  }
  function load() {
    void task('loading', async () => {
      const data = await rpc<Library>('load')
      setState(data)
      select(activeName(data), data)
      setUndo(undefined)
      if (!sandbox) void check()
      void rpc<Catalog>('catalog')
        .then(setCatalog)
        .catch((e) => setError(message(e)))
    })
  }
  useEffect(load, [])
  if (closed) return <p role="status">{t.closed}</p>
  function mutate(action: string, params: object, selected: string, success: TextKey) {
    void task(action === 'apply' ? 'applying' : 'saving', async () => {
      const data = await rpc<Library>(action, { ...params, revision: state!.revision })
      if (action === 'apply') setUndo(state!.current)
      setState(data)
      select(selected || activeName(data), data)
      setNotice(success)
    })
  }
  function save(as: string, replace?: string) {
    const team = dialog === 'new' && !dirty ? state!.current : draft
    mutate(
      'save',
      { name: as.trim(), replace, team },
      as.trim(),
      'saved',
    )
  }
  function review(kind: 'apply' | 'restore') {
    void task('validating', async () => {
      setUnknown(await rpc<string[]>('validate', { team: kind === 'restore' ? undo : draft }))
      open(kind)
    })
  }
  if (!state || !draft || !library)
    return (
      <div className="splash">
        <img src={logo} alt="" />
        <h1>Olympus Studio</h1>
        {t[error || busy || 'opening']}
        {error && picker}
        {error && <button onClick={load}>{t.retry}</button>}
      </div>
    )

  function nav(item: string) {
    const Icon = item === 'Token Efficient' ? Zap : item === 'Balanced' ? Scale : Layers
    return (
      <button
        key={item}
        title={title(item)}
        className={'item ' + (selection === item ? 'selected' : '')}
        aria-pressed={selection === item}
        onClick={() => choose(item)}
      >
        <Icon />
        <span className="truncate">{title(item)}</span>
        {active === item && <small className="active">● {t.active}</small>}
      </button>
    )
  }
  function field(role: Role, key: keyof Pair) {
    const pair = draft![role]
    const isModel = key === 'model'
    const options = isModel
      ? Object.keys(catalog?.models ?? {}).sort()
      : (catalog?.models[pair.model] ?? [])
    const values = Array.from(new Set([pair[key], ...options]))
    const label = agents[role][0] + ' ' + (isModel ? t.model : t.effort).toLowerCase()
    const change = (value: string) => {
      const variants = catalog?.models[value]
      const effort = isModel
        ? variants?.includes(pair.effort)
          ? pair.effort
          : (variants?.[0] ?? pair.effort)
        : value
      setDraft({ ...draft!, [role]: { model: isModel ? value : pair.model, effort } })
      setError('')
      setNotice('')
    }
    return (
      <div className={'field ' + (pair[key] !== state!.current[role][key] ? 'diff' : '')}>
        <select
          aria-label={label}
          value={pair[key]}
          title={pair[key]}
          disabled={!catalog}
          onChange={(event) => change(event.target.value)}
        >
          {values.map((id) => (
            <option key={id} value={id}>
              {isModel ? displayModel(id) : id}
            </option>
          ))}
        </select>
        <ChevronDown />
      </div>
    )
  }
  const alert = error && (
    <div role="alert">
      <CircleAlert />
      {t[error]}
    </div>
  )
  return (
    <main aria-busy={!!busy}>
      <aside inert={!!busy}>
        <div className="brand">
          <img src={logo} alt="" />
          <div>
            Olympus<small>STUDIO · WEB</small>
          </div>
        </div>
        <div className={sandbox ? 'mode demo' : 'mode'}>
          <b>{sandbox ? t.sandbox : t.global}</b>
          <span>{sandbox ? t.sandboxHint : t.globalHint}</span>
        </div>
        <button className="create" onClick={() => open('new')}>
          <Plus />
          {t.new}
        </button>
        <nav>
          {active === 'Current' && (
            <>
              <h3>{t.inUse}</h3>
              {nav('Current')}
            </>
          )}
          <h3>{t.templates}</h3>
          {['Token Efficient', 'Balanced'].map(nav)}
          <h3>{t.profiles}</h3>
          {Object.keys(state.saved).map(nav)}
          {!Object.keys(state.saved).length && (
            <p className="empty">{t.empty}</p>
          )}
        </nav>
        {!sandbox && <div className="base">
          <b>{t.settings}</b>
          {['engram', 'evospec'].map((id, i) => (
            <p key={id}>
              {state.extensions.includes(id) ? <Check className="green" /> : <X />}
              {i ? 'EvoSpec' : 'Engram'}
            </p>
          ))}
          <p>
            <Users />
            {t.limit(state.limit)}
          </p>
        </div>}
        <button className="end-session" onClick={() => {
          if (dirty && !window.confirm(t.confirmClose)) return
          void task('closing', async () => {
            await rpc('close')
            sessionStorage.removeItem('studio-token')
            setClosed(true)
          })
        }}>{t.end}</button>
      </aside>
      <section inert={!!busy}>
        <header>
          <span className="crumb"><SlidersHorizontal /> {t.breadcrumb} /</span>
          <b className="truncate">{title(selection)}</b>
          <strong>OlympusAgents {release?.installed || state.installed}</strong>
          {sandbox ? <small className="gray">{t.offline}</small> : <>
          <small
            className={available ? 'amber' : checking || release?.status !== 'current' ? 'gray' : 'ok'}
          >
            {checking ? (
              t.checking
            ) : available ? (
              release.latest + ' ' + t.available
            ) : release?.status === 'current' ? (
              <>
                <Check />
                {t.currentVersion}
              </>
            ) : (
              t.unchecked
            )}
          </small>
          <button
            className="link"
            title={available ? t.viewUpdate : t.check}
            disabled={checking}
            onClick={() => (available ? open('update') : void check())}
          >
            <RefreshCw />
            {available ? t.viewUpdate : t.check}
          </button>
          </>}
          <ThemePicker language={language} />
          {picker}
        </header>
        <div className="top">
          <h1 className="truncate" title={title(selection)}>
            {title(selection)}
            {dirty && ' *'}
          </h1>
          <small>{saved ? t.custom : selection === 'Current' ? (sandbox ? t.temporary : 'Global') : t.template}</small>
          <div className="spacer" />
          <button
            aria-label={t.reload}
            title={t.reload}
            onClick={() => (dirty ? open('reload') : load())}
          >
            <RefreshCw />
          </button>
          <button onClick={() => open('copy')}>
            <Copy />
            {t.duplicate}
          </button>
          {saved && (
            <button aria-label={t.edit} onClick={() => open('edit')}>
              <Ellipsis />
            </button>
          )}
        </div>
        <p className="text">
            {sandbox ? t.bundled : catalog
            ? catalog.live
              ? t.choose
              : t.fallback
            : t.fetching}
        </p>
        <div className="card">
          <div className="row head">
            <span>{t.agent}</span>
            <span>{t.model}</span>
            <span>{t.effort}</span>
          </div>
          {roles.map((role) => {
            const [label, x, y, w] = agents[role],
              k = 42 / w
            return (
              <div className="row" key={role}>
                <div className="agent">
                  <div
                    className="face"
                    style={{
                      backgroundSize: 1672 * k + 'px auto',
                      backgroundPosition: 21 - x * k + 'px ' + (21 - y * k) + 'px',
                    }}
                  />
                  <div>
                    <b>{label}</b>
                    <div>{t[role]}</div>
                  </div>
                </div>
                {field(role, 'model')}
                {field(role, 'effort')}
              </div>
            )
          })}
        </div>
        <div className="info">
          <b>
            {changes.length ? t.changes(changes.length) : t.matches}
          </b>
          <span className="spacer" />
          <ShieldCheck />
          {t.preserved}
        </div>
        {!dialog && alert}
        {notice && <p role="status">{t[notice]}</p>}
        <footer>
          <button onClick={() => open('copy')}>
            <Save />
            {t.saveAs}
          </button>
          {undo && (
            <button onClick={() => review('restore')} disabled={dirty}>
              <RotateCcw />
              {t.undo}
            </button>
          )}
          <div className="spacer" />
          {saved && (
            <button disabled={!dirty} onClick={() => save(selection, selection)}>
              {t.saveChanges}
            </button>
          )}
          <button
            className="primary"
            disabled={!changes.length || !catalog}
            onClick={() => review('apply')}
          >
            {t.review}
            <ArrowRight />
          </button>
        </footer>
      </section>
      {busy && !dialog && (
        <div className="progress" role="status">
          {t[busy]}
        </div>
      )}
      <dialog
        ref={modal}
        onCancel={(event) => {
          event.preventDefault()
          if (!busy) open()
        }}
      >
        {dialog && (
          <fieldset disabled={!!busy}>
            <div className="line">
              <h2>{t[dialog]}</h2>
              <button aria-label={t.close} onClick={() => open()}>
                <X />
              </button>
            </div>
            {['new', 'copy', 'edit'].includes(dialog) && (
              <form
                onSubmit={(event) => {
                  event.preventDefault()
                  save(name, dialog === 'edit' ? selection : undefined)
                }}
              >
                <p>
                  {dialog === 'new' && !dirty && !sandbox
                    ? t.base
                    : t.saveHint}
                </p>
                <label>
                  {t.name}
                  <input
                    autoFocus
                    maxLength={48}
                    required
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                  />
                </label>
                <div className="actions">
                  {dialog === 'edit' && (
                    <button type="button" className="danger" onClick={() => open('delete')}>
                      {t.remove}
                    </button>
                  )}
                  <button className="primary" disabled={!name.trim()}>
                    {t.save}
                  </button>
                </div>
              </form>
            )}
            {dialog === 'delete' && (
              <>
                <p>{t.deletePrompt(selection)}</p>
                <button
                  className="danger"
                  onClick={() => mutate('delete', { name: selection }, '', 'deleted')}
                >
                  {t.confirmDelete}
                </button>
              </>
            )}
            {(dialog === 'discard' || dialog === 'reload') && (
              <>
                <p>{t.lose}</p>
                <button
                  onClick={() => {
                    if (dialog === 'discard') select(next)
                    else {
                      open()
                      load()
                    }
                  }}
                >
                  {t.discardChanges}
                </button>
              </>
            )}
            {(dialog === 'apply' || dialog === 'restore') && (
              <>
                <p>
                  {sandbox ? t.temporaryChange
                    : t.globalChange}
                </p>
                {changes.map(({ role, key, from, to }) => (
                  <div key={role + key} className="change">
                    <b>{agents[role][0]}</b>
                    {displayModel(from)} <ArrowRight /> {displayModel(to)}
                  </div>
                ))}
                {unknown.length > 0 && (
                  <p className="warn">{t.unverified}: {unknown.join(', ')}</p>
                )}
                {dirty && <p>{t.applyHint}</p>}
                <div className="actions">
                  <button onClick={() => open()}>{t.cancel}</button>
                  <button
                    className="primary"
                    onClick={() =>
                      mutate(
                        'apply',
                        { team: target, previous: state.current },
                        '',
                        sandbox ? 'updatedTemp' : 'updated',
                      )
                    }
                  >
                    {t.applyTeam}
                  </button>
                </div>
              </>
            )}
            {dialog === 'update' && (
              <>
                <p>
                  {release?.installed} → {release?.latest}
                </p>
                <pre>{release?.notes}</pre>
                <p>{t.terminal}</p>
              </>
            )}
            {busy && <p role="status">{t[busy]}</p>}
            {alert}
          </fieldset>
        )}
      </dialog>
    </main>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
