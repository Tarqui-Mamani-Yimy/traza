import { expect, Page, test } from '@playwright/test';

/**
 * CU-040 (clone detection) and CU-041 (return anti-fraud) through the web UI.
 * Relies on the demo rows created by `python seed_antifraud_demo.py` (run it before each run:
 * these tests resolve reviews and create returns).
 */
/** API base as the browser sees it: '/api/v1' behind CloudFront, :8000 with `ng serve`. */
const API_URL = process.env['E2E_API_URL'] ?? 'http://localhost:8000/api/v1';
const LOGIN = { tenant: 'demo', email: 'admin@trazabilidad.com', password: 'Admin123!' };
const CLONE_SERIAL = 'DEMO-AF-CLON-01';
const SALE_VERIFY = { invoice: 'F-DEMO-0001', serial: 'DEMO-AF-VTA-01', imei: '359900000000051' };
const SALE_BLOCKED = { invoice: 'F-DEMO-0003', serial: 'DEMO-AF-VTA-03' };

test.describe.configure({ mode: 'serial' });

let page: Page;

/** Protected routes are opened from the menu: a direct URL load is redirected to /dashboard. */
async function openFromMenu(label: string, path: string): Promise<void> {
  if (!page.url().endsWith('/dashboard')) {
    await page.goto('/dashboard');
  }
  await page.locator('a', { hasText: label }).first().click();
  await expect(page).toHaveURL(new RegExp(`${path}$`));
}

/** Sale id from the search result title "Venta V-000123 · Factura F-...". */
async function saleIdOnScreen(): Promise<string> {
  const title = await page.getByText(/^Venta V-\d{6}/).first().innerText();
  return String(Number(/V-(\d{6})/.exec(title)![1]));
}

async function saleIdByInvoice(invoice: string): Promise<string> {
  await openFromMenu('Postventa (CU-029/030/031)', '/post-sales');
  await page.getByRole('button', { name: /Verificación antifraude/ }).click();
  await page.getByPlaceholder('V-000123 o N° de factura').fill(invoice);
  await page.getByRole('button', { name: 'Buscar venta' }).click();
  await expect(page.getByText(`Factura ${invoice}`)).toBeVisible();
  return saleIdOnScreen();
}

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage();
  await page.goto('/login');
  await page.locator('input[formControlName="tenant_slug"]').fill(LOGIN.tenant);
  await page.locator('input[formControlName="email"]').fill(LOGIN.email);
  await page.locator('input[formControlName="password"]').fill(LOGIN.password);
  await page.locator('button[type="submit"]').click();
  await expect(page).not.toHaveURL(/login/);
});

test.afterAll(async () => {
  await page.close();
});

test.describe('CU-040 clone detection', () => {
  test('pending review shows alert, suspicious unit and matches', async () => {
    await openFromMenu('Clonación (CU-040)', '/clone-detection');
    const row = page.locator('tr', { hasText: CLONE_SERIAL });
    await expect(row).toBeVisible();
    await row.getByRole('button', { name: 'Ver detalle' }).click();
    const modal = page.locator('.modal-card, [class*=modal]').filter({ hasText: 'Registrar resultado' }).first();
    await expect(modal).toContainText('Posible clonación');
    await expect(modal).toContainText(CLONE_SERIAL);
    await expect(modal).toContainText('Coincidencias');
    await expect(modal).toContainText('Registros Blockchain');
  });

  test('observation shorter than 3 characters is rejected', async () => {
    await page.locator('textarea').fill('x');
    await page.getByRole('button', { name: 'Guardar resultado' }).click();
    await expect(page.getByRole('button', { name: 'Guardar resultado' })).toBeVisible();
  });

  test('admin resolves the review as descartado', async () => {
    await page.locator('select').filter({ has: page.locator('option[value="descartado"]') }).last().selectOption('descartado');
    await page.locator('textarea').fill('Verificado físicamente: equipo legítimo (E2E)');
    await page.getByRole('button', { name: 'Guardar resultado' }).click();
    await expect(page.locator('.alert-success')).toContainText(/registrado/i);
  });

  test('inventory scan does not reopen the resolved review', async () => {
    await page.getByRole('button', { name: /Escanear inventario/ }).click();
    await expect(page.locator('.alert-success', { hasText: 'Inventario analizado' })).toBeVisible({ timeout: 30_000 });
    await page.locator('select').first().selectOption({ label: 'Pendiente' });
    await expect(page.locator('tr', { hasText: CLONE_SERIAL })).toHaveCount(0);
  });

  test('alerts page labels clone alerts', async () => {
    await openFromMenu('Alertas (CU-024)', '/alerts');
    await expect(page.locator('td', { hasText: 'Posible clonación' }).first()).toBeVisible();
  });
});

test.describe('CU-041 return anti-fraud verification', () => {
  test('sale found by invoice number lists the sold device', async () => {
    await saleIdByInvoice(SALE_VERIFY.invoice);
    await expect(page.getByText(SALE_VERIFY.serial)).toBeVisible();
  });

  test('mismatched serial blocks approval and raises an alert', async () => {
    await page.getByRole('button', { name: 'Verificar' }).first().click();
    await page.locator('input[name="verifSerie"]').fill('FAKE-CLONE-0001');
    await page.locator('input[name="verifImei"]').fill(SALE_VERIFY.imei);
    await page.locator('input[name="verifImei"]').press('Enter');
    await expect(page.getByText(/No coincide: aprobación bloqueada, alerta generada/)).toBeVisible();
  });

  test('matching serial and IMEI (any case, spaces) allow continuing', async () => {
    await page.locator('input[name="verifSerie"]').fill(SALE_VERIFY.serial.toLowerCase());
    await page.locator('input[name="verifImei"]').fill('359 9000 0000 0051');
    await page.locator('input[name="verifImei"]').press('Enter');
    await expect(page.getByText(/Coincide: puede continuar con la devolución/)).toBeVisible();
  });

  test('verified return is created prefilled and can be approved', async () => {
    const saleId = await saleIdOnScreen();
    await page.getByRole('button', { name: 'Continuar con la devolución' }).click();
    const form = page.locator('.modal-card', { hasText: 'Solicitar Devolución (CU-029)' });
    await expect(form.locator('input[type="number"]').first()).toHaveValue(saleId);
    await form.locator('label', { hasText: 'Descripción' }).locator('input').fill('Devolución E2E verificada');
    await form.getByRole('button', { name: 'Guardar' }).click();

    const card = page.locator('.card', { hasText: `Venta #${saleId}` }).first();
    await expect(card).toBeVisible();
    await card.locator('select').selectOption('aprobada');
    await expect(card.locator('.badge')).toHaveText('aprobada');
    await expect(page.locator('.alert-error')).toHaveCount(0);
    await expect(card.locator('select')).toHaveValue('');
  });

  test('unverified return cannot be approved (409)', async () => {
    const saleId = await saleIdByInvoice(SALE_BLOCKED.invoice);
    await expect(page.getByText(SALE_BLOCKED.serial)).toBeVisible();
    // The UI lists serials, not unit ids: read the id with the session token.
    const unitId = await page.evaluate(async ({ api, invoice }) => {
      const res = await fetch(`${api}/return-verification/sales?q=${encodeURIComponent(invoice)}`, {
        headers: { Authorization: `Bearer ${localStorage.getItem('access_token')}` },
      });
      return (await res.json()).unidades[0].idunidad as number;
    }, { api: API_URL, invoice: SALE_BLOCKED.invoice });
    expect(unitId, 'unit id of the blocked sale').toBeTruthy();

    await page.getByRole('button', { name: /Devoluciones \(CU-029\/030\)/ }).click();
    await page.getByRole('button', { name: '+ Nuevo registro' }).click();
    const form = page.locator('.modal-card', { hasText: 'Solicitar Devolución (CU-029)' });
    await form.locator('input[type="number"]').first().fill(saleId);
    await form.locator('label', { hasText: 'Descripción' }).locator('input').fill('Devolución E2E sin verificar');
    await form.locator('label', { hasText: 'IDs de unidades' }).locator('input').fill(String(unitId));
    await form.getByRole('button', { name: 'Guardar' }).click();

    const card = page.locator('.card', { hasText: `Venta #${saleId}` }).first();
    await expect(card).toBeVisible();
    await card.locator('select').selectOption('aprobada');
    await expect(page.locator('.alert-error')).toContainText('Aprobación bloqueada');
    await expect(card.locator('.badge')).toHaveText('solicitada');
    await expect(card.locator('select')).toHaveValue('');
  });
});
