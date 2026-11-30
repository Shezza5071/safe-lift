# Max - WHS advisor by KRS Solutions

*Minimising Risk, Maximising Safety*

Max reviews WHS documents and photos of work against Australian WHS/OHS legislation, approved codes of practice and the standards they reference. It finds gaps, recommends safer controls using the hierarchy of control, and answers workers' questions. **Every recommendation goes to a supervisor, who approves, approves with changes, or rejects it. A rejection needs a written reason.**

> Max supports, but does not replace, duty holders' obligations under WHS law. Verify references against the authorised legislation before relying on them.

![Worker view of a review](docs/review-worker.png)

## What it does

| Feature | How |
|---|---|
| Reviews documents | SWMS, risk assessments, task hazard assessments (THA/JHA/JSA/Take 5), daily task plans / pre-starts, procedures and policies. PDF, Word, Excel, text and photos (including a photo of a paper SWMS). Anything else is marked out of scope. |
| Legislation coverage | All 9 jurisdictions (Cth, NSW, Vic, Qld, SA, WA, Tas, ACT, NT): Acts, Regulations, model and state Codes, Victorian Compliance Codes, and referenced Australian/ISO standards. See `knowledge/`. |
| Hierarchy of control | Each recommendation shows the current control level, the recommended level, and an option at each level with a note on whether it's reasonably practicable, so crews and supervisors can make an informed choice. |
| Plain-English explanation | Each recommendation has a "Why this matters" box written for workers. |
| Photos | Workers can take photos on a phone (camera opens straight away) when they upload, or in the chat. Photos are shrunk on the phone before upload. |
| Ask Max | Chat on each review. Max knows the documents, its own findings and the supervisor's decisions. |
| Approvals | Supervisors decide on each recommendation. Rejecting needs a comment of at least 15 characters; approving with changes needs a comment. Supervisors can't approve their own uploads (unless `MAX_ALLOW_SELF_APPROVAL=1`). Once every recommendation is decided, the review closes and can't be changed. |
| Audit trail | Every upload, review, decision, comment, question and login is logged with who did it and when. |
| Report | "Print / save PDF" gives a KRS-branded report. |
| Roles | Worker (sees own reviews), supervisor (sees all, approves), admin (also manages users). |

## Guardrails (scope parameters)

These are set in `app/prompts.py` and `knowledge/`:

- Reviews only the six document types and photos of work. Anything else is returned as out of scope with no recommendations.
- Cites only the instruments in the knowledge base, for the jurisdiction the user picked, and points out where Victoria (not harmonised) or NSW (r 55C) differ.
- Never makes up a provision number. If it isn't sure, it cites the instrument and Part and flags the reference as **verify**.
- Never treats a voluntary standard (ISO 45001, ISO 45003, ISO 31000, ICMM CCM, bowtie) as a legal requirement.
- Flags recent changes (see below).
- Never says a recommendation is approved. It tells workers to stop work only where there is a serious and imminent risk (model WHS Act s 84).

## Recent changes built into the knowledge base (checked 30 Nov 2026)

- **Workplace exposure limits (WEL) replace the exposure standards (WES) from 1 December 2026.** Phosphine and diesel particulate matter are deferred. Qld has transition arrangements for 15 substances until 1 Dec 2029; WA's implementation period runs to 30 Nov 2027. [Safe Work Australia](https://safeworkaustralia.gov.au/media-centre/news/new-workplace-exposure-limits-wel-apply-1-december-2026), [WA statement of regulatory intent](https://www.wa.gov.au/system/files/2026-11/statement-of-regulatory-intent-wels.pdf), [WorkSafe Qld](https://www.worksafe.qld.gov.au/safety-and-prevention/hazards/hazardous-exposures/workplace-exposure-limits)
- **15 model Codes updated on 12 Nov 2026** for the WEL change, including *How to manage WHS risks*. [Safe Work Australia](https://www.safeworkaustralia.gov.au/media-centre/news/model-codes-practice-updated-support-transition-workplace-exposure-limits)
- **New model Codes:** *Elevating work platforms* (Jan 2026) and *Managing the risks of biological hazards at work* (Mar 2026). Check whether each state has adopted them. [EWP](https://www.safeworkaustralia.gov.au/media-centre/news/new-model-code-practice-elevating-work-platforms-now-published-0), [Biological hazards](https://www.safeworkaustralia.gov.au/doc/model-code-practice-managing-risks-biological-hazards-work)
- **NSW WHS Regulation 2025** started on 22 Aug 2025 and replaced the 2017 Regulation. Under r 55C, psychosocial risks must be managed using the r 36 hierarchy. [NSW legislation](https://legislation.nsw.gov.au/view/html/inforce/current/sl-2025-0440), [Clayton Utz](https://www.claytonutz.com/insights/2025/november/work-health-and-safety-regulation-2025-nsw-key-changes)
- **Vic OHS (Psychological Health) Regulations 2025** started on 1 Dec 2025, with the *Psychological health* Compliance Code. [WorkSafe Victoria](https://www.worksafe.vic.gov.au/psychological-health-regulations-frequently-asked-questions)
- **SA Codes on psychosocial hazards and on sexual and gender-based harassment** started on 19 Feb 2026. [SafeWork SA](https://www.safework.sa.gov.au/news-and-alerts/news/news/2025new/tools-to-help-manage-psychosocial-risks-at-work)

Items marked "verify" in `knowledge/*.json` still need checking against the authorised versions, especially industrial manslaughter section numbers and commencement dates, Vic OHS Regulations 2017 r 327, and the current list of Victorian Compliance Codes.

## Run it

```bash
cd max
pip install -r requirements.txt

# Try it without an API key (sample output; demo logins worker/worker, supervisor/supervisor, admin/admin)
MAX_DEMO_MODE=1 uvicorn app.main:app --port 8000

# Live
export ANTHROPIC_API_KEY=...          # or `ant auth login`
export MAX_SECRET_KEY=$(python -c "import secrets; print(secrets.token_hex(32))")
python -m app.manage add-user sapna "Sapna Nath Greer" admin
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Then open http://localhost:8000. Admins add workers and supervisors from the **Users** page. Run tests with `python -m pytest -q`.

Put it behind HTTPS before it's used outside a test environment (session cookies are marked secure when demo mode is off).

| Setting | Default | Purpose |
|---|---|---|
| `MAX_MODEL` | `claude-opus-5-5` | Claude model |
| `MAX_REVIEW_EFFORT` / `MAX_CHAT_EFFORT` | `high` / `medium` | Depth of reasoning (higher means better but slower and dearer) |
| `MAX_DEMO_MODE` | `0` | Sample output, no API calls |
| `MAX_ALLOW_SELF_APPROVAL` | `0` | Let a supervisor decide on their own upload (small sites) |
| `MAX_DATA_DIR` | `max/data` | Database and uploaded files |
| `MAX_FILE_MB` | `25` | Upload size limit per file |

## How it works

- `app/reviewer.py` sends the documents and photos to Claude (Opus 5.5, adaptive thinking). The review comes back as structured JSON that must match `app/schema.py`, so the approval workflow always gets well-formed recommendations. Server-side fallback is on: if Claude's safety checks decline a request, it's re-run on a fallback model rather than failing.
- The system prompt plus the full knowledge base (`app/prompts.py`, `app/knowledge.py`) is the same for every request, so it's prompt-cached. Repeat reviews and chats cost much less for that part.
- `app/main.py` is the FastAPI app: uploads, background review, decisions, chat, audit. Data is stored in SQLite (`app/db.py`).
- `static/` holds the front end (no build step), using the KRS palette and logo from the KRS Canva templates.

## Updating the knowledge base

Edit the JSON files in `knowledge/` and update `last_reviewed`. Restart the app; tests check that every jurisdiction and document type is still covered. Replace `static/krs-logo.png` with the master logo file for a sharper image (the current one was taken from a Canva thumbnail).
