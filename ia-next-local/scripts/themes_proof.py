"""Draw each Hallmark theme's own pictures for the theme gallery (materials.picture, 2 Dec 2026).

Owner, 2 Dec: "why do the AI generated illustrations stay the same when selecting each theme instead of being generated
in the style that hallmark dictates for illustrations for each theme". Hallmark directs a photograph for every theme
(subject, light, framing, print treatment); materials.picture carries that direction over to an illustration in the
theme's colours fitted to the brand ("The theme's own" picture style, worlds.HALLMARK).

Each picture shows what its specimen slide is about (themepreview.SUBJECTS; owner, 2 Dec: "make sure the images match
the content so that the AI doesn't get confused when ACTUALLY responding and generating images on the fly with few
shot"), and it is asked for exactly as the product asks: deckstudio.picture_request under the theme, the style and the
brand, so an example here is what a real task would draw.

Run it inside the app container at any time: it draws only while the owner is away and nothing else is running:

    MSYS_NO_PATHCONV=1 docker exec -i -w /app -e PYTHONPATH=/app ia-next-local python - nxt nu deciem < scripts/themes_proof.py

Arguments: brand ids (default nxt). Pictures go to /data/themes_proof/theme_<brand>_<slug>_<slot>.png with the slide and
the request beside each as .txt. A theme is drawn whole (every slot) before the next. It stops between pictures as soon
as the app reports work in flight; a second run draws only what is missing.
"""
import os
import sys
import time

from ia_next import config, deck, deckstudio, localmedia, materials, providers, themepreview, worlds

OUT = os.path.join(config.DATA_DIR, "themes_proof")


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
    slugs = [t["id"] for t in materials.listing()]
    todo = [(b, slug, key) for b in brands for slug in slugs for key in themepreview.SUBJECTS]
    drawn = 0
    for b, slug, key in todo:
        path = os.path.join(OUT, f"theme_{b}_{slug}_{key}.png")
        if os.path.isfile(path):
            continue
        wait_turn()
        t0 = time.time()
        slide, what = themepreview.SUBJECTS[key]
        with materials.use(slug), worlds.use(worlds.HALLMARK), deck.use_brand(b):
            ask = deckstudio.picture_request(what)
            png, _ = deckstudio.draw_picture(ask, "1024x1024", providers.Ledger(5.0), seed=20261202, tries=1,
                                             empty=not deckstudio.names_a_person(what))
        with open(path, "wb") as fh:
            fh.write(png)
        with open(path + ".txt", "w", encoding="utf-8") as fh:
            fh.write(f"SLIDE: {slide}\nPICTURE: {what}\n\nREQUEST:\n{ask}")
        drawn += 1
        print(f"{b} {slug} {key}: {time.time() - t0:.0f}s", flush=True)
    print(f"drew {drawn}", flush=True)


if __name__ == "__main__":
    main([deck.brand_id(a) for a in sys.argv[1:]] or ["nxt"])
