# job-application-assistant 0.5.2: market keyword list and Sri Lanka finance

Short design (small change).

## Intent

A candidate often wants the strongest CV for a job title before there is one ad to tailor to. Today the skill measures keyword coverage only against a single ad's `terms.txt`, so "the best ATS-ready CV for Senior Accounts Executive roles in Sri Lanka" has no target to measure against. The finance role profile also knows only overseas credentials (CPA, ACCA, CIMA) and international standard names, so a Sri Lankan finance CV loses keywords that local ads use and that international ads search for.

## Goals

- A **market keyword list**: when there is no single ad, build `terms.txt` from 5 to 8 recent, real ads for the target title and country, keep the terms that appear in at least two of them, and record which ads it came from. The base CV is checked against it; per-job tailoring still uses that job's own ad.
- **Sri Lanka in the finance profile**: CA Sri Lanka stages, AAT Sri Lanka (MAAT) and CMA Sri Lanka, each confirmed on the body's own site with the month checked; local standards written with their international names (SLFRS/LKAS with IFRS/IAS, SLAuS with ISA); local tax and statutory terms (VAT, SSCL, WHT, RAMIS, IRD, EPF/ETF, APIT where evidenced); local job sites to sample ads from.
- **Referees for Sri Lanka**: local ads and employers commonly expect two non-related referees. Rule: ask the candidate; recommend including two at the end with each referee's consent. The default elsewhere stays "leave them out".
- **A reworded CV is not evidence**: a claim that appears only in a rewritten CV (one the candidate or a tool produced from an older one) is confirmed with the candidate before it is kept.

## Non-goals and anti-goals

- No numeric 0 to 100 "ATS score". The checker stays a structural check plus coverage, as `ats-cv.md` already says. (Option 2 was considered and declined.)
- No invented or summarised ads: only real ads read in full, linked in the list's header comment.
- No candidate data in the skill, evals, tests or this doc. Examples are fictional.

## Approaches considered

1. **Market keyword list plus local finance guidance (chosen).** Doc changes to `ats-cv.md`, `roles/finance-accounting.md`, `SKILL.md`; checker unchanged except one heading name. Gives a real, measurable target without a pseudo-score.
2. Option 1 plus a weighted 0 to 100 score in `ats_check.py`. More code and tests; implies a vendor-style score the skill avoids promising.
3. No skill change; build the one CV by hand. Fastest today; the next Sri Lankan finance candidate hits the same gaps.

## Changes

- `references/ats-cv.md`: new section "No ad yet: the market keyword list" (method above, file header format with ad links and date, the at-least-two rule, keep only terms with evidence, coverage reported by `--terms`); Sri Lanka row in the region table gains the referee rule.
- `references/roles/finance-accounting.md`: "Sri Lanka" subsection under Keywords and credentials; local job sites; screening answer for "Are you a member of AAT / at which CA Sri Lanka level?" (stage as it is, never rounded up); Sources updated with the check month.
- `SKILL.md`: step 2 points to the market keyword list when there is no ad; one "Mistakes to avoid" line on reworded CVs; version 0.5.2 (0.6.0 is reserved for the tracker release in progress).
- `scripts/ats_check.py`: accept "Professional Qualifications" as an optional section heading (common in Commonwealth CVs), with a test in `tests/test_ats_check.py`.
- `CHANGELOG.md`: Unreleased entry.

## Builder's calls

- Exact wording, and where in each file the new text sits.
- Which official pages confirm each Sri Lankan body; anything not confirmable is listed under "Unverified: confirm".

## Then: the CV (outside the repo)

Built with the updated skill in the candidate's private folder: Old CV and certificate as evidence, New-CV-only claims and any real figures confirmed with the candidate first, market list from real Sri Lankan Senior Accounts Executive ads, A4 .docx and PDF, `ats_check.py` exits 0 with no warnings, coverage reported.
