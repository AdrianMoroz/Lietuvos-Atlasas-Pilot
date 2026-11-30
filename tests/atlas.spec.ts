import { test, expect } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import type { Page } from '@playwright/test';

async function exported(page: Page, format: string) {
  const wait = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Atsisiųsti ' + format }).click();
  const file = await wait;
  return readFile((await file.path())!, 'utf8');
}

test('pilot selection, monthly calculation and both filtered exports agree', async ({page}) => {
  await page.goto('/stebesena.html');
  await expect(page.getByRole('status')).toContainText('78 iš 83');
  await page.getByLabel('Mėginių imtis').selectOption('visi');
  await expect(page.getByRole('status')).toContainText('83 iš 83');
  await page.getByLabel('Mėginių imtis').selectOption('pilotas');
  await page.getByLabel('Matavimo metai').selectOption('2021');
  await page.getByRole('combobox', {name: 'Sezonas', exact: true}).selectOption('vasara');
  await expect(page.getByRole('status')).toContainText('4 iš 83');
  await expect(page).toHaveURL(/metai=2021/);
  await page.reload();
  const rows = JSON.parse(await exported(page, 'JSON'));
  expect(rows).toHaveLength(4);
  expect(rows.every((r: {station_id: string; year: number; is_demo: boolean}) => r.station_id === 'LTK10' && r.year === 2021 && !r.is_demo)).toBe(true);
  const csv = await exported(page, 'CSV');
  expect(csv.trim().split('\r\n')).toHaveLength(5);
  expect(csv).toContain('"HELCOM, 1988, 16-23 p. (Spektrometrinis)"');
  expect(csv).toContain(rows[0].observation_id);
  const summer = page.locator('#vasaros');
  await expect(summer).toContainText('67,4');
  await expect(summer).toContainText('64,26');
  await expect(summer).toContainText('+4,9 %');
  await page.getByLabel('Peržiūrėti vasarą').selectOption('2022');
  await expect(summer.getByRole('row', {name: /Liepa/})).toHaveText('Liepa0—');
  await expect(summer).toContainText('Vasaros vidurkio nėra');
  await page.getByLabel('Peržiūrėti vasarą').selectOption('2024');
  await expect(summer).toContainText('ISO 10260:1992');
  await expect(summer).toContainText('su atskaitos laikotarpiu nelyginama');
  await summer.getByRole('link', { name: 'Peržiūrėti šios vasaros mėginius' }).click();
  await expect(page.getByLabel('Matavimo metai')).toHaveValue('2024');
  await expect(page.getByLabel('Tyrimo metodas')).toHaveValue('iso_10260_1992_spectrometric');
  await page.getByLabel('Matavimo metai').selectOption('2021');
  await page.reload();
  await expect(page.getByLabel('Peržiūrėti vasarą')).toHaveValue('2024');
});

test('keyboard station selection, missing year, method filter and sample inspection', async ({page}) => {
  await page.goto('/stebesena.html?station=LT7&metai=2023');
  await expect(page.getByRole('status')).toContainText('0 iš');
  await expect(page.getByRole('button', {name: 'Atsisiųsti CSV'})).toBeDisabled();
  await page.getByRole('button', {name: 'Atkurti stoties filtrus'}).click();
  await page.getByRole('button', {name: 'Pasirinkti stotį LTK10', exact: true}).press('Enter');
  await expect(page.getByLabel('Matavimų stotis')).toHaveValue('LTK10');
  await page.getByLabel('Tyrimo metodas').selectOption('iso_10260_1992_spectrometric');
  await page.getByText(/Visi atrinkti mėginiai/).click();
  const first = page.locator('.aaa-rows tbody button').first();
  const date = await first.innerText();
  await first.click();
  await expect(page.locator('.aaa-specimen h3')).toContainText(date);
  await page.getByText('Šaltinio įrašas ir versija').click();
  await expect(page.locator('.aaa-specimen a')).toHaveAttribute('href', /ChlorofilasA\/[0-9a-f-]+$/);
});

test('station download failure is recoverable without showing another station’s rows', async ({page}) => {
  await page.goto('/stebesena.html');
  await expect(page.getByRole('status')).toContainText('78 iš');
  const file = '**/stations/LT46.json';
  await page.route(file, route => route.abort());
  await page.getByLabel('Matavimų stotis').selectOption('LT46');
  await expect(page.getByRole('status')).toContainText('Nepavyko');
  await expect(page.getByRole('button', {name: 'Atsisiųsti CSV'})).toHaveCount(0);
  await page.unroute(file);
  await page.getByRole('button', {name: 'Bandyti dar kartą'}).click();
  await expect(page.getByRole('status')).toContainText('stotyje LT46');
});

test('legacy links preserve charts, comparison, periods and exports', async ({page}) => {
  await page.goto('/stebesena.html?stotis=B&rodiklis=temperature&laikotarpis=recent&palyginti=C');
  await expect(page.getByLabel('Palyginti su')).toHaveValue('C');
  await page.getByText('Rodyti reikšmių lentelę').click();
  await expect(page.locator('tbody tr')).toHaveCount(3);
  const rows = JSON.parse(await exported(page, 'JSON'));
  expect(rows).toHaveLength(6);
  expect(rows.every((r: {is_demo: boolean}) => r.is_demo)).toBe(true);
  await page.getByRole('link', {name: 'Atverti AAA chlorofilo a matavimus'}).click();
  await expect(page.getByLabel('Matavimų stotis')).toHaveValue('LTK10');
});

test('place chapters lead to local records and all pilot pages remain usable on mobile', async ({page}) => {
  await page.setViewportSize({width: 375, height: 812});
  const errors: string[] = [];
  page.on('pageerror', e => errors.push(e.message));
  for (const [url, code] of [['kursiu-marios', 'LTK10'], ['lietuvos-priekrante', 'LT7'], ['baltijos-jura', 'LT46']]) {
    await page.goto('/' + url + '.html');
    await page.getByRole('link', {name: 'Atverti vietovės matavimus'}).click();
    await expect(page.getByLabel('Matavimų stotis')).toHaveValue(code);
    await expect(page.getByRole('status')).toContainText('stotyje ' + code);
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(375);
  }
  for (const path of ['/', '/duomenys.html', '/apie-pilota.html', '/dizaino-kalba.html']) {
    await page.goto(path);
    await expect(page.getByRole('heading', {level: 1})).toBeVisible();
  }
  expect(errors).toEqual([]);
});
