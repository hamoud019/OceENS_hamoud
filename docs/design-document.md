# Design Document: how soon are a survey's summaries ready?

## The problem

A programme manager closes a survey and clicks "generate". One program, the daemon, writes
the summaries one by one. Before this design, the page only showed "12/45": it did not say
whether to wait or come back later.

## The requirement

One survey's summaries are ready **within 3 h** of the click. If it takes longer, the page
shows an estimate of the time left.

Why 3 h: the only need we had was "a delay of a few hours is expected". I read this as 3 h.
It is my own choice; no user confirmed it.

## The numbers

| | Value | How I know it | How sure |
|---|---|---|---|
| A: jobs per survey | **85** | Counted on the seed data: 9 open questions, 20 modules, 1.35 teachers per module. One question about 2 teachers makes 2 jobs. | Counted, but the data is generated, not from real students |
| B: time for one job | 20 s | One job measured: 18.6 s on 25 September 2026 (model gemma4:26b). The largest took 55 s. | Low: one measure, and production now uses another model. **To measure again** |
| C: surveys generated the same evening | 10 | Guess: managers click at the last moment | Low: no data exists |

My first estimate for A was 45. The data gives 85, so I use 85. A seed job holds little text
(2 answers, about 230 characters), so real jobs may take longer than the seed suggests.

## What the code does

| Fact | Where |
|---|---|
| The click on a closed survey puts the jobs in the `summaries` table. That table is the queue. | `src/oceens/routers/summaries.py`, `generate_summaries` |
| One job per (open question, module, teacher) that has at least one answer. The number of students does not change it. | same file, lines 78–83 and 95 |
| One daemon takes the first waiting job from any survey. All surveys share one queue. | `src/oceens/summaries_generator_daemon.py`, lines 347–349 |
| A call to the model is cut after 120 s. A failed job is not tried again. | same file, line 55 |
| When the queue is empty, the daemon waits 30 s. | same file, line 53 |

## The calculation

| | One survey (85 jobs) | 10 surveys (850 jobs) |
|---|---|---|
| Typical, 20 s a job | **28 min** | **4 h 43** |
| Slowest, 120 s a job | 2 h 50 | 28 h 20 |

One survey is ready within 3 h, even at the slowest. A busy evening of 10 surveys is not: the
last one takes 4 h 43. That is why the page shows the time left.

3 h means 540 jobs at 20 s: **6 surveys** of 85 jobs.

## The design

**One module**, `src/oceens/services/summaries_progress.py`, answers one question:
`survey_progress(session, survey_id)` gives the jobs done, waiting and failed, and the
estimated time left.

- **Estimate:** all waiting jobs in the queue × 20 s. It counts every survey, because the
  queue is shared. It may count some jobs that come after yours.
- **Why one module:** locality. The three dashboards and the survey list ask it instead of
  counting themselves, so a change is made in one place.
- **Not leverage:** there is only one real database behind it. Tests use one in memory.
- **No database change.** Status 0 is waiting, 200 is done, anything else is an error.

## When it fails

- **Slow model:** the real wait is longer than the estimate.
- **Stopped daemon:** the page still shows a time left, but nothing moves.
- **The page does not refresh by itself.**

## Left out on purpose

- A second daemon or machine: it needs more model capacity.
- An order between surveys: the daemon would have to change.
- A check that the estimate is close to the real time. My goal was within 25 %; nobody has
  measured it yet.

## History

| Date | What happened |
|---|---|
| 25 September 2026 | Issue opened (EPF-MDE/OceENS#114); B measured |
| 29 September | First content: A = 45, B = 20 s, C = 10, and "a delay of a few hours is expected" |
| 2 October | First test and module ([#2](https://github.com/hamoud019/OceENS_hamoud/pull/2)) |
| 12 October | Version 1 writes the requirement as **3 h**, after the first code |
| December | Dashboards use the module (#8); seed data counted: 85 jobs, A changed from 45 (#22) |
