import { useEffect, useRef, useState } from 'react'
import { createRoot } from 'react-dom/client'
import {
  ArrowRight,
  Check,
  ChevronDown,
  CircleAlert,
  CirclePlus,
  Copy,
  Crown,
  Ellipsis,
  Feather,
  Gem,
  Layers,
  Monitor,
  Moon,
  Plus,
  RefreshCw,
  Rocket,
  RotateCcw,
  Save,
  ShieldCheck,
  SlidersHorizontal,
  Sun,
  Users,
  X,
} from 'lucide-react'
import { activeName, agents, differences, displayModel, roles, rpc, sandbox, StudioError } from './api'
import type { Catalog, Library, Pair, Release, Role, Team } from './api'
import { initialLanguage, messages, rememberLanguage } from './i18n'
import type { Language, TextKey } from './i18n'
import logo from '../logo.svg'
import './style.css'

type Dialog = 'new' | 'copy' | 'edit' | 'delete' | 'apply' | 'discard' | 'update' | 'restore' | 'reload'
const message = (e: unknown): TextKey => e instanceof StudioError ? e.key : 'connectionError'

const presetIcons = new Map([
  ['Lite', Feather],
  ['Plus', CirclePlus],
  ['Pro', Rocket],
  ['Premium', Gem],
  ['Ultra', Crown],
])
// Studio adds a suffix to a built-in label when a personal profile already uses it.
const templateName = (label: string) => label.split(' (Olympus ')[0]
const excludedFromPreset = (id: string) => /(^|[-_./:])(fast|persistent)($|[-_./:])/i.test(id)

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
  const [theme, setTheme] = useState(() => document.documentElement.dataset.theme as Theme)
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

type CodexState = {
  target: string | null
  installed: boolean
  rollback: boolean
  needsPrevious?: boolean
  compatible?: boolean
  matches?: boolean
  efforts: Record<Exclude<Role, 'kael'>, string>
  model: string
  integrations: Record<string, string>
}
type Operation = 'install' | 'update' | 'uninstall' | 'rollback'
type Plan = { operation: Operation; ticket: string; changes: string[]; target: string }

function Platform({ codex, change, language }: { codex: boolean; change: () => void; language: Language }) {
  return <div className="platform" role="group" aria-label={messages[language].platform}>
    <button aria-pressed={!codex} onClick={() => codex && change()}>OpenCode</button>
    <button aria-pressed={codex} onClick={() => !codex && change()}>Codex</button>
  </div>
}

function CodexView({ language, picker, back, end }: {
  language: Language; picker: React.ReactNode; back: () => Promise<void>; end: () => Promise<void>
}) {
  const t = messages[language]
  const [state, setState] = useState<CodexState>()
  const [plan, setPlan] = useState<Plan>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(false)
  const [done, setDone] = useState(false)
  const modal = useRef<HTMLDialogElement>(null)
  const scope = sandbox ? t.temporaryProject : t.project
  const label = (op: Operation) => op === 'update' ? t.refreshFiles : t[op]
  const load = async () => setState(await rpc<CodexState>('load', { platform: 'codex' }))
  async function run(fn: () => Promise<void>) {
    setBusy(true)
    setDone(false)
    setError(false)
    try { await fn() }
    catch {
      setPlan(undefined)
      setState(undefined)
      setError(true)
    } finally { setBusy(false) }
  }
  useEffect(() => { void run(load) }, [])
  useEffect(() => {
    if (plan) modal.current?.showModal()
    else modal.current?.close()
  }, [plan])
  function review(operation: Operation) {
    void run(async () => {
      const result = await rpc<Plan>('preview', { platform: 'codex', operation })
      setPlan({ ...result, operation })
    })
  }
  function cancel() {
    void run(async () => {
      await rpc('cancel', { platform: 'codex' })
      setPlan(undefined)
    })
  }
  function commit() {
    void run(async () => {
      await rpc('commit', { platform: 'codex', ticket: plan!.ticket })
      setPlan(undefined)
      await load()
      setDone(true)
    })
  }
  const supplied = Object.keys(state?.integrations ?? {}).filter(key => state?.integrations[key] === 'supplied evidence only')
  return <main className="codex" aria-busy={busy}>
    <aside inert={busy}>
      <div className="brand"><img src={logo} alt="" /><div>Olympus<small>STUDIO · WEB</small></div></div>
      <Platform codex language={language} change={() => void run(back)} />
      <div className={sandbox ? 'mode demo' : 'mode'}>
        <b>Codex · {scope}</b>
        {state?.target && <span className="project-path">{state.target}</span>}
      </div>
      <nav>
        <h3>{t.templates}</h3>
        <div className="item selected line"><Layers /> Experimental</div>
        <p className="empty">{t.permissions}</p>
      </nav>
      <div className="base">
        {state && (supplied.length ? <><b>{t.evidence}</b>{supplied.map(key =>
          <p key={key}><Check className="green" />{key === 'engram' ? 'Engram' : 'EvoSpec'}</p>)}</>
          : <p>{t.noEvidence}</p>)}
      </div>
      <button className="end-session" onClick={() => void run(end)}>{t.end}</button>
    </aside>
    <section inert={busy}>
      <header><SlidersHorizontal /> {t.breadcrumb} / <b>Codex</b><div className="spacer" />
        <small className="gray">{t.offline}</small><ThemePicker language={language} />{picker}</header>
      <div className="top">
        <h1>Experimental</h1><small>GPT-6 Luna</small><div className="spacer" />
        <button aria-label={t.reload} title={t.reload} onClick={() => void run(load)}><RefreshCw /></button>
      </div>
      {error && <div role="alert"><CircleAlert />{t.codexError}<button onClick={() => void run(load)}>{t.retry}</button></div>}
      {state && <>
        <p className="text">{t.fixed}</p>
        <div className="card">
          <div className="row head"><span>{t.agent}</span><span>{t.model}</span><span>{t.effort}</span></div>
          {roles.map(role => {
            const [name, x, y, width] = agents[role], scale = 42 / width
            return <div key={role} className="row">
              <div className="agent">
                <div className="face" style={{ backgroundSize: 1672 * scale + 'px auto',
                  backgroundPosition: 21 - x * scale + 'px ' + (21 - y * scale) + 'px' }} />
                <div><b>{name}</b><div>{t[role]}</div></div>
              </div>
              <span>{role === 'kael' ? t.inherited : state.model}</span>
              <span>{role === 'kael' ? t.inherited : state.efforts[role]}</span>
            </div>
          })}
        </div>
        <div className="info"><ShieldCheck />{!state.target ? t.noProject : state.installed ? t.codexInstalled : t.codexAbsent}</div>
        {state.compatible === false && <div role="alert"><CircleAlert />{t.incompatible}</div>}
        {state.needsPrevious && <p className="text">{t.prior}</p>}
        {done && <p role="status">{t.codexDone}</p>}
        {state.target && <footer>
          {state.installed && <button onClick={() => review('uninstall')}>{t.uninstall}</button>}
          {state.rollback && <button onClick={() => review('rollback')}><RotateCcw />{t.rollback}</button>}
          <div className="spacer" />
          <button className="primary" disabled={!state.compatible || state.matches}
            title={state.matches ? t.noChanges : undefined} onClick={() => review(state.installed ? 'update' : 'install')}>
            {t.apply}<ArrowRight />
          </button>
        </footer>}
      </>}
    </section>
    <dialog ref={modal} onCancel={event => {event.preventDefault(); if (!busy) cancel()}}>
      {plan && <fieldset disabled={busy}>
        <h2>{label(plan.operation)}</h2>
        <b>Codex · {scope}</b>
        <p className="project-path">{plan.target}</p>
        <p>{t.codexOnly}</p>
        {plan.changes.length ? <><b>{t.changedFiles}</b><pre>{plan.changes.join('\n')}</pre></> : <p>{t.noChanges}</p>}
        <div className="actions">
          <button onClick={cancel}>{t.cancel}</button>
          {!!plan.changes.length && <button className="primary" onClick={commit}>{label(plan.operation)}</button>}
        </div>
      </fieldset>}
    </dialog>
  </main>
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
  const [refreshing, setRefreshing] = useState(false)
  const catalogRequest = useRef(0)
  const [release, setRelease] = useState<Release>()
  const [checking, setChecking] = useState(false)
  const [selection, setSelection] = useState('Current')
  const [draft, setDraft] = useState<Team>()
  const undo = state?.previous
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
  async function refreshCatalog() {
    const id = ++catalogRequest.current
    setRefreshing(true)
    try {
      const result = await rpc<Catalog>('catalog')
      if (id === catalogRequest.current) setCatalog(local => result.live || !local ? result : local)
    } catch (e) {
      // The global editor already has the local catalog. A background failure
      // must not replace an error from a user's save or apply.
      if (sandbox && id === catalogRequest.current) setError(message(e))
    } finally {
      if (id === catalogRequest.current) setRefreshing(false)
    }
  }
  function load() {
    void task('loading', async () => {
      const data = await rpc<Library>('load')
      setState(data)
      select(activeName(data), data)
      setCatalog(data.catalog)
      void refreshCatalog()
      if (!sandbox) void check()
    })
  }
  const [codex, setCodex] = useState(document.documentElement.dataset.platform === 'codex')
  useEffect(() => { if (!codex && !state) load() }, [codex])
  if (closed) return <p role="status">{t.closed}</p>
  if (codex) return <CodexView language={language} picker={picker} back={async () => {
      await rpc('resume')
      setCodex(false)
    }}
    end={async () => {
      if (dirty && !window.confirm(t.confirmClose)) return
      await rpc('close')
      sessionStorage.removeItem('studio-token')
      setClosed(true)
    }} />
  const platform = <Platform codex={false} language={language} change={() => setCodex(true)} />
  async function applyProfile(payload: object) {
    const progress = crypto.randomUUID()
    const started = performance.now()
    let done = false
    async function poll() {
      try {
        const phase = await rpc<TextKey | null>('progress', { progress })
        if (!done && phase) setBusy(phase)
      } catch {
        // Progress is optional. Only the original apply response decides the result.
      }
      if (!done) timer = window.setTimeout(poll, 400)
    }
    let timer = window.setTimeout(poll, 250)
    try {
      return await rpc<Library>('apply', { ...payload, progress })
    } finally {
      done = true
      window.clearTimeout(timer)
      console.info('Studio apply (ms)', Math.round(performance.now() - started))
    }
  }
  function mutate(action: string, params: object, selected: string, success: TextKey) {
    void task(action === 'apply' ? 'applying' : 'saving', async () => {
      const payload = { ...params, revision: state!.revision }
      const data = action === 'apply' && !sandbox
        ? await applyProfile(payload)
        : await rpc<Library>(action, payload)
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
        {error && platform}
        {error && picker}
        {error && <button onClick={load}>{t.retry}</button>}
      </div>
    )

  const presets = Object.keys(state.templates)
  const preset = presets.includes(selection)
  const fixedModel = preset && ['Lite', 'Ultra'].includes(templateName(selection))
  const variantsFor = (id: string) => catalog?.models[id]?.filter((v) => !preset || !excludedFromPreset(v))
  const models = fixedModel ? [] : Object.keys(catalog?.models ?? {}).filter(
    (id) => !preset || (!excludedFromPreset(id) && variantsFor(id)?.length),
  ).sort()
  function nav(item: string) {
    const Icon = presets.includes(item) ? presetIcons.get(templateName(item))!
      : Layers
    return (
      <button
        key={item}
        title={title(item)}
        className={'item ' + (selection === item ? 'selected' : '')}
        aria-current={active === item ? 'true' : undefined}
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
    const efforts = ['low', 'medium', 'high', 'xhigh', 'max']
    const variants = variantsFor(pair.model)
    const options = isModel
      ? models
      : fixedModel
        ? (variants ?? (catalog?.live ? [] : efforts)).filter((id) => efforts.includes(id))
        : (variants ?? [])
    const values = Array.from(new Set([pair[key], ...options]))
    const label = agents[role][0] + ' ' + (isModel ? t.model : t.effort).toLowerCase()
    const change = (value: string) => {
      const variants = variantsFor(value)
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
          disabled={!catalog || (fixedModel && isModel)}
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
        {platform}
        <div className={sandbox ? 'mode demo' : 'mode'}>
          <b>{sandbox ? t.sandbox : t.global}</b>
          <span>{sandbox ? t.sandboxHint : t.globalHint}</span>
        </div>
        <button className="create" onClick={() => open('new')}>
          <Plus />
          {t.new}
        </button>
        <nav className="model-nav">
          {active && active !== 'Current' && (
            <div className="team-summary">
              <small>{t.inUse} · {presets.includes(active) ? t.preset : t.custom}</small>
              <strong className="truncate" title={active}>{active}</strong>
            </div>
          )}
          {active === 'Current' && (
            <>
              <h3>{t.inUse}</h3>
              {nav('Current')}
            </>
          )}
          {presets.length > 0 && <h3>{t.presets}</h3>}
          {presets.map(nav)}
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
          <small>{saved ? t.custom : selection === 'Current' ? (sandbox ? t.temporary : 'Global')
            : preset ? t.preset : t.template}</small>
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
        <p className="text catalog-hint">
          <span aria-live="polite">
            {sandbox ? t.bundled : refreshing ? t.fetching : catalog?.live
              ? <><strong>{t.catalogLive}</strong> {fixedModel ? t.fixedModelHint : t.choose}</>
              : t.fallback}
          </span>
          {!sandbox && !refreshing && !catalog?.live && (
            <button className="link" onClick={() => void refreshCatalog()}>
              <RefreshCw />{t.retry}
            </button>
          )}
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
          {undo && differences(state.current, undo).length > 0 && (
            <button title={t.restore} onClick={() => review('restore')} disabled={dirty}>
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
            <small>OpenCode · {sandbox ? t.sandbox : t.global}</small>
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
                <p>{t.terminal}</p>
                <code className="update-command">olympus update --execute</code>
                <pre>{release?.notes}</pre>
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
