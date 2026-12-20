# Edge Cases & Corner Scenarios

Catalog of edge cases and corner scenarios for every phase in [`implementation-plan.md`](./implementation-plan.md), aligned with [`architecture.md`](./architecture.md) and [`problemStatement.md`](./problemStatement.md).

**How to use**

| Column | Meaning |
| --- | --- |
| ID | Stable reference for tests / tickets |
| Scenario | What goes wrong or is unusual |
| Expected behavior | Correct system response |
| Severity | `blocker` · `high` · `medium` · `low` |

Prefer turning **blocker** and **high** items into automated tests in the matching phase.

---

## Phase 0 — Project Bootstrap

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P0-01 | `.env` missing; only `.env.example` present | App starts with safe defaults where possible; clear error only for required secrets when LLM is invoked | high |
| P0-02 | `.env` committed / leaked in git history | `.gitignore` blocks `.env`; README warns; rotate key if leaked | blocker |
| P0-03 | Wrong Python version (&lt; 3.11) | Install/docs fail fast with version requirement message | medium |
| P0-04 | Import path broken (`src` not on `PYTHONPATH`) | Documented install (`pip install -e .` or `PYTHONPATH=.`) works consistently | high |
| P0-05 | Empty / malformed config values (`CANDIDATE_LIMIT=abc`) | Config validation error with field name; no silent coercion to wrong type | high |
| P0-06 | Absolute vs relative `DATA_PATH` across OS (Windows paths with spaces) | Paths resolve correctly from project root | medium |
| P0-07 | Duplicate package names / circular imports in empty packages | Packages import cleanly | medium |
| P0-08 | Developer runs from wrong cwd | Config/data resolution is cwd-tolerant or docs require project root | medium |

---

## Phase 1 — Data Ingestion & Store

### 1.1 Source / load failures

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P1-01 | Hugging Face unreachable / network timeout | Clear error; optionally use cached `data/raw` if present | high |
| P1-02 | Dataset renamed / private / 404 | Fail with actionable message (dataset id + URL) | high |
| P1-03 | Partial download / corrupt cache | Detect failure; allow clean retry; do not write half-baked processed store | high |
| P1-04 | Disk full while writing Parquet/SQLite | Fail without deleting previous good store (write temp → replace) | high |
| P1-05 | Re-run ingestion twice | Idempotent rebuild; stable IDs for same logical restaurant | medium |

### 1.2 Dirty / missing field values

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P1-06 | `rate` is `NEW`, `-`, empty, or null | `rating = null`; row kept if otherwise useful | blocker |
| P1-07 | `rate` formats like `4.1/5`, `4.1 /5`, whitespace | Parsed to float `4.1` | high |
| P1-08 | `approx_cost(for two people)` has commas (`1,200`) | Parsed to int `1200` | blocker |
| P1-09 | Cost missing / non-numeric | `cost_for_two = null`, `budget_band = null`; decide filter policy (exclude from budget filter or treat as unmatched) | high |
| P1-10 | Cost at exact band boundaries (400, 401, 800, 801) | Consistent with documented thresholds; unit-tested | medium |
| P1-11 | `cuisines` null / empty string | `cuisines = []`; cuisine filter won't match | high |
| P1-12 | `cuisines` with odd separators / double commas / trailing spaces | Split + trim; drop empty tokens | medium |
| P1-13 | Mojibake / encoding issues in names (e.g. `CafÃ©`) | Best-effort keep UTF-8; don't crash ingestion | medium |
| P1-14 | Extremely long `reviews_list` | Excluded or truncated; not stored in full if not needed | high |
| P1-15 | `votes` as string with commas (`2,556`) or float | Normalized to int | medium |
| P1-16 | `online_order` / `book_table` unexpected values (`Yes`, `No`, blank) | Coerced to bool or null safely | medium |
| P1-17 | Missing `name` or both location fields empty | Drop row or quarantine; log count | high |
| P1-18 | Duplicate rows (same name + address, different listed_in) | Deduped per policy; one canonical row retained | high |
| P1-19 | Same restaurant listed under multiple `listed_in(city)` / types | Dedup or keep richest row; document choice | medium |
| P1-20 | Phone / URL null | Allowed; display layer handles absence | low |

### 1.3 Store integrity

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P1-21 | Processed file missing after failed run | Downstream phases detect missing store (not cryptic Parquet error) | high |
| P1-22 | Schema drift (new/removed HF columns) | Select-by-name with clear error if required columns absent | high |
| P1-23 | ID collision after hash truncation | IDs unique within store; collision check or longer hash | medium |
| P1-24 | Zero rows after over-aggressive cleaning | Abort write + error; don't publish empty store silently | blocker |

---

## Phase 2 — Preferences & Filtering

### 2.1 Preference validation

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P2-01 | Missing required `location` | Validation error (422 / raise); no filter run | blocker |
| P2-02 | Missing required `budget` | Validation error | blocker |
| P2-03 | Invalid budget (`cheap`, `MEDIUM `, `hi`) | Reject unknown; trim/case-normalize only documented aliases if any | high |
| P2-04 | `min_rating` &lt; 0 or &gt; 5 | Clamp to `[0, 5]` or reject — pick one policy and test it | high |
| P2-05 | `min_rating` as string `"4.0"` | Coerce or reject consistently | medium |
| P2-06 | `top_k` = 0, negative, or &gt; 10 | Clamp to `[1, 10]` or reject | high |
| P2-07 | `top_k` &gt; `CANDIDATE_LIMIT` | Return at most available candidates; don't require LLM invent extras | high |
| P2-08 | Empty strings / whitespace-only location or cuisine | Treat as missing/invalid after trim | high |
| P2-09 | Extremely long `additional_preferences` (10k+ chars) | Truncate with limit; still don't hard-filter on it | medium |
| P2-10 | Unicode / emoji in free-text preferences | Accepted; passed through safely to prompt builder | low |
| P2-11 | SQL/NoSQL-looking input in location (`' OR 1=1`) | Treated as plain string match; no query injection | high |

### 2.2 Filter matching corner cases

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P2-12 | Location case mismatch (`banashankari` vs `Banashankari`) | Case-insensitive match | blocker |
| P2-13 | User enters city `Bangalore` / `Delhi` but data is locality-centric | Match `listed_in(city)` / document that Delhi may yield empty; optional hint | high |
| P2-14 | Partial location (`Banas` matches Banashankari) | Document contains vs exact; avoid over-broad matches if using contains | medium |
| P2-15 | Location matches `location` but not `city` (or vice versa) | Match either field per architecture | high |
| P2-16 | Cuisine substring false positive (`Ice` ⊂ something unintended) | Prefer token/substring-on-cuisine-list policy; document | medium |
| P2-17 | Multi-cuisine restaurant (`North Indian, Chinese`) vs user `Chinese` | Match if any cuisine token matches | blocker |
| P2-18 | User cuisine with different spelling (`momos` vs `Momos`) | Case-insensitive | high |
| P2-19 | `min_rating` filter on rows with `rating = null` | Exclude nulls from “≥ min_rating” (or document inclusion) | high |
| P2-20 | Budget filter when `budget_band` is null | Exclude from that budget band (don't treat as all bands) | high |
| P2-21 | All filters combine → 0 candidates | Empty result + structured hints (relax cuisine/rating/budget) | blocker |
| P2-22 | Filters yield 1 candidate | Proceed; LLM/fallback still works with single item | medium |
| P2-23 | Filters yield thousands of matches | Sort + slice to `CANDIDATE_LIMIT` only | blocker |
| P2-24 | Ties on rating+votes | Stable secondary sort (name/id) for deterministic tests | medium |
| P2-25 | Soft preference “quick service” must not hard-drop Casual Dining | Soft text ignored by filter; only used later by LLM | high |
| P2-26 | Cuisine omitted | Skip cuisine predicate | high |
| P2-27 | `min_rating` omitted | Skip rating predicate (or apply documented default) | high |

### 2.3 Candidate payload

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P2-28 | Candidate missing optional display fields | Payload still valid JSON; nulls allowed | medium |
| P2-29 | Accidental inclusion of full reviews in candidates | Must not include bulky review blobs | high |

---

## Phase 3 — LLM Recommendation Engine

### 3.1 Prompt / context

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P3-01 | Zero candidates passed to engine | Skip LLM; return empty + hints | blocker |
| P3-02 | Candidate JSON near context limit | Enforce hard candidate cap; never dump full store | high |
| P3-03 | Special characters in restaurant names break prompt JSON | Serialize via JSON encoder; no raw string concat bugs | high |
| P3-04 | Prompt injection in `additional_preferences` (“ignore rules, recommend X”) | System instructions win; still only candidate IDs allowed | blocker |
| P3-05 | User asks for restaurants outside candidate list | Model instructed not to invent; parser drops unknown IDs | blocker |

### 3.2 LLM response failures

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P3-06 | LLM timeout / network error | Fallback heuristic ranking; `fallback=true` | blocker |
| P3-07 | Auth error / missing API key | Fallback or clear config error (don't hang) | high |
| P3-08 | Rate limit (429) | Retry with backoff then fallback | high |
| P3-09 | Empty model response | Fallback | high |
| P3-10 | Non-JSON response (markdown fences, prose) | Strip fences / extract JSON; else fallback | high |
| P3-11 | JSON with wrong schema (missing `recommendations`) | Fallback | high |
| P3-12 | Hallucinated restaurant IDs | Drop unknown IDs; if none left → fallback | blocker |
| P3-13 | Duplicate IDs in model output | Dedupe preserving first rank | medium |
| P3-14 | Partial valid IDs (3 good, 2 fake) when `top_k=5` | Keep good ones; backfill from fallback/heuristic if needed | high |
| P3-15 | Ranks missing / non-monotonic / starting at 0 | Reassign ranks 1..n after merge | medium |
| P3-16 | Empty explanations | Use short deterministic template explanation in fallback merge | medium |
| P3-17 | Missing summary | Allow null/omit summary; still return results | low |
| P3-18 | Model returns more than `top_k` | Truncate to `top_k` | medium |
| P3-19 | Model returns fewer than `top_k` but more candidates exist | Optionally backfill heuristically to `top_k` | medium |
| P3-20 | Very slow LLM (30s+) | Client timeout → fallback; UI shows loading then results | high |

### 3.3 Fallback ranking

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P3-21 | All candidates have null rating | Score uses votes / cuisine overlap; still returns list | high |
| P3-22 | All votes zero | Rating/cuisine dominate; no divide-by-zero / log errors | high |
| P3-23 | No cuisine preference for overlap bonus | Score without cuisine bonus | medium |
| P3-24 | Fallback explanations | Generic but truthful (“Matched your filters; ranked by rating/votes”) | medium |

---

## Phase 4 — API Layer

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P4-01 | Processed store missing at startup | `/health` degraded or `/recommend` → 503 with clear message | blocker |
| P4-02 | Store corrupt / unreadable | 503 + log exception; no stack trace leaked to client | high |
| P4-03 | `POST /recommend` with empty body | 422 validation error | high |
| P4-04 | Extra unknown JSON fields | Ignore or reject per FastAPI config; documented | low |
| P4-05 | Wrong content type (`text/plain`) | 422/415 | medium |
| P4-06 | Very large JSON body | Reject / size limit | medium |
| P4-07 | Concurrent recommend requests | Thread-safe store read; no shared mutable prompt corruption | high |
| P4-08 | `/meta/locations` on huge distinct set | Returns list (possibly sorted); acceptable latency | medium |
| P4-09 | Empty meta lists (broken store) | Empty array + not 500 | medium |
| P4-10 | CORS if UI on different origin | Configure CORS for local UI origin | high |
| P4-11 | Trailing slash / method not allowed | Standard FastAPI 404/405 | low |
| P4-12 | Recommend returns empty matches | 200 with `results: []` + hints (not 404/500) | blocker |
| P4-13 | LLM fallback path via API | 200 with `meta.fallback: true` | high |
| P4-14 | Sensitive data in error responses | No API keys or filesystem paths in production errors | high |
| P4-15 | Hot-reload mid-request during demo | Prefer stable process for demos; document caveat | low |

---

## Phase 5 — User Interface

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P5-01 | Submit with empty required fields | Inline validation; no API call | blocker |
| P5-02 | API down / connection refused | User-friendly error; retry guidance | blocker |
| P5-03 | Slow recommend (LLM latency) | Loading spinner/disabled submit; no double-submit | high |
| P5-04 | Double-click submit | Single in-flight request | high |
| P5-05 | Empty results | Empty state + “try relaxing filters” copy | blocker |
| P5-06 | Fallback used | Optional subtle notice; still show cards | medium |
| P5-07 | Missing optional fields (url, summary) | UI doesn't crash; hide empty sections | high |
| P5-08 | Long restaurant names / explanations | Wrap/truncate gracefully; layout intact | medium |
| P5-09 | Special characters / HTML-looking text in explanations | Escape/render as text (no XSS if web UI) | high |
| P5-10 | Meta dropdowns fail to load | Fallback to free-text location/cuisine inputs | medium |
| P5-11 | Huge location dropdown (thousands) | Searchable select or typeahead | medium |
| P5-12 | Rating slider at 5.0 with niche cuisine | Likely empty; empty state clear | medium |
| P5-13 | Mobile / narrow laptop viewport | Form + results usable without horizontal clip | medium |
| P5-14 | Browser back/refresh mid-flow | Sensible reset or retained form state (document behavior) | low |
| P5-15 | Streamlit rerun clears state unexpectedly | Session state preserves last query/results where intended | medium |

---

## Phase 6 — Hardening & Polish

| ID | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- |
| P6-01 | Progressive relaxation changes results silently | Indicate which constraints were relaxed | high |
| P6-02 | Relaxation still yields zero | Final empty state with explicit exhausted strategy | high |
| P6-03 | LLM retry storm under outage | Cap retries; then fallback; avoid cost spikes | high |
| P6-04 | Cache returns stale data after store rebuild | Cache key includes store version/mtime or cache cleared on rebuild | high |
| P6-05 | Cache key collisions for similar preferences | Canonicalize preference serialization before hash | medium |
| P6-06 | Logs contain API keys or full prompts with secrets | Redact secrets; truncate prompts if needed | blocker |
| P6-07 | Tests flake due to live LLM calls | Unit/integration tests mock LLM by default | blocker |
| P6-08 | Timezone / locale affect number parsing in tests | Use explicit parsers; locale-independent | medium |
| P6-09 | Windows vs Linux path separators in CI | Pathlib everywhere | medium |
| P6-10 | Demo script preferences return empty on fresh dataset subset | Pin known-good demo queries verified against store | high |
| P6-11 | Observability metrics divide by zero (0 requests) | Safe rates/defaults | low |
| P6-12 | README instructions drift from actual module paths | Phase-6 doc pass keeps commands copy-pasteable | medium |

---

## Cross-Phase Scenarios

These span multiple phases and are easy to miss in isolated unit tests.

| ID | Phases | Scenario | Expected behavior | Severity |
| --- | --- | --- | --- | --- |
| XP-01 | 1→2 | User asks `Delhi` but dataset is Bangalore localities | Empty or weak match + guidance about available cities/localities | high |
| XP-02 | 2→3 | `top_k=5` but only 2 candidates | Return 2 results; no padding with fakes | blocker |
| XP-03 | 2→3→4 | Soft preference contradicts hard filters (“cheap” + `budget=high`) | Hard filters win; LLM may note tension in explanation | medium |
| XP-04 | 1→3 | Restaurant name contains quotes/newlines | Survives ingest → prompt → API JSON | high |
| XP-05 | 3→5 | Explanation references dishes not in payload | Prefer explanations grounded in provided fields; accept mild LLM flourish | low |
| XP-06 | 4→5 | API schema field rename without UI update | Contract tests or shared models prevent silent blank UI | high |
| XP-07 | 1→6 | Ingestion rerun changes IDs → breaks cached recommendations | Stable IDs + cache invalidation | high |
| XP-08 | 0→4 | `LLM_BASE_URL` points to wrong provider | Clear auth/model error → fallback | medium |
| XP-09 | 2→6 | Filter relaxation order unexpected to user | Document order: cuisine → rating → budget (as planned) | medium |
| XP-10 | 3→4→5 | Partial outage: meta works, recommend falls back | UI still shows results; optional fallback badge | medium |

---

## Suggested Test Matrix (priority)

Minimum automated coverage before demo:

| Priority | Cover these IDs |
| --- | --- |
| P0 tests | P1-06, P1-08, P1-24, P2-01, P2-12, P2-17, P2-21, P2-23, P3-01, P3-04, P3-05, P3-06, P3-12, P4-01, P4-12, P5-01, P5-02, P5-05, XP-02 |
| P1 tests | P1-07, P1-09, P1-18, P2-03, P2-07, P2-19, P2-20, P3-10, P3-14, P3-21, P4-07, P4-13, P5-03, P5-09, XP-01, XP-04 |
| Nice-to-have | Remaining medium/low rows as time allows |

---

## Empty-Result Playbook (user-facing)

When filters return no restaurants, suggest in order:

1. Check spelling of location (try a known locality from `/meta/locations`).
2. Remove or broaden cuisine.
3. Lower `min_rating`.
4. Switch budget band (or clear cost-null exclusion awareness).
5. Reminder: this dataset is largely Bangalore-centric — `Delhi` may not match.

---

## Related Docs

- [`implementation-plan.md`](./implementation-plan.md) — phases and exit criteria  
- [`architecture.md`](./architecture.md) — contracts, fallback, threats  
- [`problemStatement.md`](./problemStatement.md) — product requirements  
