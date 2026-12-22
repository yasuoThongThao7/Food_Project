import { defineConfig, devices } from '@playwright/test';
import path from 'node:path';

const apiPort = Number(process.env.E2E_API_PORT ?? 8000);
const databasePath = process.env.E2E_DATABASE_PATH
  ?? path.resolve('Backend/server/e2e_food_guide.db');
const databaseUrl = `sqlite:///${databasePath.replace(/\\/g, '/')}`;

export default defineConfig({
  testDir: './e2e',
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  use: {
    baseURL: 'http://127.0.0.1:4173',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
  globalSetup: './e2e/globalSetup.ts',
  webServer: [
    {
      command: `..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port ${apiPort}`,
      cwd: './Backend/server',
      port: apiPort,
      reuseExistingServer: false,
      env: {
        DATABASE_URL: databaseUrl,
        MOCK_AI: 'true',
        CORS_ORIGINS: 'http://127.0.0.1:4173,http://127.0.0.1:5173',
      },
    },
    {
      command: 'npm run preview -- --host 127.0.0.1 --port 4173',
      cwd: './client',
      port: 4173,
      reuseExistingServer: false,
    },
  ],
});
