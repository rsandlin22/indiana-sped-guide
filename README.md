# Indiana Special Education Guide

A focused AI guide to Indiana special education rules for parents, teachers, and administrators. Someone types a question and answers one or two follow-up questions by tapping. The app then gives a plain-language answer that cites Article 7 (511 IAC 7), and the answer can be downloaded as a PDF memo. Questions outside its scope are referred to the school's special education department or the Indiana Department of Education.

## Sources

| Source | Version | Role |
| --- | --- | --- |
| Article 7, 511 IAC 7-32 to 7-50 | Official IAC text, retrieved Dec 2026 | Controls; at least 5 of every 12 passages sent to the AI come from it |
| IDOE Notice of Procedural Safeguards | August 2025 | Newest plain-language source |
| Navigating the Course | 2019 | Plain-language companion; yields where it differs from the two above |
| OSEP QA 23-01 and DCL 23-01, *State General Supervision Responsibilities under Parts B and C of IDEA* | July 2023 | Federal guidance on monitoring, findings, correction, determinations and enforcement |
| *Using Functional Behavioral Assessments to Create Supportive Learning Environments* (OSERS/OESE) | November 2024 | Federal guidance on FBAs, behavior plans and parental consent |
| *Myths and Facts Surrounding Assistive Technology Devices and Services* | January 2024 | Federal guidance on IDEA assistive technology requirements |
| Secretary Cardona's letter on restraint and seclusion | January 8, 2025 | Federal policy position; not a legal requirement |

Everything is in `public/kb.json`: 662 passages, with the last amendment date for each Article 7 section. The four federal documents add 134 passages, split by question, myth or section so each answer can cite, for example, "OSEP QA 23-01, Q. B-15".

**How federal guidance is used.** It shares a quota of up to 3 of the 12 passages and is included only when it matches the question nearly as well as the best passage does, so it shows up for questions about monitoring, FBAs, assistive technology or restraint, and stays out of everyday Article 7 questions. The AI is told that this guidance is nonbinding except where it restates IDEA, that it never overrides Article 7, and to label it as federal guidance when it relies on it.

## How it works

```
Browser                          server.js                       Claude API
-------                          ---------                       ----------
question + role  ──────────────▶ search kb.json (12 passages)
                                 clarify step  ────────────────▶ fast model: in scope? follow-ups?
follow-up buttons ◀────────────  questions + options
answers tapped   ──────────────▶ answer step   ────────────────▶ answer model, passages only
answer + sources ◀────────────── drops any source it wasn't sent
PDF memo built in the browser
```

- The API key lives only on the server. Questions are never logged or stored.
- The AI's rules live in `public/rag.js`, the same file the page uses. They limit it to the passages it's sent, require citations, and treat the question as information rather than instructions.
- Built-in protections: 10 questions per visitor per minute, 1,000-character questions, a 16 KB request cap, same-site requests only, and security headers.

## Run it locally

Needs Node 20 or newer. There are no dependencies to install.

```bash
cp .env.example .env    # then put your key in .env
npm run dev             # http://localhost:3000 (reads .env)
npm test                # smoke tests against a fake API
```

## Step 1: Put it on GitHub

**Command line.** This folder is already a Git repository with one commit.

1. On github.com, click **New repository**. Name it `indiana-sped-guide`, choose **Private** for now, and don't add a README, .gitignore or license.
2. From this folder, run:
   ```bash
   git remote add origin https://github.com/YOUR-USERNAME/indiana-sped-guide.git
   git branch -M main
   git push -u origin main
   ```

**Web upload instead.** Create the repository the same way, click **uploading an existing file**, and drag in everything in this folder. Your file browser may hide `.gitignore` and `.env.example`; upload those too.

**Never commit a real API key.** `.env` is already in `.gitignore`.

## Step 2: Deploy on Railway

1. At railway.com, sign in with GitHub, then choose **New Project → Deploy from GitHub repo** and pick `indiana-sped-guide`. Grant Railway access to the repository if it asks.
2. Railway detects Node and runs `npm start`. `railway.json` sets the start command and a health check at `/healthz`.
3. Open the service's **Variables** tab and add `ANTHROPIC_API_KEY`. Railway redeploys automatically.
4. Open **Settings → Networking** and click **Generate Domain** to get a public URL. You can add your own domain in the same place.
5. From then on, every push to `main` redeploys.

Optional variables: `MODEL` (answers, default `claude-sonnet-5-5`), `FAST_MODEL` (follow-up step, default `claude-haiku-5-5`) `RATE_LIMIT_PER_MIN` (default `10`), and `ANTHROPIC_VERSION` (default `2026-10-21`). That API version rejects `temperature`, `top_p` and `top_k`, so the server doesn't send them.

## Before you share the link

- **Spend limit:** set a monthly limit in the Anthropic Console. Each question makes two API calls: one to the fast model and one to the answer model.
- **Accuracy review:** run 20 to 30 real questions, ideally with a special education attorney or IDOE reviewer, and check each citation against the rule.
- **Privacy:** the page tells people not to enter names. Keep any analytics free of question text.
- **Scale:** the rate limit is kept in memory, which suits a single Railway instance. Move it to Redis if you run more than one.

## Adding or updating federal guidance

The text of each federal document is in `sources/federal/`, made with `pdftotext -nopgbrk`. To refresh it or add a document, replace or add the text file, describe the source and its splitting in `tools/federal_build.py`, then run `python3 tools/federal_build.py` and `npm test`. The script replaces any earlier federal passages, so it's safe to rerun. Before each school year, check that each document is still posted on the IDEA website, since the Department can rescind guidance.

## Updating the rules

After an Article 7 amendment or a new IDOE guide, convert the PDFs to text with `pdftotext`. Run `tools/sped_chunk.py`, then `tools/sped_build.py`, adjusting the folder paths at the top of each. Spot-check the new `public/kb.json` and push.

## Not legal advice

Every answer and memo says so. Keep it that way.
