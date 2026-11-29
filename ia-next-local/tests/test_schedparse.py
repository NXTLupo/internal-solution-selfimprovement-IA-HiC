"""When schedules run, in the person's own time zone, and reading a schedule request in plain words (29 Nov 2026)."""
import datetime as dt
from zoneinfo import ZoneInfo

from ia_next import schedparse as sp

TZ = "America/Los_Angeles"
Z = ZoneInfo(TZ)
NOW = dt.datetime(2026, 11, 29, 15, 0, tzinfo=Z).timestamp()          # a Sunday afternoon in Pacific time


def local(ts):
    return dt.datetime.fromtimestamp(ts, Z)


def test_times_are_read_in_plain_words():
    assert sp.parse_time("at 2am") == "02:00" and sp.parse_time("2:30 pm") == "14:30" and sp.parse_time("14:05") == "14:05"
    assert sp.parse_time("midnight") == "00:00" and sp.parse_time("noon") == "12:00" and sp.parse_time("every day") is None


def test_next_runs_follow_the_rule_in_local_time():
    nxt = local(sp.next_after({"freq": "daily", "time": "02:00"}, TZ, NOW))
    assert (nxt.day, nxt.hour, nxt.minute) == (30, 2, 0)
    wk = local(sp.next_after({"freq": "weekly", "days": [0], "time": "02:00"}, TZ, NOW))
    assert wk.weekday() == 0 and wk.hour == 2
    wd = local(sp.next_after({"freq": "weekdays", "time": "08:00"}, TZ, dt.datetime(2026, 12, 4, 9, 0, tzinfo=Z).timestamp()))
    assert wd.weekday() == 0                                                   # Friday 9 am -> Monday 8 am
    assert sp.next_after({"freq": "hours", "every": 6}, TZ, NOW) == NOW + 6 * 3600
    assert sp.next_after({"freq": "once", "date": "2026-11-28", "time": "09:00"}, TZ, NOW) is None
    mo = local(sp.next_after({"freq": "monthly", "day": 1, "time": "01:00"}, TZ, NOW))
    assert (mo.month, mo.day, mo.hour) == (12, 1, 1)


def test_the_sleep_window_wraps_past_midnight():
    assert sp.in_window(dt.datetime(2026, 11, 29, 23, 30), "23:00", "07:00")
    assert sp.in_window(dt.datetime(2026, 11, 30, 3, 0), "23:00", "07:00")
    assert not sp.in_window(dt.datetime(2026, 11, 30, 9, 0), "23:00", "07:00")
    opens = local(sp.window_start_after(NOW, TZ, "23:00", "07:00"))
    assert (opens.day, opens.hour) == (29, 23)


def test_requests_in_plain_words():
    got = sp.parse("every Monday at 2am research GLP-1 pricing news", TZ, NOW)
    assert got["kind"] == "topic_watch" and got["rule"] == {"freq": "weekly", "days": [0], "time": "02:00"} and "GLP-1 pricing" in got["topic"]
    night = sp.parse("every night while I sleep research PP405 hair loss trials", TZ, NOW)
    assert night["asleep"] and night["rule"]["freq"] == "daily" and "PP405" in night["topic"]
    tonight = sp.parse("tonight research suvomipic studies while I'm asleep", TZ, NOW)
    assert tonight["rule"]["freq"] == "once" and tonight["asleep"] and tonight["rule"]["date"] == "2026-11-30"
    ref = sp.parse("refresh the research for this engagement every week", TZ, NOW, focus_title="Men's hair loss")
    assert ref["kind"] == "research_refresh" and ref["rule"]["freq"] == "weekly"
    rem = sp.parse("remind me tomorrow at 9 to review the deck", TZ, NOW)
    assert rem["kind"] == "reminder" and rem["rule"] == {"freq": "once", "date": "2026-11-30", "time": "09:00"} and "review the deck" in rem["text"]
    assert sp.parse("every 6 hours check for news on PP405", TZ, NOW)["rule"] == {"freq": "hours", "every": 6}
    for s in ("research PP405", "what's the weather tonight?", "make a deck every time I ask", "how are you?"):
        assert sp.parse(s, TZ, NOW) is None, s


def test_rules_are_described_in_plain_words():
    assert sp.describe({"freq": "weekly", "days": [0, 3], "time": "02:00"}, asleep=True) == "Every Monday, Thursday at 2:00 AM, while you sleep"
    assert sp.describe({"freq": "hours", "every": 6}) == "Every 6 hours"


def test_every_day_of_a_list_leaves_the_subject_and_reminders_drop_their_lead_word():
    """29 Nov: "every Monday and Thursday" researched "retail AI news Thursday"; a reminder read "to check the pack"."""
    got = sp.parse("research retail AI news every Monday and Thursday at 2 AM while I sleep", TZ, NOW)
    assert got["kind"] == "topic_watch" and got["rule"] == {"freq": "weekly", "days": [0, 3], "time": "02:00"}
    assert got["topic"] == "retail AI news" and got["asleep"]
    sat = sp.parse("research SAT scores every Monday and Friday at 7am", TZ, NOW)
    assert sat["topic"] == "SAT scores" and sat["rule"]["days"] == [0, 4]
    rem = sp.parse("remind me every weekday at 9am to check the pack", TZ, NOW)
    assert rem["kind"] == "reminder" and rem["text"] == "check the pack" and rem["title"] == "Reminder: check the pack"
    two = sp.parse("remind me every Monday and Thursday at 9am to send the update", TZ, NOW)
    assert two["text"] == "send the update" and two["rule"]["days"] == [0, 3]
    for said, days in (("research customer satisfaction every Monday at 7am", [0]),
                       ("monitor retail news every Friday at 6am", [4]),
                       ("research pricing on Mon, Wed and Fri at 8am", None),
                       ("research pricing every Mon, Wed and Fri at 8am", [0, 2, 4]),
                       ("research pricing every Tuesdays and Thursdays at 8am", [1, 3])):
        got = sp.parse(said, TZ, NOW)
        if days is None:
            continue
        assert got and got["rule"]["days"] == days, (said, got and got["rule"])
    for said, days in (("research SAT scores every week", [0]), ("research customer satisfaction weekly at 7am", [0]),
                       ("research sunscreen every week on Thursday", [3])):
        got = sp.parse(said, TZ, NOW)
        assert got and got["rule"]["freq"] == "weekly" and got["rule"]["days"] == days, (said, got and got["rule"])
