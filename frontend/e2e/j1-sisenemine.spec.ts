import { expect, test } from '@playwright/test';

// J1 Tootja sisenemine (TK 5.1.1): päris GUI, nginx ja Ruuter, ilma konfiguratsiooni muutmata.
async function login(page: import('@playwright/test').Page) {
  await page.goto('/');
  await page.evaluate(() => sessionStorage.clear());
  await page.reload();
  await page.getByRole('button', { name: 'Logi sisse' }).click();
  await page.getByRole('button', { name: 'Jätka', exact: true }).click();
  await expect(page.getByText('Sisse logitud: Mari Maasikas')).toBeVisible();
  await page.getByRole('button', { name: 'Jätka ettevõtte valikuga' }).click();
}

async function pickCompany(page: import('@playwright/test').Page, code: string) {
  await page.getByLabel('Registrikood').fill(code);
  await page.getByRole('button', { name: 'Otsi äriregistrist' }).click();
}

test('kohustus on: login, ettevõte, küsimustik ja otsus suunavad registreerimisele', async ({ page }) => {
  await login(page);
  await pickCompany(page, '12345678');
  await expect(page.getByText('Näidis Akud OÜ, EMTAK 27201')).toBeVisible();
  await page.getByRole('button', { name: 'Jätka küsimustikuga' }).click();
  await expect(page.getByText(/Otsustuspuu versioon/)).toBeVisible();
  await page.getByRole('button', { name: 'Saada vastused' }).click();
  await expect(page.getByText('Teil on tootjavastutuse kohustus.')).toBeVisible();
  await page.getByRole('button', { name: 'Jätka registreerimisega' }).click();
  await expect(page.getByText(/lisanduvad etapis 5/)).toBeVisible();
});

test('kohustus puudub: turule ei lasta akusid', async ({ page }) => {
  await login(page);
  await pickCompany(page, '12345678');
  await page.getByRole('button', { name: 'Jätka küsimustikuga' }).click();
  await page.getByRole('radio', { name: 'Ei' }).first().check({ force: true });
  await page.getByRole('button', { name: 'Saada vastused' }).click();
  await expect(page.getByText('Tootjavastutuse kohustus puudub.')).toBeVisible();
});

test('ebaõnnestumine: tundmatu ettevõte (404) ja olemasolev registreering (409)', async ({ page }) => {
  await login(page);
  await pickCompany(page, '00000000');
  await expect(page.getByRole('alert')).toHaveText('Sellist ettevõtet äriregistris ei leitud.');
  await pickCompany(page, '87654321');
  await page.getByRole('button', { name: 'Jätka küsimustikuga' }).click();
  await expect(page.getByText('Olemasolev registreering: REG-0007')).toBeVisible();
});

test('ebaõnnestumine: TARA tõrge ja tühistamine', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('button', { name: 'Simuleeri TARA tõrget' }).click();
  await expect(page.getByRole('alert')).toContainText('TARA mock ei vasta');
  await page.getByRole('button', { name: 'Logi sisse' }).click();
  await page.getByRole('button', { name: 'Tühista' }).click();
  await expect(page.getByRole('alert')).toHaveText('Sisselogimine katkestati.');
});

test('jama-sisend: tarnija kood puudub, kui ostetakse Eesti tarnijalt', async ({ page }) => {
  await login(page);
  await pickCompany(page, '12345678');
  await page.getByRole('button', { name: 'Jätka küsimustikuga' }).click();
  await page.getByRole('radio', { name: 'Jah' }).nth(1).check({ force: true });
  await page.getByRole('button', { name: 'Saada vastused' }).click();
  await expect(page.getByRole('alert')).toHaveText('Eesti tarnija registrikood on kohustuslik.');
});
