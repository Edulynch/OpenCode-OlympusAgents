import { test, expect } from '@playwright/test'

test.beforeEach(async ({ page }) => {
  await page.addInitScript(() => {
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
    const saved: Record<string, typeof balanced> = {
      Desarrollo: { ...balanced, kovan: luna },
      'Revisión de código': { ...balanced, vera: luna },
    }
    const state = {
      templates: { 'Token Efficient': { ...balanced, kovan: luna, vera: luna }, Balanced: balanced },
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
    Object.assign(window, {
      __TAURI_INTERNALS__: {
        invoke: async (_: string, { request: r }: any) => {
          switch (r.action) {
            case 'check':
              return location.search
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
              state.current = r.team
              break
            case 'load':
              break
            default:
              throw new Error('Unexpected write')
          }
          return structuredClone(state)
        },
      },
    })
  })
})
test('preview, cancel, apply and restore', async ({ page }) => {
  await page.goto('/')
  await page.getByText('Desarrollo', { exact: true }).click()
  await expect(page.getByText('2 cambios frente al perfil activo')).toBeVisible()
  await expect(page.getByText('Al día')).toBeVisible()
  await page.screenshot({ path: 'test-results/studio.png' })
  await page.getByText('Revisar y aplicar').click()
  await page.getByText('Cancelar').click()
  await expect(page.getByRole('button', { name: /Balanced/ })).toContainText('Activo')
  await page.getByText('Revisar y aplicar').click()
  await page.getByText('Aplicar al equipo').click()
  await expect(page.getByRole('button', { name: /Desarrollo/ })).toContainText('Activo')
  await page.getByText('Restaurar').click()
  await page.getByText('Aplicar al equipo').click()
  await expect(page.getByRole('button', { name: /Balanced/ })).toContainText('Activo')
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
test('updates require explicit approval', async ({ page }) => {
  await page.goto('/?outdated')
  await page.getByText('Ver actualización').click()
  await expect(page.getByText('Novedades')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByText('v0.18.4 disponible')).toBeVisible()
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
