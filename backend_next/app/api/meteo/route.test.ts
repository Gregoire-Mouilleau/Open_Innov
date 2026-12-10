import { describe, it, expect, vi, afterEach } from 'vitest'
import { GET } from './route'
import { signAccessToken } from '@/lib/auth/token'

async function authedReq(url: string): Promise<Request> {
  const token = await signAccessToken({ sub: '1', email: 'a@b.fr', isAdmin: true, role: 'gerant' })
  return new Request(url, { headers: { Authorization: `Bearer ${token}` } })
}

describe('GET /api/meteo', () => {
  afterEach(() => vi.restoreAllMocks())

  it('renvoie 401 sans token', async () => {
    const res = await GET(new Request('http://x/api/meteo?lat=1&lng=2'))
    expect(res.status).toBe(401)
  })

  it('renvoie 400 si lat/lng manquants', async () => {
    const res = await GET(await authedReq('http://x/api/meteo'))
    expect(res.status).toBe(400)
  })

  it('renvoie 200 et les données quand open-meteo répond', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify({ ok: true }), { status: 200 })))
    const res = await GET(await authedReq('http://x/api/meteo?lat=1&lng=2'))
    expect(res.status).toBe(200)
    const body = await res.json()
    expect(body.mode).toBe('daily')
    expect(body.data).toEqual({ ok: true })
  })

  it('renvoie 502 si open-meteo échoue (mode hourly)', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => new Response('boom', { status: 500 })))
    const res = await GET(await authedReq('http://x/api/meteo?lat=1&lng=2&mode=hourly'))
    expect(res.status).toBe(502)
  })
})
