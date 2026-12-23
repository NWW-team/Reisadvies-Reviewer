/**
 * Alle teksten over onderwerpen die volgens de matrix niet (of alleen bij uitzondering) in een
 * reisadvies horen, per onderwerp onder elkaar, met het advies erbij. Voor het gesprek met de
 * redactie: wanneer is het wel relevant, en wanneer zeker niet?
 *
 *   node scripts/onderwerpen-voorbeelden.mjs
 *
 * Uitvoer: data/onderwerpen-voorbeelden.md. Draai eerst scripts/bouw-pagina.mjs: de toets komt uit
 * dist/app.html, net als bij de bulkslag.
 */
import { readFileSync, writeFileSync, readdirSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { dirname, join } from 'node:path';
import { createRequire } from 'node:module';
import { uitApiRespons } from '../src/adapter.js';

const wortel = join(dirname(fileURLToPath(import.meta.url)), '..');
const { Parse, Regels, REGELDATA } = createRequire(import.meta.url)('../test/harnas.cjs')(join(wortel, 'dist', 'app.html'));
const toets = Regels.maakToetser(REGELDATA);
const matrix = JSON.parse(readFileSync(join(wortel, 'regels', 'matrix.json'), 'utf8'));

const REGELS = ['h3-niet-melden', 'h3-alleen-bij-uitzondering', 'h4-niet-melden', 'tekst-niet-melden'];
const VOLGORDE = ["Foto's maken", 'Verkeersongevallen', 'Geldzaken', 'Wilde dieren', 'Kledingvoorschriften',
  'Smog', 'Gezondheidszorg'];
const norm = (s) => String(s || '').replace(/[‘’]/g, "'").replace(/\s+/g, ' ').trim();
const hoofd = (s) => s.charAt(0).toUpperCase() + s.slice(1);

/** Het onderwerp uit een melding: "… gaat over foto's maken, en dat …" of de kop zelf. */
function onderwerpVan(b) {
  const m = /gaat over (.+?)(?:, en dat|\.)/.exec(b.boodschap) || /^"([^"]+)"/.exec(b.boodschap);
  return hoofd(norm(m ? m[1] : b.boodschap));
}

/** De tekst van een blok, op documentvolgorde: alinea's als alinea, opsommingen als bullets. */
function blokTekst(blok) {
  return (blok.onderdelen || []).flatMap((o) => (o.soort === 'alinea'
    ? [norm(o.alinea.tekst)]
    : o.opsomming.items.map((i) => '- ' + norm(i))));
}

const perOnderwerp = new Map();
for (const f of readdirSync(join(wortel, 'data', 'corpus')).filter((x) => x.endsWith('.xml')).sort()) {
  const v = uitApiRespons(readFileSync(join(wortel, 'data', 'corpus', f), 'utf8'));
  const doc = Parse.parseAdvies(v.html, { land: v.land, kleurcodes: v.kleurcodes });
  const gezien = new Set();
  for (const b of toets(doc).bevindingen) {
    if (!REGELS.includes(b.regel)) continue;
    const onderwerp = onderwerpVan(b);
    let kop, tekst;
    if (b.regel === 'tekst-niet-melden') {
      // Een woord in de lopende tekst: de alinea of bullet waarin het staat, met de kop erboven.
      const z = norm(b.fragment);
      for (const blok of doc.blokken) {
        for (const regel of blokTekst(blok)) {
          if (!tekst && regel.includes(z)) { tekst = [regel]; kop = blok.kop || blok.h3 || blok.h2; }
        }
      }
      tekst = tekst || [z];
    } else {
      // Een eigen kop: het blok eronder, en bij een rubriek (H3) ook de tussenkoppen (H4) erin.
      kop = norm(b.fragment);
      const blokken = doc.blokken.filter((x) => norm(x.kop) === kop
        || (b.regel !== 'h4-niet-melden' && x.niveau === 4 && norm(x.h3) === kop));
      tekst = blokken.flatMap((x) => [...(norm(x.kop) !== kop ? ['**' + norm(x.kop) + '**'] : []), ...blokTekst(x)]);
    }
    const sleutel = onderwerp + '|' + tekst.join(' ');
    if (gezien.has(sleutel)) continue;
    gezien.add(sleutel);
    if (!perOnderwerp.has(onderwerp)) perOnderwerp.set(onderwerp, []);
    perOnderwerp.get(onderwerp).push({ land: v.land, kop, tekst, eigenKop: b.regel !== 'tekst-niet-melden' });
  }
}

const volgorde = [...VOLGORDE.filter((o) => perOnderwerp.has(o)),
  ...[...perOnderwerp.keys()].filter((o) => !VOLGORDE.includes(o)).sort()];
const toelichting = (o) => {
  const k = matrix.koppen.find((x) => norm(x.h3).toLowerCase() === o.toLowerCase());
  return k ? { tekst: k.toelichting, uitzondering: !!k.alleen_bij_uitzondering } : null;
};

const uit = [
  '# Onderwerpen die niet of alleen bij uitzondering in een reisadvies horen',
  '',
  `Gedraaid op ${new Date().toISOString().slice(0, 10)} over alle reisadviezen zoals ze die dag op de website stonden.`,
  'Per onderwerp: wat de matrix zegt, en daaronder de tekst uit elk advies waarin het voorkomt. Om te',
  'bespreken wanneer het onderwerp wel relevant is, en wanneer zeker niet.',
  '',
  '| onderwerp | in hoeveel adviezen |',
  '|---|---:|',
  ...volgorde.map((o) => `| ${o} | ${new Set(perOnderwerp.get(o).map((x) => x.land)).size} |`),
  '',
];
for (const o of volgorde) {
  const items = perOnderwerp.get(o).sort((a, b) => a.land.localeCompare(b.land, 'nl'));
  const t = toelichting(o);
  uit.push('---', '', `## ${o}`, '');
  uit.push(`In ${new Set(items.map((x) => x.land)).size} adviezen.`, '');
  if (t) uit.push(`**De matrix:** ${t.uitzondering ? 'alleen bij uitzondering. ' : 'niet melden. '}${t.tekst}`, '');
  uit.push('**Bespreken:** wanneer is dit wel relevant? Wanneer zeker niet?', '');
  uit.push('| Wel relevant als … | Zeker niet als … |', '|---|---|', '| | |', '');
  for (const it of items) {
    uit.push(`### ${it.land}${it.kop ? ' — ' + (it.eigenKop ? 'kop "' + it.kop + '"' : 'onder "' + it.kop + '"') : ''}`, '');
    uit.push(...it.tekst.flatMap((r) => [r, '']));
    uit.push('*Oordeel:* ☐ uitzondering, mag blijven   ☐ eruit   ☐ inkorten', '');
  }
}
writeFileSync(join(wortel, 'data', 'onderwerpen-voorbeelden.md'), uit.join('\n'));
console.log(volgorde.map((o) => `${o}: ${perOnderwerp.get(o).length}`).join(', '));
