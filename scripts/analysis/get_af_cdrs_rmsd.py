#!/usr/bin/env python3
"""
Usage:
  python3 get_af_cdrs_rmsd.py <true_ab_file> <true_heavy_chain_id> <af_ab_file> <af_heavy_chain_id> [scheme]

Example:
  python3 get_af_cdrs_rmsd.py true.pdb H af.cif H imgt
"""

import os
import sys
import math
import argparse
from typing import List, Dict, Tuple

import numpy as np
from Bio.PDB import PDBParser, MMCIFParser, Superimposer
from Bio.SeqUtils import seq1

from abnumber import Chain as AbNumberChain


def load_structure(path: str):
    ext = os.path.splitext(path)[1].lower()
    parser = MMCIFParser(QUIET=True) if ext in [".cif", ".mmcif"] else PDBParser(QUIET=True)
    return parser.get_structure("struct", path)


def get_chain(structure, chain_id: str):
    model = next(structure.get_models())
    if chain_id not in model:
        available = [c.id for c in model.get_chains()]
        raise ValueError(f"Chain '{chain_id}' not found. Available: {available}")
    return model[chain_id]


def is_protein_residue(res) -> bool:
    hetflag, resseq, icode = res.get_id()
    if hetflag != " ":
        return False
    # Must have at least CA to be useful
    return True


def chain_residues_and_seq(chain) -> Tuple[List, str]:
    residues = []
    seq_chars = []
    for res in chain.get_residues():
        if not is_protein_residue(res):
            continue
        resname = res.get_resname()
        aa = seq1(resname, custom_map={"MSE": "M"}, undef_code="X")
        if aa == "X":
            # skip non-standard/unknown residues
            continue
        residues.append(res)
        seq_chars.append(aa)
    return residues, "".join(seq_chars)


def cdr_indices_from_abnumber(seq: str, scheme: str):
    """
    Returns 0-based indices into seq for CDR1/2/3 (heavy chain),
    using abnumber Chain.propertyregions.
    """
    ch = AbNumberChain(seq, scheme=scheme)
    regions = ch.regions

    # abnumber may only number a subsequence of seq; find the offset
    numbered_seq = ch.seq
    offset = seq.find(numbered_seq)
    if offset == -1:
        raise RuntimeError("Could not align abnumber-numbered sequence to input sequence")

    cdrs = {"CDR1": [], "CDR2": [], "CDR3": []}

    idx = 0
    for region_name, region_dict in regions.items():
        for pos, aa in region_dict.items():
            if aa == '-':
                continue
            if region_name in cdrs:
                cdrs[region_name].append(offset + idx)
            idx += 1

    if not all(cdrs.values()):
        raise RuntimeError("Failed to extract CDR indices from propertyregions")

    for cdr_idxs, cdr_seq in zip([cdrs["CDR1"], cdrs["CDR2"], cdrs["CDR3"]], [ch.cdr1_seq, ch.cdr2_seq, ch.cdr3_seq]):
        extracted = "".join([seq[i] for i in cdr_idxs])
        assert extracted == cdr_seq, f"CDR mismatch: extracted '{extracted}' != expected '{cdr_seq}'"

    return cdrs


def superimpose_af_to_true(true_res: List, af_res: List) -> float:
    """
    Superimpose AF chain onto TRUE using paired residues by index (CA atoms).
    Applies the transform to the entire AF structure (same model).
    Returns the fit RMSD (Å).
    """
    n = min(len(true_res), len(af_res))
    true_atoms = []
    af_atoms = []

    for i in range(n):
        rt, ra = true_res[i], af_res[i]
        if "CA" in rt and "CA" in ra:
            true_atoms.append(rt["CA"])
            af_atoms.append(ra["CA"])

    if len(true_atoms) < 5:
        raise ValueError(f"Not enough paired CA atoms for superposition (got {len(true_atoms)}).")

    sup = Superimposer()
    sup.set_atoms(true_atoms, af_atoms)

    # Apply to all atoms in the AF model (so RMSDs below are in the aligned frame)
    af_model = af_atoms[0].get_parent().get_parent().get_parent()  # residue->chain->model
    sup.apply(list(af_model.get_atoms()))

    return float(sup.rms)


def rmsd(P: np.ndarray, Q: np.ndarray) -> float:
    if P.shape != Q.shape or P.shape[0] == 0:
        return float("nan")
    d = P - Q
    return float(math.sqrt(np.sum(d * d) / P.shape[0]))


def cdr_coords(true_res: List, af_res: List, idxs: List[int], mode: str) -> Tuple[np.ndarray, np.ndarray, int]:
    """
    mode: 'ca' or 'all'
    Paired residues by index.
    all-atom uses intersection of atom names within each residue pair.
    """
    n = min(len(true_res), len(af_res))
    P, Q = [], []
    matched = 0

    for i in idxs:
        if i >= n:
            continue
        rt, ra = true_res[i], af_res[i]

        if mode == "ca":
            if "CA" in rt and "CA" in ra:
                P.append(rt["CA"].get_coord())
                Q.append(ra["CA"].get_coord())
                matched += 1
        else:
            t_atoms = {a.get_id(): a for a in rt.get_atoms()}
            a_atoms = {a.get_id(): a for a in ra.get_atoms()}
            common = sorted(set(t_atoms.keys()) & set(a_atoms.keys()))
            for name in common:
                P.append(t_atoms[name].get_coord())
                Q.append(a_atoms[name].get_coord())
                matched += 1

    if matched == 0:
        return np.zeros((0, 3)), np.zeros((0, 3)), 0
    return np.vstack(P), np.vstack(Q), matched


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("true_ab_file")
    ap.add_argument("true_heavy_chain_id")
    ap.add_argument("af_ab_file")
    ap.add_argument("af_heavy_chain_id")
    ap.add_argument("scheme", nargs="?", default="imgt", help="imgt, chothia, kabat, martin, ...")
    args = ap.parse_args()

    true_struct = load_structure(args.true_ab_file)
    af_struct = load_structure(args.af_ab_file)

    true_chain = get_chain(true_struct, args.true_heavy_chain_id)
    af_chain = get_chain(af_struct, args.af_heavy_chain_id)

    true_res, true_seq = chain_residues_and_seq(true_chain)
    af_res, af_seq = chain_residues_and_seq(af_chain)

    if not true_seq or not af_seq:
        raise ValueError("Failed to extract heavy-chain sequence from one or both structures.")

    # Optional sanity check: same length/sequence (can be strict or lenient)
    if true_seq != af_seq:
        # No alignment requested; warn but continue with index pairing
        print("WARNING: Extracted sequences differ. Proceeding without alignment (index pairing).", file=sys.stderr)

    # CDRs from TRUE sequence
    cdrs = cdr_indices_from_abnumber(true_seq, args.scheme)

    # Superimpose
    fit_rms = superimpose_af_to_true(true_res, af_res)

    print(f"Scheme: {args.scheme}")
    print(f"True: {args.true_ab_file} chain {args.true_heavy_chain_id}")
    print(f"AF:   {args.af_ab_file} chain {args.af_heavy_chain_id}")
    print(f"Fit RMSD (heavy-chain CA, paired-by-index): {fit_rms:.3f} Å\n")

    print(f"{'CDR':<5} {'N_CA':>6} {'CA_RMSD(Å)':>12} {'N_all':>7} {'AllAtom_RMSD(Å)':>18}")
    print("-" * 54)

    for name in ["CDR1", "CDR2", "CDR3"]:
        idxs = cdrs[name]
        Pca, Qca, nca = cdr_coords(true_res, af_res, idxs, mode="ca")
        Pall, Qall, nall = cdr_coords(true_res, af_res, idxs, mode="all")

        r_ca = rmsd(Pca, Qca)
        r_all = rmsd(Pall, Qall)

        ca_s = f"{r_ca:.3f}" if not math.isnan(r_ca) else "nan"
        all_s = f"{r_all:.3f}" if not math.isnan(r_all) else "nan"

        print(f"{name:<5} {nca:6d} {ca_s:>12} {nall:7d} {all_s:>18}")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(1)
