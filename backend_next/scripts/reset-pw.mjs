import bcrypt from 'bcryptjs';
import pg from 'pg';
import { fileURLToPath } from 'node:url';
import { dirname, resolve } from 'node:path';
import dotenv from 'dotenv';

dotenv.config({ path: resolve(dirname(fileURLToPath(import.meta.url)), '../.env') });

const hash = await bcrypt.hash('password', 12);
const client = new pg.Client({ connectionString: process.env.DATABASE_URL });
await client.connect();
await client.query('UPDATE users SET password_hash = $1 WHERE email = $2', [
  hash, 'gregoire.mouilleau@gmail.com',
]);
console.log('Mot de passe réinitialisé à "password"');
console.log('Hash:', hash);
await client.end();
