import { defineConfig } from 'vitest/config'
import { fileURLToPath } from 'node:url'

export default defineConfig({
  resolve: {
    // Reproduit l'alias "@/*" du tsconfig pour les imports dans les tests.
    alias: { '@': fileURLToPath(new URL('.', import.meta.url)) },
  },
  test: {
    environment: 'node',
    include: ['{lib,app}/**/*.test.ts'],
    // Secrets/URL factices : certains modules les lisent à l'import.
    env: {
      JWT_SECRET: 'test-access-secret',
      JWT_REFRESH_SECRET: 'test-refresh-secret',
      OPEN_METEO_BASE_URL: 'https://example.test/v1',
    },
    coverage: {
      provider: 'v8',
      reporter: ['text', 'lcov'],
      reportsDirectory: 'coverage',
      // Couche métier + routes API réellement sous test (les autres routes
      // restent comptées à 0 % par le capteur SonarQube : gap tracé, non masqué).
      include: ['lib/**/*.ts', 'app/api/meteo/**/*.ts'],
      exclude: ['**/*.test.ts'],
    },
  },
})
