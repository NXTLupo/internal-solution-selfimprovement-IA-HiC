"""Draw the proof sheet for the picture styles (worlds.py, plan of 2 Dec 2026).

Every world in ia_next/worlds.json is drawn on the specimen pictures (themepreview.SUBJECTS, each matching its slide) by the local picture engine, in each brand asked
for, and the pictures are laid on one page for the owner to read. A world is switched on (its "approved" set true)
only after the owner has seen it here. Nothing in the product is changed by a run.

Run it inside the app container, at any time: it draws only while the owner is away and nothing else is running:

    MSYS_NO_PATHCONV=1 docker exec -i -w /app -e PYTHONPATH=/app -e IA_NEXT_WORLDS_ALL=1 ia-next-local python - nxt < scripts/worlds_proof.py

Arguments: brand ids (default nxt). It stops between pictures as soon as the app reports work in flight, and a second
run draws only what is missing. The sheet is /data/worlds_proof/index.html (docker cp it out with its pictures).
"""
import html
import os
import sys
import time

from ia_next import config, deck, deckstudio, localmedia, providers, themepreview, worlds

# each picture shows what its specimen slide is about (themepreview.SUBJECTS, owner 2 Dec: "make sure the images match
# the content"); key -> what the picture shows
SUBJECTS = [(k, v[1]) for k, v in themepreview.SUBJECTS.items()]
OUT = os.path.join(config.DATA_DIR, "worlds_proof")


def wait_turn():
    """Wait until nothing is in flight and the owner has sent no message for skills.AUTO_AWAY_MINUTES, the rule the app's
    own background tests keep (owner, 30 Nov: background model work gives the graphics card back to the person). Checked
    before every picture, so a message pauses the run within one picture and it resumes after the next long absence."""
    from ia_next import app, governor, skills
    said = False
    while True:
        try:
            clear = not app.busy().get("busy") and not governor.person_active(skills.AUTO_AWAY_MINUTES)
        except Exception:
            clear = True
        if clear:
            return
        if not said:
            print(f"waiting: work in flight, or a message in the last {skills.AUTO_AWAY_MINUTES} minutes", flush=True)
            said = True
        time.sleep(120)


def main(brands):
    os.makedirs(OUT, exist_ok=True)
    wait_turn()                                   # the engine is woken only once it is the run's turn
    if not localmedia.available(wait=localmedia.ENGINE_WAIT):
        sys.exit("the picture engine is not running")
    todo = [(b, w, key, subject) for b in brands for w in worlds._CAT["worlds"] if w["id"] != worlds.NONE for key, subject in SUBJECTS]
    drawn = 0
    for b, w, key, subject in todo:
        path = os.path.join(OUT, f"{b}_{w['id']}_{key}.png")
        if os.path.isfile(path):
            continue
        wait_turn()
        t0 = time.time()
        with deck.use_brand(b), worlds.use(w["id"]):
            ask = deckstudio.picture_request(subject)
            png, _ = deckstudio.draw_picture(ask, "1024x1024", providers.Ledger(5.0), seed=20261202, tries=1,
                                             empty=w["people"] == "none" or not deckstudio.names_a_person(subject))
        with open(path, "wb") as fh:
            fh.write(png)
        with open(path + ".txt", "w", encoding="utf-8") as fh:
            fh.write(f"SLIDE: {themepreview.SUBJECTS[key][0]}\nPICTURE: {subject}\n\nREQUEST:\n{ask}")
        drawn += 1
        print(f"{b} {w['id']} {key}: {time.time() - t0:.0f}s", flush=True)
    rows = []
    for b in brands:
        rows.append(f"<h2>{html.escape(b.upper())}</h2>")
        for w in worlds._CAT["worlds"]:
            if w["id"] == worlds.NONE:
                continue
            cells = "".join(f'<figure><img src="{b}_{w["id"]}_{k}.png" alt="" loading="lazy"><figcaption>{k}</figcaption></figure>'
                            for k, _ in SUBJECTS if os.path.isfile(os.path.join(OUT, f"{b}_{w['id']}_{k}.png")))
            if cells:
                rows.append(f'<section><h3>{html.escape(w["label"])} <small>{html.escape(w["family"])}'
                            f'{" (in the product today)" if w["approved"] else ""}</small></h3>'
                            f'<p>{html.escape(w["lineage"])}</p><div class="row">{cells}</div></section>')
    page = ('<!doctype html><meta charset="utf-8"><title>Picture styles proof sheet</title><style>'
            "body{font:15px/1.5 Archivo,system-ui,sans-serif;margin:32px;max-width:1500px;color:#0d0d0d}h3{margin:28px 0 2px}"
            "small{font-weight:400;color:#555}p{margin:0 0 8px;color:#444}.row{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}"
            "figure{margin:0}img{width:100%;display:block;border:1px solid #ddd}figcaption{font-size:13px;color:#555}"
            "</style><h1>Picture styles: proof sheet</h1><p>Each style drawn by the local picture engine on the same three "
            "subjects, the same seed. Tick the styles that should reach the plan card.</p>" + "".join(rows))
    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(page)
    print(f"drew {drawn}; sheet at {os.path.join(OUT, 'index.html')}")


if __name__ == "__main__":
    main([deck.brand_id(a) for a in sys.argv[1:]] or ["nxt"])
