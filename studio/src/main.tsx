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
import { activeName, agents, differences, displayModel, roles, rpc, preview, sandbox } from './api'
import type { Catalog, Library, Pair, Release, Role, Team } from './api'
import logo from '../logo.svg'
import './style.css'

type Dialog = 'new' | 'copy' | 'edit' | 'delete' | 'apply' | 'discard' | 'update' | 'restore' | 'reload'
const title = (name: string) => (name === 'Current' ? 'Configuración actual' : name)
const message = (e: unknown) => String(e).replace(/^Error: /, '')
const dialogs = {
  new: 'Crear perfil',
  copy: 'Guardar como',
  edit: 'Gestionar perfil',
  delete: 'Eliminar perfil',
  apply: 'Revisar cambios',
  restore: 'Restaurar configuración anterior',
  discard: 'Cambios sin guardar',
  update: 'Actualizar OlympusAgents',
  reload: 'Recargar perfiles',
}

const themes = [
  ['system', 'Sistema', Monitor],
  ['light', 'Claro', Sun],
  ['dark', 'Oscuro', Moon],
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

function ThemePicker() {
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
    <div className="themes" role="group" aria-label="Tema">
      {themes.map(([value, label, Icon]) => (
        <button key={value} type="button" title={label} aria-label={label}
          aria-pressed={theme === value} onClick={() => choose(value)}>
          <Icon aria-hidden="true" />
        </button>
      ))}
    </div>
  )
}

function App() {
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
  const [busy, setBusy] = useState('')
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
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
    else if (kind === 'copy') setName(title(selection) + ' copia')
    else setName('')
  }
  useEffect(() => {
    if (dialog) modal.current?.showModal()
    else modal.current?.close()
  }, [dialog])
  async function task(label: string, fn: () => Promise<void>) {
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
    void task('Cargando perfiles…', async () => {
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
  if (closed) return <p role="status">Sesión cerrada. Ya puedes cerrar esta pestaña.</p>
  function mutate(action: string, params: object, selected: string, success: string) {
    void task(action === 'apply' ? 'Aplicando perfil…' : 'Guardando…', async () => {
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
      'Perfil guardado. La configuración activa se conserva.',
    )
  }
  function review(kind: 'apply' | 'restore') {
    void task('Validando…', async () => {
      setUnknown(await rpc<string[]>('validate', { team: kind === 'restore' ? undo : draft }))
      open(kind)
    })
  }
  function update() {
    void task('Actualizando OlympusAgents…', async () => {
      try {
        const result = await rpc<Release>('update', {
          installed: release!.installed,
          latest: release!.latest,
        })
        setRelease(result)
        open()
        setNotice('Actualización verificada. Abre una sesión nueva de OpenCode.')
      } catch (e) {
        open()
        await check()
        throw e
      }
    })
  }
  if (!state || !draft || !library)
    return (
      <div className="splash">
        <img src={logo} alt="" />
        <h1>Olympus Studio</h1>
        {error || busy || 'Abriendo…'}
        {error && <button onClick={load}>Reintentar</button>}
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
        {active === item && <small className="active">● Activo</small>}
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
    const label = agents[role][0] + (isModel ? ' modelo' : ' razonamiento')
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
      {error}
    </div>
  )
  return (
    <main aria-busy={!!busy}>
      <aside inert={!!busy}>
        <div className="brand">
          <img src={logo} alt="" />
          <div>
            Olympus<small>{preview ? 'STUDIO · WEB' : 'STUDIO'}</small>
          </div>
        </div>
        {preview && (
          <div className={sandbox ? 'mode demo' : 'mode'}>
            <b>{sandbox ? 'Sandbox · Temporal' : 'Modo real · Global'}</b>
            <span>{sandbox ? 'Los cambios se borran al cerrar el servidor.' : 'Aplicar cambia tu equipo de OpenCode.'}</span>
          </div>
        )}
        <button className="create" onClick={() => open('new')}>
          <Plus />
          Crear perfil
        </button>
        <nav>
          {active === 'Current' && (
            <>
              <h3>En uso</h3>
              {nav('Current')}
            </>
          )}
          <h3>Plantillas</h3>
          {['Token Efficient', 'Balanced'].map(nav)}
          <h3>Mis perfiles</h3>
          {Object.keys(state.saved).map(nav)}
          {!Object.keys(state.saved).length && (
            <p className="empty">Guarda una copia del equipo para personalizarla.</p>
          )}
        </nav>
        {!sandbox && <div className="base">
          <b>Configuración global</b>
          {['engram', 'evospec'].map((id, i) => (
            <p key={id}>
              {state.extensions.includes(id) ? <Check className="green" /> : <X />}
              {i ? 'EvoSpec' : 'Engram'}
            </p>
          ))}
          <p>
            <Users />
            Límite de {state.limit} agentes
          </p>
        </div>}
        {preview && <button className="end-session" onClick={() => {
          if (dirty && !window.confirm('¿Descartar los cambios sin guardar y cerrar la sesión?')) return
          void task('Cerrando…', async () => {
            await rpc('close')
            sessionStorage.removeItem('studio-token')
            setClosed(true)
          })
        }}>Cerrar sesión web</button>}
      </aside>
      <section inert={!!busy}>
        <header>
          <span className="crumb"><SlidersHorizontal /> Perfiles /</span>
          <b className="truncate">{title(selection)}</b>
          <strong>OlympusAgents {release?.installed || state.installed}</strong>
          {sandbox ? <small className="gray">Sin conexión</small> : <>
          <small
            className={available ? 'amber' : checking || release?.status !== 'current' ? 'gray' : 'ok'}
          >
            {checking ? (
              'Buscando…'
            ) : available ? (
              release.latest + ' disponible'
            ) : release?.status === 'current' ? (
              <>
                <Check />
                Al día
              </>
            ) : (
              'Sin verificar'
            )}
          </small>
          <button
            className="link"
            disabled={checking}
            onClick={() => (available ? open('update') : void check())}
          >
            <RefreshCw />
            {available ? 'Ver actualización' : 'Buscar actualizaciones'}
          </button>
          </>}
          <ThemePicker />
        </header>
        <div className="top">
          <h1 className="truncate" title={title(selection)}>
            {title(selection)}
            {dirty && ' *'}
          </h1>
          <small>{saved ? 'Personalizado' : selection === 'Current' ? (sandbox ? 'Temporal' : 'Global') : 'Plantilla'}</small>
          <div className="spacer" />
          <button
            aria-label="Recargar perfiles"
            title="Recargar perfiles"
            onClick={() => (dirty ? open('reload') : load())}
          >
            <RefreshCw />
          </button>
          <button onClick={() => open('copy')}>
            <Copy />
            Duplicar
          </button>
          {saved && (
            <button aria-label="Gestionar perfil" onClick={() => open('edit')}>
              <Ellipsis />
            </button>
          )}
        </div>
        <p className="text">
            {sandbox ? 'Catálogo incluido. Prueba los perfiles sin modificar OpenCode.' : catalog
            ? catalog.live
              ? 'Elige el modelo y el nivel de razonamiento de cada agente.'
              : 'Catálogo local. No se pudo consultar OpenCode. Verifica la disponibilidad antes de aplicar.'
            : 'Consultando los modelos de OpenCode…'}
        </p>
        <div className="card">
          <div className="row head">
            <span>Agente</span>
            <span>Modelo</span>
            <span>Razonamiento</span>
          </div>
          {roles.map((role) => {
            const [label, desc, x, y, w] = agents[role],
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
                    <div>{desc}</div>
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
            {changes.length
              ? changes.length +
                (changes.length === 1 ? ' cambio' : ' cambios') +
                ' frente al perfil activo'
              : 'Coincide con el perfil activo'}
          </b>
          <span className="spacer" />
          <ShieldCheck />
          Se conservan las extensiones y el paralelismo.
        </div>
        {!dialog && alert}
        {notice && <p role="status">{notice}</p>}
        <footer>
          <button onClick={() => open('copy')}>
            <Save />
            Guardar como…
          </button>
          {undo && (
            <button onClick={() => review('restore')} disabled={dirty}>
              <RotateCcw />
              Restaurar
            </button>
          )}
          <div className="spacer" />
          {saved && (
            <button disabled={!dirty} onClick={() => save(selection, selection)}>
              Guardar cambios
            </button>
          )}
          <button
            className="primary"
            disabled={!changes.length || !catalog}
            onClick={() => review('apply')}
          >
            Revisar y aplicar
            <ArrowRight />
          </button>
        </footer>
      </section>
      {busy && (
        <div className="progress" role="status">
          {busy}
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
              <h2>{dialogs[dialog]}</h2>
              <button aria-label="Cerrar" onClick={() => open()}>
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
                  {dialog === 'new' && !dirty
                    ? 'Parte de la configuración global activa.'
                    : 'Se guardarán los seis modelos y sus variantes.'}
                </p>
                <label>
                  Nombre del perfil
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
                      Eliminar
                    </button>
                  )}
                  <button className="primary" disabled={!name.trim()}>
                    Guardar perfil
                  </button>
                </div>
              </form>
            )}
            {dialog === 'delete' && (
              <>
                <p>¿Eliminar «{selection}»? El equipo activo no cambiará.</p>
                <button
                  className="danger"
                  onClick={() => mutate('delete', { name: selection }, '', 'Perfil eliminado.')}
                >
                  Confirmar eliminación
                </button>
              </>
            )}
            {(dialog === 'discard' || dialog === 'reload') && (
              <>
                <p>Perderás los cambios del editor.</p>
                <button
                  onClick={() => {
                    if (dialog === 'discard') select(next)
                    else {
                      open()
                      load()
                    }
                  }}
                >
                  Descartar cambios
                </button>
              </>
            )}
            {(dialog === 'apply' || dialog === 'restore') && (
              <>
                <p>
                  {sandbox ? 'Solo cambiará el equipo temporal. Tu configuración global se conserva.'
                    : 'Se actualizará el equipo global. Los proyectos con ajustes propios conservan su prioridad.'}
                </p>
                {changes.map(({ role, key, from, to }) => (
                  <div key={role + key} className="change">
                    <b>{agents[role][0]}</b>
                    {displayModel(from)} <ArrowRight /> {displayModel(to)}
                  </div>
                ))}
                {unknown.length > 0 && (
                  <p className="warn">Sin verificar en Models.dev: {unknown.join(', ')}</p>
                )}
                {dirty && <p>Aplicar no guarda una copia de tus cambios en la biblioteca.</p>}
                <div className="actions">
                  <button onClick={() => open()}>Cancelar</button>
                  <button
                    className="primary"
                    onClick={() =>
                      mutate(
                        'apply',
                        { team: target, previous: state.current },
                        '',
                        sandbox ? 'Equipo temporal actualizado.' : 'Equipo actualizado. Abre una sesión nueva de OpenCode.',
                      )
                    }
                  >
                    Aplicar al equipo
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
                {preview ? <p>La vista web solo consulta versiones. Actualiza desde la terminal.</p> : <>
                <p>
                  Actualizará la CLI global y sus recursos con uv. Conserva tus perfiles. Cierra las
                  sesiones de OpenCode antes de continuar.
                </p>
                <button className="primary" onClick={update}>
                  Actualizar y verificar
                </button>
                </>}
              </>
            )}
            {busy && <p role="status">{busy}</p>}
            {alert}
          </fieldset>
        )}
      </dialog>
    </main>
  )
}
createRoot(document.getElementById('root')!).render(<App />)
