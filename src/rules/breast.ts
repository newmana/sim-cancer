// Breast rules: a slice of a terminal duct and its lobule, and the lineages that arise in it.
//
// `placeholder` is false, so the interface presents these as biology rather than as a stand-in.
// What that rests on: the mechanisms are real and the directions are drawn from published work.
// What it does not rest on: the numbers. Every rate here is a first estimate, chosen so the
// engine behaves and checked against the measurements below, not taken from a measured tissue.
// The validation suite in the design document is what should pin them down, and until it runs
// the right reading of this file is "the mechanisms are right and the magnitudes are guesses".
//
// What the engine can express today is five lineage modifiers: divide, crowd, spread,
// lowOxygen and shed. Each change here moves only those. Where a real mechanism has no
// modifier, it is named in MISSING at the foot of the file rather than faked with another.
//
// Scale: one tile is 25 µm, one tick is one day, rates are parts per million per tick.

import type { Rules } from '../core/rules';

export const BREAST_RULES: Rules = {
  id: 'breast',
  version: 3,
  tissue: 'breast',
  placeholder: false,
  layout: { generator: 'breast-duct-lobule' },

  // Breast epithelium turns over slowly, in weeks rather than the days of a colon crypt, and
  // most of that turnover is hormone-driven: a healthy lining sits at a low cycling fraction
  // that rises and falls with each menstrual cycle. The hormone cycle itself is a host setting
  // the engine does not have yet, so these rates stand for a cycle-averaged lining.
  //
  // Luminal cells sit on a layer of myoepithelial (barrier) cells on the basement membrane.
  // Only a group at an open surface can shed, so in practice the innermost luminal cells are
  // the ones lost to the lumen.
  cells: {
    // Not placed by the current layout generator, which starts the lining as progenitor and
    // differentiated cells. Kept so the file is complete and a later generator can use it.
    stem: { divide: 9000, shed: 0, turnover: 220, normalPack: 2 },
    // Luminal progenitors: the dividing compartment, and the cell of origin for basal-like
    // tumours in BRCA1 carriers (Lim 2009).
    progenitor: { divide: 15000, shed: 4000, turnover: 400, normalPack: 2 },
    // Mature luminal cells: long-lived, rarely dividing, shed into the lumen.
    differentiated: { divide: 5000, shed: 4000, turnover: 400, normalPack: 2 },
    // Myoepithelial cells: the layer a lesion has to get through. They are long-lived and
    // divide slowly, but they divide back into any stretch of their own bed that has been
    // broken, so a breach closes again unless a lineage keeps opening it. An intact layer is
    // a real barrier that maintains itself, which is why getting out is a race and not a step.
    barrier: { divide: 7000, shed: 0, turnover: 120, normalPack: 2 },
  },

  // No vessel runs inside a duct, so cells in the lumen live on oxygen crossing the duct wall
  // from the stroma. With these numbers a healthy two-cell lining stays well supplied on every
  // layout seed, while inside a lesion that has filled a duct the oxygen falls away with depth:
  // measured on a grown lesion, 4% of cells one tile in are below `hypoxia` and cannot divide,
  // 16% three tiles in, and 43% four tiles in, with a little debris left where cells have died
  // outright. So the lesion stalls and dies at its centre from about three to four tiles, 75 to
  // 100 µm, which is the distance Gatenby (2007) describes for DCIS, and it is what makes
  // `lowOxygen` worth having.
  oxygen: { sweeps: 2, decayShift: 7, usePerCell: 10, hypoxia: 300, anoxia: 210, anoxiaDeath: 90000 },

  // Dead cells in a duct centre are cleared slowly: debris sits where comedo necrosis would be.
  debrisClear: 1200,

  // An even contest between neighbouring lineages, which is drift. Vermeulen (2013) measured
  // this directly in intestinal crypts: a wild-type stem cell replaces its neighbour about half
  // the time, so neither gains, and a mutant one that wins more often still loses more often
  // than not. The `replace` values on the changes below are the tilt away from even.
  replaceBase: 500000,

  // Most divisions pass on nothing new. Of those that do, most changes do nothing either: the
  // weights below put four fifths of hits on a passenger. Over a lifetime at the lifelike
  // setting a breast should collect a handful of mutant lineages and almost never a cancer,
  // which is the point the extinction log has to make.
  hits: { perDivision: 350, rarity: [0.02, 0.1, 0.3, 1, 3] },

  changes: [
    // ---- passengers: the common case
    {
      id: 'breast-passenger',
      label: 'passenger change (no effect)',
      weight: 792,
      mods: {},
    },

    // ---- growth signalling: the luminal route
    {
      // The commonest driver in oestrogen-receptor-positive breast cancer. PI3K signalling
      // keeps the cell dividing without the signal it should be waiting for.
      id: 'breast-pik3ca',
      label: 'PIK3CA: divides without waiting for a signal, and holds ground',
      weight: 38,
      mods: { divide: 6000, replace: 120000 },
    },
    {
      // PTEN loss reaches the same pathway from the other side.
      id: 'breast-pten',
      label: 'PTEN lost: the same growth pathway, left on',
      weight: 8,
      mods: { divide: 8000, replace: 130000 },
    },
    {
      // Extra copies of the HER2 receptor. The strongest single push on division here, and the
      // change that makes a lesion grow visibly faster than its neighbours.
      id: 'breast-erbb2',
      label: 'ERBB2 amplified (HER2): a strong, constant growth signal',
      weight: 12,
      mods: { divide: 14000, replace: 200000 },
    },
    {
      id: 'breast-ccnd1',
      label: 'CCND1 amplified (cyclin D1): enters the cell cycle more readily',
      weight: 14,
      mods: { divide: 7000, replace: 100000 },
    },
    {
      id: 'breast-myc',
      label: 'MYC amplified: divides more and ignores crowding',
      weight: 10,
      mods: { divide: 6000, crowd: 1, replace: 100000 },
    },

    // ---- losing the brakes
    {
      // Both copies have to go for a tumour suppressor to count (Knudson 1971). The engine has
      // no two-hit logic yet, so this change stands for the loss of the second copy and is
      // weighted to match how often TP53 ends up lost, not how often a single hit lands.
      id: 'breast-tp53',
      label: 'TP53 lost: survives damage and low oxygen, ignores crowding',
      weight: 32,
      mods: { lowOxygen: 90, crowd: 1, replace: 60000 },
    },
    {
      id: 'breast-cdkn2a',
      label: 'CDKN2A lost: no longer stops when crowded',
      weight: 8,
      mods: { crowd: 1, divide: 4000, replace: 80000 },
    },

    // ---- living in a filled duct
    {
      // Cells in the middle of a filled duct are furthest from the blood supply. Those that
      // switch to glycolysis keep going where their neighbours stall, which is why a full duct
      // selects for this change rather than causing it.
      id: 'breast-glycolysis',
      label: 'glycolytic switch: keeps dividing where oxygen runs short',
      weight: 20,
      mods: { lowOxygen: 120 },
    },
    {
      // Luminal cells that lose their anchorage normally die. Surviving detachment is what lets
      // a group hold the middle of a duct and pile up there instead of being shed into it, and
      // it is the step that turns a thickened lining into a lesion that fills the duct.
      id: 'breast-anoikis',
      label: 'survives detachment: piles up in the lumen instead of being shed',
      weight: 16,
      mods: { shed: 3000, spread: 1 },
    },

    // ---- losing the shape of the tissue
    {
      // E-cadherin loss defines lobular carcinoma: the cells stop holding to each other and
      // stop forming an ordered sheet. Here that shows as daughters settling in open lumen.
      id: 'breast-cdh1',
      label: 'CDH1 lost (lobular): cells no longer hold together in a sheet',
      weight: 14,
      mods: { spread: 1 },
    },
    // ---- getting out of the duct
    {
      // Proteases break down the myoepithelial layer and the basement membrane under it. On its
      // own this opens a hole and nothing more: the cells still cannot live outside the duct,
      // and the layer repairs itself wherever the clone is not actively working on it.
      id: 'breast-protease',
      label: 'proteases: wears down the layer around the duct',
      weight: 14,
      mods: { dissolve: 7000 },
    },
    {
      // Surviving and growing in stroma is a separate step from making the hole, so this change
      // on its own gets a clone nowhere: measured over four years it never leaves the duct,
      // because the layer closes its own gaps faster than they appear. The route where the
      // surroundings give way before the cells do needs a stroma that can act, which is listed
      // as missing below.
      id: 'breast-invasive',
      label: 'invasive: lives and grows outside the duct',
      weight: 10,
      mods: { invade: 1, divide: 2000 },
    },
    {
      // GATA3 keeps a luminal cell luminal. Mutated, cells stay in the dividing compartment
      // instead of maturing and leaving.
      id: 'breast-gata3',
      label: 'GATA3: stays in the dividing compartment instead of maturing',
      weight: 12,
      mods: { divide: 3000, shed: 2500, replace: 50000 },
    },
  ],

  // Lineage sizes worth stopping for: a foothold in a duct wall, a colonised stretch of duct,
  // a duct filled end to end, and a lesion across several ducts or a lobule.
  milestones: [20, 120, 500, 1500],
};

export const RARITY_LABELS = ['lifelike', 'rare', 'uncommon', 'compressed', 'frequent'];
export const DEFAULT_RARITY = 3;

// What these numbers do, measured on this engine. A reviewer should be able to check each one.
//
// - Healthy tissue holds. With hits off, the lining settles at about 93% of its starting size
//   within three years and stays there out to ten, with no debris and no second lineage.
//   Contests never fire in healthy tissue, because all of it is one lineage.
// - The myoepithelial layer keeps itself up. Punch sixty scattered holes in it and fifty are
//   closed within a year, with no lineage involved. That is what makes getting out a race.
// - Oxygen never stops healthy tissue. The lowest-supplied lined tile over the layout seeds the
//   test suite uses is 368, above the `hypoxia` of 300.
// - Most lineages fail. Over a 90-year life at the lifelike setting a run opens one or two
//   lineages, the largest reaching a tile or two, and loses all of them. At the compressed
//   setting it opens about 60, of which the largest has run from 120 to 960 tiles, and at the
//   frequent setting about 200, where the largest has run from 250 to 1,220.
// - Stacking is what builds a lesion. One change is rarely enough: a group carrying anoikis
//   resistance, TP53 loss and ERBB2 together passes 590 tiles in ten years and 2,600 in forty,
//   and goes hypoxic and then necrotic at its centre on the way.
// - The centre of a lesion runs out of oxygen. Measured on that grown lesion, 3% of its cells
//   one tile in are below `hypoxia` and cannot divide, 15% three tiles in and 41% four tiles
//   in, with debris where cells have died outright.
// - Getting out takes both abilities and neither alone. Planted beside the layer and followed
//   for four years, that same group with proteases opens holes in the layer and never leaves
//   the duct; with the invasive change and no proteases it never leaves either, because the
//   layer closes its gaps faster than they appear; with both it is in the stroma inside three
//   years and at a vessel by day 1,178.
//
// One thing this file cannot yet do, and it is worth knowing before anyone plays the sandbox
// expecting a cancer. Across six 90-year runs, three at the compressed setting and three at
// the frequent one, no lineage escaped on its own. Lesions reached 1,200 tiles and stayed in
// their ducts. The reason is structural rather than a matter of weights: a clone has to be
// touching the myoepithelial bed before proteases can do anything, and a clone that fills a
// duct grows inwards into the lumen, away from it. Doubling the weights on the two invasion
// changes did not produce a single escape, so they are left where the rest of the list put
// them. Invasion is reachable by stacking changes deliberately, which is what the mutate tool
// and the scenario starts are for, and it will want either a reason for clones to spread along
// the lining or a stroma that can weaken the layer from the outside before it happens by itself.

// Mechanisms this file needs and the engine does not have yet. Each wants its own modifier,
// its own tests and an issue of its own before any change here can claim it.
//
// - Two hits for a tumour suppressor. TP53, PTEN, CDKN2A and the BRCA genes only count when
//   both copies are gone, and an inherited first hit is what makes a carrier different.
// - A stroma that acts. Fibroblasts should be able to weaken the myoepithelial layer from the
//   outside, which is the DCIS route where the surroundings give way before the cells do, and
//   the layer should answer to inflammation and to the immune cells around it.
// - What happens after escape. The tick is recorded; where those cells would settle, and what
//   the report shows for it, is still to build.
// - Hormones. Oestrogen and progesterone drive the breast's growth signal; the menstrual
//   cycle, pregnancy, menopause and HRT all move it, and hormone blocking is a treatment.
// - Oncogene-induced senescence. A strong oncogene on its own should mostly stall a cell, so
//   progression needs a brake to be lost as well.
// - Immune cells. Neoantigens, killing, exhaustion, and the regulatory T cells and repair
//   macrophages that make a dense infiltrate help a luminal tumour rather than fight it.
// - Acidity, nutrients, pressure and new vessels. The glycolytic switch above should acidify
//   its surroundings and kill normal neighbours; today it only tolerates low oxygen.
// - Subtypes. Luminal, HER2, basal-like and lobular should be read off a lineage's genes and
//   shown in the traits panel, and should decide where a tumour would spread.
