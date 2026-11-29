"""When a schedule runs, in the person's own time zone (29 Nov 2026, plans/schedule-2026-11-29/SCHEDULE-PLAN.md).

A rule is data: {"freq": "once" | "daily" | "weekdays" | "weekly" | "monthly" | "hours", "time": "HH:MM",
"days": [0..6] (Monday is 0, for weekly), "day": 1..28 (monthly), "every": N (hours), "date": "YYYY-MM-DD" (once)}.
`next_after` gives the next run as epoch seconds; `describe` says it in plain words; `parse` reads a request such as
"every Monday at 2am refresh the research", "every night while I sleep research PP405" or "remind me tomorrow at 9 to
review the deck". All in code: no model reads a time.
"""
import datetime as _dt
import re
from zoneinfo import ZoneInfo

DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
SHORT = {d[:3]: i for i, d in enumerate(DAYS)} | {"tues": 1, "thur": 3, "thurs": 3}
FREQS = ("once", "daily", "weekdays", "weekly", "monthly", "hours")


def zone(tz):
    try:
        return ZoneInfo(str(tz or "UTC"))
    except Exception:
        return ZoneInfo("UTC")


def parse_time(text):
    """"2am", "2:30 pm", "14:05", "midnight", "noon" -> "HH:MM"; None when no time is named."""
    t = str(text or "").strip().lower()
    if re.search(r"\bmidnight\b", t):
        return "00:00"
    if re.search(r"\bnoon\b|\bmidday\b", t):
        return "12:00"
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(a\.?m\.?|p\.?m\.?)\b", t)
    if m:
        h, mi = int(m.group(1)) % 12, int(m.group(2) or 0)
        if m.group(3).startswith("p"):
            h += 12
        return f"{h:02d}:{mi:02d}" if mi < 60 else None
    m = re.search(r"\b([01]?\d|2[0-3]):([0-5]\d)\b", t)
    if m:
        return f"{int(m.group(1)):02d}:{m.group(2)}"
    m = re.search(r"\bat (\d{1,2})\b(?!\s*(?:days?|hours?|minutes?|%))", t)
    if m and 0 <= int(m.group(1)) <= 23:
        h = int(m.group(1))
        return f"{h:02d}:00"
    return None


def _hm(s, default="00:00"):
    m = re.match(r"^(\d{1,2}):(\d{2})$", str(s or default))
    return (int(m.group(1)) % 24, int(m.group(2)) % 60) if m else _hm(default)


def in_window(local_dt, start, end):
    """True when a local time falls in a window like 23:00 to 07:00 (which wraps past midnight)."""
    sh, sm = _hm(start)
    eh, em = _hm(end)
    t = local_dt.hour * 60 + local_dt.minute
    a, b = sh * 60 + sm, eh * 60 + em
    return a <= t < b if a <= b else (t >= a or t < b)


def window_start_after(after_ts, tz, start, end):
    """The next moment the window opens after `after_ts` (or `after_ts` itself when already inside it)."""
    z = zone(tz)
    now = _dt.datetime.fromtimestamp(after_ts, z)
    if in_window(now, start, end):
        return after_ts
    sh, sm = _hm(start)
    cand = now.replace(hour=sh, minute=sm, second=0, microsecond=0)
    if cand <= now:
        cand += _dt.timedelta(days=1)
    return cand.timestamp()


def next_after(rule, tz, after_ts):
    """The next run strictly after `after_ts`, as epoch seconds; None for a one-off already past."""
    r = rule or {}
    z = zone(tz)
    now = _dt.datetime.fromtimestamp(after_ts, z)
    freq = r.get("freq") or "daily"
    h, mi = _hm(r.get("time"), "09:00")
    if freq == "hours":
        every = max(1, int(r.get("every") or 1))
        return after_ts + every * 3600
    if freq == "once":
        try:
            d = _dt.date.fromisoformat(str(r.get("date")))
        except ValueError:
            return None
        cand = _dt.datetime(d.year, d.month, d.day, h, mi, tzinfo=z)
        return cand.timestamp() if cand.timestamp() > after_ts else None
    base = now.replace(hour=h, minute=mi, second=0, microsecond=0)
    for i in range(0, 400):
        cand = base + _dt.timedelta(days=i)
        cand = cand.replace(tzinfo=None).replace(tzinfo=z)          # the wall-clock time, across daylight changes
        if cand.timestamp() <= after_ts:
            continue
        wd = cand.weekday()
        if freq == "daily":
            return cand.timestamp()
        if freq == "weekdays" and wd < 5:
            return cand.timestamp()
        if freq == "weekly" and wd in (r.get("days") or [0]):
            return cand.timestamp()
        if freq == "monthly" and cand.day == max(1, min(28, int(r.get("day") or 1))):
            return cand.timestamp()
    return None


def _clock(hm):
    h, mi = _hm(hm)
    return f"{(h % 12) or 12}:{mi:02d} {'AM' if h < 12 else 'PM'}"


def describe(rule, asleep=False):
    r = rule or {}
    freq = r.get("freq") or "daily"
    at = _clock(r.get("time") or "09:00")
    if freq == "hours":
        n = max(1, int(r.get("every") or 1))
        s = "Every hour" if n == 1 else f"Every {n} hours"
    elif freq == "once":
        s = f"Once, {r.get('date')} at {at}"
    elif freq == "daily":
        s = f"Every day at {at}"
    elif freq == "weekdays":
        s = f"Weekdays at {at}"
    elif freq == "weekly":
        names = [DAYS[d].capitalize() for d in sorted(set(r.get("days") or [0]))]
        s = f"Every {', '.join(names)} at {at}"
    else:
        s = f"Monthly on day {max(1, min(28, int(r.get('day') or 1)))} at {at}"
    return s + (", while you sleep" if asleep else "")


def local_text(ts, tz):
    if not ts:
        return ""
    d = _dt.datetime.fromtimestamp(ts, zone(tz))
    today = _dt.datetime.now(zone(tz)).date()
    day = "Today" if d.date() == today else "Tomorrow" if d.date() == today + _dt.timedelta(days=1) else d.strftime("%a %b %d").replace(" 0", " ")
    return f"{day}, {_clock(d.strftime('%H:%M'))}"


# ---- reading a request ------------------------------------------------------------------------------------------------
_ASLEEP = re.compile(r"(?i)\b(while i(?:'m| am)? (?:sleep|asleep|sleeping)|when i(?:'m| am)? (?:asleep|sleeping)|overnight|over ?night|"
                     r"at night|nightly|every night|each night|tonight|late at night|in the middle of the night)\b")
_EVERY = re.compile(r"(?i)\b(every|each)\s+(day|night|morning|evening|weekday|week|month|(\d+)\s+hours?|hour|"
                    r"mon(?:day)?s?|tue(?:s|sday)?s?|wed(?:nesday)?s?|thu(?:rs|rsday)?s?|fri(?:day)?s?|sat(?:urday)?s?|sun(?:day)?s?)\b|"
                    r"\b(daily|nightly|weekly|monthly|hourly|weekdays|on weekdays|every weekday)\b")
_WORK = re.compile(r"(?i)\b(research|refresh|re-?run|update|watch|monitor|track|check (?:for|on)|look for|listen|scan|follow)\b")
_REMIND = re.compile(r"(?i)^\s*(?:please\s+)?remind me\b\s*(?:to\s+)?(?P<what>.*)$")
_ONCE_DAY = re.compile(r"(?i)\b(today|tonight|tomorrow|this (?:evening|afternoon|morning)|on (monday|tuesday|wednesday|thursday|friday|saturday|sunday)|"
                       r"(?:this|next) (monday|tuesday|wednesday|thursday|friday|saturday|sunday))\b")
_REFRESH = re.compile(r"(?i)\b(refresh|update|re-?run)\b.{0,30}\b(research|report|findings|engagement|work)\b|\bthis engagement\b")


def _weekday_of(text):
    for m in re.finditer(r"(?i)\b(mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)[a-z]*\b", text):
        k = m.group(1).lower()
        if k in SHORT:
            return SHORT[k]
    return None


# (29 Nov) the days of a weekly rule come only from the timing phrase ("every Monday and Thursday", "on Mon, Wed and
# Fri"); before, any word starting like a day counted, so "SAT scores", "satisfaction" or "monitor" added a day
_DAY = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tues?|wed|thu(?:rs?)?|fri|sat|sun)s?"
_DAY_LIST = re.compile(r"(?i)\b(?:every|each|on)\s+(" + _DAY + r"(?:\s*(?:,\s*(?:and\s+)?|and\s+|&\s*)(?:on\s+)?"
                       + _DAY + r")*)\b")


def _list_days(t):
    m = _DAY_LIST.search(t)
    if not m:
        return set()
    heads = [d[:3] for d in DAYS]
    return {heads.index(x.lower()[:3]) for x in re.findall(r"(?i)\b" + _DAY + r"\b", m.group(1)) if x.lower()[:3] in heads}


def rule_from(text, tz, now_ts, sleep_start="23:00"):
    """(rule, asleep) for the timing words in a request; None when it names no recurrence or day."""
    t = str(text or "")
    asleep = bool(_ASLEEP.search(t))
    hm = parse_time(t)
    m = _EVERY.search(t)
    if m:
        word = (m.group(2) or m.group(4) or "").lower()
        if m.group(3):
            return {"freq": "hours", "every": max(1, min(24, int(m.group(3))))}, asleep
        if word in ("hour", "hourly"):
            return {"freq": "hours", "every": 1}, asleep
        if word in ("night", "nightly"):
            asleep = True
        if word in ("weekday", "weekdays", "on weekdays", "every weekday"):
            return {"freq": "weekdays", "time": hm or "08:00"}, asleep
        if word in ("week", "weekly"):
            return {"freq": "weekly", "days": sorted(_list_days(t)) or [0], "time": hm or ("01:00" if asleep else "08:00")}, asleep
        if word in ("month", "monthly"):
            return {"freq": "monthly", "day": 1, "time": hm or ("01:00" if asleep else "08:00")}, asleep
        wd = _weekday_of(word)
        if wd is not None:
            days = sorted(_list_days(t) or {wd})
            return {"freq": "weekly", "days": days, "time": hm or ("01:00" if asleep else "08:00")}, asleep
        default = "07:00" if word == "morning" else "18:00" if word == "evening" else ("01:00" if asleep else "08:00")
        return {"freq": "daily", "time": hm or default}, asleep
    d = _ONCE_DAY.search(t)
    if d or (asleep and re.search(r"(?i)\btonight\b", t)):
        z = zone(tz)
        now = _dt.datetime.fromtimestamp(now_ts, z)
        word = (d.group(1) if d else "tonight").lower()
        if "tomorrow" in word:
            day = now.date() + _dt.timedelta(days=1)
        elif "tonight" in word:
            day = now.date()
            hm = hm or "01:00"
            if _hm(hm)[0] < 12:                  # "tonight at 1am" is after midnight
                day = now.date() + _dt.timedelta(days=1)
        elif d and (d.group(2) or d.group(3)):
            wd = DAYS.index((d.group(2) or d.group(3)).lower())
            ahead = (wd - now.weekday()) % 7 or 7
            day = now.date() + _dt.timedelta(days=ahead)
        else:
            day = now.date()
        hm = hm or ("01:00" if asleep else "09:00")
        cand = _dt.datetime(day.year, day.month, day.day, *_hm(hm), tzinfo=z)
        if cand.timestamp() <= now_ts:
            cand += _dt.timedelta(days=1)
        return {"freq": "once", "date": cand.date().isoformat(), "time": hm}, asleep
    if hm and asleep:                            # "at 2am while I sleep" with no day: tonight
        return rule_from(t + " tonight", tz, now_ts, sleep_start)
    return None


# (29 Nov) the days after the first in "every Monday and Thursday" stayed in the subject, so a watch researched
# "retail AI news Thursday"; full day names never name a subject, abbreviations can ("SAT scores", "Sun care")
_DAY_WORDS = re.compile(r"(?i)\b(?:on\s+)?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)s?\b")


def _subject(text):
    t = str(text or "")
    t = re.sub(r"(?i)^\s*(?:please\s+|can you\s+|could you\s+)", "", t)
    for rx in (_EVERY.pattern, _ASLEEP.pattern, _ONCE_DAY.pattern):
        t = re.sub(rx, " ", t, flags=re.I)
    t = _DAY_WORDS.sub(" ", t)
    t = re.sub(r"(?i)\b(at\s+)?(\d{1,2}(:\d{2})?\s*(a\.?m\.?|p\.?m\.?)|\d{1,2}:\d{2}|midnight|noon)\b", " ", t)
    t = re.sub(r"(?i)\b(schedule|set up|set|a|an|the|run|start|do|go|and|then|for me|me|my|research on|research into|research about|"
               r"research|refresh|re-?run|update|watch|monitor|track|check (?:for|on)|look for|news on|news about|new|latest|"
               r"on|about|into|for|of|with|at|in|please|automatically|scheduled?)\b", " ", t)
    return " ".join(t.replace(",", " ").split()).strip(" .!?-")


def parse(said, tz, now_ts, focus_title=""):
    """What a plain-words schedule request asks for, or None:
    {"kind": "reminder" | "research_refresh" | "topic_watch", "rule", "asleep", "text" or "topic", "title"}."""
    s = re.sub(r"^\(From the engagement[^)]*\)\s*", "", str(said or "").strip())
    if not s or len(s) > 300 or s.endswith("?"):
        return None
    rm = _REMIND.match(s)
    if rm:
        got = rule_from(s, tz, now_ts)
        if not got:
            return None
        rule, asleep = got
        what = re.sub(r"(?i)\b(tomorrow|tonight|today|every \w+|daily|weekly|monthly|at \S+(?:\s*(?:am|pm))?|on \w+day)\b", " ", rm.group("what"))
        what = _DAY_WORDS.sub(" ", what)
        what = " ".join(what.split()).strip(" ,.")
        for _ in range(3):                       # "every weekday at 9am to check ..." left "to check ..."
            what = re.sub(r"(?i)^(?:and|to|that|about|of)\s+", "", what).strip(" ,.")
        what = what or "the thing you asked to be reminded of"
        return {"kind": "reminder", "rule": rule, "asleep": False, "text": what[:200], "title": f"Reminder: {what[:80]}"}
    if not _WORK.search(s):
        return None
    got = rule_from(s, tz, now_ts)
    if not got:
        return None
    rule, asleep = got
    if _REFRESH.search(s) and (focus_title or re.search(r"(?i)\bthis engagement\b", s)):
        return {"kind": "research_refresh", "rule": rule, "asleep": asleep, "title": f"Research refresh: {focus_title or 'this engagement'}"}
    topic = _subject(s)
    if len(topic) < 3:
        if focus_title:
            return {"kind": "research_refresh", "rule": rule, "asleep": asleep, "title": f"Research refresh: {focus_title}"}
        return None
    return {"kind": "topic_watch", "rule": rule, "asleep": asleep, "topic": topic[:160], "title": f"Research: {topic[:80]}"}
