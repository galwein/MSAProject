#!/usr/bin/env node
// Helper to write the new build_presentation.js
const fs = require("fs");
const path = require("path");
const outFile = path.join(__dirname, "build_presentation.js");

const content = `#!/usr/bin/env node
/**
 * Build academic presentation: CDR3-Focused MSA for Nanobody Structure Prediction
 * Anthropic PPTX skill design guidelines applied:
 *   - Teal Trust palette (topic-specific molecular biology feel)
 *   - Georgia + Calibri font pairing
 *   - react-icons rendered to PNG via sharp
 *   - Varied layouts (half-bleed, icon rows, stat callouts, cards, columns)
 *   - Speaker notes for all content slides
 *   - No accent lines under titles
 */
const pptxgen = require("pptxgenjs");
const p       = require("path");
const React   = require("react");
const ReactDOMServer = require("react-dom/server");
const sharp   = require("sharp");

// react-icons
const { FaCheckCircle, FaTimesCircle, FaDna, FaSearch,
        FaDatabase, FaArrowRight, FaLightbulb } = require("react-icons/fa");
const { MdScience, MdQueryStats } = require("react-icons/md");

// ── Icon helpers ──
function renderIconSvg(IconComponent, color, size) {
  color = color || "#000000";
  size = size || 256;
  return ReactDOMServer.renderToStaticMarkup(
    React.createElement(IconComponent, { color: color, size: String(size) })
  );
}
async function iconToBase64Png(IconComponent, color, size) {
  size = size || 256;
  var svg = renderIconSvg(IconComponent, color, size);
  var pngBuffer = await sharp(Buffer.from(svg)).png().toBuffer();
  return "image/png;base64," + pngBuffer.toString("base64");
}

// main
async function build() {

var pres = new pptxgen();
pres.layout = "LAYOUT_16x9";
pres.author = "Gal Weingarten";
pres.title  = "CDR3-Focused MSA Construction for Nanobody Structure Prediction with AlphaFold3";

// ── Teal Trust palette ──
var C = {
  dark:    "1A3C4A",
  primary: "028090",
  second:  "00A896",
  mint:    "02C39A",
  body:    "2D2D2D",
  muted:   "6B7B8D",
  light:   "F0F7F4",
  card:    "E6F5F0",
  white:   "FFFFFF",
  red:     "D64045",
  rule:    "C8DDD5",
};
var FH  = "Georgia";
var FB  = "Calibri";
var M   = 0.5;
var FIG = p.join(__dirname, "figures");

// Pre-render icons
var icons = {};
var iconDefs = [
  ["check",  FaCheckCircle, C.mint],
  ["cross",  FaTimesCircle, C.red],
  ["dna",    FaDna,         C.primary],
  ["search", FaSearch,      C.second],
  ["db",     FaDatabase,    C.primary],
  ["arrow",  FaArrowRight,  C.second],
  ["bulb",   FaLightbulb,   C.primary],
  ["science",MdScience,     C.primary],
  ["stats",  MdQueryStats,  C.second],
  ["checkW", FaCheckCircle, "FFFFFF"],
  ["dnaW",   FaDna,         "FFFFFF"],
];
for (var _i = 0; _i < iconDefs.length; _i++) {
  var key = iconDefs[_i][0];
  var comp = iconDefs[_i][1];
  var color = iconDefs[_i][2];
  icons[key] = await iconToBase64Png(comp, "#" + color);
}

// Shadow factory
var makeShadow = function() {
  return { type: "outer", color: "000000", blur: 4, offset: 2, angle: 135, opacity: 0.10 };
};

` +
// ═════ SLIDE 1 ═════
`
// SLIDE 1 — Title (dark teal)
{
  var s = pres.addSlide();
  s.background = { color: C.dark };
  s.addImage({ data: icons.dnaW, x: 8.5, y: 0.4, w: 0.8, h: 0.8 });
  s.addText(
    "Can CDR3-Focused MSAs Improve\\nNanobody Structure Prediction\\nwith AlphaFold3?",
    { x: 0.7, y: 0.8, w: 8.2, h: 2.4, fontSize: 34, fontFace: FH, color: C.white, bold: true, valign: "top" }
  );
  s.addText("Gal Weingarten", {
    x: 0.7, y: 3.4, w: 8.2, h: 0.45, fontSize: 20, fontFace: FB, color: C.mint,
  });
  s.addText("Supervisor: Dina Schneidmann  \\u00b7  Computational Biology  \\u00b7  2026", {
    x: 0.7, y: 3.85, w: 8.2, h: 0.35, fontSize: 14, fontFace: FB, color: C.muted,
  });
  s.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 5.15, w: 10, h: 0.1, fill: { color: C.mint },
  });
}
` +
// ═════ SLIDE 2 ═════
`
// SLIDE 2 — Motivation: What are nanobodies?
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("Nanobodies: Small, Stable, Therapeutically Promising", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  s.addImage({ path: p.join(FIG, "igg_conventional.jpg"), x: 0.8, y: 1.2, w: 3.5, h: 3.5 });
  s.addText("Conventional IgG (~150 kDa)", {
    x: 0.8, y: 4.75, w: 3.5, h: 0.35, fontSize: 12, fontFace: FB, color: C.muted, align: "center",
  });
  s.addImage({ path: p.join(FIG, "nanobody_1i3v.jpg"), x: 5.7, y: 1.2, w: 3.5, h: 3.5 });
  s.addText("Nanobody / VHH (~15 kDa)", {
    x: 5.7, y: 4.75, w: 3.5, h: 0.35, fontSize: 12, fontFace: FB, color: C.muted, align: "center",
  });
  s.addText("PDB: 1I3V  \\u00b7  Images: RCSB PDB", {
    x: M, y: 5.15, w: 9.0, h: 0.3, fontSize: 11, fontFace: FB, color: C.muted,
  });
  s.addNotes(
    "Nanobodies -- also called VHH -- are single-domain antibodies derived from camelid heavy-chain-only antibodies. They are the smallest functional antigen-binding unit at around 12-15 kDa, compared to ~150 kDa for a conventional IgG.\\n\\nTherapeutic advantages: high tissue penetration, exceptional stability, easy recombinant production. FDA-approved example: caplacizumab (2019) for thrombotic thrombocytopenic purpura.\\n\\nKey structural difference: conventional IgG uses 6 CDR loops across VH + VL to bind antigen. A nanobody has only 3 CDRs on a single domain. The CDR3 loop must compensate -- it is typically longer (up to 20+ residues) and adopts much more diverse conformations than in conventional antibodies.\\n\\nThis extended, hyper-variable CDR3 is the primary antigen-recognition element -- and the hardest part of the structure to predict computationally."
  );
}
` +
// ═════ SLIDE 3 ═════
`
// SLIDE 3 — The CDR3 problem
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("The CDR3 Loop Is the Central Prediction Bottleneck", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  // Image — left half-bleed
  s.addImage({ path: p.join(FIG, "nanobody_complex.jpg"), x: 0, y: 1.1, w: 5.0, h: 4.3 });
  s.addText("Nanobody\\u2013antigen complex (PDB: 5M13)", {
    x: 0.2, y: 5.15, w: 4.8, h: 0.3, fontSize: 11, fontFace: FB, color: C.muted,
  });
  // Right — accent-bordered cards
  var bullets3 = [
    "Only 3 CDRs (vs. 6 in IgG)",
    "CDR3 is longer & more diverse",
    "Primary antigen-binding element",
  ];
  for (var _i3 = 0; _i3 < bullets3.length; _i3++) {
    var bY3 = 1.6 + _i3 * 1.15;
    s.addShape(pres.shapes.RECTANGLE, {
      x: 5.4, y: bY3, w: 0.08, h: 0.8, fill: { color: C.second },
    });
    s.addText(bullets3[_i3], {
      x: 5.7, y: bY3, w: 3.8, h: 0.8, fontSize: 20, fontFace: FB, color: C.body, valign: "middle",
    });
  }
  s.addNotes(
    "Conventional antibodies spread binding across 6 CDR loops on two chains (VH + VL). A nanobody has only 3 CDRs on a single VHH domain.\\n\\nThe CDR3 loop compensates: it is typically much longer (sometimes 20+ residues vs ~10-12 in conventional antibodies) and samples a much wider conformational space. This makes it both the most important region for antigen recognition and the hardest loop for structure prediction tools to get right.\\n\\nThis is the image of an actual nanobody-antigen complex from PDB 5M13. The CDR3 loop is the extended region making most of the contacts with the antigen.\\n\\nPredicting this loop accurately is central to understanding nanobody binding -- and it is where current tools like AlphaFold3 still struggle most."
  );
}
` +
// ═════ SLIDE 4 ═════
`
// SLIDE 4 — Research question + hypothesis
{
  var s = pres.addSlide();
  s.background = { color: C.light };
  s.addText("Research Question", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  // Central question card
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 1.0, y: 1.2, w: 8.0, h: 1.4, fill: { color: C.white },
    line: { color: C.primary, pt: 1.5 }, rectRadius: 0.12, shadow: makeShadow(),
  });
  s.addText(
    "Can a CDR3-targeted MSA provide AlphaFold3\\nwith better evolutionary signal than its default pipeline?",
    { x: 1.2, y: 1.25, w: 7.6, h: 1.3, fontSize: 22, fontFace: FH, color: C.primary, bold: true, align: "center", valign: "middle" }
  );
  // Three icon+text cards in a row
  var qCards = [
    { icon: icons.search, text: "CDR3-similar\\nsequences in\\ncamelid DB (7M)" },
    { icon: icons.arrow,  text: "Custom MSA \\u2192\\ninject into AF3" },
    { icon: icons.science,text: "Benchmark:\\n69 crystal structures\\n(benchAbsGray)" },
  ];
  for (var _q = 0; _q < qCards.length; _q++) {
    var c4 = qCards[_q];
    var x4 = 0.6 + _q * 3.1;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: x4, y: 3.0, w: 2.8, h: 2.0, fill: { color: C.white },
      line: { color: C.rule, pt: 1 }, rectRadius: 0.08, shadow: makeShadow(),
    });
    s.addImage({ data: c4.icon, x: x4 + 1.05, y: 3.15, w: 0.5, h: 0.5 });
    s.addText(c4.text, {
      x: x4 + 0.15, y: 3.75, w: 2.5, h: 1.1, fontSize: 14, fontFace: FB, color: C.body, align: "center", valign: "top",
    });
  }
  s.addNotes(
    "Our hypothesis: AlphaFold3's default MSA pipeline searches broad databases like UniRef and BFD. For nanobodies, the CDR3-specific signal gets diluted because framework regions (~80% of the sequence) dominate the search.\\n\\nBy building MSAs from CDR3-similar sequences -- retrieved via k-mer search from a camelid-specific database (Observed Antibody Space, ~7M sequences) -- we might provide AF3 with more structurally relevant evolutionary signal.\\n\\nApproach: Extract CDR3 from the query nanobody using IMGT numbering -> search the camelid-only CDR3 DB with MMseqs2 -> retrieve full VHH sequences of hits -> align with MAFFT -> inject as A3M into AF3's unpairedMsa field.\\n\\nWe benchmark on benchAbsGray -- 69 nanobody crystal structures with known experimental coordinates. Our metric is CDR3 Ca RMSD between AF3's prediction and the crystal structure."
  );
}
` +
// ═════ SLIDE 5 ═════
`
// SLIDE 5 — AF3 + MSA background
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("AlphaFold3's Default MSA Is Not CDR3-Optimized", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  // Two cards top row
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 0.5, y: 1.2, w: 4.2, h: 1.8, fill: { color: C.card }, rectRadius: 0.1,
  });
  s.addText("How AF3 uses MSA", {
    x: 0.7, y: 1.3, w: 3.8, h: 0.4, fontSize: 18, fontFace: FH, color: C.primary, bold: true,
  });
  s.addText("Co-evolutionary constraints\\nguide structure prediction", {
    x: 0.7, y: 1.75, w: 3.8, h: 1.0, fontSize: 16, fontFace: FB, color: C.body,
  });

  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 5.3, y: 1.2, w: 4.2, h: 1.8, fill: { color: "FDEAEA" }, rectRadius: 0.1,
  });
  s.addText("The Gap", {
    x: 5.5, y: 1.3, w: 3.8, h: 0.4, fontSize: 18, fontFace: FH, color: C.red, bold: true,
  });
  s.addText("Framework regions dominate\\nk-mer matching \\u2192 CDR3 signal lost", {
    x: 5.5, y: 1.75, w: 3.8, h: 1.0, fontSize: 16, fontFace: FB, color: C.body,
  });

  // Our approach — dark bar bottom
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 0.5, y: 3.5, w: 9.0, h: 1.2, fill: { color: C.dark }, rectRadius: 0.1,
  });
  s.addText("Our approach:  Search CDR3 only  \\u2192  Retrieve full VHH  \\u2192  Align  \\u2192  Inject into AF3", {
    x: 0.7, y: 3.55, w: 8.6, h: 1.1, fontSize: 18, fontFace: FB, color: C.white, bold: true, align: "center", valign: "middle",
  });

  s.addText("Abramson et al. (2024), Nature -- AlphaFold3", {
    x: M, y: 5.15, w: 9.0, h: 0.3, fontSize: 11, fontFace: FB, color: C.muted,
  });
  s.addNotes(
    "AlphaFold3 uses MSAs (multiple sequence alignments) as evolutionary signal. The MSA provides co-evolutionary constraints -- correlated mutations between residues that indicate structural contacts. AF3 accepts custom MSAs via the unpairedMsa field in A3M format.\\n\\nThe problem with default MSAs for nanobodies: AF3 searches UniRef and BFD -- very broad databases. When you search with a full nanobody sequence, the conserved framework regions (~80% identical across all nanobodies) saturate the k-mer pre-filter stage of sequence search tools. The CDR3-specific signal -- which is what we actually care about -- gets washed out.\\n\\nOur key insight: if we search using only the CDR3 sequence against a CDR3-only database, every k-mer in the search comes from the variable region. Then we retrieve the full VHH sequences of those hits and align them with MAFFT to create a proper MSA."
  );
}
` +
// ═════ SLIDE 6 ═════
`
// SLIDE 6 — Pipeline diagram
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("Pipeline Overview", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  var steps = [
    { label: "Query\\nNanobody",       accent: C.primary },
    { label: "CDR3\\nExtraction",      accent: C.primary },
    { label: "MMseqs2\\nk-mer Search", accent: C.second },
    { label: "OAS Camelid\\nDB (7M)",  accent: C.second },
    { label: "MAFFT\\nAlignment",      accent: C.mint },
    { label: "AlphaFold3\\nPrediction",accent: C.dark },
  ];
  var boxW = 1.35;
  var gap  = 0.15;
  var totalW = steps.length * boxW + (steps.length - 1) * gap;
  var xStart = (10 - totalW) / 2;
  for (var _s6 = 0; _s6 < steps.length; _s6++) {
    var step = steps[_s6];
    var x6 = xStart + _s6 * (boxW + gap);
    var bY6 = 1.5;
    // Accent top bar
    s.addShape(pres.shapes.RECTANGLE, {
      x: x6, y: bY6, w: boxW, h: 0.08, fill: { color: step.accent },
    });
    // Card
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: x6, y: bY6 + 0.08, w: boxW, h: 2.2, fill: { color: C.light },
      line: { color: C.rule, pt: 1 }, rectRadius: 0.06,
    });
    s.addText(step.label, {
      x: x6, y: bY6 + 0.08, w: boxW, h: 2.2,
      fontSize: 13, fontFace: FB, color: C.body, bold: true, align: "center", valign: "middle",
    });
    // Arrow between boxes
    if (_s6 < steps.length - 1) {
      s.addImage({ data: icons.arrow, x: x6 + boxW + 0.01, y: bY6 + 0.95, w: 0.3, h: 0.3 });
    }
  }
  s.addText("k = number of CDR3 residues used as query  \\u00b7  tested k = 5, 6, and full CDR3", {
    x: M, y: 4.3, w: 9.0, h: 0.4, fontSize: 14, fontFace: FB, color: C.muted, align: "center",
  });
  s.addNotes(
    "Walk through the pipeline left to right:\\n\\n1. Start with a query nanobody sequence (the one we want to predict the structure of).\\n2. Extract the CDR3 region using IMGT numbering -- this gives us roughly 10-20 residues.\\n3. Use MMseqs2's k-mer pre-filter and alignment to search this CDR3 against our camelid-only CDR3 database. The 'k' parameter here refers to how many residues of the CDR3 we use as query -- we tested k=5 (last 5 residues), k=6 (last 6), and the full CDR3 sequence.\\n4. The database contains ~7 million CDR3 sequences extracted from the Observed Antibody Space (OAS) -- specifically the camelid subset.\\n5. For each CDR3 hit, we look up the full VHH sequence and align all of them with MAFFT to produce a proper MSA in A3M format.\\n6. This custom MSA is injected into AF3's unpairedMsa field, replacing the default MSA.\\n\\nLower k -> more hits but potentially less specific. Higher k -> fewer but more relevant hits. Full CDR3 -> most specific but may miss divergent sequences."
  );
}
` +
// ═════ SLIDE 7 ═════
`
// SLIDE 7 — CDR3-only DB design decision
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("CDR3-Only DB Retrieves 5\\u00d7 More Hits", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  // Green card
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 0.8, y: 1.3, w: 3.8, h: 2.8, fill: { color: C.card },
    line: { color: C.mint, pt: 2 }, rectRadius: 0.12, shadow: makeShadow(),
  });
  s.addImage({ data: icons.check, x: 2.35, y: 1.45, w: 0.6, h: 0.6 });
  s.addText("122", {
    x: 0.8, y: 2.1, w: 3.8, h: 1.0, fontSize: 64, fontFace: FH, color: C.mint, bold: true, align: "center",
  });
  s.addText("hits", {
    x: 0.8, y: 3.0, w: 3.8, h: 0.4, fontSize: 22, fontFace: FB, color: C.second, align: "center",
  });
  s.addText("CDR3-only DB", {
    x: 0.8, y: 3.5, w: 3.8, h: 0.3, fontSize: 14, fontFace: FB, color: C.muted, align: "center",
  });

  // Red card
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 5.4, y: 1.3, w: 3.8, h: 2.8, fill: { color: "FDF2F2" },
    line: { color: C.red, pt: 2 }, rectRadius: 0.12, shadow: makeShadow(),
  });
  s.addImage({ data: icons.cross, x: 6.95, y: 1.45, w: 0.6, h: 0.6 });
  s.addText("24", {
    x: 5.4, y: 2.1, w: 3.8, h: 1.0, fontSize: 64, fontFace: FH, color: C.red, bold: true, align: "center",
  });
  s.addText("hits", {
    x: 5.4, y: 3.0, w: 3.8, h: 0.4, fontSize: 22, fontFace: FB, color: C.red, align: "center",
  });
  s.addText("Full-sequence DB", {
    x: 5.4, y: 3.5, w: 3.8, h: 0.3, fontSize: 14, fontFace: FB, color: C.muted, align: "center",
  });

  s.addText("Framework regions (~80% of sequence) saturate the k-mer index in full-seq search", {
    x: M, y: 4.5, w: 9.0, h: 0.45, fontSize: 16, fontFace: FB, color: C.body, align: "center",
  });
  s.addText("OAS: Kovaltsuk et al. (2018), Nucleic Acids Research", {
    x: M, y: 5.15, w: 9.0, h: 0.3, fontSize: 11, fontFace: FB, color: C.muted,
  });
  s.addNotes(
    "This was our first key design decision -- and the one with the biggest impact.\\n\\nWe tested two database designs:\\n1. CDR3-only DB: index only the CDR3 sequences extracted from all 7M camelid sequences.\\n2. Full-sequence DB: index the full VHH sequences.\\n\\nResult: CDR3-only DB returned 122 hits vs. only 24 for full-sequence -- a 5x improvement.\\n\\nWhy? MMseqs2 uses a k-mer pre-filter stage to find candidate sequences before doing full alignment. In a full-sequence DB, the conserved framework regions (~80% identical across all nanobodies) saturate the k-mer index. Most k-mers match on framework, not CDR3. With a CDR3-only DB, every k-mer in the index comes from variable residues, so the search is concentrated on exactly the diversity we care about.\\n\\nWe also tested search parameter sensitivity: coverage thresholds (0.0 -> 0.5) dropped only 1 of 122 hits, and identity filtering had zero effect since all hits were already >=48% identical. The database design matters far more than parameter tuning."
  );
}
` +
// ═════ SLIDE 8 ═════
`
// SLIDE 8 — Results: Scatter (baseline vs k=6)
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("k=6 MSA Is Comparable to AF3 Baseline", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  s.addImage({ path: p.join(FIG, "scatter_baseline_vs_k6.png"), x: 0.2, y: 1.1, w: 6.0, h: 4.2 });
  // Stacked callout cards right
  var callouts8 = [
    { label: "14/35 targets improved", color: C.mint, bold: true },
    { label: "Median: 2.07 \\u2192 2.05 \\u00c5", color: C.body, bold: false },
    { label: "Mean: 2.94 \\u2192 3.05 \\u00c5",   color: C.muted, bold: false },
  ];
  for (var _c8 = 0; _c8 < callouts8.length; _c8++) {
    var co = callouts8[_c8];
    var y8 = 1.6 + _c8 * 1.1;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: 6.4, y: y8, w: 3.2, h: 0.85, fill: { color: C.light }, rectRadius: 0.08, shadow: makeShadow(),
    });
    s.addText(co.label, {
      x: 6.55, y: y8, w: 2.9, h: 0.85, fontSize: 17, fontFace: FB, color: co.color, bold: co.bold, valign: "middle",
    });
  }
  s.addText("benchAbsGray, 35 shared targets with \\u226510 MSA hits", {
    x: M, y: 5.15, w: 9.0, h: 0.3, fontSize: 11, fontFace: FB, color: C.muted,
  });
  s.addNotes(
    "This scatter plot compares CDR3 Ca RMSD between the AF3 baseline (x-axis) and our k=6 custom MSA run (y-axis) for 35 shared targets.\\n\\nPoints below the diagonal = our method improved the prediction. Points above = baseline was better.\\n\\nKey observations:\\n- 14 of 35 targets improved (40%) -- shown in green below the diagonal.\\n- The median RMSD is virtually identical: 2.07 A baseline -> 2.05 A for k=6.\\n- The mean is slightly worse: 2.94 -> 3.05 A -- this is pulled by 2-3 outlier targets where our MSA contained noisy or insufficient hits.\\n- Notable wins: target 7x2m improved dramatically from 3.0 to 0.5 A; 7zk1 from 1.4 to 0.7 A.\\n- The mean vs. median divergence is an important statistical observation -- it shows our results are sensitive to a few outliers, which matters for evaluation design."
  );
}
` +
// ═════ SLIDE 9 ═════
`
// SLIDE 9 — Results: Bar chart (method comparison)
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("All MSA Variants Within Range of Baseline", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  s.addImage({ path: p.join(FIG, "bar_mean_rmsd_by_method.png"), x: 0.2, y: 1.1, w: 6.0, h: 4.0 });
  // Insight card right
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 6.4, y: 1.6, w: 3.2, h: 2.5, fill: { color: C.card }, rectRadius: 0.1, shadow: makeShadow(),
  });
  s.addImage({ data: icons.bulb, x: 7.65, y: 1.75, w: 0.5, h: 0.5 });
  s.addText("k=6 closest to baseline\\n\\nHigh variance across\\nall methods\\n\\nMore hits \\u2260 better\\npredictions", {
    x: 6.6, y: 2.35, w: 2.8, h: 1.7, fontSize: 15, fontFace: FB, color: C.body, valign: "top",
  });
  s.addText("n = 30 targets present in all four conditions", {
    x: M, y: 5.15, w: 9.0, h: 0.3, fontSize: 11, fontFace: FB, color: C.muted,
  });
  s.addNotes(
    "This bar chart compares mean CDR3 RMSD (with +/-1 SD error bars) across four conditions: AF3 baseline, k=6, k=5, and exhaustive full-CDR3 search.\\n\\nKey findings:\\n- k=6 is closest to baseline -- mean difference is only +0.08 A.\\n- k=5 has the highest mean -- driven by 2-3 difficult targets where the shorter query retrieved many low-quality hits that degraded the MSA.\\n- Exhaustive search (full CDR3) also underperformed -- more hits does not necessarily mean better predictions. The additional hits may add noise.\\n- The median annotations on each bar show that means and medians diverge significantly -- this tells us the distributions are skewed by outliers.\\n- High variance across ALL methods (including baseline) -- CDR3 prediction remains inherently challenging regardless of MSA source.\\n\\nThis slide is important because it shows our method isn't worse -- it's competitive -- and the variation between k-values reveals a specificity vs. coverage tradeoff."
  );
}
` +
// ═════ SLIDE 10 ═════
`
// SLIDE 10 — Results: Winner pie
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("Custom MSA Wins on ~32% of Targets", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  s.addImage({ path: p.join(FIG, "pie_winners.png"), x: 0.3, y: 1.1, w: 5.4, h: 4.0 });
  // Two stacked insight cards right
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 6.2, y: 1.5, w: 3.4, h: 1.4, fill: { color: C.card }, rectRadius: 0.08, shadow: makeShadow(),
  });
  s.addImage({ data: icons.db, x: 7.55, y: 1.6, w: 0.4, h: 0.4 });
  s.addText("MSA depth is key\\nOnly 51% of targets had \\u226510 hits", {
    x: 6.35, y: 2.05, w: 3.1, h: 0.7, fontSize: 14, fontFace: FB, color: C.body,
  });

  s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
    x: 6.2, y: 3.2, w: 3.4, h: 1.4, fill: { color: "FDF2F2" }, rectRadius: 0.08, shadow: makeShadow(),
  });
  s.addImage({ data: icons.stats, x: 7.55, y: 3.3, w: 0.4, h: 0.4 });
  s.addText("Hit rate: 0.009%\\nof 7M camelid sequences", {
    x: 6.35, y: 3.75, w: 3.1, h: 0.7, fontSize: 14, fontFace: FB, color: C.body,
  });
  s.addText("Winner = lowest CDR3 Ca RMSD among all runs per target", {
    x: M, y: 5.15, w: 9.0, h: 0.3, fontSize: 11, fontFace: FB, color: C.muted,
  });
  s.addNotes(
    "This pie chart shows which method produced the best CDR3 RMSD for each of the 69 targets.\\n\\nThe baseline wins most often -- but our custom MSA variants collectively win on about 32% of targets. That's notable considering our MSA is built from a much smaller, domain-specific database.\\n\\nWhy doesn't custom MSA win more often?\\n1. MSA depth: only 35 of 69 targets (51%) had >=10 CDR3 hits from our camelid DB. For the rest, the MSA was too sparse to be useful.\\n2. The hit rate is only 0.009% -- out of 7 million camelid sequences, a typical query finds ~120 CDR3 matches. This is the fundamental bottleneck.\\n3. The baseline benefits from full UniRef+BFD databases -- orders of magnitude more sequences.\\n4. Template effect: we tested runs without structural templates separately and found a +0.94 A penalty. Templates provide complementary structural signal that MSA alone cannot replace."
  );
}
` +
// ═════ SLIDE 11 ═════
`
// SLIDE 11 — Key insights
{
  var s = pres.addSlide();
  s.background = { color: C.light };
  s.addText("The Bottleneck Is Data, Not Methodology", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  // 2x2 icon cards
  var insights = [
    { num: "\\u2265100 seqs",  desc: "MSA depth needed\\nfor improvement", icon: icons.db,    accent: C.mint },
    { num: "+0.94 \\u00c5",    desc: "Penalty without\\nstructural templates", icon: icons.science, accent: C.red },
    { num: "0.009%",     desc: "Hit rate from\\n7M camelid sequences", icon: icons.stats, accent: C.second },
    { num: "0 effect",   desc: "From tuning search\\nparameters", icon: icons.search,     accent: C.muted },
  ];
  for (var _in = 0; _in < insights.length; _in++) {
    var ins = insights[_in];
    var col = _in % 2;
    var row = Math.floor(_in / 2);
    var xi = 0.6 + col * 4.6;
    var yi = 1.2 + row * 1.9;
    s.addShape(pres.shapes.ROUNDED_RECTANGLE, {
      x: xi, y: yi, w: 4.2, h: 1.6, fill: { color: C.white }, rectRadius: 0.1, shadow: makeShadow(),
    });
    s.addShape(pres.shapes.RECTANGLE, {
      x: xi + 0.15, y: yi + 0.08, w: 3.9, h: 0.06, fill: { color: ins.accent },
    });
    s.addImage({ data: ins.icon, x: xi + 0.3, y: yi + 0.3, w: 0.45, h: 0.45 });
    s.addText(ins.num, {
      x: xi + 0.9, y: yi + 0.25, w: 3.0, h: 0.55, fontSize: 28, fontFace: FH, color: ins.accent, bold: true, valign: "middle",
    });
    s.addText(ins.desc, {
      x: xi + 0.3, y: yi + 0.9, w: 3.6, h: 0.55, fontSize: 14, fontFace: FB, color: C.body, valign: "top",
    });
  }
  s.addNotes(
    "Four key insights from our systematic experiments:\\n\\n1. MSA depth threshold: When our custom MSA contained >=100 sequences, we saw a -0.15 A improvement over baseline on average. But when it had <10 sequences, RMSD was +3.01 A worse. The MSA must be deep enough to provide meaningful evolutionary signal.\\n\\n2. Template dominance: Removing structural templates from AF3 incurs a +0.94 A penalty -- larger than any MSA effect we observed. This tells us templates and MSA provide complementary signals; MSA alone cannot compensate for missing templates.\\n\\n3. Hit rate: 7M camelid sequences yield only ~120 CDR3 hits per query (0.009%). The database is simply not large enough. Expanding to the full OAS camelid corpus or adding synthetic sequences could dramatically improve MSA depth.\\n\\n4. Search parameters are secondary: changing coverage thresholds (0.0 to 0.5) dropped only 1 of 122 hits; identity filtering had zero effect since all hits were already >=48% identical. The database design (CDR3-only vs full-seq) and database SIZE matter far more than parameter tuning."
  );
}
` +
// ═════ SLIDE 12 ═════
`
// SLIDE 12 — What worked / what didn't
{
  var s = pres.addSlide();
  s.background = { color: C.white };
  s.addText("What Worked and What Didn't", {
    x: M, y: 0.25, w: 9.0, h: 0.65, fontSize: 26, fontFace: FH, color: C.primary, bold: true,
  });
  // Left — green column
  var worked = [
    "CDR3-only DB design",
    "k=6 as the sweet spot",
    "Relaxed search thresholds",
  ];
  for (var _w = 0; _w < worked.length; _w++) {
    var yW = 1.3 + _w * 0.9;
    s.addImage({ data: icons.check, x: 0.7, y: yW + 0.05, w: 0.4, h: 0.4 });
    s.addText(worked[_w], {
      x: 1.25, y: yW, w: 3.5, h: 0.5, fontSize: 19, fontFace: FB, color: C.body, valign: "middle",
    });
  }

  // Right — red column
  var didnt = [
    "DB size bottleneck",
    "More hits \\u2260 better predictions",
    "Templates still essential",
  ];
  for (var _d = 0; _d < didnt.length; _d++) {
    var yD = 1.3 + _d * 0.9;
    s.addImage({ data: icons.cross, x: 5.6, y: yD + 0.05, w: 0.4, h: 0.4 });
    s.addText(didnt[_d], {
      x: 6.15, y: yD, w: 3.5, h: 0.5, fontSize: 19, fontFace: FB, color: C.body, valign: "middle",
    });
  }

  // Vertical separator
  s.addShape(pres.shapes.RECTANGLE, {
    x: 4.95, y: 1.2, w: 0.03, h: 2.8, fill: { color: C.rule },
  });
  s.addNotes(
    "What worked:\\n- CDR3-only DB over full-sequence DB: the single most impactful design decision -- 5x more hits.\\n- k=6 as the sweet spot: specific enough to find relevant CDR3 sequences, broad enough to get decent coverage. k=5 was too broad (noise), full CDR3 was too specific (missed divergent sequences).\\n- Relaxed search thresholds (coverage 0.0, evalue 100): we found all hits were already high quality (>=48% identity), so strict filtering just reduced coverage without improving quality.\\n\\nWhat didn't work / surprises:\\n- DB size is the fundamental bottleneck: 0.009% hit rate means we need a much larger camelid sequence database.\\n- Exhaustive CDR3 search underperformed: more hits does NOT mean better predictions. The additional hits added noise to the MSA.\\n- Without structural templates, custom MSA alone cannot compensate -- the +0.94 A template penalty is larger than any MSA improvement we achieved."
  );
}
` +
// ═════ SLIDE 13 ═════
`
// SLIDE 13 — Conclusions (dark)
{
  var s = pres.addSlide();
  s.background = { color: C.dark };
  s.addImage({ data: icons.dnaW, x: 8.5, y: 0.3, w: 0.7, h: 0.7 });
  s.addText("Conclusions", {
    x: M, y: 0.3, w: 8.0, h: 0.5, fontSize: 20, fontFace: FH, color: C.mint,
  });
  var takeaways = [
    "CDR3-focused MSA is a viable approach",
    "The bottleneck is data, not methodology",
    "Templates and MSA are complementary",
    "Next: expand DB, joint CDR search, combine MSAs",
  ];
  for (var _t = 0; _t < takeaways.length; _t++) {
    var yT = 1.1 + _t * 0.95;
    s.addShape(pres.shapes.OVAL, {
      x: 0.65, y: yT + 0.05, w: 0.55, h: 0.55, fill: { color: C.mint },
    });
    s.addText(String(_t + 1), {
      x: 0.65, y: yT + 0.05, w: 0.55, h: 0.55,
      fontSize: 22, fontFace: FH, color: C.dark, bold: true, align: "center", valign: "middle",
    });
    s.addText(takeaways[_t], {
      x: 1.4, y: yT, w: 8.0, h: 0.65, fontSize: 22, fontFace: FB, color: C.white, valign: "middle",
    });
  }
  s.addText("Gal Weingarten  |  Supervisor: Dina Schneidmann", {
    x: M, y: 4.85, w: 9.0, h: 0.4, fontSize: 14, fontFace: FB, color: C.muted,
  });
  s.addShape(pres.shapes.RECTANGLE, {
    x: 0, y: 5.15, w: 10, h: 0.1, fill: { color: C.mint },
  });
  s.addNotes(
    "Conclusion 1: CDR3-focused MSA is a viable approach. On specific targets, it matches or improves upon AF3's default pipeline -- proving that domain-targeted evolutionary signal can be beneficial. 14 of 35 shared targets improved, with some dramatic wins like 7x2m going from 3.0 to 0.5 A.\\n\\nConclusion 2: The bottleneck is data, not methodology. With only 7M camelid sequences yielding ~120 CDR3 hits (0.009% hit rate), expanding the database is the highest-impact next step. Our search methodology works -- we just need more sequences to search through.\\n\\nConclusion 3: Templates and MSA are complementary. The +0.94 A penalty from removing templates is larger than any MSA effect. This tells us structure prediction benefits from multiple sources of information -- evolutionary (MSA) and structural (templates).\\n\\nFuture work:\\n- Expand to the full OAS camelid corpus (currently using a subset)\\n- Explore joint CDR1+CDR2+CDR3 search for richer evolutionary signal\\n- Combine our custom MSA with AF3's default MSA rather than replacing it -- they may provide complementary information\\n- Investigate per-target MSA depth thresholds to decide when custom MSA adds value"
  );
}

// ── Save ──
var outPath = p.join(__dirname, "MSA_Nanobody_Presentation.pptx");
await pres.writeFile({ fileName: outPath });
console.log("Presentation saved to:", outPath);

} // end async build()

build().catch(function(err) {
  console.error("Build failed:", err);
  process.exit(1);
});
`;

fs.writeFileSync(outFile, content, "utf8");
console.log("Wrote", outFile, "(" + content.split("\n").length + " lines)");
