// Fails if a production build still contains bundled demo receipts.
// Usage: node scripts/check-prod-bundle.mjs [distDir]   (default: dist)
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";

const FORBIDDEN = ["SEAL-3F9A2C", "SEAL-B71D04", "SEAL-C02E88"];
const dir = process.argv[2] || "dist";

function* files(d) {
  for (const name of readdirSync(d)) {
    const p = join(d, name);
    if (statSync(p).isDirectory()) yield* files(p);
    else if (/\.(js|mjs|html|json)$/.test(name)) yield p;
  }
}

const hits = [];
for (const f of files(dir)) {
  const text = readFileSync(f, "utf8");
  for (const needle of FORBIDDEN) if (text.includes(needle)) hits.push(`${f}: ${needle}`);
}
if (hits.length) {
  console.error("Demo receipts found in production bundle:\n" + hits.join("\n"));
  process.exit(1);
}
console.log(`OK — no demo receipts in ${dir}`);
