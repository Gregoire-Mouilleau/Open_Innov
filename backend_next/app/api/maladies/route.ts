import { NextResponse } from 'next/server'
import pool from '@/lib/db/postgres'
import { requireAuth, isAuthError } from '@/lib/auth/verify'

/**
 * POST /api/maladies — diagnostic d'une photo de feuille par le service IA.
 * Corps : multipart/form-data avec `photo` (image) et `parcelle_id` (optionnel).
 * Si la feuille est malade et qu'une parcelle est donnée, une alerte 'maladie' est créée.
 */
export async function POST(request: Request) {
  const auth = await requireAuth(request)
  if (isAuthError(auth)) return auth

  const form = await request.formData()
  const photo = form.get('photo')
  if (!(photo instanceof Blob) || photo.size === 0) {
    return NextResponse.json({ error: 'champ photo manquant' }, { status: 400 })
  }
  if (photo.size > 10 * 1024 * 1024) {
    return NextResponse.json({ error: 'photo trop lourde (10 Mo max)' }, { status: 413 })
  }

  const parcelleId = form.get('parcelle_id')
  const out = new FormData()
  out.append('photo', photo, 'photo.jpg')

  if (parcelleId) {
    // la parcelle doit appartenir à la company du user
    const owns = await pool.query(
      `SELECT 1 FROM parcelle p JOIN farm f ON f.id = p.farm_id
       JOIN users u ON u.company_id = f.company_id
       WHERE p.id = $1 AND u.id = $2`,
      [Number(parcelleId), Number(auth.sub)]
    )
    if (owns.rowCount === 0) {
      return NextResponse.json({ error: 'parcelle introuvable' }, { status: 404 })
    }
    out.append('parcelle_id', String(Number(parcelleId)))
  }

  const base = process.env.AI_SERVICE_URL ?? 'http://localhost:8000'
  try {
    const res = await fetch(`${base}/maladie`, { method: 'POST', body: out, signal: AbortSignal.timeout(60_000) })
    const data = await res.json()
    return NextResponse.json(data, { status: res.ok ? 200 : res.status })
  } catch {
    return NextResponse.json({ error: 'service IA injoignable' }, { status: 503 })
  }
}
