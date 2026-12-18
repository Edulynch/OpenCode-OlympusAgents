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
    await page.getByRole('button', { name: /Balanced/ }).click()
    await page.getByText('Guardar como…').click()
    await page.getByLabel('Nombre del perfil').fill('Equipo sandbox')
    await page.getByText('Guardar perfil').click()
    await expect(page.getByRole('heading', { name: 'Equipo sandbox' })).toBeVisible()
    await page.getByText('Revisar y aplicar').click()
    await page.getByText('Aplicar al equipo').click()
    await page.getByText('Restaurar', { exact: true }).click()
    await page.getByText('Aplicar al equipo').click()
    await expect(page.getByRole('button', { name: /Token Efficient/ })).toContainText('Activo')
    await page.reload()
    await expect(page.getByRole('button', { name: /Equipo sandbox/ })).toBeVisible()
    await page.screenshot({ path: 'test-results/web-sandbox.png' })
    await page.getByRole('button', { name: 'English' }).click()
    await expect(page.getByText('Sandbox · Temporary')).toBeVisible()
    await expect(page.getByRole('button', { name: /Equipo sandbox/ })).toBeVisible()
    await page.getByText('End web session').click()
    await expect(page.getByText(/Session ended/)).toBeVisible()
    expect((await exit)[0]).toBe(0)
  } finally {
    if (server.exitCode === null) server.kill()
  }
})
