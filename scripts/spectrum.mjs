import assert from "node:assert/strict";
import { createHash } from "node:crypto";

export const archives = "https://www.archives.gov/electoral-college/allocation";
export const census = "https://www.census.gov/data/tables/time-series/dec/apportionment-data-text.html";
export const total = 538;
export const majority = 270;
const dc = "District of Columbia";
const jurisdictionCount = 51;

export function canonical(value) {
  if (typeof value === "bigint") return Number(value);
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

export function sha(value) {
  return createHash("sha256").update(value).digest("hex");
}

async function fetchPage(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(20_000) });
  assert(response.ok, `Official source HTTP ${response.status}`);
  return response.text();
}

function text(markup) {
  return markup.replace(/<[^>]*>/g, " ").replace(/&nbsp;|&#160;|&#x[aA]0;/g, " ")
    .replace(/&ndash;|&#8211;/g, "–").replace(/&mdash;|&#8212;/g, "—").replace(/\s+/g, " ").trim();
}

function matchAll(markup, pattern) {
  return [...markup.matchAll(pattern)].map(match => match[1]);
}

export function readWeights(archivePage, censusPage) {
  const tables = page => matchAll(page, /<table\b[^>]*>([\s\S]*?)<\/table\s*>/gi);
  const cells = markup => matchAll(markup, /<t[hd]\b[^>]*>([\s\S]*?)<\/t[hd]\s*>/gi).map(text);
  assert(text(archivePage).includes("based on the 2020 Census"));
  const voteTables = tables(archivePage).map(table => cells(table).map(cell => /^([A-Za-z ]+?)\s*[-–—]\s*(\d+) votes$/.exec(cell)).filter(Boolean));
  const candidates = voteTables.filter(table => table.length === jurisdictionCount);
  assert.equal(candidates.length, 1);
  const weights = canonical(Object.fromEntries(candidates[0].map(([, name, votes]) => [name, Number(votes)])));
  assert.equal(Object.keys(weights).length, jurisdictionCount);
  assert.equal(weights[dc], 3);
  const seatsTables = tables(censusPage).map(table => matchAll(table, /<tr\b[^>]*>([\s\S]*?)<\/tr\s*>/gi).map(cells))
    .filter(rows => rows.some(([label, year]) => label === "State or Region" && year === "2020 Census"));
  const populated = [];
  for (const rows of seatsTables) {
    const found = Object.create(null);
    let state;
    for (const [label, number] of rows) {
      if (label !== dc && Object.hasOwn(weights, label)) state = label;
      if (state && label === "Number of Seats") {
        assert.match(number, /^\d{1,2}$/);
        assert(!Object.hasOwn(found, state));
        found[state] = Number(number) + 2;
        state = undefined;
      }
    }
    if (Object.keys(found).length === jurisdictionCount - 1) populated.push(canonical({ [dc]: 3, ...found }));
  }
  assert.equal(populated.length, 1);
  assert.deepEqual(populated[0], weights);
  return weights;
}

export function buildProfile(input) {
  const weights = canonical(input);
  const groups = new Map();
  for (const weight of Object.values(weights)) groups.set(weight, 1 + (groups.get(weight) ?? 0));
  assert.equal(Object.values(weights).reduce((a, b) => a + b, 0), total);
  // Multiply one binomial factor per group of equal weights.
  let accumulator = [[1]];
  let currentVotes = 0;
  for (const [weight, quantity] of groups) {
    const next = Array.from({ length: accumulator.length + quantity }, () => Array(currentVotes + weight * quantity + 1).fill(0));
    let choose = 1;
    for (let taken = 0; taken <= quantity; taken++) {
      for (const [size, row] of accumulator.entries()) {
        for (const [votes, count] of row.entries()) {
          if (count) next[size + taken][votes + taken * weight] += count * choose;
        }
      }
      choose = choose * (quantity - taken) / (taken + 1);
    }
    accumulator = next;
    currentVotes += weight * quantity;
  }
  const count = values => values.reduce((sum, item) => sum + item, 0);
  const coalitions_by_weight = Array.from({ length: total + 1 }, (_, votes) => count(accumulator.map(row => row[votes])));
  const winning_by_size = accumulator.map(row => count(row.slice(majority)));
  const winning_coalitions = count(winning_by_size);
  const tied_coalitions = coalitions_by_weight[majority - 1];
  assert.equal(count(coalitions_by_weight), 2 ** jurisdictionCount);
  assert.equal(2 * winning_coalitions + tied_coalitions, 2 ** jurisdictionCount);
  assert.deepEqual(coalitions_by_weight, [...coalitions_by_weight].reverse());
  return canonical({ census_year: 2020, total, quota: majority, weights, evidence_sha256: sha(JSON.stringify(weights)),
    sources: [archives, census], coalitions_by_weight, winning_by_size, winning_coalitions, tied_coalitions,
    smallest_winning_size: winning_by_size.findIndex(value => value > 0) });
}

export async function independentProfile() {
  const [archivePage, censusPage] = await Promise.all([fetchPage(archives), fetchPage(census)]);
  return buildProfile(readWeights(archivePage, censusPage));
}

export function expectedPivotal(weights, jurisdiction, quota) {
  const distribution = Array(quota).fill(0);
  distribution[0] = 1;
  for (const [name, weight] of Object.entries(weights)) {
    if (name === jurisdiction) continue;
    for (let score = quota - 1; score >= weight; score--) distribution[score] += distribution[score - weight];
  }
  const weight = weights[jurisdiction];
  const swings = distribution.slice(Math.max(0, quota - weight)).reduce((sum, value) => sum + value, 0);
  return canonical({ weight, quota, pivotal_coalitions: swings, coalitions_without_jurisdiction: 2 ** 50 });
}
