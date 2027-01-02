// Source: PhageScope's public Dataset JSON-LD, version 2.2. See NOTICE.md.
const reference = {
  source: "https://phagescope.deepomics.org/database",
  publisher: "DeepOmics Lab, City University of Hong Kong",
  version: "2.2",
  dateModified: "2026-12-29",
  accessed: "2027-01-02",
  paper: "https://doi.org/10.1093/nar/gkag1226",
  license: "https://creativecommons.org/licenses/by/4.0/",
};

const counts = {
  indexed_records: 2576926,
  annotated_core_genomes: 1350637,
  mapped_records: 1226289,
  collections: 26,
  proteins: 131511404,
  core_proteins: 71973306,
  protein_families: 12610425,
};

export const metrics = Object.keys(counts);

export function snapshot() {
  return {
    mode: "bundled",
    reference,
    counts,
    interpretation: [
      "Indexed records = annotated core genomes + additional mapped records.",
      "Core proteins are a subset of proteins. Families and proteins count different units.",
    ],
  };
}

// Keep claims entirely local. An exact numerical match is a clue, not a reclassification.
export function checkCounts(claims) {
  const rows = Object.entries(claims).map(([metric, reported]) => ({
    metric,
    reported,
    expected: counts[metric],
    difference: reported - counts[metric],
    matches: reported === counts[metric],
    sameValueInOtherMetrics: metrics.filter(key => key !== metric && counts[key] === reported),
  }));
  return { mode: "bundled", reference, rows };
}
