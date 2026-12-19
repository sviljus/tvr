import { defineConfig } from '@playwright/test';

// Peata režiim on vaikimisi; `make pw-watch` lisab viite muutujaga PW_SLOWMO (docs/harness/10 §7).
const slowMo = Number(process.env.PW_SLOWMO ?? 0);

export default defineConfig({
  testDir: './e2e',
  retries: 0,
  use: {
    baseURL: process.env.E2E_BASE_URL ?? 'http://localhost:8080',
    launchOptions: { slowMo },
    trace: 'retain-on-failure',
    video: 'retain-on-failure',
  },
});
