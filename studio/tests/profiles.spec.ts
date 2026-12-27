import { test, expect } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  const pair = (id: string, effort: string) => ({ model: 'openai/gpt-' + id, effort })
  const balanced = {
    kael: pair('6.3-astra', 'medium'),
    atlas: pair('6.2-sol', 'medium'),
    kovan: pair('6.1-terra', 'medium'),
    veyra: pair('6-luna', 'low'),
    vera: pair('6.2-sol', 'high'),
    talos: pair('6.1-terra', 'medium'),
  }
  const luna = pair('6-luna', 'max')
  const astra = pair('6.3-astra', 'low')
  const pro = {
    kael: astra, atlas: astra, kovan: pair('6-luna', 'high'),
    veyra: astra, vera: pair('6-luna', 'high'), talos: astra,
  }
  const saved: Record<string, typeof balanced> = {
    Desarrollo: { ...balanced, kovan: luna },
    'Revisión de código': { ...balanced, vera: luna },
    Pro: { ...balanced, atlas: luna },
  }
  const state = {
    templates: { 'Pro (Olympus 1)': pro },
    previous: null as typeof balanced | null,
    saved,
    current: balanced,
    installed: 'v0.18.4',
    extensions: ['engram', 'evospec'],
    limit: 10,
    revision: 'test',
  }
  const models = Object.fromEntries(
    Object.values(balanced).map(({ model }) => [
      model,
      ['low', 'medium', 'high', 'max', ...(model.endsWith('astra') ? ['persistent'] : [])],
    ]),
  )
  models['openai/gpt-6.3-astra-fast'] = ['low']
  models['fixture/special'] = ['persistent']
  await page.route('**/api', async route => {
    const r = route.request().postDataJSON()
    function respond() {
      switch (r.action) {
        case 'check':
          return new URL(page.url()).search
            ? { installed: 'v0.18.3', status: 'available', latest: 'v0.18.4', notes: 'Novedades' }
            : { installed: 'v0.18.4', status: 'current' }
        case 'catalog':
          return { models, live: true }
        case 'validate':
          return []
        case 'save':
          if (r.replace) delete saved[r.replace]
          saved[r.name] = r.team
          break
        case 'delete':
          delete saved[r.name]
          break
        case 'apply':
          state.previous = state.current
          state.current = r.team
          break
        case 'load':
          return { ...state, catalog: { models, live: false } }
        default:
          throw new Error('Unexpected write')
      }
      return state
    }
    await route.fulfill({ json: { data: respond() } })
  })
})
test('the preset excludes Fast and Persistent without restricting a personal namesake', async ({ page }) => {
  await page.goto('/')
  const model = page.getByLabel('Kael modelo')
  const effort = page.getByLabel('Kael razonamiento')
  const fast = model.locator('option[value$="-fast"]')
  const special = model.locator('option[value="fixture/special"]')
  const persistent = effort.locator('option[value="persistent"]')
  await page.getByRole('button', { name: 'Pro (Olympus 1)', exact: true }).click()
  await expect(effort).toHaveValue('low')
  await expect(fast).toHaveCount(0)
  await expect(special).toHaveCount(0)
  await expect(persistent).toHaveCount(0)
  await page.getByRole('button', { name: 'Pro', exact: true }).click()
  await expect(effort).toHaveValue('medium')
  await expect(fast).toHaveCount(1)
  await expect(special).toHaveCount(1)
  await expect(persistent).toHaveCount(1)
})
test('a slow apply shows server progress and submits the change only once', async ({ page }) => {
  let writes = 0
  let key = ''
  let release!: () => void
  const gate = new Promise<void>((resolve) => { release = resolve })
  await page.route('**/api', async route => {
    const body = route.request().postDataJSON()
    if (body.action === 'apply') {
      writes++
      key = body.progress
      await gate
    }
    if (body.action === 'progress') {
      expect(body.progress).toBe(key)
      return route.fulfill({ json: { data: 'publishing' } })
    }
    await route.fallback()
  })
  await page.goto('/')
  await page.getByText('Desarrollo', { exact: true }).click()
  await page.getByText('Revisar y aplicar').click()
  await page.getByText('Aplicar al equipo').click()
  try {
    await expect(page.getByText('Actualizando agentes y preferencias…')).toBeVisible()
    await expect(page.getByText('Aplicar al equipo')).toBeDisabled()
  } finally {
    release()
  }
  await expect(page.getByRole('button', { name: /Desarrollo/ })).toContainText('Activo')
  expect(writes).toBe(1)
})

test('preview, cancel, apply and restore', async ({ page }) => {
  await page.goto('/')
  await page.getByText('Desarrollo', { exact: true }).click()
  await expect(page.getByText('2 cambios frente al perfil activo')).toBeVisible()
  await expect(page.getByText('Al día')).toBeVisible()
  await page.screenshot({ path: 'test-results/studio.png' })
  await page.getByText('Revisar y aplicar').click()
  await page.getByText('Cancelar').click()
  await expect(page.getByRole('button', { name: /Configuración actual/ })).toContainText('Activo')
  await page.getByText('Revisar y aplicar').click()
  await page.getByText('Aplicar al equipo').click()
  await expect(page.getByRole('button', { name: /Desarrollo/ })).toContainText('Activo')
  await page.reload()
  await expect(page.getByRole('button', { name: /Desarrollo/ })).toHaveAttribute('aria-current', 'true')
  await page.getByText('Restaurar').click()
  await page.getByText('Aplicar al equipo').click()
  await expect(page.getByRole('button', { name: /Configuración actual/ })).toContainText('Activo')
})
test('save, rename and delete a copy', async ({ page }) => {
  await page.goto('/')
  await page.getByLabel('Kael razonamiento').selectOption('persistent')
  await expect(page.getByLabel('Veyra razonamiento').locator('option[value=persistent]')).toHaveCount(0)
  await page.getByText('Guardar como…').click()
  await page.getByLabel('Nombre del perfil').fill('Mi equipo')
  await page.getByText('Guardar perfil').click()
  await page.getByLabel('Gestionar perfil').click()
  await page.getByLabel('Nombre del perfil').fill('Prueba')
  await page.getByText('Guardar perfil').click()
  await expect(page.getByRole('heading', { name: 'Prueba' })).toBeVisible()
  await page.getByLabel('Gestionar perfil').click()
  await page.getByText('Eliminar', { exact: true }).click()
  await page.getByText('Confirmar eliminación').click()
  await expect(page.getByText('Prueba')).toHaveCount(0)
})
test('release notes direct users to the terminal', async ({ page }) => {
  await page.goto('/?outdated')
  await page.getByText('Ver actualización').click()
  await expect(page.getByText('Novedades')).toBeVisible()
  await expect(page.getByRole('dialog')).toContainText('Cerrar sesión web')
  await expect(page.getByRole('dialog').locator('code')).toHaveText('olympus update --execute')
  await page.keyboard.press('Escape')
  await expect(page.getByText('v0.18.4 disponible')).toBeVisible()
  await page.getByRole('button', { name: 'English' }).click()
  await page.getByText('View update').click()
  await expect(page.getByRole('dialog')).toContainText('End web session')
  await expect(page.getByRole('dialog').locator('code')).toHaveText('olympus update --execute')
})

test('local edits survive slow discovery, fallback and a catalog-only retry', async ({ page }) => {
  let finish!: () => void
  const gate = new Promise<void>(resolve => { finish = resolve })
  const calls: string[] = []
  await page.route('**/api', async route => {
    const { action } = route.request().postDataJSON()
    calls.push(action)
    if (action === 'catalog' && calls.filter(x => x === 'catalog').length === 1) {
      await gate
      return route.fulfill({ json: { data: { models: {}, live: false } } })
    }
    return route.fallback()
  })
  await page.goto('/')
  const effort = page.getByLabel('Kael razonamiento')
  const hint = page.locator('.catalog-hint')
  try {
    await expect(hint).toContainText('mientras Studio consulta OpenCode')
    await expect(effort).toBeEnabled()
    await effort.selectOption('high')
    await page.getByText('Revisar y aplicar').click()
    await expect(page.getByText('Aplicar al equipo')).toBeVisible()
    await page.getByText('Cancelar').click()
    await page.getByRole('button', { name: 'English' }).click()
    await expect(hint).toContainText('while Studio checks OpenCode')
  } finally {
    finish()
  }
  await expect(hint).toContainText('Using the local catalog')
  await page.getByRole('button', { name: 'Español' }).click()
  await expect(hint).toContainText('Catálogo local')
  await expect(effort).toHaveValue('high')
  await page.getByRole('button', { name: 'Reintentar' }).click()
  await expect(hint).toContainText('Catálogo de OpenCode cargado')
  await expect(hint).toContainText('Elige el modelo')
  await expect(effort).toHaveValue('high')
  await page.getByRole('button', { name: 'English' }).click()
  await expect(hint).toContainText('OpenCode catalog loaded')
  expect(calls.filter(x => x === 'catalog')).toHaveLength(2)
  expect(calls.filter(x => x === 'load')).toHaveLength(1)
  expect(calls.filter(x => ['apply', 'save', 'delete'].includes(x))).toEqual([])
})

test('theme follows the system or an explicit choice without resetting edits', async ({ page }) => {
  await page.emulateMedia({ colorScheme: 'dark' })
  await page.goto('/')
  const palette = page.getByRole('group', { name: 'Tema' })
  const pick = (name: string) => palette.getByRole('button', { name })
  const model = page.getByLabel('Kael razonamiento')
  await expect(pick('Sistema')).toHaveAttribute('aria-pressed', 'true')
  await expect(model).toHaveCSS('background-color', 'rgb(28, 31, 35)')
  await model.selectOption('persistent')
  await pick('Claro').click()
  await expect(model).toHaveCSS('background-color', 'rgb(238, 244, 255)')
  await expect(model).toHaveValue('persistent')
  await page.emulateMedia({ colorScheme: 'light' })
  await pick('Oscuro').click()
  await expect(model).toHaveValue('persistent')
  await page.getByText('Guardar como…').click()
  await expect(page.getByRole('dialog')).toHaveCSS('background-color', 'rgb(28, 31, 35)')
  await page.keyboard.press('Escape')
  await page.reload()
  await expect(pick('Oscuro')).toHaveAttribute('aria-pressed', 'true')
  await page.setViewportSize({ width: 915, height: 720 })
  await expect(page.locator('header')).toBeVisible()
  expect(await page.locator('header').evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
  await pick('Sistema').click()
  await expect(model).toHaveCSS('background-color', 'rgb(255, 255, 255)')
})

test('switch languages without losing the draft, theme or saved names', async ({ page }) => {
  await page.goto('/')
  await expect(page.locator('html')).toHaveAttribute('lang', 'es')
  await page.getByRole('button', { name: 'Oscuro' }).click()
  await page.getByLabel('Kael razonamiento').selectOption('persistent')
  await page.getByRole('button', { name: 'English' }).press('Enter')
  await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  await expect(page.getByLabel('Kael reasoning')).toHaveValue('persistent')
  await expect(page.getByText('Orchestrator')).toBeVisible()
  await expect(page.getByText('1 change from the active profile')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Dark' })).toHaveAttribute('aria-pressed', 'true')
  await expect(page.getByRole('button', { name: 'Desarrollo' })).toBeVisible()
  await page.getByText('Review and apply').click()
  await expect(page.getByRole('dialog')).toContainText('Review changes')
  await page.getByText('Cancel').click()
  await page.reload()
  await expect(page.getByText('Live · Global')).toBeVisible()
  await page.setViewportSize({ width: 915, height: 720 })
  expect(await page.locator('header').evaluate(el => el.scrollWidth <= el.clientWidth)).toBe(true)
  await page.getByRole('button', { name: 'Español' }).click()
  await expect(page.getByText('Modo real · Global')).toBeVisible()
})

test.describe('English browser', () => {
  test.use({ locale: 'en-GB' })
  test('localizes errors and notices without showing server details', async ({ page }) => {
    await page.goto('/')
    await expect(page.getByText('Up to date')).toBeVisible()
    await page.getByText('Duplicate').click()
    await page.getByLabel('Profile name').fill('Equipo de prueba')
    await page.getByText('Save profile').click()
    await expect(page.getByRole('status')).toContainText('Profile saved')
    await page.getByRole('button', { name: 'Español' }).click()
    await expect(page.getByRole('status')).toContainText('Perfil guardado')
    await page.getByRole('button', { name: /Desarrollo/ }).click()
    await page.route('**/api', route => route.fulfill({ status: 422, json: { error: 'private' } }))
    await page.getByText('Revisar y aplicar').click()
    await expect(page.getByRole('alert')).toContainText('Revisa los modelos')
    await page.getByRole('button', { name: 'English' }).click()
    await expect(page.getByRole('alert')).toContainText('Check the models')
    await expect(page.getByRole('alert')).not.toContainText('private')
  })
})
