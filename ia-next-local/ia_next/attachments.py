"""Files the person attached in a conversation (plan Part 9 C2, 17 Nov owner failure).

A deck asked to use three attached documents was written from an old test interview in the same engagement: the agent
never learned which files were attached, and the builders read the whole engagement. Now:
- every message carries the conversation's attachments, checked against the engagement's stored uploads (titles come
  from the server's record, never from the page);
- the agent sees them as facts at the top of the message;
- a deck, journey map or prototype started while files attached WITH THIS MESSAGE go unnamed is refused with the
  facts, so the agent decides explicitly: pass their source ids, or say the person asked for the whole engagement.
The model interprets what the person points at; code only makes sure the choice is made, never silently skipped.
"""
import contextvars
import re

from . import store

_CURRENT = contextvars.ContextVar("ia_next_attachments", default=None)
MAX_FILES = 30


MAX_RAW = 400          # entries read from the page's list before merging (a long conversation repeats files)


def _merged(raw):
    """(28 Nov, owner: picked files "aren't appearing") the page's list with each file once, in the order first seen.
    A file attached again after it was sent is fresh, so a repeat marks it fresh instead of being dropped as a
    duplicate. When there are more than MAX_FILES, the fresh files are kept first and then the latest of the rest:
    the cap used to keep the OLDEST thirty, so in a long conversation the files just attached were the ones lost."""
    fresh, order = {}, []
    for a in (raw or [])[:MAX_RAW]:
        if not isinstance(a, dict):
            continue
        eid, sid = str(a.get("engagement_id") or "").strip(), str(a.get("source_id") or "").strip().upper()
        if not eid or not re.fullmatch(r"S\d{1,4}", sid):
            continue
        key = (eid, sid)
        if key not in fresh:
            order.append(key)
            fresh[key] = False
        fresh[key] = fresh[key] or bool(a.get("fresh"))
    now = [k for k in order if fresh[k]][:MAX_FILES]
    rest = [k for k in order if not fresh[k]]
    room = MAX_FILES - len(now)
    keep = set(now) | set(rest[-room:] if room > 0 else [])
    return [(k[0], k[1], fresh[k]) for k in order if k in keep]


def verified(raw):
    """The page's attachment list, kept only where the engagement really holds that upload. Returns
    [{engagement_id, source_id, title, fresh}] with the server's own title."""
    from . import transcripts
    out, cache = [], {}
    for eid, sid, is_fresh in _merged(raw):
        if not store.get_engagement(eid):
            continue
        if eid not in cache:
            cache[eid] = {u["id"]: u for u in transcripts.uploaded_sources(eid)}
        up = cache[eid].get(sid)
        if not up:
            continue
        title = re.sub(r"[\x00-\x1f\x7f\"]+", " ", str(up.get("title") or sid)).strip()[:160]
        # fresh: attached since the person's previous message (the page knows; it survives a restart of the service)
        out.append({"engagement_id": eid, "source_id": sid, "title": title, "fresh": is_fresh})
    return out


def describe(files):
    """The line the agent reads at the top of the message."""
    if not files:
        return ""
    parts = []
    for f in files:
        mark = " (attached with this message)" if f.get("fresh") else ""
        parts.append(f"\"{f['title']}\" is source {f['source_id']} in engagement {f['engagement_id']}{mark}")
    return ("(Files the person attached in this conversation: " + "; ".join(parts) + ". When they ask for work from the "
            "attached files, or from files they name, pass those source ids in source_ids so the work uses them alone.)")


def _source_titles(eid):
    """{source id: title} for every source the engagement holds (uploads and collected sources)."""
    from . import secondbrain
    return {x["id"]: re.sub(r"[\x00-\x1f\x7f\"]+", " ", str(x.get("title") or x["id"])).strip()[:160]
            for x in secondbrain.all_sources(eid)}


def verified_selection(raw):
    """The Sources panel's selection (plan Part 6 C2: source selection scopes everything), kept only for sources the
    engagement holds: {engagement_id, source_ids, titles}. None when nothing is selected or everything is, since a
    full selection scopes nothing."""
    if not isinstance(raw, dict):
        return None
    eid = str(raw.get("engagement_id") or "").strip()
    if not eid or not store.get_engagement(eid):
        return None
    known = _source_titles(eid)
    ids = []
    for x in (raw.get("source_ids") or [])[:400]:
        sid = str(x or "").strip().upper()
        if sid in known and sid not in ids:
            ids.append(sid)
    if not ids or len(ids) == len(known):
        return None
    return {"engagement_id": eid, "source_ids": ids, "titles": {i: known[i] for i in ids}}


def describe_selection(sel):
    if not sel:
        return ""
    names = "; ".join('"' + sel["titles"][i] + '" (' + i + ")" for i in sel["source_ids"][:40])
    return ("(Sources the person selected in the Sources panel for engagement " + sel["engagement_id"] + ": " + names
            + ". Answer from these only, and pass these ids in source_ids for any work; the other sources are switched off.)")


class scope:
    """Holds this turn's attachments for the tool layer: `files` (all in the conversation), `fresh` (attached with
    this message), `selection` (the Sources panel's checked sources) and `focus` (the focused engagement)."""

    def __init__(self, files, selection=None, focus=""):
        files = list(files or [])
        self.value = {"files": files, "fresh": [f for f in files if f.get("fresh")], "selection": selection,
                      "focus": focus or ""}

    def __enter__(self):
        self._token = _CURRENT.set(self.value)
        return self.value

    def __exit__(self, *exc):
        _CURRENT.reset(self._token)
        return False


def current():
    return _CURRENT.get() or {"files": [], "fresh": [], "selection": None, "focus": ""}


def unnamed_fresh(eid, source_ids, whole_engagement=False):
    """An error for the agent when files attached with this message, in this engagement, are left out of source_ids
    and the agent has not said the person asked for the whole engagement; None when the work may start."""
    if whole_engagement:
        return None
    named = set(source_ids or [])
    sel = current().get("selection")
    if sel and sel["engagement_id"] == eid:
        chosen = ", ".join(sel["source_ids"][:40])
        if not named:
            return {"error": (f"The person selected sources {chosen} in the Sources panel. Pass them in source_ids, or set "
                              "whole_engagement to true only if the person asked for every source.")}
        outside = sorted(named - set(sel["source_ids"]))
        if outside:
            return {"error": (f"{', '.join(outside)} are switched off in the Sources panel (selected: {chosen}). Use the "
                              "selected sources, or ask the person to switch the others on.")}
    left = [f for f in current()["fresh"] if f["engagement_id"] == eid and f["source_id"] not in named]
    if not left:
        return None
    files = "; ".join(f"\"{f['title']}\" ({f['source_id']})" for f in left)
    return {"error": (f"The person attached files with this message: {files}. Pass their ids in source_ids to build from "
                      "them, or set whole_engagement to true only if the person asked for the whole engagement's material.")}
