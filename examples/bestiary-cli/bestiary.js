#!/usr/bin/env node
/**
 * Tiny bestiary lookup CLI — the integration test for the publish path.
 *
 * It consumes the published artifact from the jsDelivr CDN (the URL that
 * exists because @bfrpg/data is on npm), not local files.
 *
 *   node bestiary.js goblin              look up by id or name substring
 *   node bestiary.js --book core --hd 4  filter by book / hit dice
 *
 * BESTIARY_URL overrides the source (useful before first publish, or to pin
 * a version): BESTIARY_URL=http://localhost:8000/bestiary.json node bestiary.js goblin
 */

const DEFAULT_URL = "https://cdn.jsdelivr.net/npm/@bfrpg/data@latest/bestiary.json";

function parseArgs(argv) {
  const args = { query: null, book: null, hd: null };
  for (let i = 0; i < argv.length; i++) {
    if (argv[i] === "--book") args.book = argv[++i];
    else if (argv[i] === "--hd") args.hd = Number(argv[++i]);
    else args.query = argv[i];
  }
  return args;
}

function statLine(m) {
  const s = m.stats;
  return [
    `AC ${s.armor_class.raw}`,
    `HD ${s.hit_dice.raw}`,
    `Move ${s.movement.raw}`,
    `Morale ${s.morale.raw}`,
    `XP ${s.xp.raw}`,
  ].join("  |  ");
}

function printMonster(m) {
  const star = m.flags.special_weapon_required ? "*" : "";
  const fam = m.family ? `  [family: ${m.family.name}]` : "";
  console.log(`\n${m.name}${star}  (${m.id}, ${m.provenance.book} p.${m.provenance.page ?? "?"})${fam}`);
  console.log(statLine(m));
  console.log(`Attacks: ${m.stats.attacks.raw}  |  Damage: ${m.stats.damage.raw}`);
  if (m.description[0]) console.log(`\n${m.description[0]}\n`);
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.query && !args.book && args.hd === null) {
    console.error("usage: bestiary.js <name-or-id> [--book core|fg1|fg2] [--hd N]");
    process.exit(2);
  }

  const url = process.env.BESTIARY_URL || DEFAULT_URL;
  const res = await fetch(url);
  if (!res.ok) {
    console.error(`fetch failed: ${res.status} ${url}`);
    process.exit(1);
  }
  const { meta, data } = await res.json();

  let hits = data;
  if (args.book) hits = hits.filter((m) => m.provenance.book === args.book);
  if (args.hd !== null) hits = hits.filter((m) => m.stats.hit_dice.value === args.hd);
  if (args.query) {
    const q = args.query.toLowerCase();
    const exact = hits.filter((m) => m.id === q);
    hits = exact.length
      ? exact
      : hits.filter((m) => m.name.toLowerCase().includes(q) || m.id.includes(q));
  }

  console.log(`bfrpg-data ${meta.dataset_version} — ${hits.length} match(es)`);
  if (hits.length <= 3) hits.forEach(printMonster);
  else hits.forEach((m) => console.log(`  ${m.id.padEnd(32)} ${m.name} (${m.provenance.book})`));
}

main().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
