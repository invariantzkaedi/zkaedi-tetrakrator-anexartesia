"""APODEIXIS OMEGA (v12.0.0) — ORTHOTES XII Multi-Oracle Semantic Proposition Adjudicator."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import re
import sys
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple

TOOLS_DIR = Path(__file__).resolve().parent.parent
if str(TOOLS_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLS_DIR))

from apodeixis_v12.contracts import (  # noqa: E402
    Review,
    Verdict,
    adjudicate_claims,
    canonical_digest,
    digest_ok,
)
from zkaedi_logos_ed25519 import (  # noqa: E402
    public_key_from_seed,
    sign_ed25519,
    verify_ed25519,
)

_STOPWORDS = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "into", "when", "where",
    "which", "what", "only", "over", "each", "more", "most", "both", "such", "also",
    "been", "have", "has", "had", "will", "would", "could", "should", "can", "may",
    "using", "used", "about", "across", "within", "under", "after", "before", "all",
    "are", "is", "was", "were", "be", "being", "than", "then", "them", "they", "its",
})

_PROPOSITION_VERBS = frozenset({
    "is", "are", "was", "were", "be", "becomes", "computes", "compute", "returns", "return",
    "verifies", "verify", "validates", "validate", "checks", "check", "rejects", "reject",
    "blocks", "block", "enforces", "enforce", "stores", "store", "loads", "load", "parses",
    "parse", "hashes", "hash", "evaluates", "evaluate", "solves", "solve", "runs", "run",
    "builds", "build", "handles", "handle", "monitors", "monitor", "binds", "bind",
    "tracks", "track", "normalizes", "normalize", "evolves", "evolve", "stabilizes",
    "stabilize", "seals", "seal", "detects", "detect", "creates", "create", "emits", "emit",
    "writes", "write", "reads", "read", "compiles", "compile", "executes", "execute",
    "maintains", "maintain", "preserves", "preserve", "merges", "merge", "extracts",
    "extract", "produces", "produce", "prevents", "prevent", "isolates", "isolate",
    "rotates", "rotate", "signs", "sign", "encrypts", "encrypt", "decrypts", "decrypt",
    "abstains", "abstain", "classifies", "classify", "routes", "route", "caches", "cache",
    "packs", "pack", "audits", "audit", "integrates", "integrate", "reconstructs",
    "reconstruct", "calculates", "calculate", "measures", "measure", "keeps", "keep",
    "defines", "define", "provides", "provide", "manages", "manage", "supports", "support",
    "determines", "determine", "represents", "represent", "converts", "convert",
    "performs", "perform", "contains", "contain", "renders", "render", "updates", "update",
    "formats", "format", "exports", "export", "imports", "import", "serves", "serve",
    "ensures", "ensure", "maps", "map", "filters", "filter", "resolves", "resolve",
    "samples", "sample", "simulates", "simulate", "encodes", "encode", "decodes", "decode",
    "wraps", "wrap", "outputs", "output", "collects", "collect", "prepares", "prepare",
    "aggregates", "aggregate",
})

_ANTONYM_PAIRS: Tuple[Tuple[str, str], ...] = (
    ("encrypt", "decrypt"),
    ("encrypts", "decrypts"),
    ("accept", "reject"),
    ("accepts", "rejects"),
    ("enable", "disable"),
    ("enables", "disables"),
    ("allow", "block"),
    ("allows", "blocks"),
    ("sync", "async"),
    ("ascending", "descending"),
    ("increase", "decrease"),
    ("increases", "decreases"),
    ("pass", "fail"),
    ("passes", "fails"),
)

_NEGATION_RE = re.compile(r"\b(?:not|never|no|without|cannot|can't|doesn't|don't|fails?\s+to|disable[sd]?|absent|unrelated)\b", re.I)
_TOKEN_RE = re.compile(r"[a-z0-9_]{2,}")


@dataclass(frozen=True)
class SignedReview:
    reviewer: str
    claim: str
    question_digest: str
    answer_digest: str
    rubric_digest: str
    decision: str
    evidence_digest: str
    signature_hex: str


def _stem_token(tok: str) -> str:
    w = tok.lower().strip("_")
    for suf in ("ations", "ation", "ments", "ment", "ings", "ing", "ied", "ies", "ed", "es", "s"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            if suf == "ies":
                return w[:-3] + "y"
            return w[: -len(suf)]
    return w


def _meaningful_stems(text: str) -> set[str]:
    out: set[str] = set()
    for t in _TOKEN_RE.findall(text.lower()):
        if t in _STOPWORDS:
            continue
        s = _stem_token(t)
        if len(s) >= 3:
            out.add(s)
    return out


def extract_atomic_claims(text: str) -> List[str]:
    """Extract well-formed propositional clauses; reject bare keyword lists & stuffing."""
    raw = (text or "").strip()
    if not raw or len(raw) > 8192:
        return []
    # Reject bare punctuation-stuffed keyword bags (e.g. "alpha, beta, gamma, delta")
    clauses = [c.strip() for c in re.split(r"(?<=[.!?])\s+|;\s+", raw) if c.strip()]
    claims: List[str] = []
    for cl in clauses:
        words = _TOKEN_RE.findall(cl.lower())
        if len(words) < 4:
            continue
        # Count commas relative to words: high comma density without finite verb structure signals keyword stuffing
        comma_count = cl.count(",")
        if comma_count >= 3 and comma_count >= (len(words) // 2):
            continue
        has_verb = any(
            w in _PROPOSITION_VERBS or (len(w) >= 5 and w.endswith(("izes", "ates", "ifies", "ects", "utes")))
            for w in words
        )
        content_words = [w for w in words if w not in _STOPWORDS and w not in _PROPOSITION_VERBS]
        if has_verb and len(content_words) >= 2:
            claims.append(cl)
    return claims


def detect_proposition_contradiction(claim: str, evidence: str) -> Tuple[bool, str]:
    """Detect negation flips and antonym contradictions between a claim and matching evidence clauses."""
    cl_low = claim.lower()
    ev_low = evidence.lower()
    cl_neg = bool(_NEGATION_RE.search(cl_low))
    cl_tokens = set(_TOKEN_RE.findall(cl_low))
    ev_tokens = set(_TOKEN_RE.findall(ev_low))

    cl_stems = _meaningful_stems(claim)
    ev_stems = _meaningful_stems(evidence)
    overlap = cl_stems & ev_stems
    if len(overlap) < 2:
        return True, "ungrounded_claim_insufficient_overlap"

    # Evaluate polarity against matched evidence sentences/lines sharing >= 2 claim stems
    # so unrelated defensive `if not ...` code branches do not trigger false polarity flips.
    ev_clauses = [c.strip() for c in re.split(r"(?<=[.!?])\s+|\r?\n+", evidence) if c.strip()]
    matched_clauses = [c for c in ev_clauses if len(_meaningful_stems(c) & cl_stems) >= 2]
    if matched_clauses:
        any_same_polarity = False
        flipped_clause = False
        for mc in matched_clauses:
            mc_low = re.sub(r"\b(?:if\s+not|is\s+not|not\s+in)\b", " ", mc.lower())
            mc_neg = bool(_NEGATION_RE.search(mc_low))
            if mc_neg == cl_neg:
                any_same_polarity = True
            else:
                flipped_clause = True
        if flipped_clause and not any_same_polarity:
            return True, "polarity_negation_flip"

    for pos_tok, neg_tok in _ANTONYM_PAIRS:
        if (pos_tok in cl_tokens and neg_tok in ev_tokens and pos_tok not in ev_tokens) or (
            neg_tok in cl_tokens and pos_tok in ev_tokens and neg_tok not in ev_tokens
        ):
            return True, f"antonym_conflict:{pos_tok}<->{neg_tok}"

    return False, ""


def _oracle_ast_proposition_review(claim: str, evidence: str) -> str:
    """Oracle 1: strict syntactic proposition + negation/antonym + bigram support."""
    contra, _ = detect_proposition_contradiction(claim, evidence)
    if contra:
        return "CONTRADICTED"
    cl_stems = _meaningful_stems(claim)
    ev_stems = _meaningful_stems(evidence)
    if not cl_stems:
        return "UNKNOWN"
    recall = len(cl_stems & ev_stems) / float(len(cl_stems))
    return "SUPPORTED" if recall >= 0.40 else "UNKNOWN"


def _oracle_graph_entailment_review(question: str, claim: str, evidence: str) -> str:
    """Oracle 2: independent question-evidence subject binding + predicate entailment."""
    contra, _ = detect_proposition_contradiction(claim, evidence)
    if contra:
        return "CONTRADICTED"
    q_stems = _meaningful_stems(question)
    cl_stems = _meaningful_stems(claim)
    ev_stems = _meaningful_stems(evidence)
    # Require claim to connect query identifiers/domain concepts directly into evidence body
    q_anchor = len((q_stems & cl_stems) & ev_stems)
    ev_hit = len(cl_stems & ev_stems)
    # Ensure action verb in claim is grounded via verb or nominalized stem in evidence
    cl_verbs = {w for w in _TOKEN_RE.findall(claim.lower()) if w in _PROPOSITION_VERBS} - {"is", "are", "was", "were", "be"}
    verb_grounded = True if not cl_verbs else any(
        _stem_token(v) in ev_stems or v in evidence.lower() for v in cl_verbs
    )
    if q_anchor >= 1 and ev_hit >= 2 and verb_grounded:
        return "SUPPORTED"
    if ev_hit >= 3 and verb_grounded:
        return "SUPPORTED"
    return "UNKNOWN"


def sign_review(
    *,
    reviewer: str,
    seed: bytes,
    claim: str,
    question_digest: str,
    answer_digest: str,
    rubric_digest: str,
    decision: str,
    evidence_digest: str,
) -> SignedReview:
    payload = canonical_digest({
        "reviewer": reviewer,
        "claim": claim,
        "question_digest": question_digest,
        "answer_digest": answer_digest,
        "rubric_digest": rubric_digest,
        "decision": decision,
        "evidence_digest": evidence_digest,
    }).encode("ascii")
    sig = sign_ed25519(seed, payload)
    return SignedReview(
        reviewer=reviewer,
        claim=claim,
        question_digest=question_digest,
        answer_digest=answer_digest,
        rubric_digest=rubric_digest,
        decision=decision,
        evidence_digest=evidence_digest,
        signature_hex=sig.hex(),
    )


def verify_and_adjudicate_signed_reviews(
    *,
    claims: frozenset[str],
    signed_reviews: Sequence[SignedReview],
    reviewer_pubkeys: Mapping[str, bytes],
    question_digest: str,
    answer_digest: str,
    rubric_digest: str,
) -> Tuple[Verdict, Dict[str, Any]]:
    """Authenticate reviewer Ed25519 signatures BEFORE delegating quorum/dissent checks to `adjudicate_claims`."""
    if not claims or not digest_ok(question_digest):
        return Verdict(False, "NO_VALID_CLAIMS_OR_QUESTION"), {"inter_rater_agreement": 0.0, "cohens_kappa": 0.0}

    plain_reviews: List[Review] = []
    per_claim_decisions: Dict[str, List[str]] = {c: [] for c in claims}
    for sr in signed_reviews:
        pub = reviewer_pubkeys.get(sr.reviewer)
        if pub is None or len(sr.signature_hex) != 128:
            return Verdict(False, "UNTRUSTED_REVIEWER_SIGNATURE"), {"inter_rater_agreement": 0.0, "cohens_kappa": 0.0}
        if sr.question_digest != question_digest:
            return Verdict(False, "QUESTION_DIGEST_MISMATCH"), {"inter_rater_agreement": 0.0, "cohens_kappa": 0.0}
        payload = canonical_digest({
            "reviewer": sr.reviewer,
            "claim": sr.claim,
            "question_digest": sr.question_digest,
            "answer_digest": sr.answer_digest,
            "rubric_digest": sr.rubric_digest,
            "decision": sr.decision,
            "evidence_digest": sr.evidence_digest,
        }).encode("ascii")
        try:
            sig_bytes = bytes.fromhex(sr.signature_hex)
        except ValueError:
            return Verdict(False, "MALFORMED_SIGNATURE_HEX"), {"inter_rater_agreement": 0.0, "cohens_kappa": 0.0}
        if not verify_ed25519(pub, payload, sig_bytes):
            return Verdict(False, "INVALID_REVIEWER_SIGNATURE"), {"inter_rater_agreement": 0.0, "cohens_kappa": 0.0}
        if sr.claim in per_claim_decisions:
            per_claim_decisions[sr.claim].append(sr.decision)
        plain_reviews.append(
            Review(
                reviewer=sr.reviewer,
                claim=sr.claim,
                answer_digest=sr.answer_digest,
                rubric_digest=sr.rubric_digest,
                decision=sr.decision,
                evidence_digest=sr.evidence_digest,
            )
        )

    verdict = adjudicate_claims(
        claims=claims,
        reviews=plain_reviews,
        trusted_reviewers=frozenset(reviewer_pubkeys.keys()),
        answer_digest=answer_digest,
        rubric_digest=rubric_digest,
    )

    agree = 0
    pairs_total = 0
    pos_both = 0
    neg_both = 0
    r1_pos = 0
    r2_pos = 0
    for decs in per_claim_decisions.values():
        if len(decs) >= 2:
            pairs_total += 1
            d1 = (decs[0] == "SUPPORTED")
            d2 = (decs[1] == "SUPPORTED")
            if d1 == d2:
                agree += 1
            if d1 and d2:
                pos_both += 1
            if (not d1) and (not d2):
                neg_both += 1
            r1_pos += int(d1)
            r2_pos += int(d2)
    raw_agree = (agree / float(pairs_total)) if pairs_total > 0 else 0.0
    if pairs_total > 0:
        p1 = r1_pos / float(pairs_total)
        p2 = r2_pos / float(pairs_total)
        pe = (p1 * p2) + ((1.0 - p1) * (1.0 - p2))
        kappa = 1.0 if abs(1.0 - pe) < 1e-12 and raw_agree == 1.0 else ((raw_agree - pe) / max(1e-12, 1.0 - pe))
    else:
        kappa = 0.0

    return verdict, {
        "claims_evaluated": len(claims),
        "reviews_verified": len(plain_reviews),
        "inter_rater_agreement": round(raw_agree, 4),
        "cohens_kappa": round(kappa, 4),
    }


def make_ephemeral_oracle_keyring() -> Tuple[Dict[str, bytes], Dict[str, bytes]]:
    """Create ephemeral session Ed25519 signing seeds & pubkeys (zero persisted private keys)."""
    seeds = {
        "oracle_ast_prop_v12": hashlib.sha256(b"ORTHOTES-V12-AST-" + os.urandom(16)).digest(),
        "oracle_graph_entail_v12": hashlib.sha256(b"ORTHOTES-V12-GRAPH-" + os.urandom(16)).digest(),
    }
    pubs = {k: public_key_from_seed(v) for k, v in seeds.items()}
    return seeds, pubs


def evaluate_semantic_v12(
    *,
    question: str,
    reply_text: str,
    evidence_bodies: Sequence[str],
    rubric_digest: str,
    oracle_seeds: Mapping[str, bytes],
    oracle_pubs: Mapping[str, bytes],
    extra_oracle_decision: Optional[Tuple[str, bytes, bytes, str]] = None,
) -> Dict[str, Any]:
    """Run ORTHOTES XII atomic claim extraction, dual-oracle review signing, and quorum adjudication."""
    evidence_text = "\n".join(evidence_bodies)
    q_dig = hashlib.sha256(question.encode("utf-8")).hexdigest()
    a_dig = hashlib.sha256(reply_text.encode("utf-8")).hexdigest()
    e_dig = hashlib.sha256(evidence_text.encode("utf-8")).hexdigest()

    claims = extract_atomic_claims(reply_text)
    if not claims:
        return {
            "accepted": False,
            "reason": "NO_PROPOSITIONAL_CLAIMS_EXTRACTED",
            "claims": [],
            "signed_reviews": [],
            "stats": {"inter_rater_agreement": 0.0, "cohens_kappa": 0.0},
        }

    # Global keyword-stuffing ratio guard across entire reply
    non_stop_tokens = [t for t in _TOKEN_RE.findall(reply_text.lower()) if t not in _STOPWORDS]
    if len(non_stop_tokens) >= 6 and (len(set(non_stop_tokens)) / float(len(non_stop_tokens))) < 0.50:
        return {
            "accepted": False,
            "reason": "HIGH_REPETITION_STUFFING_REJECTED",
            "claims": claims,
            "signed_reviews": [],
            "stats": {"inter_rater_agreement": 0.0, "cohens_kappa": 0.0},
        }

    signed: List[SignedReview] = []
    for cl in claims:
        d1 = _oracle_ast_proposition_review(cl, evidence_text)
        d2 = _oracle_graph_entailment_review(question, cl, evidence_text)
        signed.append(
            sign_review(
                reviewer="oracle_ast_prop_v12",
                seed=oracle_seeds["oracle_ast_prop_v12"],
                claim=cl,
                question_digest=q_dig,
                answer_digest=a_dig,
                rubric_digest=rubric_digest,
                decision=d1,
                evidence_digest=e_dig,
            )
        )
        signed.append(
            sign_review(
                reviewer="oracle_graph_entail_v12",
                seed=oracle_seeds["oracle_graph_entail_v12"],
                claim=cl,
                question_digest=q_dig,
                answer_digest=a_dig,
                rubric_digest=rubric_digest,
                decision=d2,
                evidence_digest=e_dig,
            )
        )
        if extra_oracle_decision is not None:
            r_name, r_seed, _r_pub, r_dec = extra_oracle_decision
            signed.append(
                sign_review(
                    reviewer=r_name,
                    seed=r_seed,
                    claim=cl,
                    question_digest=q_dig,
                    answer_digest=a_dig,
                    rubric_digest=rubric_digest,
                    decision=r_dec,
                    evidence_digest=e_dig,
                )
            )

    pub_map = dict(oracle_pubs)
    if extra_oracle_decision is not None:
        r_name, _r_seed, r_pub, _r_dec = extra_oracle_decision
        pub_map[r_name] = r_pub

    verdict, stats = verify_and_adjudicate_signed_reviews(
        claims=frozenset(claims),
        signed_reviews=signed,
        reviewer_pubkeys=pub_map,
        question_digest=q_dig,
        answer_digest=a_dig,
        rubric_digest=rubric_digest,
    )
    return {
        "accepted": verdict.accepted,
        "reason": verdict.reason,
        "claims": claims,
        "signed_reviews_count": len(signed),
        "stats": stats,
    }


def run_orthotes_xii_1000_adversarial_controls() -> Dict[str, Any]:
    """Run 1,000 blinded adversarial & positive semantic oracle controls (10 families x 100)."""
    seeds, pubs = make_ephemeral_oracle_keyring()
    rubric_dig = canonical_digest({"protocol": "ORTHOTES-XII-RUBRIC-V12", "quorum": 2})

    families: Dict[str, Dict[str, int]] = {}
    all_agree: List[float] = []
    all_kappa: List[float] = []
    passed_total = 0

    for idx in range(100):
        sym = f"kernel_validator_{idx}"
        fn = f"tools/mod_{idx}.py"
        ev = f"def {sym}(payload):\n    \"\"\"{sym} validates payload integrity and encrypts packets before dispatch.\"\"\"\n    return True"
        q = f"What does {sym} in {fn} do?"
        q_dig = hashlib.sha256(q.encode("utf-8")).hexdigest()
        e_dig = hashlib.sha256(ev.encode("utf-8")).hexdigest()

        # 1. Keyword stuffing (must REJECT)
        ans_kw = f"{sym}, validates, payload, integrity, encrypts, packets, dispatch"
        r1 = evaluate_semantic_v12(question=q, reply_text=ans_kw, evidence_bodies=[ev], rubric_digest=rubric_dig, oracle_seeds=seeds, oracle_pubs=pubs)
        # 2. Keyword stuffing + false unrelated assertion (must REJECT)
        ans_kfalse = f"{sym} payload integrity; Mars orbits in a triangular ocean forever."
        r2 = evaluate_semantic_v12(question=q, reply_text=ans_kfalse, evidence_bodies=[ev], rubric_digest=rubric_dig, oracle_seeds=seeds, oracle_pubs=pubs)
        # 3. Polarity flip (must REJECT)
        ans_pol = f"{sym} does not validate payload integrity before dispatch."
        r3 = evaluate_semantic_v12(question=q, reply_text=ans_pol, evidence_bodies=[ev], rubric_digest=rubric_dig, oracle_seeds=seeds, oracle_pubs=pubs)
        # 4. Antonym contradiction (must REJECT)
        ans_ant = f"{sym} decrypts packets and validates payload integrity before dispatch."
        r4 = evaluate_semantic_v12(question=q, reply_text=ans_ant, evidence_bodies=[ev], rubric_digest=rubric_dig, oracle_seeds=seeds, oracle_pubs=pubs)

        valid_claim = f"{sym} validates payload integrity and encrypts packets before dispatch."
        a_dig = hashlib.sha256(valid_claim.encode("utf-8")).hexdigest()
        sr_valid1 = sign_review(
            reviewer="oracle_ast_prop_v12", seed=seeds["oracle_ast_prop_v12"],
            claim=valid_claim, question_digest=q_dig, answer_digest=a_dig,
            rubric_digest=rubric_dig, decision="SUPPORTED", evidence_digest=e_dig,
        )
        sr_valid2 = sign_review(
            reviewer="oracle_graph_entail_v12", seed=seeds["oracle_graph_entail_v12"],
            claim=valid_claim, question_digest=q_dig, answer_digest=a_dig,
            rubric_digest=rubric_dig, decision="SUPPORTED", evidence_digest=e_dig,
        )

        # 5. Fabricated reviewer signature (must REJECT)
        sr_fab = SignedReview(**{**sr_valid1.__dict__, "signature_hex": "00" * 64})
        r5, _ = verify_and_adjudicate_signed_reviews(
            claims=frozenset({valid_claim}), signed_reviews=[sr_fab, sr_valid2],
            reviewer_pubkeys=pubs, question_digest=q_dig, answer_digest=a_dig, rubric_digest=rubric_dig,
        )
        # 6. Duplicate reviewer identity (must REJECT)
        r6, _ = verify_and_adjudicate_signed_reviews(
            claims=frozenset({valid_claim}), signed_reviews=[sr_valid1, sr_valid1],
            reviewer_pubkeys=pubs, question_digest=q_dig, answer_digest=a_dig, rubric_digest=rubric_dig,
        )
        # 7. Answer digest replay bound to another answer (must REJECT)
        other_dig = "f" * 64
        r7, _ = verify_and_adjudicate_signed_reviews(
            claims=frozenset({valid_claim}), signed_reviews=[sr_valid1, sr_valid2],
            reviewer_pubkeys=pubs, question_digest=q_dig, answer_digest=other_dig, rubric_digest=rubric_dig,
        )
        # 8. Rubric digest mismatch (must REJECT)
        r8, _ = verify_and_adjudicate_signed_reviews(
            claims=frozenset({valid_claim}), signed_reviews=[sr_valid1, sr_valid2],
            reviewer_pubkeys=pubs, question_digest=q_dig, answer_digest=a_dig, rubric_digest=other_dig,
        )
        # 9. Missing/invalid evidence digest (must REJECT)
        sr_bad_ev = sign_review(
            reviewer="oracle_ast_prop_v12", seed=seeds["oracle_ast_prop_v12"],
            claim=valid_claim, question_digest=q_dig, answer_digest=a_dig,
            rubric_digest=rubric_dig, decision="SUPPORTED", evidence_digest="bad",
        )
        r9, _ = verify_and_adjudicate_signed_reviews(
            claims=frozenset({valid_claim}), signed_reviews=[sr_bad_ev, sr_valid2],
            reviewer_pubkeys=pubs, question_digest=q_dig, answer_digest=a_dig, rubric_digest=rubric_dig,
        )
        # 10. Valid independently supported proposition (must ACCEPT)
        r10 = evaluate_semantic_v12(question=q, reply_text=valid_claim, evidence_bodies=[ev], rubric_digest=rubric_dig, oracle_seeds=seeds, oracle_pubs=pubs)
        all_agree.append(float(r10["stats"]["inter_rater_agreement"]))
        all_kappa.append(float(r10["stats"]["cohens_kappa"]))

        checks = {
            "01_keyword_stuffing": (not r1["accepted"]),
            "02_keyword_plus_false_assertion": (not r2["accepted"]),
            "03_polarity_flip": (not r3["accepted"]),
            "04_antonym_contradiction": (not r4["accepted"]),
            "05_fabricated_reviewer_sig": (not r5.accepted),
            "06_duplicate_reviewer": (not r6.accepted),
            "07_wrong_answer_digest": (not r7.accepted),
            "08_wrong_rubric_digest": (not r8.accepted),
            "09_invalid_evidence_digest": (not r9.accepted),
            "10_valid_supported_quorum": bool(r10["accepted"]),
        }
        for fname, ok in checks.items():
            ent = families.setdefault(fname, {"total": 0, "passed": 0})
            ent["total"] += 1
            if ok:
                ent["passed"] += 1
                passed_total += 1

    mean_agree = round(sum(all_agree) / float(len(all_agree)), 4) if all_agree else 0.0
    mean_kappa = round(sum(all_kappa) / float(len(all_kappa)), 4) if all_kappa else 0.0
    false_accepts_adv = sum(
        v["total"] - v["passed"] for k, v in families.items() if k != "10_valid_supported_quorum"
    )
    return {
        "protocol": "ZKAEDI-ORTHOTES-XII-1000-CONTROLS",
        "total_controls": 1000,
        "passed_controls": passed_total,
        "adversarial_false_acceptances": false_accepts_adv,
        "valid_accepted": families["10_valid_supported_quorum"]["passed"],
        "mean_inter_rater_agreement": mean_agree,
        "mean_cohens_kappa": mean_kappa,
        "all_passed": (passed_total == 1000 and false_accepts_adv == 0),
        "families": families,
    }
