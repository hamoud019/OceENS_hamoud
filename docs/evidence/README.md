# Evidence index: where to look for each point

Branch: `course-2026-fallback-clean-bench`. PostHog and the deployed app need a login, so
what they showed is saved here as screenshots and written in the files below.
The PostHog screenshots show times in my local time (UTC+1); the docs use UTC.

## C1: Design under a number

| Point | Open this |
|---|---|
| C1.a: the number before the design | [ADR 0002](../adr/0002-summaries-wait-is-announced-not-shortened.md), "What came before the code": "a few hours, with an estimate if longer" on 29 September, code on 2 October ([#2](https://github.com/hamoud019/OceENS_hamoud/pull/2)), made precise as 3 h on 12 October |
| C1.b: where the number comes from | ADR 0002, "Where the number comes from": the numbers A–D (85 jobs counted on the seed), and the code facts with file and line; also [Design Document](../design-document.md) |
| C1.c: the seam, and locality | ADR 0002, "The seam, and why it earns its place"; the module: `src/oceens/services/summaries_progress.py`, line 74; [#8](https://github.com/hamoud019/OceENS_hamoud/pull/8) |
| C1.d: a test proves the number | `tests/test_summaries_progress.py`: an in-memory database, passed to the module; [#2](https://github.com/hamoud019/OceENS_hamoud/pull/2) (red first), [#11](https://github.com/hamoud019/OceENS_hamoud/pull/11) (against 3 h) |
| C1.e: where the design stops holding | ADR 0002, "Where it stops holding", "What the user sees", "Deliberately left out" |

## C2: CI/CD pipeline

| Point | Open this |
|---|---|
| C2.a: the Architecture Check | [c2a-architecture-check-violation.jpg](c2a-architecture-check-violation.jpg): `[FAIL] src/oceens/sondage_loader.py:12` reaches the private `oceens.core.auth._build_msal_app` (run 37014237744, [#1](https://github.com/hamoud019/OceENS_hamoud/pull/1)). The boundaries are in [`tach.toml`](../../tach.toml). |
| C2.b: red on a real mistake | [#10](https://github.com/hamoud019/OceENS_hamoud/pull/10): the estimate counted one survey only, `assert 900 == 9000` |
| C2.c: the ruleset blocks a red PR | [c2c-ruleset-blocks-red-pr.jpg](c2c-ruleset-blocks-red-pr.jpg): #10 reopened on 20 December, `test` red and **Required**, the merge button disabled; closed again without merging |
| C2.d: only what passed ships | `.github/workflows/architecture.yml`: `needs: [architecture, test]`, and the image tagged with the commit |
| C2.e: the Promotion | [#18](https://github.com/hamoud019/OceENS_hamoud/pull/18): a red staging deploy, skipped by the promotion run, which shipped the last green image; reverted in #19 |
| C2.f: what the pipeline missed | [#12](https://github.com/hamoud019/OceENS_hamoud/pull/12): a bug all 27 tests missed, and the test that catches it |
| C2.g: the cost of a push | [#13](https://github.com/hamoud019/OceENS_hamoud/pull/13) and [`docs/ci-cost.md`](../ci-cost.md): from 4 to 2 billed minutes per push |

## C3: Production errors

| Point | Open this |
|---|---|
| C3.a: an error production showed | [c3a-production-error-gateway-503.jpg](c3a-production-error-gateway-503.jpg): in production, the summaries daemon failed because the LLM gateway answered `503`. The code looks right; only production showed it. |
| C3.b: who an error reached | [#4](https://github.com/hamoud019/OceENS_hamoud/pull/4) (the signed-in email on each request, the daemon under `oceens-summaries`), [#5](https://github.com/hamoud019/OceENS_hamoud/pull/5) (caught errors sent with `report()`) |
| C3.c: ranked by users, then rate | [`docs/production-errors.md`](../production-errors.md), "What production measured" and "How they are ranked" |
| C3.d: one left for later | `docs/production-errors.md`, "Left for later": the data, and what would bring each one back |
| C3.e: a fix proved in production | [c3e-fix-16-addresses-gone.jpg](c3e-fix-16-addresses-gone.jpg): request lines with an address until the promotion of [#16](https://github.com/hamoud019/OceENS_hamoud/pull/16), then none; also [#15](https://github.com/hamoud019/OceENS_hamoud/pull/15) |
| C3.f: a missing signal | [#14](https://github.com/hamoud019/OceENS_hamoud/pull/14): PostHog could not count requests per page, so no rate; the code now sends one line per request |
