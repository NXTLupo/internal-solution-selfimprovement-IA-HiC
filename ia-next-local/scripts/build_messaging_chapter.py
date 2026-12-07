"""Writes docs/system-engineering/14-brand-messaging-and-the-walkthrough-deck.md from docs/system/screens/story.json: the brand
idea, the six values, the approved headline and copy for every feature, and how the walkthrough deck is laid out. Run
from the ia-next-local folder: python scripts/build_messaging_chapter.py . Run it again after editing story.json, so
the guide and the deck say the same thing."""
import json
import os
import sys

ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), ".."))
SRC = os.path.join(ROOT, "docs", "system", "screens", "story.json")
OUT = os.path.join(ROOT, "docs", "system-engineering", "14-brand-messaging-and-the-walkthrough-deck.md")   # (2 Dec) engineering record
st = json.load(open(SRC, encoding="utf-8"))
c, m, v, z = st["cover"], st["manifesto"], st["values"], st["close"]
out = ["# Brand, messaging and the walkthrough deck: what Intelligence Augmentation promises and how the product is presented", "",
       "## In plain words", "",
       "This chapter holds the approved way to describe IA Next Local to a customer: the brand idea, the six values, and "
       "for every feature a business headline, the sentence under it, what the person does and what IA does, and the "
       "technical detail. It is written by a script from one file, `docs/system/screens/story.json`, so the guide, the "
       "chat answers and the walkthrough deck all use the same words.", "",
       "## The brand idea", "",
       f"The line on the title page is: \"{c['headline']}\".", "", c["sub"], "",
       f"Why it exists: \"{m['headline']}\"", "", m["sub"], "",
       "Intelligence Augmentation means people stay in control and the system does the reading, the checking and the "
       "first draft. Each feature is described as a pair: what you do, and what IA does.", "",
       "## The six values", "",
       "| Value | What it means for the customer |", "|---|---|"]
out += [f"| {x['name']} | {x['line']} |" for x in v["items"]]
out += ["", "## The approved message for every feature", ""]
for f in st["features"]:
    out += [f"### {f['table'][0]}: {f['headline']}", "",
            f"Value: {f['value'].title()}. {f['lead']}", "",
            f"- You: {f['you']}", f"- IA: {f['ia']}", f"- Under the hood: {f['tech']}",
            f"- On the product screen: {'; '.join(f.get('callouts') or [])}.", ""]
out += ["## The full feature table", "", "| Feature | What you get | How it works |", "|---|---|---|"]
out += [f"| {a} | {b} | {d} |" for a, b, d in (f["table"] for f in st["features"])]
out += ["", "## Next steps for a new customer", "", z["headline"] + ".", ""]
out += [f"{i + 1}. {x['name']}. {x['line']}" for i, x in enumerate(z["steps"])]
out += ["", "## How the walkthrough deck is built", "",
        "A deck about the system, made in the guide's own engagement for an audience, is laid out by `ia_next/showcase.py` "
        "from `story.json`. `selfdocs.screens_for_deck` hands the story and the screenshots to `deckstudio.place_screens`, "
        "which calls `showcase.apply`. When the request names a voice of its own, the composer's slides are kept instead.", "",
        "The deck has these slides, in order: a title page with the product on it; a statement of why the product exists; "
        "the six values; one page per feature; a technical architecture slide; the full feature table; the next steps; "
        "and the pages of sources.", "",
        "A feature page has two halves. One half is text: the value as a small label, the business headline, one "
        "sentence, a \"YOU\" row and an \"IA\" row, and the technical detail under the words \"UNDER THE HOOD\". The other "
        "half is a light color field with a drawn scene that stands for the value, the product's own screen in a window "
        "on top of it, and two short callouts on the screen. The halves swap sides from page to page.", "",
        "Behind each product screen is an illustration that stands for the value: a key turned in the roof of a house for "
        "private, a diver bringing one page up from a sea of books for deeper, an archer aiming at one window of a city for "
        "targeted, a figure walking a row of identical stamps for deterministic, a head that opens as a cabinet of drawers "
        "for personal, a staircase its climber is still building for self-improving. The illustrations are files in "
        "`docs/system/screens/art/`, made once on the local picture engine in one editorial style (`showcase.art_style`) and "
        "approved by the owner. `showcase.keep_art` copies each beside the deck and reads its background color, so the field "
        "around it matches. A slide with no illustration falls back to a scene drawn from simple shapes (`showcase.SCENES`), "
        "which also serve as the small marks on the values slide.", "",
        "An ordinary deck can use the same look. The deck's plan card has a Style choice, Classic or Abstract, and Classic is "
        "the default. A request that says \"in the abstract style\" sets it. With Abstract, `showcase.restyle` lays the "
        "composer's own slides out on these pages with their words unchanged, and `showcase.make_art` asks the picture "
        "engine for up to eight illustrations, each one visual idea for its slide's claim, in the brand's colors.", "",
        "Any generated picture of a finished deck can be made again. The deck's panel has a closed section, Change a "
        "picture, that lists each generated picture with the request it was made from. The person can edit that request "
        "and press Make it again. `deckstudio.regenerate_picture` draws only that picture, keeps the one before beside it, "
        "and writes the page and the PowerPoint again with no writing model call (`GET` and `POST /api/tasks/{tid}/pictures`). "
        "A screenshot of the system is not a generated picture and is not offered.", "",
        "The screenshots are captured from the running app one element at a time and cut on the element's own edges, so "
        "no control is sliced in half. They are files beside `story.json`.", "",
        "## How the same look serves other brands and other decks", "",
        "The layouts take every color and font from the brand tokens in `deck.py`. `showcase.enter` picks the accent: "
        "for NXT it is the brand's cyan with teal, and a brand whose accent is its identity, such as Northeastern's red, "
        "keeps it. The same deck renders in the NXT brand and in the Northeastern brand with no other change "
        "(`deckstudio.rerender`). The story file is the only part that is about this product: another product, client or "
        "subject needs its own story file with the same fields, and its own screenshots or pictures.", "",
        "## Settings and constants", "",
        "| Name | Value | Where set | What it decides |", "|---|---|---|---|",
        "| `FIELD_W` | 7.45 inches | `ia_next/showcase.py` | The width of the color field on a feature page |",
        "| `REGION` | 0.20, 0.36, 0.94, 0.93 | `ia_next/showcase.py` | Where the product window sits inside the field |",
        "| `FIELDS` | rail, mist, teal | `ia_next/showcase.py` | The fields used in turn on the values slide |",
        "| `palette.accent` | cyan | `docs/system/screens/story.json` | Which brand token is the accent for NXT |", "",
        "## Known limits and failure handling", "",
        "- The copy in `story.json` is written by people and approved by the owner. The local model does not rewrite it.",
        "- A feature whose screenshot file is missing is drawn with its scene and no window.",
        "- The walkthrough layouts are used for a deck about the system. Other decks use the composer's own layouts until a story file exists for them.", "",
        "## Questions this chapter answers", "",
        f"- What is the brand line? \"{c['headline']}\".",
        "- What are the six values? " + ", ".join(x["name"] for x in v["items"]) + ".",
        "- What does Intelligence Augmentation mean? People stay in control and the system does the reading, the checking and the first draft.",
        "- Where is the approved product copy kept? In `docs/system/screens/story.json`.",
        "- Which file lays out the walkthrough deck? `ia_next/showcase.py`.",
        "- How do I change a headline on the walkthrough deck? Edit `story.json`, run `python scripts/build_messaging_chapter.py .`, then make the deck again.",
        "- Can the walkthrough look be used for the Northeastern brand? Yes. The layouts read the brand tokens, so the same deck renders in either brand.", ""]
text = "\n".join(out).replace(chr(0x2014), ", ")
open(OUT, "w", encoding="utf-8", newline="\n").write(text)
print(os.path.basename(OUT), len(text.split()), "words")
