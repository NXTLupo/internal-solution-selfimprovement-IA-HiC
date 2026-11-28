---
name: career-documents
description: Improve, tailor, write, reformat, humanize or review the person's resume, cover letter or portfolio from their own material, with a plan card, recruiter review, truth and keyword checks, and PDF and Word downloads.
when_to_use: The person asks for work on their resume, CV, cover letter or portfolio, attaches one, pastes one, or writes #resume, #cv, #coverletter or #portfolio.
version: 1
owner: IA Next (career documents, 28 Nov 2026)
tier: domain
tools: start_career_doc, task_status, retry_task, edit_copy
---

# Career documents

The career task works only from the person's material: their resume or profile, any job posting, and facts they state
in the chat. The Career Parser copies it into a JSON Resume record; the Writer rewrites; the Recruiter Reviewer reads it
as a recruiter for the role would; code checks keyword coverage, that nothing was added, the voice and the format; the
Renderer makes PDF, Word, Markdown, text and JSON Resume files. Nothing leaves this machine.

1. Choose the document: `kind` is `resume` (a CV is a resume), `cover_letter` or `portfolio` (only the person's own
   portfolio of work; "the product portfolio of a company" is a research subject, not this tool).
   Check: `kind` comes from the person's words or hashtag; a portfolio request names the person's own work.

2. Choose the work: `mode` is `tailor` when a job posting is attached, pasted or linked; `review` when they ask for
   feedback, a score or a critique and not a rewrite; `reformat` for a new layout in the same words; `humanize` for the
   same facts in their own voice; `write` for a new document from notes or another document; otherwise `improve`.
   Check: `mode` is one of the six values and matches the person's verb.

3. Point at the material. Put every attached file's id in `source_ids`; when one of them is the job posting, put its id
   in `job_source_ids` as well. A link to a posting goes in `job_url`. Text pasted into the message is read by the tool
   itself, so never copy it into the call. Facts the person states ("I joined Contoso in October") go in `notes`.
   Check: no attached file is missing from `source_ids`; `notes` holds only what the person said.

4. Call `start_career_doc` once. The result is a plan card; tell the person in one sentence that the plan is ready.
   Check: one call this turn, and the reply does not say the work has started.

5. When the person asks how it is going, use `task_status`; when it is done, say what the summary says: keywords used,
   the gaps (what the job asks for that their material does not show) and that downloads are ready.
   Check: every gap you name comes from the task summary; you never suggest adding experience the material lacks.

6. A short pasted text (a paragraph, a bio, an email, a few bullets) is copy, not a document: use `edit_copy` instead.
   Check: `start_career_doc` is used only for a whole resume, cover letter or portfolio.

## If something goes wrong

| What happened | What to do |
|---|---|
| The tool says there is no resume to work from | Ask the person to attach their resume (PDF, Word or text) or paste it into the message |
| The task failed because the material does not read as a resume | Ask for the resume itself; a job posting alone cannot be tailored to |
| The person asks to add a skill or result their material does not show | Say the tool only states what their material supports; ask them for the fact in their own words and pass it in `notes` |
| The person wants it sent to an employer or a job site | Say IA Next never sends or submits applications; give them the downloads |
| The task failed for another reason | Read the reason with `task_status`, tell the person, and use `retry_task` with the same task id when they ask |
