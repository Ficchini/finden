import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

// Caminho relativo ao arquivo de teste (funciona em qualquer diretório/repositório).
const manifestPath = new URL("../public/manifest.json", import.meta.url);

function parseBrlToCents(raw) {
  const cleaned = raw.replace(/R\$/gi, "").replace(/\s/g, "").trim();
  if (!cleaned) return null;

  let normalized;
  if (cleaned.includes(",")) {
    normalized = cleaned.replace(/\./g, "").replace(",", ".");
  } else if (/^\d+\.\d{1,2}$/.test(cleaned)) {
    normalized = cleaned;
  } else if (/^\d{1,3}(\.\d{3})+$/.test(cleaned)) {
    normalized = cleaned.replace(/\./g, "");
  } else if (/^\d+$/.test(cleaned)) {
    normalized = cleaned;
  } else {
    return null;
  }

  const value = Number(normalized);
  if (!Number.isFinite(value) || value < 0) return null;
  return Math.round(value * 100);
}

test("parseBrlToCents trata formatos BR, prefixo R$ e ponto decimal sem erro de 100x", () => {
  assert.equal(parseBrlToCents("45.000,00"), 4_500_000);
  assert.equal(parseBrlToCents("R$ 45.000,50"), 4_500_050);
  assert.equal(parseBrlToCents("45000.50"), 4_500_050);
  assert.equal(parseBrlToCents("45.000"), 4_500_000);
  assert.equal(parseBrlToCents("1200"), 120_000);
  assert.equal(parseBrlToCents("-100"), null);
  assert.equal(parseBrlToCents("abc"), null);
  assert.equal(parseBrlToCents(""), null);
});

test("manifest.json PWA tem campos mínimos válidos", () => {
  const manifest = JSON.parse(readFileSync(manifestPath, "utf-8"));
  assert.equal(manifest.display, "standalone");
  assert.equal(manifest.start_url, "/");
  assert.ok(Array.isArray(manifest.icons) && manifest.icons.length >= 1);
});
