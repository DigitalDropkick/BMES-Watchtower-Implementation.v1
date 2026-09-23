import { readFileSync } from 'node:fs';
import { createHash } from 'node:crypto';
const guide = readFileSync(new URL('../public/setup-guide.pdf', import.meta.url));
const expected = '9443ccf85dcd9f16a276fa1b50babe065471ca9a0d1b118b6ad37f4bee15f1b4';
if (createHash('sha256').update(guide).digest('hex') !== expected) throw new Error('Supplied setup guide differs from reviewed file');
for (const name of ['index.html', 'app.js', 'watchtower-panel.js', 'telegram-login.js', 'style.css', 'favicon.svg']) readFileSync(new URL('../public/' + name, import.meta.url));
console.log('Required assets and original setup-guide checksum verified.');
