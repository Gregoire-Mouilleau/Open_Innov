import { NextResponse } from 'next/server'
import pool from '@/lib/db/postgres'
import { requireAuth, isAuthError } from '@/lib/auth/verify'

/**
 * GET /api/assistant?parcelle_id=3&question=... — explication en langage simple
 * de l'état d'une parcelle (mesures, conseil d'irrigation, alertes), par le service IA.
 */
export async function GET(request: Request) {
  const auth = await requireAuth(request)
  if (isAuthError(auth)) return auth

  const { searchParams } = new URL(request.url)
  const parcelleId = Number(searchParams.get('parcelle_id'))
  const question = (searchParams.get('question') ?? '').slice(0, 500)
  if (!parcelleId) {
    return NextResponse.json({ error: 'parcelle_id requis' }, { status: 400 })
  }

  const owns = await pool.query(
    `SELECT 1 FROM parcelle p JOIN farm f ON f.id = p.farm_id
     JOIN users u ON u.company_id = f.company_id
     WHERE p.id = $1 AND u.id = $2`,
    [parcelleId, Number(auth.sub)]
  )
  if (owns.rowCount === 0) {
    return NextResponse.json({ error: 'parcelle introuvable' }, { status: 404 })
  }

  const base = process.env.AI_SERVICE_URL ?? 'http://localhost:8000'
  const url = new URL(`${base}/assistant/${parcelleId}`)
  if (question) url.searchParams.set('question', question)
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(45_000) })
    const data = await res.json()
    if (!res.ok) return NextResponse.json(data, { status: res.status })
    return NextResponse.json({ reponse: data.reponse, source: data.source, modele: data.modele }, { status: 200 })
  } catch {
    return NextResponse.json({ error: 'service IA injoignable' }, { status: 503 })
  }
}
