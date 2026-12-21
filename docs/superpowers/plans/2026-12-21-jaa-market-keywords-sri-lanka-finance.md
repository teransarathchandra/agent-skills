# job-application-assistant 0.6.0: market keyword list and Sri Lanka finance — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let the skill build and measure a CV against a market keyword list when there is no single ad, and give the finance profile what Sri Lankan finance CVs need.

**Architecture:** Mostly reference-doc changes inside `skills/job-application-assistant/`. One code change: `ats_check.py` accepts "Professional Qualifications" as an optional heading. Coverage against the market list reuses the existing `--terms` flag unchanged.

**Tech Stack:** Markdown; Python 3.9+ standard library (`ats_check.py`); `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-21-jaa-market-keywords-sri-lanka-finance-design.md`

## Global Constraints

- No numeric 0 to 100 "ATS score"; the checker stays a structural check plus coverage.
- No invented or summarised ads: only real ads read in full, linked in the list's header comment.
- No candidate data in the skill, evals, tests, plan or spec. Examples are fictional (`[CANDIDATE]`, "a fictional 3-entity group").
- Every credential fact names its body and is confirmed on the body's own site; the Sources section records "Checked 2026-12". Anything not confirmable goes under "Unverified: confirm".
- Skill version becomes `0.6.0`; CHANGELOG line under `## [Unreleased]`; Conventional Commits.
- Before finishing: `python scripts/validate_skills.py` and `python -W error -m unittest discover -s tests` both pass.

## Review Focus

1. A market list built from fewer than five real ads: the doc says to say so and use what exists, not pad it.
2. A market term the candidate has no evidence for: stays out of the CV (named as a gap), even though it appears in many ads.
3. "Professional Qualifications" as the only qualifications heading: the Education requirement still warns, so the CV keeps an Education heading. Pinned by a test in Task 1.
4. A part-qualified CA Sri Lanka stage ("Corporate Level, following"): screening answers give the stage as it is, never "qualified".
5. Referees on a non-Sri-Lanka version: still left out; the new rule is scoped to the Sri Lanka row only.

---

### Task 1: Checker accepts "Professional Qualifications"

**Files:**
- Modify: `skills/job-application-assistant/scripts/ats_check.py` (`HEADING_GROUPS["Other"]`)
- Test: `tests/test_ats_check.py`

**Interfaces:**
- Produces: `"professional qualifications"` in the `Other` accepted set (optional section, not a substitute for Education).

- [ ] **Step 1: Write the failing tests** in `CheckDocxTests`:
  - `test_professional_qualifications_heading_is_known`: `clean_paragraphs() + [para("Professional Qualifications", style="Heading1"), para("Member, a fictional accounting body")]` → no warning containing `'Professional Qualifications'`; `result["warnings"] == []`.
  - `test_professional_qualifications_does_not_replace_education`: a document with contact, Summary, Skills, Experience and "Professional Qualifications" headings but no Education → some warning contains `"Education"`.
- [ ] **Step 2: Run** `python -W error -m unittest tests.test_ats_check -v` → the first new test FAILS (unknown heading warning); the second passes.
- [ ] **Step 3: Add** `"professional qualifications"` to the `Other` set in `HEADING_GROUPS`.
- [ ] **Step 4: Run** the same command → all PASS.
- [ ] **Step 5: Commit** `feat(jaa): accept Professional Qualifications as a CV heading`.

### Task 2: Market keyword list and the reworded-CV rule

**Files:**
- Modify: `skills/job-application-assistant/references/ats-cv.md` (Contents list; new section after "Keywords from the ad"; Sri Lanka row of the region table; Layout bullet on referees points to the region table)
- Modify: `skills/job-application-assistant/SKILL.md` (step 2; "Mistakes to avoid")

**Interfaces:**
- Produces: section anchor `ats-cv.md#no-ad-yet-the-market-keyword-list`, linked from SKILL.md step 2 and from the finance profile (Task 3).

- [ ] **Step 1: Write the section "No ad yet: the market keyword list"** with these fixed rules:
  1. Use when the candidate wants a base CV for a title and country with no single ad yet.
  2. Find 5 to 8 recent (last 60 days), real ads for that title in that country, from the role profile's job sites or ones the candidate links; read each in full. Fewer than five: say so and use what exists.
  3. Write `terms.txt` as usual (one term per line, aliases with `|`); keep a term only if it appears in at least two ads. Header comments: title, country, month built, and one `# ad: <URL>` line per ad.
  4. Put a term in the CV only where evidence supports it; a frequent term without evidence is a gap to raise with the candidate, never added.
  5. Run `python scripts/ats_check.py CV.docx --terms market-terms.txt`; report coverage as "N of M market terms". It is a guide, not a score.
  6. Per-job tailoring (step 5) still uses that job's own ad. Rebuild the list if it is older than about three months.
- [ ] **Step 2: Sri Lanka row** notes: "Two non-related referees are common in local CVs: ask; recommend including two at the end, with each referee's consent." Update the Layout bullet that says to leave out references to add "except where the region table says otherwise".
- [ ] **Step 3: SKILL.md step 2**: one sentence: "With no ad yet, build a market keyword list from 5 to 8 real ads and check coverage against it: [link]." Add one "Mistakes to avoid" line: "Treating a reworded CV as evidence. A claim found only in a rewritten CV (by the candidate or a tool) is confirmed with the candidate before it stays; the older CV, certificates and records are the sources."
- [ ] **Step 4: Run** `python scripts/validate_skills.py` → exits 0 (Contents list matches headings, links resolve).
- [ ] **Step 5: Commit** `feat(jaa): market keyword list for a base CV, and reworded CVs are not evidence`.

### Task 3: Sri Lanka in the finance profile

**Files:**
- Modify: `skills/job-application-assistant/references/roles/finance-accounting.md`

**Interfaces:**
- Consumes: anchor from Task 2.

- [ ] **Step 1: Confirm facts on official sites** (casrilanka.com, aatsl.lk, cma-srilanka.org): CA Sri Lanka level names (for example Business / Corporate / Strategic levels) and member designations (ACA); AAT Sri Lanka levels and member designation (MAAT); CMA Sri Lanka designation. Note any that could not be confirmed.
- [ ] **Step 2: Add a "Sri Lanka" subsection** under "Keywords and credentials":
  - The bodies and designations as confirmed; a stage in progress is written as "CA Sri Lanka, Corporate Level (in progress)", never rounded up.
  - Write local standards with their international names once each: "SLFRS / LKAS (IFRS / IAS)", "SLAuS (ISA)".
  - Local terms to list where evidenced: VAT, SSCL, WHT, Stamp Duty, APIT, RAMIS e-filing, Inland Revenue Department (IRD), EPF / ETF, bank reconciliations, month-end close.
  - Local job sites for the market list: topjobs.lk, xpress.jobs, LinkedIn Jobs (Sri Lanka); link to the Task 2 anchor.
- [ ] **Step 3: Screening questions**: add "AAT member, or which CA Sri Lanka level?": the designation held, or the stage and body as it is.
- [ ] **Step 4: Sources**: add "Checked 2026-12" lines per body, with confirmed or unverified status.
- [ ] **Step 5: Run** `python scripts/validate_skills.py` → exits 0. **Commit** `feat(jaa): Sri Lanka credentials and terms in the finance profile`.

### Task 4: Version, changelog, full check

**Files:**
- Modify: `skills/job-application-assistant/SKILL.md` (`version: "0.6.0"`), `CHANGELOG.md` (`## [Unreleased]` → `### Added`)

- [ ] **Step 1:** Bump version; add one CHANGELOG line: "`job-application-assistant` 0.6.0: a market keyword list (5 to 8 real ads, terms in at least two) to build and measure a base CV before there is one ad; Sri Lanka credentials (CA Sri Lanka, AAT Sri Lanka, CMA Sri Lanka), local standards paired with IFRS/ISA names, local tax terms and job sites in the finance profile; the referee rule for Sri Lankan CVs; reworded CVs are confirmed, not taken as evidence; `ats_check.py` accepts "Professional Qualifications"."
- [ ] **Step 2: Run** `python scripts/validate_skills.py && python -W error -m unittest discover -s tests` → both pass; show the output.
- [ ] **Step 3:** `graphify update .`; **Commit** `chore(jaa): 0.6.0, its changelog entry`.

## After the plan (outside the repo)

Build the CV with the updated skill in the candidate's private folder outside the repo: market list from real Sri Lankan Senior Accounts Executive ads, claims confirmed with the candidate, A4 `.docx` and PDF, `ats_check.py` exits 0 with no warnings, coverage reported.
