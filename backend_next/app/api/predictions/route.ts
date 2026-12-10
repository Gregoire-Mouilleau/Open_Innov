import { NextResponse } from 'next/server'
import pool from '@/lib/db/postgres'
import { requireAuth, isAuthError } from '@/lib/auth/verify'

/**
 * GET /api/predictions — prédictions du service IA pour les parcelles du user.
 *
 * Query :
 *   parcelle_id  filtre sur une parcelle
 *   type         'irrigation' (défaut : tous)
 *   historique   'true' → toutes les prédictions (sinon : la plus récente par parcelle)
 *   limit        max 200 (défaut 50)
 */
export async function GET(request: Request) {
  const auth = await requireAuth(request)
  if (isAuthError(auth)) return auth

  const { searchParams } = new URL(request.url)
  const limit      = Math.min(parseInt(searchParams.get('limit') ?? '50'), 200)
  const parcelleId = searchParams.get('parcelle_id')
  const type       = searchParams.get('type')
  const historique = searchParams.get('historique') === 'true'

  const userRes = await pool.query<{ company_id: number | null }>(
    'SELECT company_id FROM users WHERE id = $1', [Number(auth.sub)]
  )
  const companyId = userRes.rows[0]?.company_id

  const conds: string[] = ['f.company_id = $1']
  const params: (number | string)[] = [companyId ?? -1]
  let i = 2
  if (parcelleId) { conds.push(`pr.parcelle_id = $${i++}`); params.push(Number(parcelleId)) }
  if (type)       { conds.push(`pr.type = $${i++}`); params.push(type) }
  params.push(limit)

  const select = `
    SELECT ${historique ? '' : 'DISTINCT ON (pr.parcelle_id, pr.type)'}
           pr.id, pr.parcelle_id, pr.modele, pr.type, pr.horizon_h,
           pr.valeur_actuelle::float AS valeur_actuelle,
           pr.valeur_predite::float  AS valeur_predite,
           pr.marge_erreur::float    AS marge_erreur,
           pr.action, pr.recommandation, pr.details, pr.created_at,
           p.nom AS parcelle_nom, p.culture_type, f.nom AS ferme_nom
    FROM prediction_ia pr
    JOIN parcelle p ON p.id = pr.parcelle_id
    JOIN farm f     ON f.id = p.farm_id
    WHERE ${conds.join(' AND ')}
    ORDER BY ${historique ? 'pr.created_at DESC' : 'pr.parcelle_id, pr.type, pr.created_at DESC'}
    LIMIT $${i}`

  try {
    const result = await pool.query(select, params)
    return NextResponse.json({ predictions: result.rows }, { status: 200 })
  } catch (err) {
    // table absente tant que le service IA n'a jamais démarré
    if ((err as { code?: string }).code === '42P01') {
      return NextResponse.json({ predictions: [] }, { status: 200 })
    }
    throw err
  }
}

/**
 * POST /api/predictions — relance immédiatement le service IA
 * (irrigation + détection d'anomalies). Réservé aux admins.
 */
export async function POST(request: Request) {
  const auth = await requireAuth(request)
  if (isAuthError(auth)) return auth
  if (!auth.isAdmin) {
    return NextResponse.json({ error: 'réservé aux administrateurs' }, { status: 403 })
  }

  const base = process.env.AI_SERVICE_URL ?? 'http://localhost:8000'
  try {
    const res = await fetch(`${base}/run`, { method: 'POST', signal: AbortSignal.timeout(120_000) })
    if (!res.ok) {
      return NextResponse.json({ error: `service IA : HTTP ${res.status}` }, { status: 502 })
    }
    const data = await res.json()
    return NextResponse.json({ irrigation: data.irrigation, anomalies: data.anomalies }, { status: 200 })
  } catch {
    return NextResponse.json({ error: 'service IA injoignable' }, { status: 503 })
  }
}
