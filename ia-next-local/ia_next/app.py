"""IA Next HTTP service: the agent, the task list, memory, approvals and the workspace page.

Bound to 127.0.0.1:9400 by its compose file, on its own network. It shares nothing with the existing
Intelligence Augmentation suite except the provider keys read from the workbench's root .env.
"""
import hashlib
import json
import os
import re
import threading
import time

from fastapi import FastAPI, HTTPException
from fastapi import File, Form, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import __version__, agent, config, control, memory, store

app = FastAPI(title="IA Next", version=__version__)
WEB = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "web")


class _RevalidatedStatic(StaticFiles):
    """The workspace page's CSS and JS. Browsers revalidate on every load (ETag), so a deploy is never stale."""
    def file_response(self, *args, **kwargs):
        resp = super().file_response(*args, **kwargs)
        resp.headers["Cache-Control"] = "no-cache"
        return resp


app.mount("/static", _RevalidatedStatic(directory=WEB, check_dir=False), name="static")


@app.on_event("startup")
def _startup():
    from . import plan
    plan.recover()                           # a plan that was mid-sequence says so on its card
    config.ensure_dirs()
    store.conn()
    # A task left "running" by a previous process cannot still be running: a research task resumes from its last
    # finished step (harness WS-H16); other work says it was interrupted. Not under test (a late thread would run on a
    # database being reset).
    from . import lifecycle
    lifecycle.resume_interrupted(start=os.environ.get("IA_NEXT_KEEP_READY", "1") != "0")
    try:                                     # the conversation model is in memory before the first message (E8)
        from . import providers as _prov
        _prov.ready_soon("the app started", delay=8.0)
        _prov.keep_ready_watch()
    except Exception:
        pass
    from . import schedule
    schedule.start_background(agent.execute_tool)
    if os.environ.get("IA_NEXT_KEEP_READY", "1") != "0":      # (30 Nov) the system guide is filed shortly after start
        from . import selfdocs
        selfdocs.sync_later()
    try:                                     # (29 Nov) once: the memory files' entries become beliefs with a scope
        from . import beliefs
        beliefs.migrate_files()
    except Exception:
        pass

    def _resume_media():                     # a clip the person approved before the restart is made now
        time.sleep(20)
        try:
            from . import media
            media.recover(agent.execute_tool)
        except Exception:
            pass
    def _warm_routing():                     # (27 Nov) the 250 routing examples' vectors, so the first turn matches by meaning
        time.sleep(30)                       # after the conversation model is back on the card
        try:
            from . import routing
            routing._vectors(routing.load())
        except Exception:
            pass
    if os.environ.get("IA_NEXT_KEEP_READY", "1") != "0":       # not under test: a late thread on a database being reset crashes the run
        threading.Thread(target=_resume_media, daemon=True, name="resume-media").start()
        threading.Thread(target=_warm_routing, daemon=True, name="warm-routing").start()


@app.get("/health")
def health():
    keys = {"anthropic": False, "google": False, "openai": False}          # this build reads no provider key
    return {"status": "healthy", "service": "ia-next-local", "version": __version__, "port": config.PORT,
            "provider_keys_present": keys, "local": True, "model_server": config.OLLAMA_URL}


@app.get("/api/lanes")
def lanes_now():
    """Who holds the studio, the card and the network lanes, and how long work has waited for each."""
    from . import lanes
    return lanes.snapshot()


@app.get("/health/deep")
def health_deep(force: int = 0):
    """Every service IA Next Local depends on, checked, with what each outage disables (uplift plan WS-3 step 1)."""
    from . import health as _health
    return _health.deep(force=bool(force))


@app.get("/")
def index():
    return FileResponse(os.path.join(WEB, "index.html"), headers={"Cache-Control": "no-store"})


@app.get("/favicon.ico")
def favicon():
    from fastapi.responses import Response
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><rect width="16" height="16" fill="#0D0D0D"/><circle cx="8" cy="8" r="3" fill="#B8B800"/></svg>'
    return Response(svg, media_type="image/svg+xml")


@app.get("/api/seats")
def seats():
    return {"seats": config.SEATS, "task_spend_approval_usd": config.TASK_SPEND_APPROVAL_USD}


class NewMessage(BaseModel):
    text: str
    engagement_id: str | None = None      # optional: the engagement the person has focused in the workspace
    notes: list[str] = []                 # optional: what happened in the workspace since the last message (B6)
    attachments: list[dict] = []          # optional: files attached in this conversation, {engagement_id, source_id, fresh} (C2)
    selected_sources: dict | None = None  # optional: the Sources panel's checked sources, {engagement_id, source_ids} (Part 6 C2)
    packs: list[str] = []                 # optional: the data packs the person selected for research (2026-11-19)
    web: bool = False                     # optional: the composer's Web search toggle is on (2026-11-27)


@app.get("/api/packs")
def data_packs():
    """The data packs for the composer's picker (HiC's 17, copied into IA Next Local, and the local ones), and how many
    sources sit in no pack (searched on every research run). Answered on this machine (3 Dec)."""
    from . import hic
    try:
        packs = hic._call("GET", "/api/source-packs", 20).get("packs") or []
    except hic.HicUnavailable as e:
        return {"available": False, "reason": str(e)[:200], "packs": []}
    return {"available": True, "general_sources": len(hic.general_source_ids()), "pack_sources": hic.pack_source_count(),
            "packs": [{k: p.get(k) for k in ("id", "name", "kind", "industries", "description", "sourceCount")}
                      for p in packs if p.get("id") in hic.PACKS or p.get("id")]}


@app.post("/api/conversations")
def new_conversation():
    return {"id": agent.new_conversation()}


class ConvItems(BaseModel):
    items: list = []


@app.get("/api/conversations")
def conversations():
    """Past conversations, newest first, so the person can reopen one (Part 1: conversations kept on the server)."""
    return {"conversations": store.list_conversations()}


@app.get("/api/conversations/{cid}")
def conversation(cid: str):
    c = store.load_conversation(cid)
    if not c:
        raise HTTPException(404, "no such conversation")
    return c


@app.put("/api/conversations/{cid}/items")
def save_conversation_items(cid: str, body: ConvItems):
    try:
        return {"saved": store.save_conversation(cid, body.items)}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/conversations/{cid}/messages")
def post_message(cid: str, m: NewMessage):
    if not m.text.strip():
        raise HTTPException(400, "empty message")
    text = m.text.strip()
    notes = [" ".join(str(n).split())[:300] for n in (m.notes or [])[:8] if str(n).strip()]
    if notes:
        # B6: an upload that failed, an approval decided on a card, work that finished or stopped, media made after an
        # approval. Written by the workspace page, shown to the agent as context, never as the person's request.
        text = "(Since your last message, in the workspace: " + " ".join(n.rstrip(". ") + "." for n in notes) + ")\n" + text
    eng = store.get_engagement(m.engagement_id) if m.engagement_id else None
    if eng:
        title = " ".join(str(eng["title"] or "").split())[:200]
        # B2: the focused engagement's own work rides with every message, so the agent never says it "isn't in my
        # list" and never borrows another engagement's work as evidence
        text = f"(Focused engagement: {title} [{eng['id']}]. {agent.focus_context(eng['id'])})\n{text}"
    try:
        extra = {"packs": m.packs} if m.packs else {}      # the data packs the person chose, when they chose any
        if m.web:
            extra["web"] = True                            # the Web search toggle (27 Nov)
        said = agent.SAID.set(m.text.strip())      # what the person typed, apart from the page's context note
        try:
            return agent.turn(cid, text, attachments=m.attachments, selection=m.selected_sources, focus=m.engagement_id or "",
                              **extra)
        finally:
            agent.SAID.reset(said)
    except Exception as e:
        store.event("agent_error", {"conversation": cid, "error": str(e)[:400]})
        raise HTTPException(502, f"the agent could not answer: {str(e)[:300]}")


@app.get("/api/conversations/{cid}/live")
def live_reply(cid: str):
    """The reply as the model writes it (streaming chat, 26 Nov); empty when nothing is being written."""
    got = agent.LIVE.get(cid) or {}
    return {"text": got.get("text", ""), "ts": got.get("ts", 0)}


@app.get("/api/events")
def events(after: int = 0, engagement_id: str = None):
    return {"events": store.events_after(after, engagement_id)}


@app.get("/api/engagements")
def engagements(include_library: int = 0, include_hidden: int = 0):
    """Client engagements. The imported research library is a background store, not an engagement, so it is
    left out unless asked for; the agent and evidence search still use it. Hidden engagements (made by automated
    checks, or hidden by the person) are left out unless asked for (C6); `hidden_count` says how many."""
    from .library import LIBRARY_TITLE
    rows = store.list_engagements(include_hidden=True)
    if not include_library:
        rows = [e for e in rows if e["title"] != LIBRARY_TITLE]
    hidden = sum(1 for e in rows if e.get("hidden"))
    if not include_hidden:
        rows = [e for e in rows if not e.get("hidden")]
    return {"engagements": rows, "hidden_count": hidden}


class Hidden(BaseModel):
    hidden: bool


class LibraryAdd(BaseModel):
    ids: list[str]
    engagement_id: str


@app.get("/api/library/search")
def library_search(q: str = "", engagement: str = "", pack: str = "", publisher: str = "", period: str = "", limit: int = 60,
                   kind: str = "", collection: str = "", project: str = ""):
    """The Library (Gap 1): every source this machine has collected, from the local full-text index; the migrated HiC
    library included (26 Nov), filterable by kind, collection and project."""
    from . import libraryview
    return libraryview.search(q[:200], engagement[:40], pack[:40], publisher[:120], period[:12], max(1, min(int(limit), 200)),
                              kind[:20], collection[:40], project[:120])


@app.post("/api/dreaming/run")
def dreaming_run():
    """Review the recent turns now (harness WS-H12); the run is a task with visible stages, and its proposals wait as
    approval cards."""
    from . import dreaming
    t = threading.Thread(target=lambda: dreaming._quiet(dreaming.run), daemon=True, name="dreaming")
    t.start()
    return {"started": True}


def _career_task(tid):
    t = store.get_task(tid)
    if not t or t["kind"] != "career_doc":
        raise HTTPException(404, "no such career document")
    if t["status"] != "done":
        raise HTTPException(409, "the document is not finished yet")
    return t


class CareerFields(BaseModel):
    form: dict


class CareerApproval(BaseModel):
    accepted: list[str] = []


@app.get("/api/tasks/{tid}/career-fields")
def career_fields(tid: str):
    """(Owner, 28 Nov) a finished career document as plain fields for the form editor."""
    from . import career
    t = _career_task(tid)
    try:
        return career.fields(t["engagement_id"], tid)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, str(e)[:300])


@app.put("/api/tasks/{tid}/career-fields")
def career_fields_save(tid: str, body: CareerFields):
    """Save the form editor's fields: the checks run again and every file (Word, PDF, ...) is made again."""
    from . import career
    t = _career_task(tid)
    try:
        return career.save_fields(t["engagement_id"], tid, body.form)
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, str(e)[:300])


@app.get("/api/tasks/{tid}/career-jobs")
def career_jobs(tid: str):
    """(Owner, 28 Nov: "Build a job finder") the postings a job search found, scored against the resume."""
    import json as _json
    t = _career_task(tid)
    try:
        with open(store.safe_path(t["engagement_id"], f"results/tasks/{tid}/career.json"), encoding="utf-8") as fh:
            c = _json.load(fh)
    except (OSError, ValueError):
        raise HTTPException(404, "no job search here")
    return {"queries": c.get("queries") or [], "jobs": c.get("jobs") or []}


@app.get("/api/tasks/{tid}/career-changes")
def career_changes(tid: str):
    """(Owner, 28 Nov) the advice on a resume's writing and layout, and each proposed change with the person's original."""
    from . import career
    t = _career_task(tid)
    try:
        return career.changes(t["engagement_id"], tid)
    except FileNotFoundError as e:
        raise HTTPException(400, str(e)[:300])


@app.post("/api/tasks/{tid}/career-changes")
def career_changes_apply(tid: str, body: CareerApproval):
    """Make the approved version: only the accepted changes, then Word, PDF and the other files made again."""
    from . import career
    t = _career_task(tid)
    try:
        return career.apply_changes(t["engagement_id"], tid, body.accepted[:200])
    except (ValueError, FileNotFoundError) as e:
        raise HTTPException(400, str(e)[:300])


@app.get("/api/search-health")
def search_health():
    """(Owner, 28 Nov: "does web search even work?") every search source's state: answering, cooling down after a
    refusal (and for how long, and why), and which key slots are switched on."""
    from . import websources
    return {"sources": websources.status(), "engines_asked": websources.searx_engines(), "key_slots": websources.keys()}


@app.get("/api/tasks/{tid}/process")
def task_process(tid: str):
    """How the work was made (owner, 28 Nov: full transparency in the UI): stages and models, each model call in its
    step, the web queries, data packs, Reddit, YouTube, Library picks, period, skills and the plan card's choices."""
    from . import process
    got = process.account(tid)
    if got is None:
        raise HTTPException(404, "no such task")
    return got


@app.get("/api/tasks/{tid}/timeline")
def task_timeline(tid: str):
    """Where a task's time went: each step's lines with their seconds (harness WS-H18)."""
    if not store.get_task(tid):
        raise HTTPException(404, "no such task")
    rows = store.timeline(tid)
    by = {}
    for r in rows:
        by[r["specialist"]] = round(by.get(r["specialist"], 0) + r["seconds"], 1)
    return {"task_id": tid, "lines": rows, "seconds_by_step": by}


@app.get("/api/hooks")
def hooks_in_force():
    """The rules every tool call passes (harness WS-H2): the floor that cannot be turned off, the owner's deny rules
    from data/hooks.json, and the handlers in order."""
    from . import hooks
    return hooks.describe()


@app.get("/api/judge/calibration")
def judge_calibration():
    """(harness WS-H15) how often the judge agrees with the owner's accept and reject on finished work."""
    from . import verify
    return verify.judge_calibration()


@app.get("/api/harness")
def harness_report(days: float = 7):
    """What the harness has been doing over a period (harness WS-H18): how turns ended, what the loop stepped in for,
    model loads, learning proposals, skill quality and where recent task time went."""
    from . import harnessreport
    return harnessreport.report(max(0.1, min(float(days), 90)))


class Autonomy(BaseModel):
    mode: str


@app.get("/api/autonomy")
def autonomy_get():
    """The autonomy mode (harness WS-H17): ask, auto-research or auto. The approval floor applies in every mode."""
    from . import plan
    return {"mode": plan.autonomy(), "modes": list(plan.MODES)}


@app.post("/api/autonomy")
def autonomy_set(a: Autonomy):
    from . import plan
    try:
        return plan.set_autonomy(a.mode)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/papercuts")
def papercut_list(state: str = ""):
    """Friction reported by the agent and by IA Next's specialists, grouped and counted (harness WS-H13)."""
    from . import papercuts
    return {"papercuts": papercuts.grouped(state or None)}


class PapercutState(BaseModel):
    state: str


@app.post("/api/papercuts/{pid}")
def papercut_state(pid: int, body: PapercutState):
    from . import papercuts
    try:
        return papercuts.set_state(pid, body.state)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/traces/{trace}")
def trace_view(trace: str):
    """One conversation turn end to end (harness WS-H3): its transcript, events, model calls and the tasks it started."""
    if not re.fullmatch(r"tr_[0-9a-f]{12}", trace or ""):
        raise HTTPException(400, "not a trace id")
    return store.trace_view(trace)


# (5 Dec 2026, owner: "Finish, then remove") HiC's wiki import finished on 5 Dec; the route that started it and the
# wiki mount are gone, so nothing in IA Next Local reads HiC's files. The migration's state stays readable here.
@app.get("/api/library/migration")
def library_migration():
    from . import hicmigrate
    return hicmigrate.status()


@app.post("/api/library/backfill")
def library_backfill(limit: int = 200):
    """Dates and vectors for stored sources that lack them (also done on the idle pass)."""
    from . import libraryview
    return libraryview.backfill(limit=max(1, min(int(limit), 500)))


@app.get("/api/packs/index")
def pack_index():
    """What the local pack index holds, by pack."""
    from . import packindex
    rows = packindex._db().execute("SELECT pack, COUNT(*) AS n, MAX(date) AS newest FROM pack_items GROUP BY pack ORDER BY n DESC").fetchall()
    return {"items": packindex.count(), "packs": [dict(r) for r in rows]}


@app.post("/api/packs/index/probe")
def pack_index_probe(budget: int = 240):
    """Ask each suspect feed alone now: the ones that answer are cleared, the ones that hang are set aside for a week."""
    from . import hic, packindex
    return dict(packindex.probe(hic._call, owner=hic.pack_owner(), budget_seconds=max(30, min(int(budget), 540))),
                set_aside_now=sorted(packindex.set_aside()))


@app.post("/api/packs/index/ingest")
def pack_index_ingest(packs: str = ""):
    """Read more of the named packs' feeds into the local index now (comma-separated ids)."""
    from . import hic, packindex
    ids = [p for p in packs.split(",") if p in hic.PACKS][:4]
    if not ids:
        raise HTTPException(400, "name one to four data packs")
    return packindex.ingest(ids, hic._call)


@app.get("/api/library/item/{ev}")
def library_item(ev: str):
    from . import libraryview
    it = libraryview.item(ev)
    if not it:
        raise HTTPException(404, "no such source")
    return it


def _file_response(data, name, media):
    from urllib.parse import quote
    ascii_name = re.sub(r"[^A-Za-z0-9._-]+", "-", name) or "download"
    return Response(data, media_type=media, headers={
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.get("/api/library/item/{ev}/download/{fmt}")
def library_item_download(ev: str, fmt: str):
    """(Owner, 28 Nov) one Library source as a file: txt, md, docx or pdf, opening with where it came from."""
    from . import librarydownload
    try:
        return _file_response(*librarydownload.one(ev, fmt))
    except librarydownload.NotFound:
        raise HTTPException(404, "no such source")
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    except Exception as ex:                      # the PDF needs the page renderer; say so instead of a bare 500
        raise HTTPException(502, f"The {fmt.upper()} could not be made: {type(ex).__name__}")


class LibraryDownload(BaseModel):
    ids: list[str]


@app.get("/api/system-guide")
def system_guide():
    """(30 Nov) The system guide: its switch, its engagement, and every chapter with its size."""
    from . import selfdocs
    return selfdocs.status()


class GuideSwitch(BaseModel):
    on: bool


@app.post("/api/system-guide")
def system_guide_switch(body: GuideSwitch):
    from . import selfdocs
    return selfdocs.set_on(body.on)


@app.get("/api/pictures/wanted")
def pictures_wanted():
    """For the host helper scripts/picture_engine_on_demand.ps1: start the picture engine when this says wanted."""
    from . import localmedia
    return dict(localmedia.wanted(), helper=localmedia.helper())


@app.post("/api/system-guide/sync")
def system_guide_sync():
    from . import selfdocs
    return selfdocs.sync(force=True)


@app.get("/api/system-guide/download")
def system_guide_download():
    """Every chapter as Markdown files in one zip, for reading offline."""
    from . import selfdocs
    data, name = selfdocs.bundle()
    return _file_response(data, name, "application/zip")


@app.post("/api/library/download")
def library_download(body: LibraryDownload):
    """The picked Library sources as one zip: a Markdown file for each and sources.csv listing them."""
    from . import librarydownload
    try:
        data, name = librarydownload.bundle(body.ids)
    except librarydownload.NotFound:
        raise HTTPException(404, "none of the picked sources could be found")
    except ValueError as ex:
        raise HTTPException(400, str(ex))
    return _file_response(data, name, "application/zip")


@app.get("/api/library/ids")
def library_ids(q: str = "", engagement: str = "", pack: str = "", publisher: str = "", period: str = "",
                kind: str = "", collection: str = "", project: str = ""):
    """(Owner, 28 Nov: "Select All/Select None") the ids of every source the search and filters match, up to 1,000."""
    from . import libraryview
    return libraryview.matching_ids(q[:200], engagement[:40], pack[:40], publisher[:120], period[:12], kind[:20],
                                    collection[:40], project[:120])


@app.post("/api/library/add")
def library_add(body: LibraryAdd):
    from . import libraryview
    try:
        return libraryview.add(body.ids[:libraryview.ADD_MAX], body.engagement_id)
    except KeyError:
        raise HTTPException(404, "no such engagement")


class Rename(BaseModel):
    title: str


class EngagementEdit(BaseModel):
    title: str | None = None
    client: str | None = None
    description: str | None = None
    tags: list[str] | None = None
    pinned: bool | None = None
    archived: bool | None = None
    settings: dict | None = None


class Merge(BaseModel):
    ids: list[str]
    into: str = ""              # an engagement to fold the others into; or leave empty and give a title for a new one
    title: str = ""
    copy_sources: bool = True


class Bulk(BaseModel):
    ids: list[str]
    archived: bool | None = None
    pinned: bool | None = None
    add_tags: list[str] = []
    remove_tags: list[str] = []


@app.get("/api/engagements/{eid}/settings")
def engagement_settings(eid: str):
    """One engagement as a project: its name, client, description, tags, defaults and what it holds (Gap 3)."""
    e = store.get_engagement(eid)
    if not e:
        raise HTTPException(404, "no such engagement")
    row = next((x for x in store.list_engagements(include_hidden=True) if x["id"] == eid), e)
    titles = {x["id"]: x["title"] for x in store.list_engagements(include_hidden=True)}
    return dict(row, description=e["description"] or e.get("objective") or "",
                merged_titles=[titles.get(x, x) for x in row.get("merged") or []],
                merged_into_title=titles.get(e["merged_into"], "") if e["merged_into"] else "")


@app.post("/api/engagements/{eid}/settings")
def edit_engagement(eid: str, body: EngagementEdit):
    """Edit an engagement: only the fields sent change (Gap 3)."""
    changes = {k: v for k, v in body.model_dump().items() if v is not None}
    try:
        e = store.update_engagement(eid, changes)
    except ValueError as err:
        raise HTTPException(400, str(err))
    if e is None:
        raise HTTPException(404, "no such engagement")
    return e


@app.post("/api/engagements/bulk")
def bulk_engagements(body: Bulk):
    """Archive, pin or tag several engagements at once (Gap 3: selecting more than one)."""
    done = []
    for eid in list(dict.fromkeys(body.ids))[:200]:
        e = store.get_engagement(eid)
        if not e:
            continue
        ch = {}
        if body.archived is not None:
            ch["archived"] = body.archived
        if body.pinned is not None:
            ch["pinned"] = body.pinned
        if body.add_tags or body.remove_tags:
            gone = {t.lower() for t in body.remove_tags}
            ch["tags"] = [t for t in e["tags"] if t.lower() not in gone] + list(body.add_tags)
        if ch:
            store.update_engagement(eid, ch)
            done.append(eid)
    return {"updated": done}


@app.post("/api/engagements/merge")
def merge_engagements(body: Merge):
    """Fold several engagements into one. Their work and chats show under the one that remains, their sources are
    copied into it (same address once), and they leave the list. Nothing is deleted; each can be separated again."""
    ids = [i for i in dict.fromkeys(body.ids) if store.get_engagement(i)]
    into = body.into
    if not into:
        title = " ".join(body.title.split())[:160]
        if not title:
            raise HTTPException(400, "choose the engagement to keep, or name a new one")
        into = store.create_engagement(title, title)
    if not store.get_engagement(into):
        raise HTTPException(404, "no such engagement")
    ids = [i for i in ids if i != into]
    if not ids:
        raise HTTPException(400, "choose at least one other engagement to merge")
    copied = 0
    if body.copy_sources:
        from . import libraryview
        for eid in ids:
            ev = [r["id"] for r in store.conn().execute("SELECT id FROM evidence WHERE engagement_id = ? ORDER BY added", (eid,))]
            for i in range(0, len(ev), 40):
                copied += len(libraryview.add(ev[i:i + 40], into)["added"])
    done = store.merge_engagements(ids, into)
    return {"into": into, "merged": done, "sources_copied": copied}


@app.post("/api/engagements/{eid}/unmerge")
def unmerge_engagement(eid: str):
    if not store.unmerge_engagement(eid):
        raise HTTPException(404, "that engagement is not merged into another")
    return {"id": eid}


@app.post("/api/engagements/{eid}/rename")
def rename_engagement(eid: str, r: Rename):
    """Rename an engagement (Gap 3). Nothing else about it changes."""
    try:
        title = store.rename_engagement(eid, r.title)
    except ValueError as e:
        raise HTTPException(400, str(e))
    if title is None:
        raise HTTPException(404, "no such engagement")
    return {"id": eid, "title": title}


@app.post("/api/engagements/{eid}/hidden")
def hide_engagement(eid: str, h: Hidden):
    """Hide an engagement from the list, or show it again (C6). Nothing is deleted."""
    if not store.set_hidden(eid, h.hidden):
        raise HTTPException(404, "no such engagement")
    return {"id": eid, "hidden": h.hidden}


@app.get("/api/tasks")
def tasks(engagement_id: str = None, deleted: bool = False):
    """Work, newest first; deleted=true lists Recently deleted instead."""
    return {"tasks": store.list_tasks(engagement_id, 200 if deleted else 50, deleted=deleted)}


class TaskEdit(BaseModel):
    title: str = ""


@app.patch("/api/tasks/{tid}")
def task_edit(tid: str, body: TaskEdit):
    """(Owner, 28 Nov: manage outputs) rename an output; an empty name goes back to the automatic one."""
    try:
        return store.rename_task(tid, body.title)
    except KeyError:
        raise HTTPException(404, "no such task")


@app.delete("/api/tasks/{tid}")
def task_delete(tid: str, forever: bool = False):
    """Delete an output (kept in Recently deleted), or, with forever=true, delete one already there for good."""
    try:
        return store.purge_task(tid) if forever else store.delete_task(tid)
    except KeyError:
        raise HTTPException(404, "no such task")
    except ValueError as e:
        raise HTTPException(409, str(e)[:300])


@app.post("/api/tasks/{tid}/restore")
def task_restore(tid: str):
    try:
        return store.restore_task(tid)
    except KeyError:
        raise HTTPException(404, "no such task")


@app.get("/api/tasks/{tid}")
def task(tid: str):
    t = store.get_task(tid)
    if not t:
        raise HTTPException(404, "no such task")
    return t


@app.get("/api/tasks/{tid}/report", response_class=PlainTextResponse)
def task_report(tid: str):
    t = store.get_task(tid)
    if not t or t["status"] != "done" or not t["result_path"]:
        raise HTTPException(404, "no finished report for this task")
    with open(t["result_path"], encoding="utf-8") as fh:
        return fh.read()


@app.get("/api/tasks/{tid}/view")
def task_view(tid: str, embed: int = 0):
    """A finished HTML exhibit (a journey map), served as a page. embed=1 drops the prototype page's top line,
    for the workspace, which frames the prototype inside its own card."""
    t = store.get_task(tid)
    if t and t["status"] == "done" and t["kind"] == "artifact":
        # HiC's artifact is model-written HTML from untrusted sources: the same sandbox and CSP as a prototype
        from html import escape
        return HTMLResponse(f"""<!doctype html><html><head><meta charset="utf-8"><title>Artifact</title>
<style>body{{margin:0;background:#fff}} iframe{{border:0;display:block;width:100%;height:100vh;background:#fff}}</style></head>
<body><iframe sandbox="allow-scripts" referrerpolicy="no-referrer" src="/api/tasks/{escape(tid)}/artifact"></iframe>
<script>addEventListener('message',function(e){{var d=e.data;if(d&&d.ianext==='ask'&&typeof d.text==='string'&&parent!==window)parent.postMessage({{ianext:'ask',text:d.text.slice(0,400)}},location.origin);}});</script>
</body></html>""",
                            headers={"Cache-Control": "no-store"})
    if t and t["status"] == "done" and t["kind"] == "prototype":
        # A prototype is model-written code: it is served with a strict CSP and only inside a sandboxed
        # iframe without allow-same-origin, so it can run its own script and reach nothing else.
        from html import escape
        # Part 8 (P4): no text strip above the prototype in either view; the protection is the sandbox and the CSP,
        # unchanged. The page title names the product when the build recorded one.
        bar, height = "", "100vh"
        return HTMLResponse(f"""<!doctype html><html><head><meta charset="utf-8"><title>Prototype</title>
<style>body{{margin:0;font-family:system-ui;background:#0D0D0D;color:#fff}} header{{padding:8px 12px;font-size:12px}} iframe{{border:0;display:block;width:100%;height:{height};background:#fff}}</style></head>
<body>{bar}
<iframe sandbox="allow-scripts" referrerpolicy="no-referrer" src="/api/tasks/{escape(tid)}/prototype"></iframe></body></html>""",
                            headers={"Cache-Control": "no-store"})
    if not t or t["status"] != "done" or not (t["result_path"] or "").endswith(".html"):
        raise HTTPException(404, "no finished exhibit for this task")
    headers = {"Cache-Control": "no-store"}
    if t["kind"] == "prototype":
        try:
            from .prototype import PROTOTYPE_CSP
        except ImportError:
            PROTOTYPE_CSP = "default-src 'none'"
        headers["Content-Security-Policy"] = PROTOTYPE_CSP
    if t["kind"] == "social":
        from . import social
        return HTMLResponse(social.labelled_page(t), headers=headers)
    if t["kind"] == "journey_map":            # its own script may run; the policy lets it reach nothing
        from . import artifacts as _art
        headers = dict(headers, **_art.ARTIFACT_HEADERS)
    return FileResponse(t["result_path"], media_type="text/html", headers=headers)


@app.get("/api/tasks/{tid}/mindmap")
def task_mindmap(tid: str):
    """A finished mind map as data: the subject, each branch with its sentences and the checked passages behind it.
    The workspace draws its interactive tree from this (the picture page is framed without scripts)."""
    import json as _json
    t = store.get_task(tid)
    if not t or t["status"] != "done" or t["kind"] != "diagram":
        raise HTTPException(404, "no finished mind map for this task")
    try:
        with open(os.path.join(os.path.dirname(t["result_path"]), "diagram.json"), encoding="utf-8") as fh:
            d = _json.load(fh)
    except (OSError, ValueError):
        raise HTTPException(404, "this picture has no saved data")
    sec = (d.get("sections") or [{}])[0]
    if sec.get("family") != "mindmap":
        raise HTTPException(404, "this picture is not a mind map")
    from .diagram import branch_points
    names = {s.get("id"): s.get("title") or s.get("id") for s in d.get("sources") or [] if isinstance(s, dict)}
    branches = []
    for it in sec.get("items") or []:
        ev = [{"quote": e.get("quote"), "source_id": e.get("source_id"), "pointer": e.get("pointer"),
               "source": e.get("title") or names.get(e.get("source_id")) or e.get("source_id") or ""} for e in it.get("evidence") or []]
        branches.append({"label": it.get("label"), "points": branch_points(it.get("label"), it.get("detail")), "evidence": ev,
                         "group": " ".join(str(it.get("group") or "").split())})
    # the areas the branches sit under, in the order they first appear; shown only when they really divide the map
    names_ = list(dict.fromkeys(b["group"] for b in branches if b["group"]))
    areas = ([{"label": g, "branches": [b for b in branches if b["group"] == g]} for g in names_]
             if 2 <= len(names_) <= 6 and all(b["group"] for b in branches) else [])
    return {"title": d.get("title"), "hub": sec.get("hub") or sec.get("heading") or d.get("title"), "takeaway": sec.get("takeaway"),
            "engagement_id": t["engagement_id"], "branches": branches, "areas": areas,
            "nodes": 1 + len(areas) + len(branches) + sum(len(b["points"]) for b in branches)}


@app.get("/api/tasks/{tid}/verification")
def task_verification(tid: str):
    t = store.get_task(tid)
    if not t:
        raise HTTPException(404, "no such task")
    per_task = os.path.join(os.path.dirname(t["result_path"] or ""), "verification.json")     # B1: the task's own check
    p = per_task if t["result_path"] and os.path.isfile(per_task) else store.safe_path(t["engagement_id"], "results/verification.json")
    if not os.path.isfile(p):
        return {"verified": False}            # older work has no check record; not an error the browser should log
    import json
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


@app.get("/api/memory")
def get_memory(engagement: str = "", conversation: str = ""):
    snap = memory.snapshot()
    return {"user": snap["user"], "memory": snap["memory"],
            # (WS-H11 tiers) the notes for the engagement in focus and for this conversation
            "engagement_notes": memory.scoped_notes("engagement", engagement.strip()) if engagement.strip() else [],
            "conversation_notes": memory.scoped_notes("conversation", conversation.strip()) if conversation.strip() else [],
            "scratch_days": memory.SCRATCH_DAYS}


class Remember(BaseModel):
    text: str
    kind: str = "memory"
    engagement_id: str = ""
    conversation_id: str = ""


@app.post("/api/memory/remember")
def remember(r: Remember):
    if r.kind == "engagement":
        got = memory.remember_scoped("engagement", r.engagement_id, r.text, "workspace", belief=True)
    elif r.kind == "conversation":
        got = memory.remember_scoped("conversation", r.conversation_id, r.text, "workspace")
    else:
        return memory.remember_now(r.text, "workspace", "user" if r.kind == "user" else "memory", belief=True)
    if got.get("error"):
        raise HTTPException(400, got["error"])
    return got


@app.post("/api/memory/notes/{note_id}/keep")
def memory_keep_note(note_id: int):
    """A conversation note moved into the notes for all work (WS-H11 tiers)."""
    got = memory.keep_note(note_id)
    if got.get("error"):
        raise HTTPException(404, got["error"])
    return got


@app.delete("/api/memory/notes/{note_id}")
def memory_drop_note(note_id: int):
    got = memory.drop_note(note_id)
    if got.get("error"):
        raise HTTPException(404, got["error"])
    return got


class Forget(BaseModel):
    match: str


@app.get("/api/memory/versions")
def memory_versions(name: str = "MEMORY.md", limit: int = 20):
    """Every change to a memory file with who made it, why and the turn it came from (harness WS-H11)."""
    if name not in ("USER.md", "MEMORY.md"):
        raise HTTPException(400, "name is USER.md or MEMORY.md")
    return {"name": name, "hash": memory.current_hash(name), "versions": memory.versions(name, max(1, min(200, limit)))}


class Rollback(BaseModel):
    version: int


@app.post("/api/memory/rollback")
def memory_rollback(r: Rollback):
    got = memory.rollback(r.version)
    if got.get("error"):
        raise HTTPException(404, got["error"])
    return got


@app.get("/api/memory/export")
def memory_export():
    return memory.export_memory()


@app.post("/api/memory/import")
def memory_import(data: dict):
    return memory.import_memory(data)


@app.post("/api/memory/forget")
def forget(f: Forget):
    if len(f.match.strip()) < 3:
        raise HTTPException(400, "give at least three characters to match")
    return memory.forget(f.match.strip())


# ---- beliefs: what IA Next remembers about the person, with scope and status (29 Nov, memory plan approaches 4 and 5) --
def _belief_out(b, focus=""):
    from . import beliefs
    if not b:
        raise HTTPException(404, "no such memory")
    return {"belief": {k: b.get(k) for k in ("id", "claim", "scope_kind", "scope", "scope_label", "status", "told", "source",
                                             "source_kind", "evidence", "uses", "confirms", "corrections", "utility", "created",
                                             "updated", "supersedes")},
            "options": beliefs.scope_options(b, focus)}


@app.get("/api/beliefs")
def beliefs_list(status: str = "active,proposed,stale"):
    from . import beliefs
    want = tuple(s for s in status.split(",") if s in beliefs.STATUSES) or ("active", "proposed", "stale")
    return {"beliefs": [_belief_out(b)["belief"] for b in beliefs.all_beliefs(want)], "proposed": beliefs.proposed_count()}


class BeliefScope(BaseModel):
    scope_kind: str
    scope: str = ""
    focus: str = ""


class BeliefText(BaseModel):
    claim: str
    focus: str = ""


def _belief_call(fn, *a):
    try:
        return fn(*a)
    except KeyError:
        raise HTTPException(404, "no such memory")
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/beliefs/{bid}")
def belief_get(bid: str, focus: str = ""):
    from . import beliefs
    b = beliefs.get(bid)
    out = _belief_out(b, focus)
    out["history"] = [{k: x.get(k) for k in ("id", "claim", "scope_label", "status", "updated")} for x in beliefs.chain(bid)[1:]]
    return out


@app.post("/api/beliefs/{bid}/scope")
def belief_scope(bid: str, body: BeliefScope):
    """Where a memory applies: everything, one engagement, one client, or one kind of work."""
    from . import beliefs
    return _belief_out(_belief_call(beliefs.rescope, bid, body.scope_kind, body.scope), body.focus)


@app.post("/api/beliefs/{bid}/accept")
def belief_accept(bid: str, body: BeliefScope | None = None):
    """Yes to something IA Next noticed (optionally narrowing where it applies)."""
    from . import beliefs
    if body and body.scope_kind:
        return _belief_out(_belief_call(beliefs.accept, bid, body.scope_kind, body.scope), body.focus)
    return _belief_out(_belief_call(beliefs.accept, bid))


@app.post("/api/beliefs/{bid}/decline")
def belief_decline(bid: str):
    from . import beliefs
    return _belief_out(_belief_call(beliefs.decline, bid))


@app.post("/api/beliefs/{bid}/edit")
def belief_edit(bid: str, body: BeliefText):
    """New wording: the old version stays in the history, superseded."""
    from . import beliefs
    return _belief_out(_belief_call(beliefs.supersede, bid, body.claim), body.focus)


@app.post("/api/beliefs/{bid}/forget")
def belief_forget(bid: str):
    from . import beliefs
    return _belief_out(_belief_call(beliefs.forget, bid))


@app.post("/api/beliefs/{bid}/not_here")
def belief_not_here(bid: str, body: BeliefScope):
    """A receipt's "Not here": the memory stays, but is not used in this engagement, client or kind of work again."""
    from . import beliefs
    if body.scope_kind not in ("engagement", "client", "kind") or not body.scope.strip():
        raise HTTPException(400, "say where: an engagement, a client or a kind of work")
    return _belief_out(_belief_call(beliefs.not_here, bid, body.scope_kind, body.scope.strip()), body.focus)


@app.post("/api/beliefs/{bid}/wrong")
def belief_wrong(bid: str):
    """A receipt's "Wrong": the memory is forgotten and counts against what produced it."""
    from . import beliefs
    return _belief_out(_belief_call(beliefs.correct, bid))


@app.get("/api/memory/ledger")
def memory_ledger(focus: str = ""):
    """Everything IA Next keeps about the person: what they told it, what it noticed, what the workspace holds."""
    from . import beliefs
    return beliefs.ledger(focus.strip())


class Personalization(BaseModel):
    mode: str
    engagement_id: str = ""


@app.post("/api/personalization")
def personalization_set(body: Personalization):
    """Personal, light or off: for the person, or for one engagement ("" there follows the person's setting)."""
    from . import beliefs
    if body.engagement_id.strip():
        if body.mode not in ("", *beliefs.MODES):
            raise HTTPException(400, "personalization is personal, light or off")
        try:
            e = store.update_engagement(body.engagement_id.strip(), {"settings": {"personalization": body.mode}})
        except ValueError as err:
            raise HTTPException(400, str(err))
        if not e:
            raise HTTPException(404, "no such engagement")
        return {"engagement_id": e["id"], "mode": beliefs.engagement_mode(e["id"]), "effective": beliefs.mode_for(e["id"])}
    try:
        return {"mode": beliefs.set_person_mode(body.mode)}
    except ValueError as err:
        raise HTTPException(400, str(err))


class PairAsk(BaseModel):
    conversation_id: str
    focus: str = ""


class PairPick(BaseModel):
    pick: str


@app.post("/api/personalization/compare")
def personalization_compare(body: PairAsk):
    """Opt-in blind pair: the newest question answered with and without personal memory, in a random order."""
    from . import blindpairs
    busy = bool(agent.studio_busy(config.SEATS["orchestration"]["primary"]))
    got = blindpairs.make(body.conversation_id.strip(), body.focus.strip(), busy=busy)
    if got.get("error"):
        raise HTTPException(409, got["error"])
    return got


@app.post("/api/personalization/pairs/{pid}")
def personalization_pick(pid: str, body: PairPick):
    from . import blindpairs
    try:
        return blindpairs.pick(pid, body.pick)
    except KeyError:
        raise HTTPException(404, "no such comparison")
    except ValueError as e:
        raise HTTPException(400, str(e))


# ---- the memory studio (29 Nov, memory plan step 4: approaches 7 and 10) -------------------------------------------------
@app.get("/api/beliefs-history")
def beliefs_history(limit: int = 40):
    """Replaced wordings and scopes, forgotten ones (content gone), declined suggestions and what may be out of date."""
    from . import beliefs
    return {"history": beliefs.history(max(1, min(200, limit)))}


class BeliefNew(BaseModel):
    claim: str
    scope_kind: str = "always"
    scope: str = ""
    focus: str = ""


@app.post("/api/beliefs")
def belief_new(body: BeliefNew):
    """Something the person typed into the memory studio, kept in their words where they said it applies."""
    from . import beliefs
    if body.scope_kind not in beliefs.SCOPES:
        raise HTTPException(400, "scope is everything, an engagement, a client or a kind of work")
    got = beliefs.keep(body.claim, body.scope_kind, body.scope, body.focus, source="you told me")
    if got.get("error"):
        raise HTTPException(400, got["error"])
    return _belief_out(got["belief"], body.focus)


@app.post("/api/beliefs/{bid}/keep")
def belief_keep(bid: str):
    """"Still right": something marked as maybe out of date is used again."""
    from . import beliefs
    return _belief_out(_belief_call(beliefs.keep_anyway, bid))


class Retention(BaseModel):
    days: int


@app.post("/api/memory/retention")
def memory_retention(body: Retention):
    """How long a noticed suggestion waits for a yes: 30 or 90 days, or until answered (0)."""
    from . import beliefs
    try:
        return {"days": beliefs.set_retention(body.days)}
    except ValueError as e:
        raise HTTPException(400, str(e))


class VoiceNew(BaseModel):
    audience: str
    passages: list[str] = []


class VoiceApprove(BaseModel):
    rules: list[str] | None = None


class VoiceTry(BaseModel):
    text: str


@app.get("/api/voice")
def voice_list():
    from . import voice
    return {"voices": voice.listing()}


@app.post("/api/voice")
def voice_create(body: VoiceNew):
    """A draft voice for one audience from up to three passages the person wrote; used only once approved."""
    from . import voice
    try:
        v = voice.create(body.audience, [str(p)[:4000] for p in body.passages[:3]])
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"voice": {k: v[k] for k in ("id", "audience", "status", "header", "rules")}}


def _voice_call(fn, *a):
    try:
        return fn(*a)
    except KeyError:
        raise HTTPException(404, "no such voice")
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/voice/{vid}/approve")
def voice_approve(vid: str, body: VoiceApprove | None = None):
    from . import voice
    v = _voice_call(voice.approve, vid, (body.rules if body else None))
    return {"voice": {k: v[k] for k in ("id", "audience", "status", "header", "rules")}}


@app.post("/api/voice/{vid}/retire")
def voice_retire(vid: str):
    from . import voice
    _voice_call(voice.retire, vid)
    return {"ok": True}


@app.post("/api/voice/{vid}/compare")
def voice_compare(vid: str, body: VoiceTry):
    """Blind: the pasted paragraph rewritten with and without the voice, in a random order."""
    from . import voice
    busy = bool(agent.studio_busy(config.SEATS["orchestration"]["primary"]))
    return _voice_call(voice.compare, vid, body.text, None, busy)


class ProfileAnswers(BaseModel):
    answers: dict[str, str] = {}


@app.post("/api/profile")
def profile_save(body: ProfileAnswers):
    """"Get to know me": each answer kept in the person's own words, for everything."""
    from . import beliefs
    kept = beliefs.save_profile({str(k)[:20]: str(v)[:400] for k, v in list(body.answers.items())[:8]})
    return {"kept": [_belief_out(b)["belief"] for b in kept]}


class PlanStart(BaseModel):
    skip: list[str] = []
    # a choice is one value, or a short list (the Library pages and videos ticked on the card). 28 Nov: lists were refused
    # here (dict[str, str]), so a card with any Library page ticked could not start.
    options: dict[str, str | list[str]] = {}


def _card_option(v):
    return [str(x)[:80] for x in v[:12]] if isinstance(v, list) else str(v)[:40]


@app.get("/api/plans/{pid}")
def plan_get(pid: str):
    from . import plan
    p = plan.get(pid)
    if not p:
        raise HTTPException(404, "no such plan")
    return p


@app.post("/api/plans/{pid}/start")
def plan_start(pid: str, body: PlanStart):
    from . import plan
    try:
        return plan.start(pid, [str(k)[:40] for k in body.skip[:12]],
                          options={str(k)[:40]: _card_option(v) for k, v in list(body.options.items())[:14]})
    except KeyError:
        raise HTTPException(404, "no such plan")


class PlanVideos(BaseModel):
    options: dict[str, str | list[str]] = {}
    research: bool = True


@app.post("/api/plans/{pid}/videos")
def plan_videos(pid: str, body: PlanVideos):
    """(28 Nov) the card's YouTube offer follows its choices: the period and "Data packs" choice it shows now, and
    none while its research step is off."""
    from . import plan
    try:
        return plan.refresh_videos(pid, {str(k)[:40]: _card_option(v) for k, v in list(body.options.items())[:14]},
                                   bool(body.research))
    except KeyError:
        raise HTTPException(404, "no such plan")


@app.post("/api/plans/{pid}/dismiss")
def plan_dismiss(pid: str):
    from . import plan
    try:
        return plan.dismiss(pid)
    except KeyError:
        raise HTTPException(404, "no such plan")


@app.get("/api/approvals/{aid}/video")
def approved_video(aid: str):
    """Where an approved clip stands, for its card: working, ready (with its view), failed (with the reason)."""
    from . import media
    try:
        return media.video_state(aid)
    except KeyError:
        raise HTTPException(404, "no such video approval")


@app.get("/api/files")
def files_library():
    """Every file the person has uploaded, whichever engagement it was uploaded in (E16: files are not locked to one)."""
    from . import transcripts
    return {"files": transcripts.library()}


class RemoveFile(BaseModel):
    removed: bool = True


@app.post("/api/engagements/{eid}/files/{sid}/remove")
def file_remove(eid: str, sid: str, body: RemoveFile):
    """Take a file out of the person's library, or put it back (removed: false). The click on the page is the person's
    own decision; the engagement keeps the file so finished work still resolves its citations."""
    from . import transcripts
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    try:
        return transcripts.set_removed(eid, sid, body.removed)
    except KeyError:
        raise HTTPException(404, "no such file in this engagement")


class UseFiles(BaseModel):
    files: list[dict]


@app.post("/api/engagements/{eid}/files/use")
def files_use(eid: str, body: UseFiles):
    """Make files from the library present in this engagement (copies; the engagement they came from keeps them)."""
    from . import transcripts
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    mapping = {}
    for f in body.files[:60]:
        src, sid = str(f.get("engagement_id") or ""), str(f.get("id") or "").upper()
        u = next((x for x in transcripts.uploaded_sources(src) if x["id"] == sid), None) if store.get_engagement(src) else None
        if u:
            mapping.update({f"{src}:{k}": v for k, v in (transcripts.copy_uploads(src, [u], eid) if src != eid else {sid: sid}).items()})
    return {"engagement_id": eid, "source_ids": mapping}


@app.get("/api/busy")
def busy():
    """Everything in flight that a restart would end: tasks, plans, and approved media that is not a task. A rebuild
    waits until this is empty (25 Nov: a rebuild checked only the task list and ended a video the person had approved)."""
    from . import media
    tasks = [{"id": t["id"], "kind": t["kind"], "status": t["status"]} for t in store.list_tasks(limit=500) if t["status"] in ("queued", "running", "stopping")]
    from . import plan
    plans = [r["id"] for r in plan._db().execute("SELECT id FROM plans WHERE status = 'running'").fetchall()]
    vids = media.inflight()
    from . import studio                           # (28 Nov) a report's independent review runs after delivery
    reviews = studio.reviews_running()
    from . import skills                            # (29 Nov) a held-out test of new instructions runs in the background
    tests = [skills.eval_running()] if skills.eval_running() else []
    return {"busy": bool(tasks or plans or vids or reviews or tests), "tasks": tasks, "plans": plans, "media": vids,
            "reviews": reviews, "instruction_tests": tests}


@app.get("/api/approvals")
def approvals():
    return {"pending": control.pending()}


class Decision(BaseModel):
    approve: bool


@app.post("/api/approvals/{aid}")
def decide(aid: str, d: Decision):
    try:
        row, changed = control.decide(aid, d.approve, with_change=True)
    except KeyError:
        raise HTTPException(404, "no such approval")
    started = None
    if changed and row["status"] == "approved":      # only the click that changed pending -> approved launches (B8)
        import json
        args = json.loads(row["args_json"])                                # exactly the approved call
        if row["tool"] == "start_research_report":
            started = agent.launch_research(args)
        elif row["tool"] == "start_social_analysis":
            from . import social
            started = social.launch(args)
        elif row["tool"] == "retry_task":
            from . import lifecycle
            try:
                started = lifecycle.retry(args["task_id"], approved=True, attempt=args.get("attempt"))
            except (KeyError, ValueError) as e:
                started = {"error": str(e)}
        elif row["tool"] == "create_schedule":
            from . import schedule
            started = schedule.create(args["tool"], args["args"], args["every_minutes"])
        elif row["tool"] in agent.MODULE_FOR_TOOL and row["tool"].startswith("start_"):
            # a start_ tool only queues its task and returns at once, so the card gets the task id and shows the work
            # running (17 Nov: an approved HiC document started with no card to follow)
            started = agent.execute_tool(row["tool"], args)
        elif row["tool"] == "generate_video":
            # followed to its end: started, ready or failed is recorded, and a restart makes it again (media.recover)
            from . import media
            threading.Thread(target=media.run_approved, args=(row["id"], args, agent.execute_tool), daemon=True,
                             name=f"video-{row['id']}").start()
            started = {"running": row["tool"], "approval_id": row["id"]}
        elif row["tool"] in agent.MODULE_FOR_TOOL:
            threading.Thread(target=agent.execute_tool, args=(row["tool"], args), daemon=True).start()
            started = {"running": row["tool"]}
        elif row["tool"] == "apply_dream":       # an accepted dreaming proposal (harness WS-H12)
            from . import dreaming
            started = dreaming.apply(args)
        elif row["tool"] == "evaluate_skill":
            from . import skills, studio
            threading.Thread(target=skills.evaluate, args=(args["evaluate_skill"],
                             lambda eid, brief, f, s, led, system: studio.writer(eid, brief, f, s, led, system=system)), daemon=True).start()
            started = {"running": "evaluate_skill"}
    return {"approval": row, "started": started}


@app.get("/api/tasks/{tid}/posts.csv")
def task_posts_csv(tid: str):
    """Part 4 step 4: every post a social analysis read, with its sentiment and the themes that quote it, as CSV. Served
    from the run's own file, or rebuilt from the saved analysis for runs made before posts were exported."""
    from fastapi.responses import Response
    from . import social
    t = store.get_task(tid)
    if not t or t["kind"] != "social" or t["status"] != "done":
        raise HTTPException(404, "no finished social analysis for this task")
    eid = t["engagement_id"]
    for rel in (f"results/tasks/{tid}/posts.csv",):
        p = store.safe_path(eid, rel)
        if os.path.isfile(p):
            return FileResponse(p, media_type="text/csv", filename="reddit-posts.csv")
    try:
        result = social._load(eid, "results/social.json")
        sources = (social._load(eid, "results/social_sources.json").get("sources") or [])[:social.MAX_POSTS]
    except (FileNotFoundError, ValueError):
        raise HTTPException(404, "this analysis has no saved posts")
    body = social.posts_csv(sources, result.get("post_labels") or {}, result.get("themes") or [])
    return Response(body, media_type="text/csv", headers={"Content-Disposition": 'attachment; filename="reddit-posts.csv"'})


# ---- the Sources panel and the passage behind a citation (plan Part 6 N1, C1, C2) -------------------------------
@app.get("/api/engagements/{eid}/sources")
def engagement_sources(eid: str):
    """Every source with its origin (upload, pack, named, reused, web, library), whether it is in the second brain, and
    its guide (summary, key topics, suggested questions), which is made on add with no button."""
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    from . import secondbrain
    return {"sources": secondbrain.overview(eid), "coverage": secondbrain.coverage(eid)}


@app.post("/api/engagements/{eid}/sources/{sid}/guide")
def engagement_source_guide(eid: str, sid: str):
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    from . import secondbrain
    try:
        return secondbrain.guide(eid, sid.upper(), force=True)
    except ValueError as e:
        raise HTTPException(404, str(e))


@app.get("/api/engagements/{eid}/passage")
def engagement_passage(eid: str, pointer: str = "", source: str = ""):
    """C1: a citation chip opens the exact passage. pointer: a manifest pointer from this engagement's sources;
    source: a source id (its details and the verified quotes taken from it, each with its pointer)."""
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    if not pointer and not source:
        raise HTTPException(400, "pointer or source required")
    from . import hic, secondbrain
    try:
        return secondbrain.passage(eid, pointer=pointer.strip(), source_id=source.strip().upper())
    except ValueError as e:
        raise HTTPException(404, str(e))
    except hic.HicUnavailable as e:
        raise HTTPException(503, str(e))


# ---- reading while work runs (QA 25 Nov, E1): the whole source, where a subject is mentioned, and a question ----------
class Ask(BaseModel):
    question: str
    source_ids: list[str] = []
    subject: str = ""


_JOINING = set("the of and to a in is that for it as with was on are by this be at from or an have not they their has but were which who when than".split())


def _sentence(x):
    """True for a sentence a person wrote, False for a run of menu words and headings."""
    words = re.findall(r"[A-Za-z']+", x.lower())
    return len(words) >= 6 and sum(1 for w in words if w in _JOINING) / len(words) >= 0.2 and "skip to" not in x.lower()


def _held_rows(eid):
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    return store.evidence_for(eid)


@app.get("/api/engagements/{eid}/reading")
def engagement_reading(eid: str, source: str):
    """One source in full, as held: readable the moment a running task has read it."""
    rows = [r for r in _held_rows(eid) if str(r["source_id"]).upper() == source.strip().upper()]
    if not rows:
        raise HTTPException(404, "this engagement holds no source with that number")
    r = rows[-1]
    from . import secondbrain
    meta = next((s for s in secondbrain.all_sources(eid) if s["id"] == r["source_id"]), {})
    return {"source_id": r["source_id"], "title": r["title"], "url": r["url"] or "", "publisher": meta.get("publisher") or "",
            "date": str(meta.get("date") or "")[:10], "text": str(r["text"] or "")[:120000], "chars": len(r["text"] or "")}


@app.get("/api/engagements/{eid}/mentions")
def engagement_mentions(eid: str, subject: str):
    """Where the held sources mention a subject: each source with up to three of its sentences that name it."""
    sub = " ".join(subject.lower().split())
    if len(sub) < 3:
        raise HTTPException(400, "subject required")
    out = []
    for r in _held_rows(eid):
        text = str(r["text"] or "")
        if sub not in " ".join(text.lower().split()):
            continue
        hits = [" ".join(x.split()) for x in re.split(r"(?<=[.!?])\s+|\n+", text)
                if sub in " ".join(x.lower().split()) and 30 <= len(x) <= 420 and _sentence(x)]
        if not hits:
            continue
        out.append({"source_id": r["source_id"], "title": r["title"], "url": r["url"] or "", "sentences": hits[:3], "count": len(hits)})
    out.sort(key=lambda x: -x["count"])
    return {"subject": subject, "sources": out[:40]}


@app.post("/api/engagements/{eid}/ask")
def engagement_ask(eid: str, a: Ask):
    """A question about the open source, subject or theme. Running work is never stopped: the answer takes the next
    turn on the card, or runs on the processor."""
    _held_rows(eid)
    q = " ".join(a.question.split())[:600]
    if len(q) < 3:
        raise HTTPException(400, "question required")
    from . import answers, providers
    try:
        got = answers.ask(eid, q, [s for s in a.source_ids if s][:12], a.subject.strip()[:120])
    except (providers.ProviderError, ValueError) as e:
        raise HTTPException(503, f"The question could not be answered just now: {str(e)[:200]}")
    if not got:
        return {"reply": "Nothing is held on that yet.", "points": 0, "sources": []}
    return got


# ---- engagement files (images, videos, decks, prototypes) --------------------------------------
@app.get("/api/engagements/{eid}/files/{rel:path}")
def engagement_file(eid: str, rel: str):
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    try:
        p = store.safe_path(eid, rel)
    except PermissionError:
        raise HTTPException(403, "outside the engagement workspace")
    if not os.path.isfile(p):
        raise HTTPException(404, "no such file")
    headers = {"Cache-Control": "no-store"}
    if p.endswith(".html"):
        try:
            from .prototype import PROTOTYPE_CSP
        except ImportError:
            PROTOTYPE_CSP = "default-src 'none'; style-src 'unsafe-inline'; img-src data:"
        headers["Content-Security-Policy"] = PROTOTYPE_CSP
    return FileResponse(p, headers=headers)


MEDIA_KINDS = {"images": (".png", ".jpg", ".jpeg", ".webp", ".gif"), "videos": (".mp4", ".webm", ".mov")}


@app.get("/api/engagements/{eid}/media")
def engagement_media(eid: str):
    """The images and videos the Media Producer saved for an engagement, newest first, with their view URLs."""
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    out = {}
    for kind, exts in MEDIA_KINDS.items():
        rel_dir = f"results/{kind}"
        d = store.safe_path(eid, rel_dir)
        items = []
        if os.path.isdir(d):
            for name in os.listdir(d):
                p = os.path.join(d, name)
                if not name.lower().endswith(exts) or not os.path.isfile(p) or os.path.getsize(p) == 0:
                    continue
                rel = f"{rel_dir}/{name}"
                st = os.stat(p)
                items.append({"name": name, "path": rel, "view": f"/api/engagements/{eid}/files/{rel}",
                              "bytes": st.st_size, "modified": st.st_mtime})
        out[kind] = sorted(items, key=lambda i: -i["modified"])
    return {"engagement_id": eid, **out}


@app.get("/api/tasks/{tid}/prototype")
def task_prototype(tid: str):
    """The prototype document itself, only ever loaded by the sandboxed iframe in /view."""
    from . import prototype
    t = store.get_task(tid)
    if not t or t["status"] != "done" or t["kind"] != "prototype":
        raise HTTPException(404, "no finished prototype for this task")
    path = prototype.html_path_for_task(tid)
    with open(path, encoding="utf-8") as fh:
        doc = fh.read()
    try:                                       # Part 8: the brand faces, embedded at serve time (never in the model's file)
        import json as _json
        from . import deck
        with open(os.path.join(os.path.dirname(path), "prototype.json"), encoding="utf-8") as fh:
            brand = _json.load(fh).get("brand") or "nxt"
        faces = deck.brand_kit(brand)["fonts_css"]
    except (OSError, ValueError):
        faces = ""
    if faces:
        style = f"<style>{faces}</style>"
        m = re.search(r"(?i)<head[^>]*>", doc)
        doc = doc[:m.end()] + style + doc[m.end():] if m else style + doc
    return HTMLResponse(doc, headers=dict(prototype.PROTOTYPE_HEADERS))


def _artifact_doc(tid):
    from . import artifacts
    t = store.get_task(tid)
    if not t or t["status"] != "done" or t["kind"] != "artifact":
        raise HTTPException(404, "no finished artifact for this task")
    with open(artifacts.html_path_for_task(tid), encoding="utf-8") as fh:
        return t, fh.read()


@app.get("/api/tasks/{tid}/artifact")
def task_artifact(tid: str):
    """HiC's artifact itself, only ever loaded by the sandboxed iframe in /view, with the brand faces embedded."""
    from . import artifacts, exporter
    t, doc = _artifact_doc(tid)
    # HiC links Google Fonts; the sandbox's policy refuses them (a console error per page) and the faces are embedded
    # here, so the links are dropped rather than left to fail
    doc = exporter.with_faces(doc, t["brief"].get("brand") or "nxt")
    return HTMLResponse(doc, headers=dict(artifacts.ARTIFACT_HEADERS))


@app.get("/api/tasks/{tid}/artifact/download")
def task_artifact_download(tid: str):
    from . import artifacts
    t, doc = _artifact_doc(tid)
    name = re.sub(r"[^A-Za-z0-9 _-]+", "", f"{artifacts.label(t['brief'].get('kind', ''))} {t['id']}").strip().replace(" ", "_")
    return HTMLResponse(doc, headers={"Content-Disposition": f'attachment; filename="{name or "artifact"}.html"',
                                      **artifacts.ARTIFACT_HEADERS})


class NewEngagement(BaseModel):
    title: str
    objective: str
    test: bool = False          # made by an automated check: kept, but hidden from the person's list (C6)


@app.post("/api/engagements")
def create_engagement(e: NewEngagement):
    if not e.title.strip() or not e.objective.strip():
        raise HTTPException(400, "title and objective are required")
    return {"id": store.create_engagement(e.title.strip(), e.objective.strip(), hidden=e.test)}


class NewHome(BaseModel):
    source_ids: list[str]
    title: str = ""


@app.post("/api/engagements/{eid}/uploads/new-engagement")
def uploads_to_new_engagement(eid: str, n: NewHome):
    """C4: files dropped into an engagement that is about something else get an engagement of their own. The files are
    copied (the first engagement keeps them, so nothing built from them breaks) and the new engagement is returned with
    the new source ids, so the conversation's attachment list can point at them."""
    from . import secondbrain, transcripts
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    ups = {u["id"]: u for u in transcripts.uploaded_sources(eid)}
    picked = [ups[s] for s in dict.fromkeys(str(x).strip().upper() for x in n.source_ids) if s in ups]
    if not picked:
        raise HTTPException(400, "none of those files are uploads of this engagement")
    title = (n.title or "").strip() or re.sub(r"[_-]+", " ", re.sub(r"\.[A-Za-z0-9]+$", "", picked[0]["title"])).strip()[:80]
    names = ", ".join(u["title"] for u in picked)
    new = store.create_engagement(title or "Uploaded files", f"Find what matters in the uploaded files: {names}"[:500])
    mapping = {}
    for u in picked:
        sid = transcripts.add_text_source(new, u["title"], u["text"], u.get("kind") or "document", origin=u.get("origin") or "upload")
        mapping[u["id"]] = sid
        secondbrain.archive_upload_later(new, sid)
    store.event("uploads_rehomed", {"from": eid, "files": len(mapping)}, new)
    return {"engagement_id": new, "title": title, "source_ids": mapping}


AUDIO = (".mp3", ".m4a", ".wav", ".webm", ".mp4", ".mpeg", ".mpga", ".ogg")


@app.post("/api/engagements/{eid}/uploads")
async def upload(eid: str, file: UploadFile = File(...), title: str = Form(""), conversation: str = Form("")):
    """A transcript, a document as text, or an audio recording (transcribed). Uploads are sources: data,
    quoted and cited, never instructions."""
    from . import providers, secondbrain, transcripts
    if not store.get_engagement(eid):
        raise HTTPException(404, "no such engagement")
    name = (file.filename or "upload").lower()
    from . import videotranscript
    big_audio = name.endswith(AUDIO) and (file.size or 0) > 25 * 1024 * 1024
    if name.endswith(videotranscript.VIDEO_EXT + videotranscript.AUDIO_EXT) and (big_audio or not name.endswith(AUDIO) or name.endswith(videotranscript.VIDEO_EXT)):
        # 22 Nov (owner): uploaded videos are transcribed by Whisper large-v3 here, kept in the second brain and
        # downloadable. The file is streamed to disk (videos run to gigabytes) and a task does the work.
        if not videotranscript.model_ready():
            raise HTTPException(503, "the Whisper large-v3 weights are not on this machine yet")
        folder = store.safe_path(eid, "uploads/videos")
        os.makedirs(folder, exist_ok=True)
        safe = re.sub(r"[^A-Za-z0-9._-]", "_", os.path.basename(file.filename or "video"))[:120]
        dest = os.path.join(folder, f"{int(time.time())}-{safe}")
        size = 0
        with open(dest, "wb") as fh:
            while True:
                block = await file.read(1 << 20)
                if not block:
                    break
                size += len(block)
                if size > videotranscript.MAX_BYTES:
                    fh.close()
                    os.remove(dest)
                    raise HTTPException(413, "files over 4 GB cannot be transcribed here")
                fh.write(block)
        # a file that did not arrive whole is refused now, with the reason (25 Nov: a 54 MB part of a 900 MB recording
        # failed half a minute later with "Invalid data found when processing input")
        wrong = videotranscript.container_problem(dest)
        if wrong:
            os.remove(dest)
            raise HTTPException(422, wrong)
        title_ = (title or os.path.splitext(os.path.basename(file.filename or "video"))[0])[:180]
        tid, _ = videotranscript.start(eid, {"upload_path": dest, "title": title_, "brand": "nxt"})
        # the transcript belongs to the conversation the file was attached in: its card is drawn there and the
        # assistant knows this work is that conversation's (QA 25 Nov, E15)
        store.link_task(str(conversation or "")[:80], tid)
        return {"task_id": tid, "kind": "video_transcript", "transcribing": True, "bytes": size, "title": title_,
                "message": "uploaded; Whisper large-v3 is transcribing it on this machine"}
    data = await file.read()
    if name.endswith(AUDIO):
        if len(data) > 25 * 1024 * 1024:
            raise HTTPException(413, "audio over 25 MB; split the recording")
        try:
            out = transcripts.transcribe_audio(eid, file.filename, data, providers.Ledger(limit_usd=2.0))
        except Exception as ex:
            raise HTTPException(502, f"transcription failed: {str(ex)[:200]}")
        if isinstance(out, dict) and out.get("source_id"):
            secondbrain.archive_upload_later(eid, out["source_id"])
        return out
    if name.endswith((".txt", ".md", ".vtt", ".srt", ".csv")):
        text = data.decode("utf-8", errors="replace")
        sid = transcripts.add_text_source(eid, title or file.filename, text, "transcript" if name.endswith((".vtt", ".srt")) else "document")
        secondbrain.archive_upload_later(eid, sid)          # into the second brain (plan Part 2)
        return {"source_id": sid, "chars": len(text)}
    from . import hic
    if name.endswith(hic.DOC_EXT):
        # PDF (scanned ones too), Word, PowerPoint, Excel and images, read on this machine (localhic: the local vision
        # model for pictures and scans, python-docx, python-pptx and openpyxl for Office files)
        try:
            got = hic.parse_upload(file.filename, data, file.content_type or "")
        except hic.HicUnavailable as ex:
            raise HTTPException(503, f"{ex}. Text, subtitle, CSV and audio files still work.")
        except ValueError as ex:
            raise HTTPException(422, f"nothing readable in {file.filename}: {str(ex)[:160]}")
        sid = transcripts.add_text_source(eid, title or file.filename, got["text"], "document")
        secondbrain.archive_upload_later(eid, sid)          # into the second brain (plan Part 2)
        return {"source_id": sid, "chars": len(got["text"]), "read_by": "this machine", "method": got["method"]}
    raise HTTPException(415, "send a document (.pdf .docx .pptx .xlsx), an image, a text file (.txt .md .vtt .srt .csv) "
                             "or audio (.mp3 .m4a .wav .webm .mp4 .ogg)")


class Feedback(BaseModel):
    verdict: str
    text: str = ""


@app.post("/api/tasks/{tid}/repair")
def task_repair(tid: str):
    """(29 Nov) "Fix these points": the same repair the idle pass makes, now (figurefix.py). No model call."""
    from . import figurefix
    got = figurefix.repair_task(tid, by="person")
    if got.get("error"):
        raise HTTPException(400, got["error"])
    return got


@app.post("/api/tasks/{tid}/repair/undo")
def task_repair_undo(tid: str):
    from . import figurefix
    got = figurefix.undo(tid)
    if got.get("error"):
        raise HTTPException(400, got["error"])
    return got


@app.get("/api/lessons")
def lessons_list():
    """(29 Nov) What the writer learns from the repairs of its own work, with each lesson's measured effect."""
    from . import lessons
    return {"lessons": lessons.view(), "needed": lessons.MIN_REPORTS}


@app.post("/api/lessons/{rule}/{kind}/{action}")
def lessons_switch(rule: str, kind: str, action: str):
    from . import lessons
    if action not in ("on", "off"):
        raise HTTPException(400, "on or off")
    return lessons.set_on(rule, kind, action == "on")


@app.post("/api/tasks/{tid}/feedback")
def task_feedback(tid: str, f: Feedback):
    """The owner's verdict on finished work (uplift plan WS-1 step 3): accept, or reject with what is wrong. A rejection
    and the task's scorecard are a labelled failure case for the improvement loop (improve.py)."""
    t = store.get_task(tid)
    if not t:
        raise HTTPException(404, "no such task")
    verdict = f.verdict.strip().lower()
    if verdict not in ("accept", "reject"):
        raise HTTPException(400, "verdict is accept or reject")
    store.event("task_feedback", {"verdict": verdict, "text": f.text.strip()[:2000], "kind": t["kind"]}, t["engagement_id"], tid)
    memory.episode(t, verdict=verdict, verdict_text=f.text.strip())          # WS-5 step 3: the verdict joins its line
    return {"recorded": True, "verdict": verdict}


@app.post("/api/tasks/{tid}/score")
def task_score(tid: str):
    """Score a finished task again with today's checks (uplift plan WS-1)."""
    from . import scorecard
    t = store.get_task(tid)
    if not t or t["status"] != "done":
        raise HTTPException(404, "no finished task with that id")
    return scorecard.run(tid) or {}


@app.post("/api/improve/run")
def improve_run():
    """One pass of the improvement loop now (it also runs by itself every ten scored tasks)."""
    from . import improve
    return improve.run()


@app.get("/api/tasks/{tid}/telemetry")
def task_telemetry(tid: str):
    """How the local models served one task (plan WS-2 step 1): calls, loads, prompt tokens sent and evaluated."""
    from . import providers
    if not store.get_task(tid):
        raise HTTPException(404, "no such task")
    return providers.cache_report(tid)


@app.api_route("/api/tasks/{tid}/video", methods=["GET", "HEAD"])
def task_video(tid: str):
    """The video overview of an audio overview: its voices over the engagement's slides, as one MP4 (narrated.py)."""
    from . import narrated
    t = store.get_task(tid)
    if not t:
        raise HTTPException(404, "no such task")
    try:
        path = narrated.path_of(t)
    except narrated.NotReady as ex:
        raise HTTPException(409, str(ex))
    # served as a file a player can stream: inline, with byte ranges (a browser's video player asks for parts of the
    # file and showed nothing when every answer was the whole file as a download, 22 Nov)
    return FileResponse(path, media_type="video/mp4", filename="video-overview.mp4", content_disposition_type="inline",
                        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.get("/api/tasks/{tid}/export/{fmt}")
def task_export(tid: str, fmt: str):
    """Any finished artifact as pictures (png, or a zip of 16:9 pages), a PDF or 16:9 PowerPoint slides (pptx)."""
    from urllib.parse import quote
    from . import exporter
    t = store.get_task(tid)
    if not t:
        raise HTTPException(404, "no such task")
    try:
        data, name, media = exporter.make(t, fmt)
    except exporter.ExportError as ex:
        raise HTTPException(409 if t.get("status") != "done" else 422, str(ex))
    ascii_name = re.sub(r"[^A-Za-z0-9._-]+", "-", name) or f"export.{fmt}"
    return Response(data, media_type=media, headers={
        "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(name)}",
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"})


@app.get("/api/tasks/{tid}/download")
def task_download(tid: str):
    """The editable PowerPoint of a deck task."""
    t = store.get_task(tid)
    if not t or t["status"] != "done" or t["kind"] != "deck":
        raise HTTPException(404, "no finished deck for this task")
    per_task = os.path.join(os.path.dirname(t["result_path"] or ""), "deck.pptx")
    p = per_task if t["result_path"] and os.path.isfile(per_task) else store.safe_path(t["engagement_id"], "results/deck.pptx")
    return FileResponse(p, filename=_deck_filename(t),
                        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation")


@app.post("/api/tasks/{tid}/audio")
def task_audio(tid: str):
    """Render the voices of a finished audio overview script (plan Part 6, S1): a pending approval with the price on
    the first press; the render itself once the person has approved that exact call."""
    from . import audio
    out = audio.request_voices(tid, by_person=True)       # the card's own button: the person is asking
    if out.get("error") and not out.get("task_id"):
        raise HTTPException(409, out["error"])
    return out


@app.post("/api/tasks/{tid}/stop")
def task_stop(tid: str):
    """Stop a running task (enhancement plan B4). The answer is the server's: 'stopping' at once, then 'stopped' once
    the step in flight returns. 409 when the work has already ended."""
    from . import lifecycle
    try:
        return lifecycle.stop(tid)
    except KeyError:
        raise HTTPException(404, "no such task")
    except ValueError as e:
        raise HTTPException(409, str(e))


@app.post("/api/tasks/{tid}/retry")
def task_retry(tid: str):
    """Try a failed or stopped task again with the same brief and budget (B4). Returns the new task id, or a pending
    approval when the budget is above the threshold."""
    from . import lifecycle
    try:
        out = lifecycle.retry(tid)
    except KeyError:
        raise HTTPException(404, "no such task")
    except ValueError as e:
        raise HTTPException(409, str(e))
    if "approval_row" in out:
        out["approval_row"] = dict(out["approval_row"])
    return out


class Rebrand(BaseModel):
    brand: str


@app.post("/api/tasks/{tid}/rebrand")
def task_rebrand(tid: str, body: Rebrand):
    """Re-render a finished deck in another brand (plan Part 7, BR3): the same slides, words, images and sources, no
    model call and no cost. Returns the updated task."""
    from . import deck
    if body.brand not in deck.BRANDS:
        raise HTTPException(400, f"brand must be one of: {', '.join(sorted(deck.BRANDS))}")
    try:
        return deck.rebrand(tid, body.brand)
    except ValueError as e:
        raise HTTPException(409, str(e))


class PictureAsk(BaseModel):
    prompt: str = ""
    world: str = ""            # (2 Dec) a picture style for this one picture (worlds.py); "" keeps the deliverable's


@app.get("/api/pictures/styles")
def picture_styles():
    """The picture styles a person may pick (2 Dec), the default first."""
    from . import worlds
    return {"styles": worlds.listing(), "default": worlds.DEFAULT}


# ---- the Look picker: any page theme with any picture style, previewed before the work starts (2 Dec) -------------
# Owner, 2 Dec: "I want to be able to hand select (and give the user the ability to hand select) any image style with any
# theme! And have a preview so they see what that looks like prior to committing". The plan card's Look row opens the
# picker; the preview is ia_next/themepreview.py's page, framed, with the person's brand, theme and picture style.
_LOOK_PICTURES = ("design_previews", "themes_proof", "worlds_proof")      # drawn on this machine, newest kind first
_LOOK_LOCK = threading.Lock()


@app.get("/design/")
def design_page():
    from . import themepreview
    return HTMLResponse(themepreview.page(), headers={"Cache-Control": "no-cache"})


@app.get("/design/real")
def design_real(kind: str, brand: str = "nxt", theme: str = "", world: str = "", look: str = "", sample: str = ""):
    """A deliverable as itself (3 Dec, owner: "Editing the style of a journeymap should be done on the deliverable not the
    pptx form of that deliverable!"): drawn by its own renderer from the sample engagement in the theme, picture style and
    look (lookpreview). edit=1 and sel= in the address switch on click-to-change, as on the specimen page."""
    from . import lookpreview
    try:
        lk = json.loads(look) if look else {}
    except ValueError:
        lk = {}
    lk = lk if isinstance(lk, dict) else {}
    picked = dict(x.split(":", 1) for x in sample.split(",") if ":" in x)
    page = lookpreview.render(kind, brand, theme, world, lk, picked)
    if not page:
        raise HTTPException(404, "that deliverable is shown by its specimen")
    return HTMLResponse(lookpreview.dress(page, lookpreview.fitted_note(brand, theme, lk)), headers={"Cache-Control": "no-cache"})


@app.get("/design/kits/{slug}.css")
def design_kit(slug: str):
    from . import materials
    css = materials.kit(slug)
    if not css:
        raise HTTPException(404, "no kit for that theme")
    return Response(css, media_type="text/css", headers={"Cache-Control": "no-cache"})


@app.get("/design/hallmark/{slug}.jpg")
def design_hallmark(slug: str):
    from . import materials
    path = os.path.join(materials.HERE, "pictures", materials.clean(slug) + ".jpg")
    if not materials.clean(slug) or not os.path.isfile(path):
        raise HTTPException(404, "no picture for that theme")
    return FileResponse(path, headers={"Cache-Control": "max-age=86400"})


@app.get("/design/pictures/{name}")
def design_picture(name: str):
    if not re.fullmatch(r"[a-z0-9_-]+\.png", name or ""):
        raise HTTPException(404, "no such picture")
    for d in _LOOK_PICTURES:
        path = os.path.join(config.DATA_DIR, d, name)
        if os.path.isfile(path):
            return FileResponse(path, media_type="image/png", headers={"Cache-Control": "max-age=3600"})
    raise HTTPException(404, "not drawn yet")


@app.get("/api/design/looks")
def design_looks():
    """The page themes and picture styles a person may combine, with the defaults (the brand's own page, the line
    illustration). The theme list carries what the picker shows for each: its genre, posture and paper."""
    from . import lookpreview, materials, worlds
    themes = [{"id": materials.BRAND, "label": "Brand standard", "genre": "brand", "material": "the brand's own pages"}]
    themes += [{k: t[k] for k in ("id", "label", "genre", "posture", "band", "material")} for t in materials.listing()]
    styles = [w for w in worlds.listing()] + [{"id": worlds.HALLMARK, "label": "The theme's own", "family": "theme",
                                                 "lineage": "the picture Hallmark directs for the theme, drawn as an illustration"}]
    from . import brands
    every = brands.ids() + [brands.PURE]            # (3 Dec) brands as data: drafts too, so a new brand can be previewed
    return {"themes": themes, "pictures": styles, "default_theme": materials.BRAND, "default_pictures": worlds.DEFAULT,
            "swatches": {b: materials.swatches(b) for b in every}, "defaults": materials.defaults(),
            "ink_swatches": {b: materials.ink_swatches(b) for b in every}, "brands": brands.listing(),
            "deliverables": [dict(d, real=bool(lookpreview.form(d["id"])), slots=lookpreview.SLOTS.get(lookpreview.form(d["id"]), ""))
                             for d in materials.deliverables()], "tool_kind": materials.TOOL_KIND}


# ---- brands as data (3 Dec, owner: "a loader for new branding to load into the system later") ----------------------
class BrandIn(BaseModel):
    core: dict = {}
    id: str = ""


class BrandLive(BaseModel):
    live: bool = True


@app.get("/api/brands")
def brands_list():
    """Every brand: the shipped three and any added in the Looks gallery, drafts marked, with what a tile shows."""
    from . import brands
    return {"brands": brands.listing(), "live": brands.ids(live=True)}


@app.post("/api/brands/extract")
async def brands_extract(file: UploadFile = File(...)):
    """A proposed brand read from a PowerPoint template, a PDF brand guide, a picture or an SVG logo, with no model.
    Nothing is kept: the person confirms the fields and saves."""
    from . import brands
    data = await file.read()
    if len(data) > 60 * 1024 * 1024:
        raise HTTPException(413, "That file is over 60 MB.")
    try:
        return brands.extract(file.filename or "", data)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:                         # a damaged file: say so plainly
        raise HTTPException(400, f"That file could not be read as a brand source ({type(e).__name__}).")


@app.post("/api/brands")
def brands_save(body: BrandIn):
    """Keep a brand as a draft (or change an added one): its faces are fetched and it can be previewed at once."""
    from . import brands
    try:
        p = brands.save(body.core or {}, body.id)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"brand": next(x for x in brands.listing() if x["id"] == p["id"]), "brands": brands.listing()}


@app.put("/api/brands/{bid}")
def brands_live(bid: str, body: BrandLive):
    """Make an added brand live (offered wherever a brand is chosen) or take it back to a draft."""
    from . import brands
    try:
        brands.set_live(bid, body.live)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"brands": brands.listing()}


@app.delete("/api/brands/{bid}")
def brands_remove(bid: str):
    from . import brands
    try:
        brands.remove(bid)
    except ValueError as e:
        raise HTTPException(400, str(e))
    return {"brands": brands.listing()}


@app.get("/api/design/css")
def design_css(theme: str = "", brand: str = "nxt", paper: str = "", panel: str = "", type: str = "", fit: str = "stretch",
               look: str = ""):
    """The declarations for a theme (or the brand's own pages) in the person's look, for the preview: the colour
    variables, the type rules (materials.look_rules, scoped to the specimens), and each colour as used, since a colour
    that would not read is moved until it does and the picker says so. `look` is the whole look as JSON (3 Dec, the
    click-to-change preview); paper, panel and type remain for the older links."""
    from . import deck, materials
    b, t = deck.brand_id(brand), materials.clean(theme)
    try:
        sent = json.loads(look) if look else {}
    except ValueError:
        sent = {}
    lk = materials.clean_look((sent if isinstance(sent, dict) else {}) | {k: v for k, v in (("paper", paper), ("panel", panel), ("type", type)) if v})
    css = materials.css(t, b, stretch=fit != "strict", look=lk) if t else materials.brand_css(b, lk)
    used = dict(x.split(":", 1) for x in css.strip(";").split(";") if x.startswith("--color-"))
    pp = used.get("--color-paper", "")
    head = materials.readable(lk["head"], pp or "#FFFFFF", 4.5) if lk.get("head") else ""
    return {"css": css, "rules": materials.look_rules(lk, pp, scope=".stage", heads="h1,h2,h3,.d"),
            "paper": pp, "panel": used.get("--color-paper-2", ""), "ink": used.get("--color-ink", ""), "head": head,
            "accent": used.get("--color-accent", "")}


class LookDefault(BaseModel):
    kind: str
    theme: str = ""
    pictures: str = ""
    look: dict = {}


@app.put("/api/design/defaults")
def design_set_default(body: LookDefault):
    """Keep the look a deliverable starts with (kind "*": every deliverable), or clear it with no theme and no pictures.
    Owner, 2 Dec: "the ability to set default themes for each deliverable separately"."""
    from . import materials
    try:
        return {"defaults": materials.set_default(body.kind, body.theme, body.pictures, body.look)}
    except ValueError as e:
        raise HTTPException(400, str(e))


class LookSample(BaseModel):
    brand: str = "nxt"
    theme: str = ""
    pictures: str = ""
    subject: str = "cover"
    look: dict = {}


@app.post("/api/design/sample")
def design_sample(body: LookSample):
    """One picture drawn in the chosen style, in the chosen theme's colours and brand, for the preview (about 45 s on
    the local picture engine; drawn once per combination and slot, and kept). {"name"} of the picture, "" for No picture."""
    from . import deck, deckstudio, materials, themepreview, worlds
    brand, theme = deck.brand_id(body.brand), materials.clean(body.theme)
    style = worlds.clean(body.pictures) or worlds.DEFAULT
    subject = body.subject if body.subject in themepreview.SUBJECTS else "cover"   # each matches its own slide
    look = materials.clean_look(body.look)
    if style == worlds.NONE:
        return {"name": ""}
    key = hashlib.sha256(f"{brand}|{theme}|{style}|{subject}|{json.dumps(look, sort_keys=True)}|v2".encode()).hexdigest()[:16]
    name = f"look_{key}.png"
    out = os.path.join(config.DATA_DIR, "design_previews", name)
    if os.path.isfile(out):
        return {"name": name}
    with _LOOK_LOCK:                                 # one preview picture at a time on the engine
        if not os.path.isfile(out):
            os.makedirs(os.path.dirname(out), exist_ok=True)
            with materials.use(theme or materials.BRAND, look), worlds.use(style), deck.use_brand(brand):
                what = themepreview.SUBJECTS[subject][1]
                ask = deckstudio.picture_request(what)
                from . import providers
                png, _ = deckstudio.draw_picture(ask, "1024x1024", providers.Ledger(5.0), seed=20261202, tries=1,
                                                 empty=worlds.current()["people"] == "none" or not deckstudio.names_a_person(what))
            with open(out + ".part", "wb") as fh:
                fh.write(png)
            os.replace(out + ".part", out)
    return {"name": name}


@app.get("/api/tasks/{tid}/pictures")
def task_pictures(tid: str):
    """The generated pictures of a finished deck, each with the request it was made from (1 Dec)."""
    from . import deckstudio
    t = store.get_task(tid)
    if t and t["status"] == "done" and t["kind"] in ("journey_map", "diagram"):      # (2 Dec) the same panel for these
        from . import illustrated, journeyart
        folder = os.path.dirname(t.get("result_path") or "")
        rows = journeyart.pictures(t) if t["kind"] == "journey_map" else illustrated.pictures(folder)
        base = f"/api/engagements/{t['engagement_id']}/files/results/tasks/{tid}/" + ("deck_art/" if t["kind"] == "journey_map" else "")
        return {"pictures": [dict(r, url=(base + r["file"]) if r["file"] else "") for r in rows]}
    if not t or t["kind"] != "deck" or t["status"] != "done":
        raise HTTPException(404, "no finished deck for this task")
    rows = deckstudio.deck_pictures(t["engagement_id"], tid)
    base = f"/api/engagements/{t['engagement_id']}/files/results/decks/{tid}/"
    return {"pictures": [dict(r, url=(base + r["file"]) if r["file"] else "") for r in rows]}


@app.post("/api/tasks/{tid}/pictures/{n}")
def task_picture_again(tid: str, n: int, body: PictureAsk):
    """Make one picture of a finished deliverable again, from its own request or an edited one, in the deliverable's
    picture style or the one asked for. Only that picture changes."""
    from . import worlds
    t = store.get_task(tid)
    with worlds.use(worlds.clean(body.world) or worlds.of((t or {}).get("brief"), tid, (t or {}).get("engagement_id") or "")):
        return _task_picture_again(tid, n, body)


def _task_picture_again(tid, n, body):
    from . import deckstudio
    t = store.get_task(tid)
    if t and t["status"] == "done" and t["kind"] in ("journey_map", "diagram"):
        from . import illustrated, journeyart
        try:
            if t["kind"] == "journey_map":
                return journeyart.regenerate(t, n, body.prompt[:900])
            return illustrated.regenerate(os.path.dirname(t.get("result_path") or ""), n, body.prompt[:900])
        except ValueError as e:
            raise HTTPException(409, str(e))
        except Exception as e:
            raise HTTPException(503, f"the picture could not be made: {str(e)[:200]}")
    if not t or t["kind"] != "deck" or t["status"] != "done":
        raise HTTPException(404, "no finished deck for this task")
    try:
        return deckstudio.regenerate_picture(t["engagement_id"], tid, n, body.prompt[:900])
    except ValueError as e:
        raise HTTPException(409, str(e))
    except Exception as e:
        raise HTTPException(503, f"the picture could not be made: {str(e)[:200]}")


@app.post("/api/tasks/{tid}/pictures/{n}/undo")
def task_picture_back(tid: str, n: int):
    """Put back the picture a slide had before it was last made again (1 Dec)."""
    from . import deckstudio
    t = store.get_task(tid)
    if t and t["status"] == "done" and t["kind"] in ("journey_map", "diagram"):
        from . import illustrated, journeyart
        try:
            if t["kind"] == "journey_map":
                return journeyart.restore(t, n)
            return illustrated.restore(os.path.dirname(t.get("result_path") or ""), n)
        except ValueError as e:
            raise HTTPException(409, str(e))
    if not t or t["kind"] != "deck" or t["status"] != "done":
        raise HTTPException(404, "no finished deck for this task")
    try:
        return deckstudio.restore_picture(t["engagement_id"], tid, n)
    except ValueError as e:
        raise HTTPException(409, str(e))


def _deck_filename(t):
    """A download name from the deck's own title (16 Nov audit: every download was "deck.pptx", so decks overwrote
    each other in Downloads). Falls back to the task id."""
    import json
    import re
    title = ""
    try:
        meta = os.path.join(os.path.dirname(t["result_path"] or ""), "deck.json")
        title = json.load(open(meta, encoding="utf-8")).get("deck_title") or ""
    except (OSError, ValueError, TypeError):
        pass
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title).strip("-")[:70] or f"deck-{t['id'][-8:]}"
    return f"{slug}.pptx"


# ---- schedules ---------------------------------------------------------------------------------
class Label(BaseModel):
    label: str
    reason: str = ""


@app.post("/api/tasks/{tid}/label")
def label_task(tid: str, body: Label):
    """A person's thumbs up or down on a finished output (plan 6.5). It calibrates judges; it changes no prompt."""
    from . import labels
    try:
        return labels.add(tid, body.label, body.reason)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/calibration")
def calibration():
    from . import labels
    return labels.calibration()


@app.get("/api/spend")
def spend():
    """Spend by day and by model from every metered call (plan 6.7: a meter the person can read)."""
    import time as _t
    from . import providers
    c = store.conn()
    providers._spend_table(c)
    day0 = _t.time() - (_t.time() % 86400)
    week0 = day0 - 6 * 86400
    today = c.execute("SELECT COALESCE(SUM(usd),0) s, COUNT(*) n FROM spend WHERE ts >= ?", (day0,)).fetchone()
    week = c.execute("SELECT COALESCE(SUM(usd),0) s, COUNT(*) n FROM spend WHERE ts >= ?", (week0,)).fetchone()
    by_model = [dict(r) for r in c.execute("SELECT model, COUNT(*) calls, ROUND(SUM(usd),4) usd, ROUND(AVG(seconds),1) avg_seconds "
                                           "FROM spend WHERE ts >= ? GROUP BY model ORDER BY usd DESC", (week0,))]
    # prompt caching at work: of the input the models read today, how much came from the cache (17 Nov)
    cache = c.execute("SELECT COALESCE(SUM(input_tokens),0) fresh, COALESCE(SUM(cache_read_tokens),0) cached, "
                      "COALESCE(SUM(cache_write_tokens),0) written FROM spend WHERE ts >= ?", (day0,)).fetchone()
    total_in = cache["fresh"] + cache["cached"] + cache["written"]
    agent = c.execute("SELECT COALESCE(SUM(usd),0) s, COUNT(*) n FROM spend WHERE ts >= ? AND label LIKE 'agent%'", (day0,)).fetchone()
    return {"today_usd": round(today["s"], 4), "today_calls": today["n"], "week_usd": round(week["s"], 4), "week_calls": week["n"],
            "by_model_7d": by_model,
            "today_cache": {"input_tokens": total_in, "read_from_cache": cache["cached"], "written_to_cache": cache["written"],
                            "share_from_cache": round(cache["cached"] / total_in, 3) if total_in else 0.0},
            "today_agent_turns": {"usd": round(agent["s"], 4), "calls": agent["n"]},
            "note": "models without a published price are metered at a conservative placeholder"}


@app.get("/api/digest")
def digest():
    """Since you last looked (plan Phase 8, proactive): finished and failed work, what waits for you, spend."""
    from . import schedule
    c = store.conn()
    c.execute("CREATE TABLE IF NOT EXISTS prefs (k TEXT PRIMARY KEY, v TEXT)")
    r = c.execute("SELECT v FROM prefs WHERE k = 'digest_seen_event'").fetchone()
    seen = int(r["v"]) if r else 0
    ev = store.events_after(seen, limit=1000)
    done = [e["data"].get("summary") for e in ev if e["kind"] == "task_done"]
    failed = [e["data"].get("error") for e in ev if e["kind"] == "task_failed"]
    paused = [s for s in schedule.list_all() if s["status"] == "paused"]
    cands = sum(e["data"].get("count", 0) for e in ev if e["kind"] == "memory_candidates")
    attention = [e["data"] for e in ev if e["kind"] == "attention_item"][-10:]          # code fixes the loop asks for
    proposals = sum(1 for e in ev if e["kind"] == "skill_candidate")
    return {"since_event": seen, "last_event": ev[-1]["id"] if ev else seen,
            "finished": done[-10:], "failed": [f for f in failed if f][-10:], "pending_approvals": len(control.pending()),
            "paused_schedules": [{"id": s["id"], "tool": s["tool"], "error": s["last_error"]} for s in paused],
            "new_memory_candidates": cands, "spend": spend()["today_usd"],
            "needs_attention": [{"kind": a.get("kind"), "check": a.get("check"), "tasks": len(a.get("tasks") or []),
                                 "examples": (a.get("examples") or [])[:2]} for a in attention],
            "skill_proposals": proposals}


@app.post("/api/digest/seen")
def digest_seen():
    c = store.conn()
    c.execute("CREATE TABLE IF NOT EXISTS prefs (k TEXT PRIMARY KEY, v TEXT)")
    last = c.execute("SELECT COALESCE(MAX(id), 0) m FROM events").fetchone()["m"]
    c.execute("INSERT INTO prefs VALUES ('digest_seen_event', ?) ON CONFLICT(k) DO UPDATE SET v = excluded.v", (str(last),))
    return {"seen_through_event": last}


@app.get("/api/regression")
def regression_report():
    """Plan 7.6: per absorbed application, whether IA Next's real outputs pass that app's regression cases."""
    from . import regression
    return regression.run()


# ---- scheduled work (29 Nov 2026, plans/schedule-2026-11-29/SCHEDULE-PLAN.md) ---------------------------------------------
@app.get("/api/schedules")
def schedules():
    from . import schedule
    return {"schedules": [schedule.view(s) for s in schedule.list_all()], "settings": schedule.settings(),
            "kinds": [k for k in schedule.KINDS if k != "tool"]}


class ScheduleNew(BaseModel):
    kind: str
    rule: dict
    title: str = ""
    args: dict = {}
    asleep: bool = False
    engagement_id: str = ""
    tz: str = ""


@app.post("/api/schedules")
def schedule_new(body: ScheduleNew):
    """A schedule the person made on the panel: active at once (their own act)."""
    from . import schedule
    try:
        return {"schedule": schedule.make(body.kind, body.rule, body.title, body.args, body.asleep, body.engagement_id,
                                          body.tz or None, created_by="person")}
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/schedules/settings")
def schedule_settings():
    from . import schedule
    return schedule.settings()


@app.post("/api/schedules/settings")
def schedule_settings_set(changes: dict):
    from . import schedule
    try:
        return schedule.set_settings(changes)
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.get("/api/schedules/resources")
def schedule_resources():
    """What is using the computer now, read from every source this container can see, and whether a heavy scheduled
    run would start or wait (and why)."""
    from . import schedule
    return schedule.resources()


@app.get("/api/schedules/notices")
def schedule_notices(after: int = 0, unseen: int = 0):
    import datetime as _dt
    from . import schedparse, schedule
    st = schedule.settings()
    quiet = bool(st["quiet_notices_at_night"]) and schedparse.in_window(_dt.datetime.now(schedparse.zone(st["tz"])), st["sleep_start"], st["sleep_end"])
    return {"notices": schedule.notices(after, bool(unseen)), "quiet": quiet, "notify_browser": bool(st["notify_browser"])}


class NoticeSeen(BaseModel):
    ids: list[int] = []


@app.post("/api/schedules/notices/seen")
def schedule_notices_seen(body: NoticeSeen):
    from . import schedule
    return schedule.mark_seen(body.ids[:200])


@app.get("/api/schedules/awake")
def schedule_awake():
    """For the host keep-awake helper (scripts/keep_awake_for_schedules.ps1): keep the computer awake now?"""
    from . import schedule
    st = schedule.settings()
    return {"awake": schedule.awake_needed(), "on_battery_too": bool(st["run_on_battery"])}


@app.get("/api/schedules/idle")
def schedule_idle():
    """The idle pass's last result, step by step."""
    from . import schedule
    return schedule.idle_last()


@app.get("/api/schedules/{sid}")
def schedule_get(sid: str):
    from . import schedule
    s = schedule.get(sid)
    if not s or s["status"] == "deleted":
        raise HTTPException(404, "no such schedule")
    return {"schedule": schedule.view(s), "runs": schedule.runs(sid, 20)}


class ScheduleEdit(BaseModel):
    title: str | None = None
    rule: dict | None = None
    asleep: bool | None = None
    args: dict | None = None


@app.post("/api/schedules/{sid}/edit")
def schedule_edit(sid: str, body: ScheduleEdit):
    from . import schedule
    try:
        return {"schedule": schedule.update(sid, {k: v for k, v in body.model_dump().items() if v is not None})}
    except KeyError:
        raise HTTPException(404, "no such schedule")
    except ValueError as e:
        raise HTTPException(400, str(e))


@app.post("/api/schedules/{sid}/{action}")
def schedule_action(sid: str, action: str):
    from . import schedule
    if action not in ("pause", "resume", "run", "delete"):
        raise HTTPException(400, "pause, resume, run or delete")
    s = schedule.get(sid)
    if not s or s["status"] == "deleted":
        raise HTTPException(404, "no such schedule")
    if action == "delete":
        return schedule.delete(sid)
    if action == "run":
        schedule.run_now(sid, agent.execute_tool)
        return {"schedule": schedule.view(schedule.get(sid)), "runs": schedule.runs(sid, 3)}
    return {"schedule": schedule.view(schedule.set_status(sid, "paused" if action == "pause" else "active"))}


# ---- skills (self-improvement behind the held-out gate) ----------------------------------------
class Proposal(BaseModel):
    skill: str
    text: str
    reason: str


@app.get("/api/skills/changes")
def skills_changes():
    """(29 Nov) Instruction changes the system drafted, tested and tried on its own, for the Scheduled work panel."""
    from . import skills
    return {"changes": skills.changes(), "testing": skills.eval_running(), "auto": skills.AUTO,
            "canary_every": skills.CANARY_EVERY, "canary_min": skills.CANARY_MIN_TASKS}


@app.post("/api/skills/versions/{vid}/rollback")
def skills_rollback(vid: str):
    from . import skills
    got = skills.rollback(vid)
    if got.get("error"):
        raise HTTPException(400, got["error"])
    return got


@app.post("/api/skills/versions/{vid}/stop")
def skills_stop(vid: str):
    from . import skills
    got = skills.stop(vid)
    if got.get("error"):
        raise HTTPException(400, got["error"])
    return got


@app.get("/api/skills")
def skills_list():
    """Every creator's governed skill (plan P7): the active version, and how many candidates wait."""
    from . import skills
    skills.seed_all()
    out = []
    for name in sorted(skills.REGISTRY):
        vs = skills.versions(name)
        active = next((v for v in reversed(vs) if v["status"] == "active"), None)
        out.append({"skill": name, "active_version": active["version"] if active else None,
                    "candidates": sum(1 for v in vs if v["status"] == "candidate"), "versions": len(vs),
                    "held_out_cases": len(skills.prompt_cases(name)) if name != "writer" else len(skills.held_out_cases()),
                    "quality": skills.quality(name)})
    return {"skills": out}


@app.get("/api/skills/metrics")
def skills_metrics(days: int = 30):
    """(WS-H9) usage, who chose each skill, versions, reach, failures, model time and co-use, for every skill."""
    from . import agentskills
    return agentskills.metrics(max(1, min(365, days)))


@app.get("/api/skills/agent")
def skills_agent():
    """(WS-H9) the agent-facing skill packages: what the agent's instructions list, and each one's lint."""
    from . import agentskills
    return {"skills": [dict(r, lint=agentskills.lint(r["name"]), graduation=agentskills.graduation(r["name"]),
                            references=agentskills.package(r["name"])["references"]) for r in agentskills.catalog()]}


@app.get("/api/model-server")
def model_server():
    """(WS-H19) the model server's version and the contract last checked on it."""
    from . import modelserver
    return {"version": modelserver.version(), "contract": modelserver.saved()}


@app.post("/api/model-server/check")
def model_server_check():
    """(WS-H19) check the model server's contract now, as a visible task."""
    from . import hicmigrate, modelserver
    if hicmigrate.foreground_busy():
        raise HTTPException(409, "work is running; the check waits for the machine to be idle")
    return {"contract": modelserver.check(force=True)}


@app.post("/api/skills/recheck/pause")
def skill_recheck_pause(minutes: float = 60):
    """(WS-H9) hold the idle re-checks for a while (0 resumes them); one in flight stops before its next case."""
    from . import skills
    return skills.pause_rechecks(max(0.0, min(24 * 60, minutes)))


@app.post("/api/skills/{skill}/recheck")
def skill_recheck(skill: str):
    """(WS-H9) score the active version on today's model now, in the background, as the idle pass would."""
    from . import hicmigrate, skills
    if skill not in skills.REGISTRY:
        raise HTTPException(404, "no such skill")
    if not skills._RECHECK_LOCK.acquire(blocking=False):
        return {"started": False, "message": "a re-check is already running"}
    skills._RECHECK_LOCK.release()
    import threading as _th

    def go():
        with skills._RECHECK_LOCK:
            from . import studio
            skills.run_recheck(skill, idle=lambda: not hicmigrate.foreground_busy(),
                           writer_fn=lambda eid, brief, f, s_, led, system: studio.writer(eid, brief, f, s_, led, system=system))
    _th.Thread(target=go, daemon=True, name=f"skill-recheck-{skill}").start()
    return {"started": True, "skill": skill}


@app.get("/api/skills/{skill}")
def skill_versions(skill: str):
    from . import skills
    skills.seed_all()
    return {"versions": skills.versions(skill)}


@app.post("/api/skills/proposals")
def skill_propose(p: Proposal):
    from . import skills
    skills.seed_all()
    return skills.propose(p.skill, p.text, p.reason)


@app.post("/api/skills/versions/{vid}/evaluate")
def skill_evaluate(vid: str):
    from . import skills, studio
    return skills.evaluate(vid, lambda eid, brief, f, s, led, system: studio.writer(eid, brief, f, s, led, system=system))


@app.post("/api/skills/versions/{vid}/promote")
def skill_promote(vid: str, canary: int = 0):
    from . import skills
    return skills.promote(vid, canary=bool(canary))


# ---- channels: one signed webhook for every non-web surface ------------------------------------
from fastapi import Request  # noqa: E402


@app.post("/api/channels/teams")
async def teams_messages(request: Request):
    """Bot Framework messaging endpoint for Microsoft Teams (off until the bot's app id and secret are set)."""
    from . import channels, teams
    if not teams.enabled():
        raise HTTPException(503, "Teams is off: set MICROSOFT_APP_ID and MICROSOFT_APP_PASSWORD from the Azure Bot registration")
    try:
        activity = await request.json()
    except Exception:
        raise HTTPException(400, "not an activity")
    try:
        teams.verify_token(request.headers.get("authorization", ""), service_url=activity.get("serviceUrl"))
    except Exception:
        raise HTTPException(401, "token not valid for this bot")
    if not teams.trusted_service_url(activity.get("serviceUrl")):
        raise HTTPException(400, "untrusted serviceUrl")
    return teams.handle(activity, agent.turn, channels.conversation_for, agent.new_conversation)


@app.get("/api/channels/teams/status")
def teams_status():
    from . import teams
    c = teams.config()
    return {"enabled": teams.enabled(), "app_id_set": bool(c["app_id"]), "secret_set": bool(c["password"]),
            "tenant_set": bool(c["tenant"]), "endpoint_path": "/api/channels/teams",
            "needs": [n for n, ok in (("MICROSOFT_APP_ID", c["app_id"]), ("MICROSOFT_APP_PASSWORD", c["password"])) if not ok]}


@app.post("/api/channels/webhook")
async def channel_webhook(request: Request):
    from . import channels
    if not channels.secret():
        raise HTTPException(503, "channels are off: set IA_NEXT_CHANNEL_SECRET to enable the webhook")
    raw = await request.body()
    if not channels.verify_signature(raw, request.headers.get("x-ia-signature", "")):
        raise HTTPException(401, "bad signature")
    import json
    try:
        body = json.loads(raw)
        person, channel, text = str(body["person_key"]), str(body.get("channel") or "webhook"), str(body["text"]).strip()
    except Exception:
        raise HTTPException(400, "body needs person_key and text")
    if not text:
        raise HTTPException(400, "empty message")
    cid = channels.conversation_for(person, channel, agent.new_conversation)
    out = agent.turn(cid, text)
    return {"conversation_id": cid, "reply": out["reply"], "pending_approvals": len(control.pending())}
