import { describe, it, expect } from 'vitest'
import {
  signAccessToken,
  signRefreshToken,
  verifyAccessToken,
  verifyRefreshToken,
} from './token'

const payload = { sub: '42', email: 'a@b.fr', isAdmin: true, role: 'gerant' }

describe('token', () => {
  it('signe puis vérifie un access token (aller-retour)', async () => {
    const token = await signAccessToken(payload)
    const decoded = await verifyAccessToken(token)
    expect(decoded.sub).toBe('42')
    expect(decoded.email).toBe('a@b.fr')
    expect(decoded.isAdmin).toBe(true)
    expect(decoded.role).toBe('gerant')
  })

  it('signe puis vérifie un refresh token', async () => {
    const token = await signRefreshToken({ sub: '42' })
    const decoded = await verifyRefreshToken(token)
    expect(decoded.sub).toBe('42')
  })

  it('rejette un access token vérifié avec le secret de refresh', async () => {
    const token = await signAccessToken(payload)
    await expect(verifyRefreshToken(token)).rejects.toThrow()
  })

  it('rejette un token altéré', async () => {
    const token = await signAccessToken(payload)
    await expect(verifyAccessToken(token + 'tampered')).rejects.toThrow()
  })
})
