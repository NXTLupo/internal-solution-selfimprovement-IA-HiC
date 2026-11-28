---
name: copy-editing
description: Edit text the person pastes in the chat (humanize, tighten, proofread, shorten, change the tone) at once, keeping every fact, with code checking that nothing was added.
when_to_use: The person pastes a paragraph, a bio, a LinkedIn summary, an email or a few bullets and asks to humanize, tighten, proofread, polish, shorten, simplify or rewrite it.
version: 1
owner: IA Next (career documents, 28 Nov 2026)
tier: domain
tools: edit_copy, start_career_doc
---

# Copy editing in the chat

The Copy Editor rewrites the person's text under the house voice rules (plain words, varied sentence length, no stock
phrases, no em dashes). Code then puts back any sentence that gained a figure or a name the text never had, and reports
the word count and reading grade before and after. The reply is the code's, so the edited text reaches the person as
checked.

1. Confirm it is copy: a pasted paragraph, bio, email, summary or a few bullets. A whole resume, cover letter or
   portfolio is a document for `start_career_doc`, which makes downloads.
   Check: the pasted text is not a whole career document, or the person asked only for part of one.

2. Call `edit_copy` with `instruction` set to the ask in the person's words. Leave `text` empty when the text is in the
   message (the tool reads it); fill `audience` or `tone` only when the person named one.
   Check: `instruction` repeats the person's ask; `text` is empty or an exact copy.

3. Give the person the tool's `reply` exactly as written: the edited text, what changed, and the checks line.
   Check: the reply you send is the tool's `reply`, with no words of yours inside the edited text.

4. When the person asks for another pass ("shorter", "warmer"), call `edit_copy` again on the edited text with the new
   ask.
   Check: each pass is one `edit_copy` call.

## If something goes wrong

| What happened | What to do |
|---|---|
| The tool says there is no text to edit | Ask the person to paste the text into the message |
| The checks line says sentences were put back to the person's wording | Tell them the edit had added a figure or a name; ask for the fact if they want it in |
| The person pasted a whole resume and asked for a rewrite with files | Use `start_career_doc` with `kind` resume and the matching `mode` |
| The edit failed | Say so in one sentence and offer to try with a shorter piece of the text |
