"""Strict literature metadata verification: DOI-first, OpenAlex fallback.

Every reference used by `docs/LITERATURE_REVIEW_PAPER1.md` is verified here by one of two
authoritative paths:

* **DOI path** — the DOI is resolved through Crossref (`api.crossref.org/works/<doi>`) and the
  returned title must match the expected title (token overlap >= 0.6); the abstract is then taken
  from OpenAlex (reconstructed from its inverted index).
* **no-DOI path** — the paper is located with an OpenAlex title search; the top hit must match the
  expected title (>= 0.6), and its DOI / landing-page URL / venue / year are recorded. This is how
  ICLR, NeurIPS, ICML/PMLR papers are handled (they have no Crossref DOI).

Output: `results/preregistration/literature_verified.json`.
"""
from __future__ import annotations

import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.common.paths import RESULTS, ensure_dir  # noqa: E402

OUT = RESULTS / "preregistration" / "literature_verified.json"
UA = "P1-Multiscale-Stability/0.1 (mailto:p1@localhost)"

# (key, topic, expected title, expected year, doi-or-None)
REFS = [
    ("omni_anomaly", "MVTS-AD baseline",
     "Robust Anomaly Detection for Multivariate Time Series through Stochastic Recurrent Neural Network",
     2019, "10.1145/3292500.3330672"),
    ("usad", "MVTS-AD baseline",
     "USAD: UnSupervised Anomaly Detection on Multivariate Time Series", 2020,
     "10.1145/3394486.3403392"),
    ("tranad", "MVTS-AD baseline",
     "TranAD: deep transformer networks for anomaly detection in multivariate time series data",
     2022, "10.14778/3514061.3514067"),
    ("anomaly_transformer", "MVTS-AD baseline",
     "Anomaly Transformer: Time Series Anomaly Detection with Association Discrepancy", 2022, None),
    ("mtad_gat", "relational / dependency-aware",
     "Multivariate Time-Series Anomaly Detection via Graph Attention Network", 2020,
     "10.1109/ICDM50108.2020.00093"),
    ("gdn", "relational / dependency-aware",
     "Graph Neural Network-Based Anomaly Detection in Multivariate Time Series", 2021,
     "10.1609/aaai.v35i5.16523"),
    ("dcdetector", "MVTS-AD baseline",
     "DCdetector: Dual Attention Contrastive Representation Learning for Time Series Anomaly Detection",
     2023, "10.1145/3580305.3599295"),
    ("timesnet", "multiscale",
     "TimesNet: Temporal 2D-Variation Modeling for General Time Series Analysis", 2023, None),
    ("patchtst", "multiscale",
     "A Time Series is Worth 64 Words: Long-term Forecasting with Transformers", 2023, None),
    ("informer", "multiscale",
     "Informer: Beyond Efficient Transformer for Long Sequence Time-Series Forecasting", 2021,
     "10.1609/aaai.v35i12.17325"),
    ("mtgnn", "time-varying dependency",
     "Connecting the Dots: Multivariate Time Series Forecasting with Graph Neural Networks", 2020,
     "10.1145/3394486.3403118"),
    ("nonstationary", "normality under distribution shift",
     "Non-stationary Transformers: Exploring the Stationarity in Time Series Forecasting", 2022, None),
    ("conditional_anomaly", "conditional anomaly detection",
     "Conditional Anomaly Detection", 2007, "10.1109/TKDE.2007.1009"),
    ("vus", "evaluation",
     "Volume under the surface: a new accuracy evaluation measure for time-series anomaly detection",
     2022, "10.14778/3551793.3551830"),
    ("kim_rigorous", "evaluation",
     "Towards a Rigorous Evaluation of Time-Series Anomaly Detection", 2022,
     "10.1609/aaai.v36i7.20680"),
    ("wu_keogh", "evaluation",
     "Current Time Series Anomaly Detection Benchmarks are Flawed and are Creating the Illusion of Progress",
     2021, "10.1109/TKDE.2021.3112126"),
    ("timeeval", "evaluation",
     "TimeEval: a benchmarking toolkit for time series anomaly detection algorithms", 2022,
     "10.14778/3554821.3554873"),
    ("tab", "evaluation",
     "TAB: Unified Benchmarking of Time Series Anomaly Detection Methods", 2025,
     "10.14778/3746405.3746407"),
    ("neural_spline_flows", "probabilistic conditional",
     "Neural Spline Flows", 2019, None),
    ("normalizing_flows", "probabilistic conditional",
     "Variational Inference with Normalizing Flows", 2015, None),
    ("imdiffusion", "probabilistic conditional",
     "ImDiffusion: Imputed Diffusion Models for Multivariate Time Series Anomaly Detection", 2023,
     "10.14778/3632093.3632101"),
    ("graph_anomaly_survey", "relational / dependency-aware",
     "A Comprehensive Survey on Graph Anomaly Detection With Deep Learning", 2021,
     "10.1109/TKDE.2021.3118815"),
    ("causal_survey", "time-varying dependency",
     "Survey and Evaluation of Causal Discovery Methods for Time Series", 2022,
     "10.1613/jair.1.13428"),
    ("dl_tsad_survey", "MVTS-AD baseline",
     "Deep Learning for Time Series Anomaly Detection: A Survey", 2024, "10.1145/3691338"),
]

CROSSREF_DOI = "https://api.crossref.org/works/"
OPENALEX_DOI = "https://api.openalex.org/works/https://doi.org/"
OPENALEX_SEARCH = "https://api.openalex.org/works"


def fetch_json(url: str, timeout: int = 40):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def norm(s: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", (s or "").lower()).strip()


def overlap(a: str, b: str) -> float:
    ta, tb = set(norm(a).split()), set(norm(b).split())
    return len(ta & tb) / max(len(ta), len(tb), 1)


def abstract_from_openalex(inv) -> str:
    if not inv:
        return ""
    pos = []
    for word, idxs in inv.items():
        for i in idxs:
            pos.append((i, word))
    pos.sort()
    return " ".join(w for _, w in pos)


def openalex_work(doi: str | None = None, title: str | None = None):
    if doi:
        url = OPENALEX_DOI + urllib.parse.quote(doi, safe="")
        try:
            return fetch_json(url)
        except Exception:
            return None
    if title:
        url = OPENALEX_SEARCH + "?" + urllib.parse.urlencode(
            {"search": title, "per-page": 5})
        try:
            data = fetch_json(url)
            best, score = None, -1.0
            for w in data.get("results", []):
                s = overlap(w.get("title") or "", title)
                if s > score:
                    best, score = w, s
            return best
        except Exception:
            return None
    return None


def main() -> int:
    ensure_dir(OUT.parent)
    out = []
    for key, topic, expected_title, expected_year, doi in REFS:
        print(f"[lit] {key} ...", flush=True)
        rec = {"key": key, "topic": topic, "expected_title": expected_title,
               "expected_year": expected_year, "declared_doi": doi}
        crossref_ok = False
        title = None
        year = None
        venue = None
        authors = []
        if doi:
            try:
                doc = fetch_json(CROSSREF_DOI + urllib.parse.quote(doi, safe=""))
                m = doc.get("message", {})
                title = (m.get("title") or [""])[0]
                try:
                    year = int(m["issued"]["date-parts"][0][0])
                except Exception:
                    year = None
                venue = (m.get("container-title") or [""])[0] if m.get("container-title") else ""
                authors = [" ".join(filter(None, [a.get("given"), a.get("family")])).strip()
                           for a in (m.get("author") or [])[:10]]
                crossref_ok = True
            except Exception as exc:
                rec["crossref_error"] = repr(exc)
        oa = openalex_work(doi if crossref_ok else None,
                           None if crossref_ok else expected_title)
        if oa and not crossref_ok:
            title = oa.get("title")
            year = oa.get("publication_year")
            venue = ((oa.get("primary_location") or {}).get("source") or {}).get("display_name")
            authors = [a["author"]["display_name"] for a in (oa.get("authorships") or [])[:10]]
        sim = overlap(title or "", expected_title)
        rec.update({
            "title": title,
            "year": year,
            "venue": venue,
            "authors": authors,
            "doi": (oa or {}).get("doi") if oa else doi,
            "openalex_id": (oa or {}).get("id"),
            "landing_url": ((oa or {}).get("primary_location") or {}).get("landing_page_url")
            or (((oa or {}).get("primary_location") or {}).get("source") or {}).get("host_organization_name"),
            "title_similarity": round(sim, 3),
            "metadata_verified": bool(title) and sim >= 0.6,
            "metadata_source": "crossref" if crossref_ok else "openalex",
            "year_matches_expected": (year == expected_year) if year else None,
        })
        rec["abstract"] = abstract_from_openalex((oa or {}).get("abstract_inverted_index"))
        rec["abstract_verified"] = bool(rec["abstract"])
        rec["cited_by_count_openalex"] = (oa or {}).get("cited_by_count")
        out.append(rec)
        time.sleep(0.12)
    payload = {"n_refs": len(out), "records": out,
               "n_metadata_verified": sum(1 for r in out if r["metadata_verified"]),
               "n_abstract_verified": sum(1 for r in out if r["abstract_verified"]),
               "n_year_mismatch": sum(1 for r in out if r["year_matches_expected"] is False)}
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: payload[k] for k in
                      ("n_refs", "n_metadata_verified", "n_abstract_verified", "n_year_mismatch")},
                     ensure_ascii=False))
    for r in out:
        if not r["metadata_verified"] or r["year_matches_expected"] is False:
            print("CHECK:", r["key"], "sim", r["title_similarity"], "year", r["year"],
                  "|", (r["title"] or "")[:90])
    return 0


if __name__ == "__main__":
    sys.exit(main())
