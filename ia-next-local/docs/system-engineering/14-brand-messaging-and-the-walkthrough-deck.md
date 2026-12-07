# Brand, messaging and the walkthrough deck: what Intelligence Augmentation promises and how the product is presented

## In plain words

This chapter holds the approved way to describe IA Next Local to a customer: the brand idea, the six values, and for every feature a business headline, the sentence under it, what the person does and what IA does, and the technical detail. It is written by a script from one file, `docs/system/screens/story.json`, so the guide, the chat answers and the walkthrough deck all use the same words.

## The brand idea

The line on the title page is: "Deep research your team can check, built on your industry's sources".

IA Next Local runs on your own computer. It searches the data packs for your industry, reads the best pages in full, checks every quote in code, remembers how you work and keeps the changes that raise its scores.

Why it exists: "A chatbot answers from memory. IA Next Local reads the sources first."

A general chatbot gives a different answer each time and keeps nothing when the window closes. IA Next Local searches your industry's sources, quotes them word for word, checks each quote in code and files every page in your Library. A person approves the plan before the work starts.

Intelligence Augmentation means people stay in control and the system does the reading, the checking and the first draft. Each feature is described as a pair: what you do, and what IA does.

## The six values

| Value | What it means for the customer |
|---|---|
| Deeper | It reads whole pages and compares hundreds of passages for one question. |
| Deterministic | Each run follows the same steps, and code checks every quote. |
| Targeted | Data packs list your industry's publications, regulators, feeds and forums. |
| Personal | It remembers your preferences, your voice and your clients, and you can edit what it keeps. |
| Self-improving | It scores each piece of work and keeps a change only when the score goes up. |
| Private | Every model runs on your computer, so client files stay on it. |

## The approved message for every feature

### Local models: Client files stay on your computer

Value: Private. Every model runs on the machine in front of you. Nothing you upload or ask is sent to a model provider, and there is no fee per question.

- You: Keep every file, question and draft on your own machine.
- IA: Runs each model call on your graphics card.
- Under the hood: Open-weight Qwen models served by Ollama. The app runs in Docker on a local address. A guard in the code refuses any paid model host.
- On the product screen: Runs on this computer; No paid API.

### Agent and plan cards: Every run follows the same checked steps

Value: Deterministic. Ask in plain words. IA Next Local shows the steps, the sources and the time first, and starts when you approve. Code then tests the finished work against a fixed list of checks.

- You: Approve the plan and mark the result Good or Needs work.
- IA: Routes the request in code and runs the steps in order.
- Under the hood: Code routes are tried before any model is asked. Work that makes something goes through a plan card. Each finished piece is scored by checks written in code.
- On the product screen: Checked by code; Same steps each run.

### Industry data packs: Research starts from your industry's own sources

Value: Targeted. Choose an industry and IA Next Local searches the publications, regulators, feeds and forums listed for it. Your clients already read these sources.

- You: Choose the data packs and the period.
- IA: Searches every source in the pack and reads the best pages in full.
- Under the hood: Each pack lists trade press, regulators, feeds, subreddits and video channels. Pages are dated, then judged for relevance in two stages before they are kept.
- On the product screen: Over 200 sources in a pack; Sources your clients read.

### Deep research reports: Every finding comes with the quote behind it

Value: Deeper. Five specialists build a report in turn. Each finding carries a word-for-word quote and its source, so your team can open the passage and check the claim.

- You: Set the question and open any finding to check it.
- IA: Pulls the quotes, writes from them and verifies each one.
- Under the hood: Brief Lead, Research Lead, Analyst, Writer and Verifier run in turn. Code confirms every quote appears in its source. A model from a different maker reviews deep reports.
- On the product screen: Every quote checked in code; Five specialists in turn.

### Theme extraction and listening: It names the themes that several sources share

Value: Deeper. IA Next Local groups hundreds of passages by meaning and names a theme only when several of them make the same point. Each theme shows its quote and its sources.

- You: Decide which themes matter for the client.
- IA: Groups the passages, names each theme and attaches the evidence.
- Under the hood: Passages are grouped by meaning with a local embedding model. A theme needs a minimum number of passages. A theme whose quote is not in its passage is shown without one.
- On the product screen: Named from passages; Quote and source on each.

### The Library (second brain): Your firm keeps every page it has read

Value: Deeper. IA Next Local files each source in your Library as it reads it. The next engagement searches those pages first, so your research builds up from one project to the next.

- You: Choose which sources an answer may use.
- IA: Files each page by passage and finds it again by meaning.
- Under the hood: A local database holds each source with its passages, searchable by words and by meaning. Every citation points to the exact passage it came from.
- On the product screen: Thousands of sources kept; Search by meaning.

### Memory and personalization: You decide what it remembers about you

Value: Personal. Tell IA Next Local your preferences, your writing voice and your clients once. It applies them to later work, and you can read, edit or delete any note.

- You: Say what to remember and set the level for each client.
- IA: Applies your notes where they fit and asks before it keeps anything it noticed.
- Under the hood: Only your own words become lasting notes. Three levels, Personal, Light and Off, can be set for everything or for one engagement.
- On the product screen: Your words only; Forget anything, any time.

### Self-improvement: It scores its own work and keeps what scores better

Value: Self-Improving. Code scores every finished piece. When a weakness repeats, IA Next Local writes itself a lesson, tests it on earlier work and keeps it only if the scores rise.

- You: Mark work Good or Needs work, and turn any lesson off.
- IA: Tests each change on past work before it goes live.
- Under the hood: A scorecard of code checks runs on every output. New instructions are tried on earlier work first and are rolled back if they do not score better.
- On the product screen: Kept only if it scores better; Every change can be undone.

### Scheduled research: It researches overnight and reports in the morning

Value: Deeper. Set a question and a schedule once. IA Next Local runs the research while the computer is free and reads only what is new since the last run.

- You: Set the schedule and your sleep window.
- IA: Runs the research, files the new pages and leaves a note for the morning.
- Under the hood: A governor reads the graphics card and holds heavy work when it is busy or hot. Your own message always goes first.
- On the product screen: Every Sunday, 1:00 AM; Ready by morning.

### Decks, documents, journey maps, data tables: One set of findings feeds every client deliverable

Value: Deterministic. The checked findings from a research run become a slide deck, a report, a journey map or a data table. Each one cites the same sources.

- You: Pick the output, the brand and the audience.
- IA: Writes from the findings and builds the finished file.
- Under the hood: Decks are native, editable PowerPoint. Colors and fonts come from brand tokens. Every quote on a slide is checked against its source.
- On the product screen: Editable PowerPoint; On brand by default.

### Study aids, infographics, prototypes, audio, video: The same findings reach each audience in its own format

Value: Deterministic. Ask for an infographic, a study guide, flashcards, a quiz, a clickable prototype or a two-voice audio briefing. IA Next Local builds each one from the same sources.

- You: Ask for the format in plain words.
- IA: Builds it on this machine and checks it before you see it.
- Under the hood: Pictures, audio and video are made by local engines. Every output downloads as PDF, PowerPoint or an image.
- On the product screen: Made on this machine; PDF, PowerPoint or image.

## The full feature table

| Feature | What you get | How it works |
|---|---|---|
| Local models | Client files stay on your machine, with no fee per question | Qwen models on Ollama, the app in Docker on a local address, a code guard that refuses paid hosts |
| Agent and plan cards | Work you approve before it starts, checked the same way each time | Code routes before any model call, a plan card with steps and time, a fixed tool list |
| Industry data packs | Evidence from the sources your clients already read | Curated lists of trade press, regulators, feeds, Reddit and YouTube per industry, with dating and a two-stage relevance gate |
| Deep research reports | Findings your team can check, each with its quote and source | Five workers in sequence, verbatim quote checks in code, figures kept inside source quotes, an independent reviewer model |
| Theme extraction and listening | Themes from articles, Reddit posts and transcripts, each with its evidence | Embedding-based grouping, a passage floor per theme, verbatim quotes checked against their passages |
| The Library (second brain) | Every source your firm has read, searchable by meaning | Local SQLite store, full-text and embedding search, passage-level pointers behind every citation |
| Memory and personalization | Drafts that match your voice and your clients | A notebook of the person's own words, noticed items held for approval, three levels set per engagement |
| Self-improvement | Scores that rise as tested lessons are kept | Scorecards on every output, lessons kept while flags fall, instruction changes tested on past work with rollback |
| Scheduled research | Research that runs on a schedule | Calendar rules, a sleep window, a governor that watches the graphics card, research limited to what is new |
| Decks, documents, journey maps, data tables | Client-ready files made from findings already checked | Native PowerPoint and page output, brand tokens, quote checks on every slide and cell |
| Study aids, infographics, prototypes, audio, video | The same findings in the format each audience needs | Local picture, speech and video engines, rendered checks, export to PDF, PowerPoint and image |

## Next steps for a new customer

Start with one engagement on one computer.

1. Install it on one computer. Use one machine with a capable graphics card. It needs no account with a model provider.
2. Run one real engagement. Use your own files and one industry data pack, then check the findings against their sources.
3. Name one owner. One person reviews the outputs, marks them Good or Needs work and decides the next engagement.

## How the walkthrough deck is built

A deck about the system, made in the guide's own engagement for an audience, is laid out by `ia_next/showcase.py` from `story.json`. `selfdocs.screens_for_deck` hands the story and the screenshots to `deckstudio.place_screens`, which calls `showcase.apply`. When the request names a voice of its own, the composer's slides are kept instead.

The deck has these slides, in order: a title page with the product on it; a statement of why the product exists; the six values; one page per feature; a technical architecture slide; the full feature table; the next steps; and the pages of sources.

A feature page has two halves. One half is text: the value as a small label, the business headline, one sentence, a "YOU" row and an "IA" row, and the technical detail under the words "UNDER THE HOOD". The other half is a light color field with a drawn scene that stands for the value, the product's own screen in a window on top of it, and two short callouts on the screen. The halves swap sides from page to page.

Behind each product screen is an illustration that stands for the value: a key turned in the roof of a house for private, a diver bringing one page up from a sea of books for deeper, an archer aiming at one window of a city for targeted, a figure walking a row of identical stamps for deterministic, a head that opens as a cabinet of drawers for personal, a staircase its climber is still building for self-improving. The illustrations are files in `docs/system/screens/art/`, made once on the local picture engine in one editorial style (`showcase.art_style`) and approved by the owner. `showcase.keep_art` copies each beside the deck and reads its background color, so the field around it matches. A slide with no illustration falls back to a scene drawn from simple shapes (`showcase.SCENES`), which also serve as the small marks on the values slide.

An ordinary deck can use the same look. The deck's plan card has a Style choice, Classic or Abstract, and Classic is the default. A request that says "in the abstract style" sets it. With Abstract, `showcase.restyle` lays the composer's own slides out on these pages with their words unchanged, and `showcase.make_art` asks the picture engine for up to eight illustrations, each one visual idea for its slide's claim, in the brand's colors.

Any generated picture of a finished deck can be made again. The deck's panel has a closed section, Change a picture, that lists each generated picture with the request it was made from. The person can edit that request and press Make it again. `deckstudio.regenerate_picture` draws only that picture, keeps the one before beside it, and writes the page and the PowerPoint again with no writing model call (`GET` and `POST /api/tasks/{tid}/pictures`). A screenshot of the system is not a generated picture and is not offered.

The screenshots are captured from the running app one element at a time and cut on the element's own edges, so no control is sliced in half. They are files beside `story.json`.

## How the same look serves other brands and other decks

The layouts take every color and font from the brand tokens in `deck.py`. `showcase.enter` picks the accent: for NXT it is the brand's cyan with teal, and a brand whose accent is its identity, such as Northeastern's red, keeps it. The same deck renders in the NXT brand and in the Northeastern brand with no other change (`deckstudio.rerender`). The story file is the only part that is about this product: another product, client or subject needs its own story file with the same fields, and its own screenshots or pictures.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `FIELD_W` | 7.45 inches | `ia_next/showcase.py` | The width of the color field on a feature page |
| `REGION` | 0.20, 0.36, 0.94, 0.93 | `ia_next/showcase.py` | Where the product window sits inside the field |
| `FIELDS` | rail, mist, teal | `ia_next/showcase.py` | The fields used in turn on the values slide |
| `palette.accent` | cyan | `docs/system/screens/story.json` | Which brand token is the accent for NXT |

## Known limits and failure handling

- The copy in `story.json` is written by people and approved by the owner. The local model does not rewrite it.
- A feature whose screenshot file is missing is drawn with its scene and no window.
- The walkthrough layouts are used for a deck about the system. Other decks use the composer's own layouts until a story file exists for them.

## Questions this chapter answers

- What is the brand line? "Deep research your team can check, built on your industry's sources".
- What are the six values? Deeper, Deterministic, Targeted, Personal, Self-improving, Private.
- What does Intelligence Augmentation mean? People stay in control and the system does the reading, the checking and the first draft.
- Where is the approved product copy kept? In `docs/system/screens/story.json`.
- Which file lays out the walkthrough deck? `ia_next/showcase.py`.
- How do I change a headline on the walkthrough deck? Edit `story.json`, run `python scripts/build_messaging_chapter.py .`, then make the deck again.
- Can the walkthrough look be used for the Northeastern brand? Yes. The layouts read the brand tokens, so the same deck renders in either brand.
