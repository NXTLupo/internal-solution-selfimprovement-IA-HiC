"""Small talk answered personally and fast (owner, 29 Nov 2026; plans/memory-2026-11-29/MEMORY-PLAN.md, approach 1).

"how are you?" took 18 seconds and 13,640 tokens (the whole tool list rode along) and came back printed twice. Small talk
is recognized in code and answered from the person's standing context (personal.standing: their name if they gave it,
work that finished, work running, approvals waiting) on a short prompt with no tools, in one to three sentences that
name the one thing that matters to them now and offer the next step. While the studio holds the graphics card the small
model on the processor words it, so the reply never waits behind a running task. Local models only.
"""
import re

from . import config, personal, providers

_GREET = r"(hi|hello|hey|hiya|howdy|yo|good (morning|afternoon|evening|day)|morning|afternoon|evening)"
_PHRASES = re.compile(
    r"(?i)^(" + _GREET + r"|how are (you|things|we)( doing| today| going)?|how('?s| is) (it going|your day|everything)|"
    r"how have you been|how('?s| is) life|what'?s up|sup|thanks?( you)?( so much| a lot| very much)?|thank you|ty|cheers|"
    r"much appreciated|appreciate it|(ok|okay|great|nice|cool|perfect|awesome|got it|sounds good)( thanks?| thank you)?|"
    r"bye|goodbye|good night|night|see you( later| soon| tomorrow)?|talk (to you )?(later|soon|tomorrow)|"
    r"nice to meet you|you there|are you there)$")
_FILLER = re.compile(r"(?i)\b(there|ia next|buddy|friend|again|mate|today|so much)\b")


def is_small_talk(said):
    """True for a greeting, thanks or goodbye with nothing asked of the work ("hi, how are you?", "thanks!", "bye")."""
    s = re.sub(r"^\([^)]*\)\s*", "", str(said or "")).strip()
    s = re.sub(r"[!?.,;:]+", " ", s.lower())
    s = re.sub(r"\s+", " ", s).strip()
    if not s or len(s.split()) > 7:
        return False
    if _PHRASES.match(s):
        return True
    greet = re.match(r"^" + _GREET + r"\b\s*", s, flags=re.I)
    rest = re.sub(r"\s+", " ", _FILLER.sub(" ", s[greet.end():] if greet else s)).strip()
    if greet and not rest:
        return True                              # "hi there", "good morning again"
    return bool(rest) and bool(_PHRASES.match(rest))     # "hey, how are you", "thanks so much", "how are you today"


SYSTEM = ("You are IA Next, the person's research partner on their own computer. They made small talk. Reply in one to "
          "three short sentences, warm and plain, the way a colleague would. When the context shows something that matters "
          "to them now (work that finished, work waiting on their approval, work running), mention the single most useful "
          "item by name and offer the next step. Use their name only if the context gives it. Never guess their mood, "
          "schedule or plans, and never state anything the context does not give. For thanks or a goodbye, reply in a few "
          "words and add nothing else. No lists, no markdown, no emoji.")


def suggestions(ctx):
    """Next steps shaped by what the person's workspace holds now, as the page's suggestion chips."""
    out = []
    if ctx.get("finished"):
        f = ctx["finished"][0]
        out.append({"label": f"What did the {f['label']} find?"[:80], "text": f"What did the {f['label']} find?", "send": True})
    if ctx.get("waiting"):
        out.append({"label": "What is waiting for me?", "text": "What is waiting for my approval?", "send": True})
    if ctx.get("running"):
        out.append({"label": "How is the running work going?", "text": "How is my running work going?", "send": True})
    out.append({"label": "What's going on today?", "text": "What's going on today?", "send": True})
    return out[:3]


def _fallback(said, ctx):
    """A code reply when no model answers: the same facts, plainly."""
    s = str(said or "").lower()
    if re.search(r"\b(thank|thanks|cheers|appreciate)", s):
        return "You're welcome."
    if re.search(r"\b(bye|goodbye|good night|see you|talk (to you )?later)", s):
        return "Talk soon."
    hello = f"Hi {ctx['name']}." if ctx.get("name") else "Hi."
    if ctx.get("finished"):
        f = ctx["finished"][0]
        return f"{hello} Your {f['label']} finished {f['ago']}. Want me to go through it?"
    if ctx.get("waiting"):
        return f"{hello} {ctx['waiting']} item{'s' if ctx['waiting'] != 1 else ''} wait for your approval."
    return f"{hello} What would you like to work on?"


def reply(said, ledger=None, busy=False, call=None, mode="personal"):
    """{"reply", "model", "context", "suggest"} for small talk. With personalization off (approach 9) the reply knows
    the work and its status, never the person's name or interests."""
    ctx = personal.standing()
    if mode == "off":
        ctx = dict(ctx, name="", interests=[])
    else:
        try:                                     # (schedule plan step 6) scheduled work that finished, told once (the digest)
            from . import schedule
            done = schedule.overnight()
            if done:
                ctx = dict(ctx, scheduled=[{"title": n["title"], "body": n["body"][:160], "level": n["level"]} for n in done])
        except Exception:
            pass
        try:                                     # (memory plan step 4) one memory that may be out of date, mentioned once
            from . import beliefs
            st = beliefs.stale_to_mention()
            if st:
                ctx = dict(ctx, stale={"claim": st["claim"], "why": st.get("stale_reason") or "it may have changed"})
        except Exception:
            pass
    msg = f"<context>\n{personal.context_lines(ctx)}\n</context>\nThe person said: \"{str(said or '')[:200]}\""
    model = config.SEATS["fast"]["primary"] if busy else config.SEATS["orchestration"]["primary"]
    tok = providers.ON_PROCESSOR.set(True) if busy else None
    text, used = "", ""
    try:
        text, u, _ = (call or providers.chat)(model, SYSTEM, [{"role": "user", "content": msg}], ledger, max_tokens=200, effort="low")
        used = getattr(u, "model", "") or model
    except Exception:
        text = ""
    finally:
        if tok is not None:
            providers.ON_PROCESSOR.reset(tok)
    text = re.sub(r"\s+", " ", providers.strip_thinking(text or "")).strip().strip('"')
    if not text:
        text, used = _fallback(said, ctx), "code"
    return {"reply": text, "model": used, "context": ctx, "suggest": suggestions(ctx)}
