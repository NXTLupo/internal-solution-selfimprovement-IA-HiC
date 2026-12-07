# Questions that span several parts: how the pieces fit when a question crosses chapters

## In plain words

Most chapters of this guide describe one part of IA Next Local. Some questions are about how two parts relate: typing a request against picking it on the page, when code decides against when the model decides, what happens between pressing Start and a finished deck. This chapter answers those questions in one place, and names the chapter that holds the detail.

## Where this lives

| Subject | Code | Chapter with the detail |
|---|---|---|
| Reading a typed request | `ia_next/router.py`, `ia_next/agent.py` | The agent |
| Tiles and the capability panel | `web/app.js`, `web/catalog.js` | The workspace page |
| Plan cards and their choices | `ia_next/plan.py` | The agent |
| Deck pictures | `ia_next/deckstudio.py`, `ia_next/localmedia.py` | Deliverable pipelines, part A |
| Answering questions about the system | `ia_next/selfdocs.py` | Start here |

## Typing a request against choosing it on the page: what differs and what is the same

Both ways end as words in the message box, and both lead to the same plan card and the same work. The difference is how sure the routing is, and which choices you are shown first.

What happens when you choose on the page:

1. A tile on the home page opens the capability panel. The panel shows what the capability does, example requests, and for five capabilities a few steering options (slide deck, audio overview, mind map or infographic, data table, clickable prototype).
2. Pressing Start in the panel writes the chosen values into a request and puts that request in the message box. It does not send it. You can still edit the words.
3. The request the panel writes often carries a hashtag, such as `#infographic`, `#audio` or `#podcast`.
4. When you send it, `router.route` reads it in code. A hashtag names its tool, so the routing is the same every time and no model is asked which tool to use.

What happens when you type the request yourself:

1. `router.route` reads your words by rules, in order: a video or recording link, a hashtag, a request about a resume or cover letter, a question (nothing is made), then a named output such as "deck", "journey map" or "infographic", then a document kind such as "PRD" or "personas".
2. The named-output rules apply only when the message opens with a making verb such as make, create, build, draft or write. When it does not, the route returns nothing and the model decides which tool fits, from the tool list.
3. `router.stated` reads the choices your words state, such as portrait or landscape, detailed or concise, a brand, or the abstract style, and uses them as the plan card's starting values.

What is the same in both cases:

- `plan.gate` turns the tool call into a plan card. Nothing starts until you press Start on that card.
- The card offers only choices the tool really takes (`plan.options_for`), and you can change them there whatever you typed or picked.
- The same specialists do the work, the same checks score it, and the result is the same kind of card.

What differs:

- Certainty. A tile or a hashtag is routed by code and gives the same tool every time. Plain words with no making verb and no named output are left to the model, which can choose differently on another day.
- Reach. Typed words can also name the audience, the subject, the tone and voice, the files to use and the period. The panel's options cover only the few choices listed for that capability.
- When you see the choices. The panel shows its options before the request exists. The plan card shows the tool's choices after the request is understood.

In practice: use a tile or a hashtag when you want a particular output without any doubt, and type freely when you want to say who it is for and how it should sound. Check the plan card either way, because it shows what was understood before any work starts.

## When code decides and when the model decides

Code decides first. `agent.turn()` tries its code routes in order before any model is asked: questions about work in progress are answered from records, questions about the system are answered from this guide, a request for live facts goes to web search, and hashtags and named outputs go straight to their tools. The model is asked only when no route takes the message. It then chooses a tool from the fixed tool list or answers in words, and code checks around it still apply: a tool that makes something goes through a plan card, and quotes and figures are checked against sources after the writing.

In practice: the more exactly a request names its output, the more of the decision is made by code.

## What happens between pressing Start and a finished piece of work

1. `plan.start` records your choices and runs the card's steps in order.
2. The material step reports what the engagement already holds.
3. The research step, when it is on, collects and reads sources and pulls findings with exact quotes.
4. The make step calls the tool, which starts a task. A specialist writes the work in small steps, and code checks quotes and figures as it goes.
5. A scorecard of checks written in code runs on the finished work. When a hard check fails and code can repair it, the work is repaired once and scored again.
6. The task card shows the result, its checks, and its downloads.

In practice: the steps and the model that did each one are listed under "How this was made" on the finished card.

## How a deck gets its pictures, and how to change one

Every picture of an ordinary deck is a line illustration in the brand's colors. A slide's own picture request describes a place and its objects; a person is drawn only when that request names one, and then one person, small in the scene. The picture engine is told what to avoid, and each picture is drawn once, one at a time, at about 43 seconds each on this machine. An automatic check by the local vision model, with redraws, exists but is off by default since 1 December 2026: the graphics card cannot hold the picture model and the vision model together, and on a real deck the check added about half an hour. `IA_NEXT_PICTURE_CHECK=1` turns it on. A deck made in the abstract style has an editorial illustration on each feature slide instead.

To change a picture after the deck is made, open the deck, press Change a picture, edit the request beside the picture if you want something different, and press Make it again. Put the earlier one back undoes it.

## How long a piece of work takes, and where the estimate comes from

The time on a plan card and beside a running step is the median of the last three finished runs of that step on this machine (`plan.expected`, `store.usual_seconds`). A deck corrects its own estimate while it runs: once the slides are written it counts its pictures and adds their time (`store.expect_more`), then adjusts after each picture from the pace of this deck. A deck with pictures takes about five minutes of writing plus about 43 seconds per picture.

In practice: the estimate is most accurate after the slides are written, when the step line reads "drawing 14 pictures".

## How questions about the system are answered

A question about IA Next Local itself is answered from this guide by `selfdocs.answer`, with no web search. The sections that go to the model are found three ways and merged: by the question's own words, by the words the guide uses for what the person called something else (`SAID_AS`, for example "UI selections" for tiles, the capability panel and the plan card), and by meaning, using the local embedding model on every section (`embed_sections`, `_by_meaning`). Up to sixteen sections are read, at most five from one chapter.

When the first answer says the pages do not hold the answer, the guide takes a second look at other sections and answers from both. The answer is written in a warm, direct voice: the answer first, then how it works, then one line on what to do. When no section states the answer in so many words, it is worked out from how the parts are described, and the reply says so.

## What leaves this computer and what never does

No file you upload, no question you ask and no draft the system writes is sent to a model provider. Every model runs on this computer, and a guard in `providers.py` refuses any paid model host.

Some things do go out to the public internet, because research reads public sources. A web search sends the search words to public search engines through the self-hosted SearXNG service. Research then fetches the public pages, Reddit posts and video transcripts it reads. The words of a search can therefore be seen by the search engines and the sites visited. Your uploaded files and the text of your reports are not part of those requests.

In practice: for work that must not touch the internet at all, ask for it "from the uploaded files only" and leave Web search off. The plan card then shows the research step switched off.

## The system guide's switch: one setting for every engagement

The system guide has one switch. The row in the Library and the row in each engagement's Files tab show the same setting, kept on the server (`POST /api/system-guide` with `{"on": false}`). Switching it off in one place switches it off everywhere: questions about the system are then no longer answered from the guide in any engagement or conversation. There is no switch for a single engagement.

The chapters themselves are sources of the guide's own engagement, "How IA Next Local works". In that engagement's Files tab each chapter has its own switch, like any source, which decides whether work made in that engagement may use it.

## Settings and constants

| Name | Value | Where set | What it decides |
|---|---|---|---|
| `ANSWER_BUDGET` | 24,000 characters | `ia_next/selfdocs.py` | How much of the guide one answer reads |
| `ANSWER_SECTIONS` | 16 | `ia_next/selfdocs.py` | The most sections in one answer |
| `PER_CHAPTER` | 5 | `ia_next/selfdocs.py` | The most sections from one chapter |
| `PICTURE_TRIES` | 1 (3 with the check on) | `ia_next/deckstudio.py` | How many times a deck picture may be drawn |
| `PICTURE_SECONDS` | 43 | `ia_next/deckstudio.py` | The starting estimate for one picture, corrected during the deck |

## Known limits and failure handling

- The embeddings of the guide's sections are made in the background after the guide changes. Until they are ready, sections are found by words alone.
- A question that crosses parts not described here is answered by working it out from the chapters involved, and the reply says so.
- The vision check of a picture is off by default. When on, it is made by a general vision model, which can flag a sound picture or miss a subtle fault.

## Questions this chapter answers

- What is the difference between specifying a deliverable in the prompt and choosing it with the tiles or options on the page? Both become words in the message box and lead to the same plan card; a tile or hashtag is routed by code every time, and plain words may be left to the model.
- Does choosing a tile start the work? No. It writes a request into the message box; you send it, and the plan card must still be started.
- When does the model choose the tool? Only when no code route takes the message, for example plain words that do not open with a making verb.
- Can I change the choices after typing a request? Yes, on the plan card, before pressing Start.
- What happens after I press Start? The card's steps run in order, the work is checked by a scorecard, and the task card shows the result.
- Why does a deck take longer than a report? Its pictures are drawn one at a time, about 43 seconds each, after about five minutes of writing.
- How do I change a picture in a finished deck? Open the deck, press Change a picture, edit the request and press Make it again.
- Does any of my data leave this computer? No file, question or draft goes to a model provider. A web search sends its search words to public search engines, and research fetches public pages.
- Can I switch the system guide off for one engagement only? No. It is one switch for every engagement, shown in the Library and in each Files tab.
- How does IA Next Local find the answer to a question about itself? By words, by the guide's own words for what was asked, and by meaning, then it reads up to sixteen sections.
