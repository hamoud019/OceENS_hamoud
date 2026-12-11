# What the pipeline costs

This fork is public, so GitHub runs its jobs for free. On a private repository, GitHub
bills every job by the minute, and rounds each job up to a whole minute. The figures
below would be the cost if the repository were private.

## Measured, 12 December 2026

| Run | Job | Duration | Billed |
|---|---|---|---|
| pull request #12, run 48895481373 | architecture | 9 s | 1 min |
| | test | 24 s | 1 min |
| merge of #12, run 48895607703 | architecture | 9 s | 1 min |
| | test | 18 s | 1 min |
| | deploy to staging | 133 s | 3 min |

## Before: every push ran twice

The workflow ran on `push` *and* `pull_request`, with no branch filter. A push to a pull
request's branch therefore started two runs, run 48895471261 (push) and run 48895481373
(pull request), each with `architecture` and `test`: **4 minutes billed** for checks that
ran twice.

A pull request with three pushes, then its merge: 3 × 4 + 5 = **17 minutes**.

## After: push runs on the default branch only

`push` now runs on `course-2026-fallback-clean-bench` alone. A push to a pull request's
branch starts only its `pull_request` run: **2 minutes**. The same pull request costs
3 × 2 + 5 = **11 minutes**, about a third less.

This changes nothing that the ruleset or the deploy relies on:
- the ruleset reads `architecture` and `test` from the pull request's own run;
- `deploy to staging` and the promotion's search read push runs on the default branch,
  and those still run.

**What it costs.** A branch pushed without a pull request is no longer checked. Open the
pull request, as a draft if needed, to get its checks.

## Not done, and why

- **Merging `architecture` and `test` into one job** would bill 1 minute instead of 2. It
  is not done: the ruleset requires them by name, and two jobs show which one failed.
- **The staging deploy (3 min)** spends most of its time building the image and waiting
  for the app to answer. It runs once per merge, so it is the price of shipping only what
  passed.
