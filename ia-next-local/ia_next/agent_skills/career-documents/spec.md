# career-documents: specification

## Goal
The person's resume, cover letter or portfolio improved, tailored, written, reformatted, humanized or reviewed from
their own material only, started through a plan card, with every added figure, name or job keyword the material does
not show taken out by code.

## Outputs
- One `start_career_doc` call per turn, returning a plan card.
- A finished task with a page (the document on paper, the checks under it) and PDF, Word, Markdown, text and, for a
  resume, JSON Resume files.
- A one-sentence reply that the plan is ready to review.

## Required
- Every attached file in `source_ids`; an attached job posting also in `job_source_ids`; a posting link in `job_url`.
- `mode` set to `tailor` whenever a job posting is given.
- Facts the person states in the chat in `notes`.

## Forbidden
- Copying pasted material into the call (the tool reads the message).
- Suggesting experience, results, tools or credentials the person's material does not show.
- Sending, submitting or auto-applying anywhere.
- Using an outside AI detector or any outside service (everything runs on this machine).
- Using this tool for a company's product or investment portfolio (that is research).

## Target models
The agent seat of IA Next Local (Qwen 3.8 27B, local); any model that calls tools from a JSON schema. Each step's check
can be verified against the call's own arguments.
