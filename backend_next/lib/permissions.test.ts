import { describe, it, expect } from 'vitest'
import {
  PERMISSIONS,
  ALL_PERMISSIONS,
  DEFAULT_ROLES,
  hasPermission,
} from './permissions'

describe('permissions (constantes)', () => {
  it('ALL_PERMISSIONS contient chaque permission déclarée', () => {
    expect(ALL_PERMISSIONS).toHaveLength(6)
    expect(ALL_PERMISSIONS).toContain('manage_farms')
    expect(ALL_PERMISSIONS).toContain(PERMISSIONS.MANAGE_ROLES)
  })

  it('le Gérant a toutes les permissions, l\'Agriculteur seulement view_reports', () => {
    const gerant = DEFAULT_ROLES.find((r) => r.base_role === 'gerant')!
    const farmer = DEFAULT_ROLES.find((r) => r.base_role === 'farmer')!
    expect(gerant.permissions).toEqual(ALL_PERMISSIONS)
    expect(farmer.permissions).toEqual(['view_reports'])
  })
})

describe('hasPermission', () => {
  // Faux pool pg : on injecte le résultat de COUNT(*) sans vraie base.
  const fakePool = (count: string) =>
    ({ query: async () => ({ rows: [{ count }] }) }) as unknown as import('pg').Pool

  it('renvoie true quand le rôle accorde la permission (count > 0)', async () => {
    expect(await hasPermission(fakePool('1'), 1, 'manage_farms')).toBe(true)
  })

  it('renvoie false quand le count est à zéro', async () => {
    expect(await hasPermission(fakePool('0'), 1, 'manage_farms')).toBe(false)
  })
})
