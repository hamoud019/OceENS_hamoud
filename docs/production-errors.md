# Production errors, 20 December 2026: observed, ranked, fixed

Fork production (`hamoud019-oceens-production`) and Fork staging, read in the fork's PostHog
project (Error tracking and Logs). Fork production holds generated data and no real
users. The usage behind these figures was one session on 20 December, from 10:00 to
11:40 UTC, with these accounts:
- the programme manager, `oceens.program.manager@epf.fr`, who created a survey (MDAI5
  Printemps 2026-2027, 6 students), opened, exported and closed it, opened its charts and
  generated its summaries;
- five students, `oceens.student07` to `oceens.student11`, who answered it in different ways:
  every comment filled, all comments left empty, "Non" to the module, a 5,050-character
  comment, emoji and HTML in comments;
- `bob.leponge` and `oceens.student16`, who opened their dashboards.

The figures are small. They come from one session, not from a week of real users.

## What production measured

Requests come from PostHog Logs, which has one `uvicorn.access` line per request since #14.
Production received **269 page and API requests** (static files and `/favicon.ico` left
out) between 09:00 and 11:40 UTC.

| # | What failed | Where | Users reached | Occurrences, and rate | Status |
|---|---|---|---|---|---|
| 1 | Every page showed unstyled: CSS linked over `http://`, blocked by the browser | every page, staging and production | every visitor: 8 accounts used | every page view, since the first deploy | **fixed in #15**, proved |
| 2 | The visitor's address was sent to PostHog in each request line | every request, after #15 | every visitor after #15 | every request line, from #15's promotion (11:14) to #16's (11:38) | **fixed in #16**, proved |
| 3 | Summaries fail: the course's LLM gateway answered `503 Service Unavailable` when the daemon listed its models | `oceens-summaries`, `POST /api/surveys/5/generate-summaries` | 1: the programme manager | 1 generation out of 1, so 3 summaries out of 3 failed (100 %) | open: the gateway is outside this repo |
| 4 | The error of row 3 never reached Error tracking; log batches time out on their way to PostHog | both processes, both environments | none directly: it hides the errors of all the others | 7 failed log batches in production and 10 in staging that morning; 0 of 1 exception arrived | open |
| 5 | `/favicon.ico` answers 303, redirecting to `/` | every page view | 0: nobody sees it | 69 requests, against 269 page and API requests | **left for later** |
| 6 | At every start, the four `seed_answers*.csv` files are reported missing from the image | `oceens`, at start | 0: no request involved | 4 warnings per start | **left for later** |

## How they are ranked

By the users each one reached, then by its rate:

1. **Rows 1 and 2 first.** Every visitor met them, on every page or request.
   - Row 1 made the app look broken to everyone.
   - Row 2 sent personal data to a third party.
2. **Then row 3.** It reached one person, but it broke the whole summaries feature for
   them (100 % failure), and the page only says "0/3 (3 erreur(s))".
3. **Row 4 next**, because it hides the others. Without it, row 3 shows up in Logs but
   not in Error tracking, so a ranking made from Error tracking alone would miss it.
4. **Rows 5 and 6 last.** Nobody is reached.

## Fixed, and proved by production's data after the deploy

**Row 1, unstyled pages (#15).**
- Cause: App Service ends HTTPS and forwards plain HTTP. uvicorn trusted the forwarded
  header only from `127.0.0.1`, so `url_for` wrote `http://` links, which browsers block on
  an https page.
- Fix: the deploy sets `FORWARDED_ALLOW_IPS=*`. It now also fails if `/dev/login` links a
  file over http; that check, run on the old production, reported `responsive.css`,
  `site_header.css` and `theme.css`.
- Proved: after the promotion, production (`d9d6e13`) links
  `https://…/static/css/theme.css`, and the student dashboard shows styled again.

**Row 2, the visitor's address (#16).**
- Proved: PostHog's production request lines carried `37.66.226.164` until the promotion
  of `4ecf7d7` at about 11:38 UTC. From 11:39:02 they start with `- -`, and the requests are
  still counted per route.
- Test: `test_a_request_line_reaches_posthog_without_the_client_address` failed before the
  fix.

## Open

**Row 3, the gateway's 503.**
- This is the traceback of the one failed check, as PostHog Logs keeps it:
  `llm_client._list_models`, then `raise_for_status()`,
  `503 Server Error: Service Unavailable`.
- The gateway is the course's, so the fix is not in this repo. The next step is to ask the
  Instructor whether the gateway lists its models (`GET …/models`), then generate again and
  read the result.
- What would change in this repo: show the reason of a failed summary to the programme
  manager, not only a count.

**Row 4, lost signals.**
- The same code delivers an exception locally: against a fake PostHog it sent one `/batch/`
  with the `$exception`, with or without a token in the provider's URL.
- So the loss is on the way from Azure to `eu.i.posthog.com`, where log exports time out
  after 10 s.
- The next step is to measure it: count, per hour, the `Failed to export` lines against the
  lines that arrive, and check whether the PostHog client logs its own failed uploads.

## Left for later, and what would bring each one back

**`/favicon.ico` answers 303.**
- The data behind it: 69 redirects in one session, on every page view; no person sees
  anything wrong.
- What would bring it back: PostHog Logs nearing its quota (these lines are about a sixth
  of all request lines: 69 of 440), or a browser showing an error for it.

**Missing seed answers in the image.**
- The data behind it: 4 warnings at each start; no request involved. Students' surveys
  still show as completed.
- What would bring it back: a demo or a test on staging that needs the seeded answers.
