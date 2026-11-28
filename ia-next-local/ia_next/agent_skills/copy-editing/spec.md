# copy-editing: specification

## Goal
Pasted text edited in the chat as the person asked, every fact, figure and name kept, with code checking that the edit
added nothing and measuring the change.

## Outputs
- One `edit_copy` call per pass.
- The tool's reply, given as written: the edited text, up to five lines on what changed, and a checks line (nothing
  added or what was put back, words before and after, reading grade before and after).

## Required
- `instruction` in the person's words.
- The reply passed through unchanged.

## Forbidden
- Adding figures, names, results or claims the text does not hold.
- Rewording the tool's edited text in the reply.
- Sending the text anywhere, or passing it to an outside AI detector.

## Target models
The agent seat of IA Next Local (Qwen 3.8 27B, local); the Copy Editor runs on the same model.
