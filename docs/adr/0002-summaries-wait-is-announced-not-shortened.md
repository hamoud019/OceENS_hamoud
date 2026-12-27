# The summaries' wait is announced, not shortened

**Requirement (D).** One survey's summaries are ready within **3 h** of the click on
"generate", or, beyond that, the programme manager sees a true estimate of the time left,
not a bare "12/45". (Design Document, EPF-MDE/OceENS#114; spec EPF-MDE/OceENS#153.)

**The number came first.** The order, by date:
1. **25 September 2026:** I wrote the 3 h requirement and its assumptions in my Design Document
   (EPF-MDE/OceENS#114), before any code.
2. **2 October 2026:** the module and its first test came after it, in
   [#2](https://github.com/hamoud019/OceENS_hamoud/pull/2). The test was red before the module existed.
3. **December 2026:** this ADR brings that requirement into this repository and adds the
   design's limits, since the Design Document lives outside it.

**Where the number comes from.**

| | Value | Kind | Source |
|---|---|---|---|
| A | 45 jobs per survey | assumption | my estimate for a real programme: 3 open questions × 12 modules × 1.2 teachers, plus a few survey-wide questions |
| B | 20 s per job, typically | assumption, measured | 18.6 s on a median seeded job, 25 September 2026, rounded up |
| C | 10 surveys the same evening | assumption | programmes ask at the last moment |
| D | 3 h | requirement | above |
| | one shared queue | fact in the code | `src/oceens/summaries_generator_daemon.py`, lines 347–349: the daemon takes the first pending job of any survey |
| | 120 s at most per job | fact in the code | `src/oceens/summaries_generator_daemon.py`, line 55 |
| | one job per (open question, module, teacher) that has at least one answer | fact in the code | `src/oceens/routers/summaries.py`, lines 78–83 and 95: the number of students does not change it |

10 × 45 × 20 s = 9,000 s = **2 h 30**, within D.

**A checked against the seed data (20 December 2026).** The four seeded surveys each have
20 modules and 1.35 teachers per module, and the query of `routers/summaries.py` gives
**85 jobs** each (79 about a module and a teacher, 6 survey-wide), not 45. So A depends on
the programme:
- with A = 45 (my estimate for a real programme): 10 surveys take 2 h 30, within D;
- with A = 85 (the seed): one survey takes 85 × 20 s ≈ 28 min, within D, but 10 surveys take
  850 × 20 s ≈ **4 h 43**, beyond D.

The estimate on the button does not use A or C: it counts the real pending jobs × B. So a
wrong A or C never makes the button lie; it only changes whether D is met.

**Decision.** Keep one daemon and one shared queue. One module,
`oceens.services.summaries_progress`, counts the whole queue and returns the time left
(pending jobs of the queue × `SECONDS_PER_JOB`); the three dashboards and the survey list
read it, and the robot button shows "environ N min restantes".

**The seam, and why it earns its place: locality, not leverage.**
- **The seam:** `survey_progress(session, survey_id)` in
  `src/oceens/services/summaries_progress.py`, line 74 (and `every_survey_progress`, line 90,
  for the dashboards).
- **Why locality:** the three dashboards (programme manager, facilitator, admin) and the survey
  list used to count done, pending and errors themselves, and a template decided alone what
  "finished" means. Now they all ask the module
  ([#8](https://github.com/hamoud019/OceENS_hamoud/pull/8)), so a change to the estimate
  (`SECONDS_PER_JOB`, or how the queue is counted) is made in one place.
- **Why not leverage:** only one table and one daemon sit behind it, so there is no second
  real version to plug in. The in-memory database of the tests is the only other one.

**Where it stops holding.**

- **More than 540 jobs in the queue** (3 h ÷ 20 s). That is **12 surveys** of 45 jobs, but
  only **6 surveys** of the seed's 85 jobs (6 × 85 = 510 jobs, 2 h 50; a 7th makes 3 h 18).
  With 52 surveys of 45 (every campus the same week), 13 h. D is missed, but the estimate
  stays true: the button says "environ 780 min restantes". Two tests pin these limits:
  `test_twelve_surveys_still_fit_d_and_a_thirteenth_does_not` and
  `test_with_the_seeds_85_jobs_six_surveys_fit_d_and_a_seventh_does_not`.
- **Slow jobs.** The estimate uses the typical 20 s. A busy GPU or a slower provider
  makes the real wait longer, up to 120 s a job (6 times the estimate), and nothing
  compares the estimate with what happened.
- **A stopped daemon.** The button keeps showing time left while nothing moves.

**What the user sees when it fails.** A long but true estimate, shown in minutes only
(780 min, not "13 h"). The page does not refresh by itself: the user clicks the button
to reload. Nothing says that the daemon has stopped.

**Deliberately left out.**

- A second machine or parallel workers: they would shorten the wait, but at the cost
  of a second GPU or LLM quota, and C = 10 fits D with one when A is about 45. With
  programmes the size of the seed (85 jobs), it would be the first thing to reconsider.
- A per-survey order, such as first come, first served: the daemon takes any pending job.
  A fair order would need changing the daemon, and the estimate would still have to count
  every survey ahead.
- Showing hours: minutes are enough while C is about 10.
