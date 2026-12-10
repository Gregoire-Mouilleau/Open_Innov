import { describe, it, expect } from 'vitest'
import { hashPassword, comparePassword } from './password'

describe('password', () => {
  it('produit un hash différent du mot de passe en clair', async () => {
    const hash = await hashPassword('s3cret')
    expect(hash).not.toBe('s3cret')
    expect(hash.length).toBeGreaterThan(0)
  })

  it('comparePassword renvoie true pour le bon mot de passe', async () => {
    const hash = await hashPassword('s3cret')
    expect(await comparePassword('s3cret', hash)).toBe(true)
  })

  it('comparePassword renvoie false pour un mauvais mot de passe', async () => {
    const hash = await hashPassword('s3cret')
    expect(await comparePassword('wrong', hash)).toBe(false)
  })
})
