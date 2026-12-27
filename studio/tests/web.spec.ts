import { expect, test } from '@playwright/test'
import { spawn } from 'node:child_process'
import { once } from 'node:events'
import { createInterface } from 'node:readline'
import { resolve } from 'node:path'

test('web sandbox uses the Python bridge and forgets the session on close', async ({ page }) => {
  test.setTimeout(90000)
  const server = spawn(process.platform === 'win32' ? 'python' : 'python3',
    ['-B', '-m', 'olympus', 'profiles', '--web', '--sandbox', '--no-browser'],
    { cwd: resolve('..'), env: { ...process.env, PYTHONUTF8: '1' }, stdio: ['ignore', 'pipe', 'inherit'] })
  const exit = once(server, 'exit')
  try {
    const output = createInterface({ input: server.stdout })
    let url = ''
    for await (const line of output) {
      if (line.startsWith('http://127.0.0.1:')) {
        url = line
        break
      }
    }
    if (!url) throw new Error('Studio failed to start')
    await page.goto(url)
    await expect(page.getByText('Sandbox · Temporal')).toBeVisible()
    await expect(page).toHaveURL(new URL(url).origin + '/')
    const models = page.locator('.card select[aria-label$="modelo"]')
    await expect(page.getByRole('heading', { name: 'Perfiles oficiales' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Mis perfiles' })).toBeVisible()
    const plus = page.getByRole('button', { name: /^Plus/ })
    await expect(plus).toContainText('Activo')
    await expect(models.locator('option[value="openai/gpt-6.3-astra"]:checked')).toHaveCount(3)
    for (const [name, astraCount] of [['Lite', 1], ['Pro', 4], ['Premium', 6]] as const) {
      const preset = page.getByRole('button', { name: new RegExp('^' + name + '\\b') })
      await preset.click()
      await expect(models).toHaveCount(6)
      await expect(models.locator('option[value="openai/gpt-6.3-astra"]:checked')).toHaveCount(astraCount)
      await expect(page.getByLabel('Atlas razonamiento')).toHaveValue('low')
      await expect(page.getByLabel('Veyra razonamiento')).toHaveValue(name === 'Lite' ? 'max' : 'low')
      await expect(preset).not.toContainText('Activo')
      await page.getByText('Revisar y aplicar').click()
      await page.getByText('Aplicar al equipo').click()
      await expect(preset).toContainText('Activo')
      await page.getByText('Restaurar', { exact: true }).click()
      await page.getByText('Aplicar al equipo').click()
      await expect(plus).toContainText('Activo')
    }
    await page.getByRole('button', { name: 'Premium' }).click()
    for (const model of await models.all()) {
      await expect(model).toBeDisabled()
      await expect(model).toHaveValue('openai/gpt-6.3-astra')
    }
    const effort = page.locator('.card select:enabled').first()
    await expect(effort.locator('option[value="persistent"]')).toHaveCount(0)
    await effort.selectOption('medium')
    await page.getByText('Revisar y aplicar').click()
    await page.getByText('Aplicar al equipo').click()
    await page.getByText('Restaurar', { exact: true }).click()
    await page.getByText('Aplicar al equipo').click()
    await page.getByRole('button', { name: /^Lite/ }).click()
    await page.getByText('Guardar como…').click()
    await page.getByLabel('Nombre del perfil').fill('Equipo sandbox')
    await page.getByText('Guardar perfil').click()
    await expect(page.getByRole('heading', { name: 'Equipo sandbox' })).toBeVisible()
    await page.getByText('Revisar y aplicar').click()
    await page.getByText('Aplicar al equipo').click()
    await page.getByText('Restaurar', { exact: true }).click()
    await page.getByText('Aplicar al equipo').click()
    await expect(plus).toContainText('Activo')
    await page.reload()
    await expect(page.getByRole('button', { name: /Equipo sandbox/ })).toBeVisible()
    await page.screenshot({ path: 'test-results/web-sandbox.png' })
    await page.getByRole('button', { name: 'English' }).click()
    await expect(page.getByText('Sandbox · Temporary')).toBeVisible()
    await expect(page.getByRole('button', { name: /Equipo sandbox/ })).toBeVisible()
    const editor = page.getByLabel('Kael reasoning')
    await editor.selectOption('low')
    await page.getByRole('button', { name: 'Dark' }).click()
    const button = (name: string) => page.getByRole('button', { name, exact: true })
    await button('Codex').click()
    await expect(page.getByText('Inherited')).toHaveCount(2)
    await expect(page.getByText('gpt-6-luna')).toHaveCount(5)
    await expect(page.getByText('Equipo sandbox')).toHaveCount(0)
    await expect(button('Dark')).toHaveAttribute('aria-pressed', 'true')
    await expect(page.locator('.card')).toHaveCSS('background-color', 'rgb(28, 31, 35)')
    await page.screenshot({ path: 'test-results/codex-dark.png' })
    await button('Review changes').click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toContainText('.codex/agents/atlas.toml')
    await button('Cancel').click()
    await expect(dialog).not.toBeVisible()
    await button('Español').click()
    await button('Claro').click()
    await expect(page.getByText('Heredado')).toHaveCount(2)
    await expect(page.locator('.card')).toHaveCSS('background-color', 'rgb(255, 255, 255)')
    await page.route('**/api', route => route.fulfill({ status: 422, json: { error: 'private-test' } }), { times: 1 })
    await button('Revisar cambios').click()
    await expect(page.getByRole('alert')).toContainText('No se pudo verificar')
    await expect(page.getByRole('alert')).not.toContainText('private-test')
    await button('Reintentar').click()
    await button('Revisar cambios').click()
    await dialog.getByRole('button', { name: 'Instalar perfil' }).click()
    await expect(page.getByText(/Archivos instalados/)).toBeVisible()
    await page.screenshot({ path: 'test-results/codex-light.png' })
    await button('OpenCode').click()
    await expect(page.getByLabel('Kael razonamiento')).toHaveValue('low')
    await expect(page.getByRole('button', { name: /Equipo sandbox/ })).toBeVisible()
    await button('Codex').click()
    await button('Quitar perfil').click()
    await dialog.getByRole('button', { name: 'Quitar perfil' }).click()
    await expect(page.getByText('Sin instalar')).toBeVisible()
    await button('English').click()
    page.once('dialog', dialog => dialog.accept())
    await page.getByText('End web session').click()
    await expect(page.getByText(/Session ended/)).toBeVisible()
    expect((await exit)[0]).toBe(0)
  } finally {
    if (server.exitCode === null) server.kill()
  }
})
