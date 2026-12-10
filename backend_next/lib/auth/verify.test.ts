import { describe, it, expect } from 'vitest'
import { NextResponse } from 'next/server'
import { requireAuth, isAuthError } from './verify'
import { signAccessToken } from './token'

describe('requireAuth', () => {
  it('renvoie 401 si le header Authorization est absent', async () => {
    const res = await requireAuth(new Request('http://x'))
    expect(isAuthError(res)).toBe(true)
    expect((res as NextResponse).status).toBe(401)
  })

  it('renvoie 401 si le token est invalide', async () => {
    const req = new Request('http://x', { headers: { Authorization: 'Bearer not-a-token' } })
    const res = await requireAuth(req)
    expect(isAuthError(res)).toBe(true)
    expect((res as NextResponse).status).toBe(401)
  })

  it('renvoie le payload si le token est valide', async () => {
    const token = await signAccessToken({ sub: '7', email: 'u@b.fr', isAdmin: false, role: 'farmer' })
    const req = new Request('http://x', { headers: { Authorization: `Bearer ${token}` } })
    const res = await requireAuth(req)
    expect(isAuthError(res)).toBe(false)
    expect((res as { sub: string }).sub).toBe('7')
  })
})

describe('isAuthError', () => {
  it('true pour une NextResponse, false pour un payload', () => {
    expect(isAuthError(NextResponse.json({}))).toBe(true)
    expect(isAuthError({ sub: '1' })).toBe(false)
  })
})
