"""Validate the Paper 1 preregistration protocol (v1.3.0, PREREG-05 Acceptance Patch).

Checks
------
* every required field exists and is non-empty;
* the three anomaly layers are defined and conditional-response is explicitly NOT relational;
* the group system A1/A2/A_cap/B1/B2/C1/C2/D/E is complete, with A2 the primary univariate
  comparator and B2 the relational model compared against A2, A_cap, D and E;
* exactly four H2 comparison families exist (H2-A, H2-D, H2-E, H2-CAP);
* statistics are complete: 5000 bootstrap / permutation reps, Holm families, per-dataset block
  lengths and the frozen seeds;
* event evaluation is enabled with point_adjust disabled and the minimum-events rule;
* H1 block partition is consistent with the data fingerprints (mean block length in range);
* the RQ2 window is fixed at 128 and equals the middle of the 32/128/512 span grid;
* the quantile method is linear and the historical audit numbers are recorded;
* governance is NOT_GRANTED and the guard refuses formal experiments;
* the revision hash is computed and recorded (final sealing deferred).

Usage
-----
    python scripts/validate_protocol.py            # verify only
    python scripts/validate_protocol.py --record-hash  # record the unsealed revision hash

Writes `results/preregistration/protocol_validation_v1_1.json`.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402
from src.protocol import (  # noqa: E402
    DEFAULT_PROTOCOL_PATH, ExperimentNotAuthorised, assert_experiment_authorised,
    compute_protocol_hash, get, hash_record_path, load_yaml, missing_fields,
)

OUT = RESULTS / "preregistration" / "protocol_validation_v1_3_patch.json"
RESULTS_DIR = RESULTS / "preregistration"
FINGERPRINTS = RESULTS_DIR / "data_fingerprints.json"
BASELINE = RESULTS_DIR / "revision_baseline.json"
LOADER = Path(r"D:/第三篇论文/src/datasets/loader.py")
EXPECTED_GROUPS = {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2", "D", "E"}


def check(name: str, ok: bool, detail) -> dict:
    return {"check": name, "ok": bool(ok), "detail": detail}


def run_checks(doc: dict) -> list:
    checks = []
    checks.append(check("required fields present", not missing_fields(doc),
                        missing_fields(doc)))

    # ---- three layers
    cdef = get(doc, "research.anomaly_layers.conditional_response", {}) or {}
    rdef = get(doc, "research.anomaly_layers.relational", {}) or {}
    checks.append(check("three anomaly layers defined",
                        all(get(doc, f"research.anomaly_layers.{k}.definition")
                            for k in ("marginal", "conditional_response", "relational")),
                        list((get(doc, "research.anomaly_layers", {}) or {}).keys())))
    warn = str(cdef.get("explicit_warning", "")).upper()
    checks.append(check("conditional-response explicitly not relational",
                        "NOT RELATIONAL" in warn or "CONDITIONAL RESPONSE IS NOT" in warn, warn[:120]))
    checks.append(check("relational layer forbids using marginal/conditional scores",
                        "must not use" in str(rdef.get("input_scope", "")).lower(),
                        rdef.get("input_scope")))

    # ---- groups
    groups = get(doc, "research.groups", {}) or {}
    checks.append(check("group set complete", set(groups) == EXPECTED_GROUPS, sorted(groups)))
    a2 = groups.get("A2", {})
    b2 = groups.get("B2", {})
    checks.append(check("A2 is the primary univariate comparator",
                        "PRIMARY" in str(a2.get("role", "")).upper(), a2.get("role")))
    comp = str(b2.get("comparator", ""))
    checks.append(check("B2 compared against A2, A_cap, D and E",
                        all(x in comp for x in ("A2", "A_cap", "D", "E")), comp))
    checks.append(check("B2 is the relational layer", b2.get("level") == "relational",
                        b2.get("level")))
    checks.append(check("B1 is the conditional layer", groups.get("B1", {}).get("level") == "conditional",
                        groups.get("B1", {}).get("level")))

    # ---- H2 comparisons
    comps = get(doc, "research.primary_comparisons", []) or []
    rights = sorted(c["right"] for c in comps)
    checks.append(check("four H2 primary comparisons", len(comps) == 4,
                        [c.get("id") for c in comps]))
    checks.append(check("all H2 comparisons use B2 as the left side and {A2,D,E,A_cap} as right",
                        all(c.get("left") == "B2" for c in comps)
                        and rights == ["A2", "A_cap", "D", "E"], rights))
    checks.append(check("H2 families are unique",
                        len({c.get("family") for c in comps}) == len(comps),
                        [c.get("family") for c in comps]))
    conds = list(get(doc, "research.hypothesis_ids.h2_necessary_conditions", []) or [])
    checks.append(check("H2 necessary conditions = H2-A/D/E/CAP",
                        sorted(conds) == sorted(["H2-A", "H2-D", "H2-E", "H2-CAP"]), conds))

    # ---- statistics
    st = get(doc, "research.statistics", {}) or {}
    checks.append(check("bootstrap reps = 5000", int(st.get("bootstrap_reps", 0)) == 5000,
                        st.get("bootstrap_reps")))
    checks.append(check("paired bootstrap enabled", st.get("paired") is True, st.get("paired")))
    checks.append(check("Holm within comparison families",
                        "Holm" in str(st.get("multiplicity", "")), st.get("multiplicity")))
    checks.append(check("unadjusted CI labelling required",
                        (get(doc, "reporting.unadjusted_ci_labelling") is True),
                        get(doc, "reporting.unadjusted_ci_labelling")))
    checks.append(check("Cliffs delta effect size", "Cliffs" in str(st.get("effect_size", "")),
                        st.get("effect_size")))
    checks.append(check("win/tie/loss reported", st.get("win_tie_loss") is True,
                        st.get("win_tie_loss")))

    # ---- block lengths vs datasets
    ds = [d["name"] for d in get(doc, "data.datasets", [])]
    bl = st.get("block_lengths_steps", {}) or {}
    checks.append(check("block lengths defined for all five datasets",
                        sorted(bl) == sorted(ds), bl))
    checks.append(check("block lengths within [10, 2000] clamp",
                        all(10 <= int(v) <= 2000 for v in bl.values()), bl))

    # ---- H1 permutation
    sh = get(doc, "data.window_definition.rq1_circular_shift", {}) or {}
    checks.append(check("H1 permutation reps = 5000", int(sh.get("n_permutations", 0)) == 5000,
                        sh.get("n_permutations")))
    checks.append(check("H1 permutation seed recorded", int(sh.get("random_seed", 0)) == 2027,
                        sh.get("random_seed")))
    checks.append(check("H1 null is circular shift, not iid shuffle",
                        "circularly shifted" in str(sh.get("operation", "")).lower()
                        and "i.i.d." in str(sh.get("forbidden", "")).lower(),
                        sh.get("operation")))
    bp = get(doc, "data.window_definition.rq1_block_partition", {}) or {}
    checks.append(check("H1 block partition uses integer boundaries over all Fit rows",
                        "floor(i * n_fit / 10)" in str(bp.get("rule", "")),
                        bp.get("boundary_rule")))
    # mean block length check against the fingerprints
    mean_ok, mean_detail = True, {}
    if FINGERPRINTS.is_file():
        fp = json.loads(FINGERPRINTS.read_text(encoding="utf-8"))
        lo, hi = int(bp.get("mean_block_len_min", 0)), int(bp.get("mean_block_len_max", 0))
        for name in ds:
            rec = ((fp.get("datasets") or {}).get(name) or {}).get("split") or {}
            t = rec.get("official_train_rows")
            if not t:
                mean_ok = False
                mean_detail[name] = "missing train rows"
                continue
            mean_len = int(t * 0.9) / 10.0
            mean_detail[name] = round(mean_len, 1)
            if not (lo <= mean_len <= hi):
                mean_ok = False
        checks.append(check("mean H1 block length inside the frozen [min,max] range",
                            mean_ok, {"mean_block_len": mean_detail, "range": [lo, hi]}))
    else:
        checks.append(check("fingerprint manifest exists", False, str(FINGERPRINTS)))

    # ---- windows
    checks.append(check("RQ2 window fixed at 128",
                        int(get(doc, "data.window_definition.rq2_relation_window_steps", 0)) == 128,
                        get(doc, "data.window_definition.rq2_relation_window_steps")))
    grid = [int(x) for x in get(doc, "data.window_definition.span_grid_steps", [])]
    checks.append(check("span grid = [32, 128, 512] and 128 is its middle",
                        grid == [32, 128, 512] and grid[1] == 128, grid))
    checks.append(check("RQ3 short/long = 32/512",
                        int(get(doc, "data.window_definition.rq3_short_steps", 0)) == 32
                        and int(get(doc, "data.window_definition.rq3_long_steps", 0)) == 512,
                        [get(doc, "data.window_definition.rq3_short_steps"),
                         get(doc, "data.window_definition.rq3_long_steps")]))

    # ---- event evaluation
    ev = get(doc, "evaluation.event_evaluation", {}) or {}
    checks.append(check("event evaluation enabled", ev.get("enabled") is True, ev.get("enabled")))
    checks.append(check("point adjustment disabled", ev.get("point_adjust") is False,
                        ev.get("point_adjust")))
    checks.append(check("minimum events = 5", int(ev.get("minimum_events", 0)) == 5,
                        ev.get("minimum_events")))
    checks.append(check("event merge/dedup/delay rules present",
                        all(k in ev for k in ("alarm_merging", "duplicate_rule", "hit_definition",
                                              "detection_delay", "event_bootstrap")),
                        sorted(ev.keys())))
    checks.append(check("event bootstrap reps = 5000",
                        int((ev.get("event_bootstrap") or {}).get("n_reps", 0)) == 5000,
                        (ev.get("event_bootstrap") or {}).get("n_reps")))

    # ---- quantile method + historical audit
    cal = str(get(doc, "evaluation.calibration_protocol", ""))
    checks.append(check("quantile method is linear", "linear" in cal, cal))
    qa = get(doc, "evaluation.quantile_audit", {}) or {}
    audit_ok = False
    audit_detail = qa
    if BASELINE.is_file():
        base = json.loads(BASELINE.read_text(encoding="utf-8"))
        q = base.get("quantile_audit") or {}
        audit_detail = {"linear_exact": q.get("linear_exact"), "higher_exact": q.get("higher_exact")}
        audit_ok = (q.get("linear_exact") == 430 and q.get("higher_exact", 0) < 430
                    and "linear" in str(qa.get("historical_method_verified", "")))
    checks.append(check("historical 430-run quantile audit supports linear", audit_ok, audit_detail))
    checks.append(check("protocol forbids mixing 'higher'",
                        "never mixed" in str(qa.get("mixing_rule", "")).lower(),
                        qa.get("mixing_rule")))

    # ---- support rules
    sr = get(doc, "research.support_rules", {}) or {}
    checks.append(check("support rules for H1/H2-A/H2-D/H2-E/H2-CAP/H3/H4 present",
                        all(k in sr for k in ("H1", "H2-A", "H2-D", "H2-E", "H2-CAP", "H3", "H4")),
                        sorted(sr)))
    checks.append(check("H2 overall rule requires all four conditions",
                        all(x in str(sr.get("H2_overall", "")) for x in
                            ("all four", "identifiability", "leakage")), sr.get("H2_overall")))
    checks.append(check("non-support rules present (B1-only / capacity / random)",
                        all(x in str(get(doc, "research.non_support_rules.H2", ""))
                            for x in ("B1", "capacity", "random")),
                        get(doc, "research.non_support_rules.H2")))

    # ---- relationships
    est = get(doc, "relationships.estimators", {}) or {}
    checks.append(check("relationship estimators include robust option",
                        any("winsor" in str(v.get("type", "")).lower()
                            or "spearman" in str(v.get("type", "")).lower()
                            for v in est.values()), list(est)))
    diag = get(doc, "relationships.marginal_contamination_diagnostics", {}) or {}
    checks.append(check("five marginal-contamination diagnostics present", len(diag) == 5,
                        list(diag)))

    # ---- v1.2 revision checks: R1 partitioning
    ver = str(get(doc, "protocol.protocol_version", ""))
    checks.append(check("protocol version is v1.3.x", ver.startswith("p1-nrs-prereg-v1.3"), ver))
    bp = get(doc, "data.window_definition.rq1_block_partition", {}) or {}
    checks.append(check("R1: edges formula frozen",
                        "floor(i * n_fit / 10)" in str(bp.get("boundary_rule", "")),
                        bp.get("boundary_rule")))
    checks.append(check("R1: remainder distributed by formula (no last-block claim)",
                        "never all assigned to the last block"
                        in str(bp.get("remainder_rule", "")), bp.get("remainder_rule")))
    checks.append(check("R1: 103-row example matches the formula",
                        bp.get("example_103_lengths") == [10, 10, 10, 11, 10, 10, 11, 10, 10, 11],
                        bp.get("example_103_lengths")))
    try:
        from src.relationships.stability import h1_identifiability, h1_partition
        p103 = h1_partition(103, 10)
        impl_ok = (p103["lengths"] == bp.get("example_103_lengths")
                   and h1_identifiability(5000)["identifiable"] is True)
    except Exception:  # pragma: no cover
        impl_ok = False
    checks.append(check("R1: implementation matches the frozen partition", impl_ok, ""))

    # ---- PREREG-04 (v1.3): H1 permutation implementation
    cs = get(doc, "data.window_definition.rq1_circular_shift", {}) or {}
    checks.append(check("v1.3 H1: shift sampling is inclusive uniform integer",
                        "INCLUSIVE" in str(cs.get("shift_distribution", "")).upper()
                        and "UniformInteger" in str(cs.get("shift_sampling", "")),
                        cs.get("shift_sampling")))
    checks.append(check("v1.3 H1: reject rule for n_fit <= 2*block_len",
                        "NOT_IDENTIFIABLE" in str(cs.get("reject_rule", "")), cs.get("reject_rule")))
    checks.append(check("v1.3 H1: run record fields include shift bounds and counts",
                        all(k in (cs.get("run_record_fields") or []) for k in
                            ("n_permutations_requested", "n_permutations_effective",
                             "n_permutations_failed", "seed", "block_len", "shift_min",
                             "shift_max", "shift_distribution", "permutation_failures")),
                        cs.get("run_record_fields")))
    checks.append(check("v1.3 H1: implementation path declared",
                        "src/relationships/stability.py" in str(cs.get("implementation", "")), ""))
    try:
        from src.relationships.stability import (
            PROTOCOL_H1_N_PERMUTATIONS, PROTOCOL_H1_SEED, h1_shift_range)
        h1_ok = (PROTOCOL_H1_N_PERMUTATIONS == int(cs.get("n_permutations", 0))
                 and PROTOCOL_H1_SEED == int(cs.get("random_seed", 0))
                 and h1_shift_range(1000, 100) == (100, 900))
    except Exception:  # pragma: no cover
        h1_ok = False
    checks.append(check("v1.3 H1: code constants and shift range match YAML", h1_ok, ""))

    # ---- PREREG-04 (v1.3): FPR one-sided bootstrap test
    st_fpr = get(doc, "evaluation.fpr_non_inferiority.statistical_test", {}) or {}
    checks.append(check("v1.3 FPR: one-sided paired block bootstrap declared",
                        "one-sided" in str(st_fpr.get("method", "")).lower()
                        and st_fpr.get("bootstrap_type") == "paired_non_overlapping_block_bootstrap",
                        st_fpr.get("method")))
    checks.append(check("v1.3 FPR: alpha one-sided frozen at 0.05",
                        float(st_fpr.get("alpha_one_sided", 0)) == 0.05, st_fpr.get("alpha_one_sided")))
    checks.append(check("v1.3 FPR: decision uses upper confidence bound",
                        "U_{0.95}" in str(st_fpr.get("decision_rule", "")), st_fpr.get("decision_rule")))
    checks.append(check("v1.3 FPR: block-max recomputed per replicate",
                        "recomputed inside every bootstrap replicate"
                        in str(st_fpr.get("block_max_rule", "")), ""))
    checks.append(check("v1.3 FPR: point-estimate and unpaired bootstrap forbidden",
                        any("point-estimate" in str(x) for x in (st_fpr.get("forbidden") or []))
                        and any("unpaired" in str(x) for x in (st_fpr.get("forbidden") or [])), ""))
    try:
        from src.evaluation.noninferiority import DEFAULT_ALPHA, METRIC_KEYS
        nf_ok = (DEFAULT_ALPHA == 0.05 and set(METRIC_KEYS) == set(
            (st_fpr.get("metric_keys") or {}).keys()))
    except Exception:  # pragma: no cover
        nf_ok = False
    checks.append(check("v1.3 FPR: code alpha/metric keys match YAML", nf_ok, ""))

    # ---- PREREG-04 (v1.3): seed aggregation and effect size
    sau = get(doc, "research.seed_and_statistical_unit.seed_aggregation", {}) or {}
    checks.append(check("v1.3 seed aggregation order frozen",
                        sau.get("d_e_ap_aggregation_order") == "per_seed_delta_then_mean",
                        sau.get("d_e_ap_aggregation_order")))
    checks.append(check("v1.3 D/E bootstrap applies identical indices to all seeds",
                        "ALL five seed" in str(sau.get("d_e_bootstrap_order", "")),
                        sau.get("d_e_bootstrap_order")))
    esp = get(doc, "research.seed_and_statistical_unit.effect_size_policy", {}) or {}
    checks.append(check("v1.3 effect size: Cliff's delta NOT_ESTIMABLE",
                        "NOT_ESTIMABLE" in str(esp.get("cliffs_delta", "")), esp.get("cliffs_delta")))
    checks.append(check("v1.3 effect size: bootstrap replicates/seeds are not samples",
                        esp.get("bootstrap_replicates_are_not_samples") is True
                        and esp.get("seeds_are_not_samples") is True, ""))
    try:
        from src.evaluation.statistics import SEED_AGGREGATION_ORDER, paired_effect_summary
        eff_ok = (SEED_AGGREGATION_ORDER == sau.get("d_e_ap_aggregation_order")
                  and paired_effect_summary({"x": 0.1})["cliffs_delta_status"] == "NOT_ESTIMABLE")
    except Exception:  # pragma: no cover
        eff_ok = False
    checks.append(check("v1.3 effect size/seed code matches YAML", eff_ok, ""))

    # ---- R2 seed / statistical unit
    su = get(doc, "research.seed_and_statistical_unit", {}) or {}
    checks.append(check("R2: primary unit is the dataset",
                        su.get("primary_unit") == "dataset", su.get("primary_unit")))
    checks.append(check("R2: uncertainty unit is paired time-block bootstrap",
                        su.get("uncertainty_unit") == "paired_time_block_bootstrap",
                        su.get("uncertainty_unit")))
    checks.append(check("R2: deterministic groups exclude D/E",
                        set(su.get("deterministic_groups") or [])
                        == {"A1", "A2", "A_cap", "B1", "B2", "C1", "C2"},
                        su.get("deterministic_groups")))
    checks.append(check("R2: stochastic groups are D and E",
                        set(su.get("stochastic_groups") or []) == {"D", "E"},
                        su.get("stochastic_groups")))
    checks.append(check("R2: seeds are never independent replicates",
                        "NEVER" in str(su.get("seed_role", "")).upper(), su.get("seed_role")))
    checks.append(check("R2: pseudo-replication forbidden",
                        "copying" in str(su.get("prohibition", "")).lower(),
                        su.get("prohibition")))

    # ---- R3 event matching semantics
    ev = get(doc, "evaluation.event_evaluation", {}) or {}
    hit = str(ev.get("hit_definition", ""))
    checks.append(check("R3: hit window is [event_start, event_start+tol]",
                        "event_start <= alarm_start <= event_start + delay_tolerance_steps" in hit,
                        hit))
    checks.append(check("R3: late alarms never counted as hits",
                        "not counts as successful detections" in str(ev.get("late_alarms_policy", ""))
                        or "not counted" in str(ev.get("late_alarms_policy", "")).lower(),
                        ev.get("late_alarms_policy")))
    checks.append(check("R3: maximum-cardinality matching with min-delay tie-break",
                        "maximum-cardinality" in str(ev.get("matching_algorithm", "")).lower()
                        and "minimum total delay" in str(ev.get("matching_algorithm", "")).lower(),
                        ev.get("matching_algorithm")))
    checks.append(check("R3: event bootstrap scope is recall only",
                        "recall_only" in str((ev.get("event_bootstrap") or {}).get("scope", "")),
                        (ev.get("event_bootstrap") or {}).get("scope")))
    checks.append(check("N2: required event counts and details present",
                        len(ev.get("required_counts") or []) >= 7
                        and len(ev.get("required_details") or []) >= 8, ""))

    # ---- R4 FPR non-inferiority
    fpr = get(doc, "evaluation.fpr_non_inferiority", {}) or {}
    checks.append(check("R4: non-inferiority marked BLOCKED_PENDING_OWNER_DECISION",
                        fpr.get("status") == "BLOCKED_PENDING_OWNER_DECISION", fpr.get("status")))
    checks.append(check("R4: margin is null until owner decides", fpr.get("margin") is None,
                        fpr.get("margin")))
    checks.append(check("R4: margin must be frozen before test inspection",
                        "before any test result" in str(fpr.get("freeze_policy", "")),
                        fpr.get("freeze_policy")))
    checks.append(check("R4: non-significance cannot be used as evidence",
                        fpr.get("cannot_use_nonsignificance") is True, ""))
    checks.append(check("R4: decision matrix A-E present",
                        set((fpr.get("decision_matrix") or {}).keys()) == {"A", "B", "C", "D", "E"},
                        list((fpr.get("decision_matrix") or {}).keys())))
    checks.append(check("R4: four candidate margin schemes present",
                        set((fpr.get("candidate_schemes") or {}).keys())
                        == {"absolute_delta", "relative_ratio", "burden_per_10k", "block_max"},
                        list((fpr.get("candidate_schemes") or {}).keys())))

    # ---- R5 capacity matching
    cap = get(doc, "research.groups_capacity", {}) or {}
    checks.append(check("R5: four capacity dimensions separated",
                        set((cap.get("dimensions") or {}).keys())
                        == {"parameter_count", "effective_dof", "compute_budget",
                            "input_information"}, list((cap.get("dimensions") or {}).keys())))
    checks.append(check("R5: A_cap not-identifiable rule present",
                        "NOT_IDENTIFIABLE" in str(cap.get("a_cap_not_identifiable_rule", "")),
                        cap.get("a_cap_not_identifiable_rule")))
    checks.append(check("R5: fabrication of parameters forbidden",
                        "fabricate" in str(cap.get("prohibition", "")).lower(),
                        cap.get("prohibition")))

    # ---- N1 bootstrap contract
    st = get(doc, "research.statistics", {}) or {}
    bc = st.get("bootstrap_contract", {}) or {}
    checks.append(check("N1: bootstrap type named exactly",
                        st.get("bootstrap_type") == "paired_non_overlapping_block_bootstrap",
                        st.get("bootstrap_type")))
    checks.append(check("N1: contract states pairing / invalid / reps semantics",
                        all(k in bc for k in ("pairing", "invalid_sample_policy",
                                              "n_reps_semantics", "not_supported")),
                        sorted(bc)))
    try:
        from src.evaluation.statistics import bootstrap_contract
        checks.append(check("N1: code contract matches YAML",
                            bootstrap_contract()["bootstrap_type"] == st.get("bootstrap_type"), ""))
    except Exception:  # pragma: no cover
        checks.append(check("N1: code contract matches YAML", False, "import failed"))

    # ---- PREREG-05 Acceptance Patch checks
    checks.append(check("v1.3 patch: H1 p-value denominator fixed at 5001",
                        int(get(doc, "data.window_definition.rq1_circular_shift.p_value_denominator", 0)) == 5001,
                        get(doc, "data.window_definition.rq1_circular_shift.p_value_denominator")))
    checks.append(check("v1.3 patch: all 5000 permutations required",
                        get(doc, "data.window_definition.rq1_circular_shift.all_permutations_required") is True, ""))
    checks.append(check("v1.3 patch: failure rule -> NOT_IDENTIFIABLE",
                        "NOT_IDENTIFIABLE" in str(get(doc, "data.window_definition.rq1_circular_shift.failure_rule", "")), ""))
    st = get(doc, "evaluation.fpr_non_inferiority.statistical_test", {}) or {}
    checks.append(check("v1.3 patch: FPR required metrics are all four",
                        set(st.get("required_metrics") or []) == {"abs", "rel", "burden", "block_max"},
                        st.get("required_metrics")))
    checks.append(check("v1.3 patch: empty/incomplete margin -> INVALID_CONFIGURATION",
                        "INVALID_CONFIGURATION" in str(st.get("margin_validation", "")), ""))
    checks.append(check("v1.3 patch: abs/burden unit consistency rule",
                        "10000 * margin_abs" in str(st.get("unit_consistency_rule", "")), ""))
    sau = get(doc, "research.seed_and_statistical_unit.seed_aggregation", {}) or {}
    checks.append(check("v1.3 patch: D/E required seeds 42-46",
                        sau.get("required_seeds") == [42, 43, 44, 45, 46], sau.get("required_seeds")))
    try:
        from src.evaluation.noninferiority import REQUIRED_FPR_METRICS
        from src.evaluation.statistics import REQUIRED_SEEDS
        from src.relationships.stability import evaluate_stability
        import inspect as _inspect
        patch_ok = (set(REQUIRED_FPR_METRICS) == {"abs", "rel", "burden", "block_max"}
                    and tuple(REQUIRED_SEEDS) == (42, 43, 44, 45, 46)
                    and "n_permutations" not in _inspect.signature(evaluate_stability).parameters
                    and "seed" not in _inspect.signature(evaluate_stability).parameters)
    except Exception:  # pragma: no cover
        patch_ok = False
    checks.append(check("v1.3 patch: code constants and formal-entry lock match YAML", patch_ok, ""))

    # ---- split & loader
    split = get(doc, "data.split_definition", {}) or {}
    checks.append(check("split is FB_v1.1_90_10", split.get("name") == "FB_v1.1_90_10",
                        split.get("name")))
    loader_ok, loader_detail = False, "loader not found"
    if LOADER.is_file():
        txt = LOADER.read_text(encoding="utf-8")
        ratios = {m.group(1): float(m.group(2))
                  for m in re.finditer(r'"(\w+)": dict\(fit_ratio=([\d.]+)\)', txt)}
        loader_ok = bool(ratios) and all(abs(v - 0.9) < 1e-12 for v in ratios.values())
        loader_detail = ratios
    checks.append(check("executing loader uses fit_ratio=0.9", loader_ok, loader_detail))

    # ---- governance + revision state
    gov = get(doc, "governance.experiment_authorisation")
    checks.append(check("formal experiments not authorised",
                        str(gov).upper() == "NOT_GRANTED", gov))
    guard_ok = False
    try:
        assert_experiment_authorised(doc)
    except ExperimentNotAuthorised:
        guard_ok = True
    checks.append(check("governance guard refuses formal experiments", guard_ok, ""))
    status = str(get(doc, "protocol.status", ""))
    checks.append(check("revision status recorded",
                        status.upper().startswith("REVISION"), status))
    checks.append(check("final seal deferred",
                        str(get(doc, "protocol.seal_status", "")).upper()
                        == "DEFERRED_PENDING_REVIEW", get(doc, "protocol.seal_status")))
    return checks


def record_hash(doc: dict, path: Path) -> dict:
    """Record the revision hash (or final seal) and update the YAML hash field."""
    computed = compute_protocol_hash(doc)
    record = hash_record_path(doc, path)
    record.write_text(computed + "\n", encoding="utf-8")
    text = path.read_text(encoding="utf-8")
    text = re.sub(r'(?m)^(\s*protocol_hash:\s*)"[^"]*"', rf'\1"{computed}"', text)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    resealed = load_yaml(path)
    return {"record": str(record), "protocol_hash": computed,
            "hash_stable_after_write": compute_protocol_hash(resealed) == computed}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", default=str(DEFAULT_PROTOCOL_PATH))
    ap.add_argument("--seal", action="store_true",
                    help="FINAL seal only (forbidden in the acceptance patch phase)")
    ap.add_argument("--record-hash", action="store_true",
                    help="record the revision hash only; seal_status remains deferred")
    ap.add_argument("--output", type=Path, default=OUT, help="validation report path")
    args = ap.parse_args()
    ensure_dir(args.output.parent)
    path = Path(args.protocol)
    doc = load_yaml(path)
    checks = run_checks(doc)
    computed = compute_protocol_hash(doc)
    record = hash_record_path(doc, path)
    recording = None
    if args.seal or args.record_hash:
        recording = record_hash(doc, path)
        recording["mode"] = "final_seal" if args.seal else "revision_hash_only"
        checks.append(check("hash recorded and stable after writing the YAML",
                            recording["hash_stable_after_write"], recording))
    declared = recording["protocol_hash"] if recording else get(doc, "protocol.protocol_hash")
    recorded_ok = record.is_file() and record.read_text(encoding="utf-8").strip() == computed
    checks.append(check("declared protocol_hash matches computed hash", declared == computed,
                        {"declared": declared, "computed": computed}))
    checks.append(check("revision hash file matches computed hash", recorded_ok, str(record)))

    payload = {
        "protocol_file": str(path),
        "protocol_version": get(doc, "protocol.protocol_version"),
        "protocol_status": get(doc, "protocol.status"),
        "seal_status": get(doc, "protocol.seal_status"),
        "protocol_hash": computed,
        "hash_record": str(record),
        "recording": recording,
        "checks": checks,
        "n_checks": len(checks),
        "n_failed": sum(1 for c in checks if not c["ok"]),
        "all_pass": all(c["ok"] for c in checks),
    }
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({"protocol_version": payload["protocol_version"],
                      "protocol_hash": computed, "n_checks": payload["n_checks"],
                      "n_failed": payload["n_failed"], "all_pass": payload["all_pass"]},
                     ensure_ascii=False))
    for c in checks:
        if not c["ok"]:
            print("FAILED:", c["check"], c["detail"])
    return 0 if payload["all_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
