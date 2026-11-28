"""The period when none is named (owner's choice 27 Nov 2026, "widen only to fill"): research reads up to 90 days back,
keeps the last 30 days first and reaches back only as far as the detail level's evidence floor needs, each older page
marked with its age. A period the person names or picks is used exactly; the plan card offers "30 days, more if thin"
only when the request names no period."""
import datetime as dt

import pytest

from ia_next import currency, plan, studio

pytestmark = pytest.mark.period          # the 30-day default applies here (conftest turns it off elsewhere)


def _src(i, days_old, **kw):
    d = (currency.today() - dt.timedelta(days=days_old)).isoformat()
    return dict({"id": f"S{i}", "url": f"https://x.example/{i}", "date": d, "title": f"page {i}"}, **kw)


def _fill(floor):
    return {"primary": currency.window(""), "floor": floor}


def test_current_pages_stay_and_older_ones_fill_only_to_the_floor():
    sources = [_src(1, 3), _src(2, 10), _src(3, 40), _src(4, 70), _src(5, 55), _src(6, 85)]
    left = {"older": 0}
    fill = _fill(4)
    keep = studio.apply_fill(sources, fill, left)
    assert [s["id"] for s in keep] == ["S3", "S5"]                      # newest older pages first, two to reach four
    assert {s["id"] for s in sources} == {"S1", "S2", "S3", "S5"}
    assert left["older"] == 2 and fill["current"] == 2 and fill["kept_older"] == 2 and fill["left_older"] == 2
    assert keep[0]["filled"].startswith("40 days old: reached back past the last 30 days")


def test_enough_current_pages_means_no_older_page_is_kept():
    sources = [_src(i, i) for i in range(1, 12)] + [_src(20, 60)]
    fill = _fill(10)
    assert studio.apply_fill(sources, fill, {}) == [] and len(sources) == 11


def test_named_requested_ticked_and_social_sources_always_stay():
    sources = [_src(1, 80, requested=True), _src(2, 80, reused="ticked"), _src(3, 80, kind="social"), _src(4, 80)]
    fill = _fill(0)
    studio.apply_fill(sources, fill, {})
    assert [s["id"] for s in sources] == ["S1", "S2", "S3"]


def test_the_floor_follows_the_detail_level():
    assert studio.fill_floor({"depth": "deep"}) > studio.fill_floor({}) >= studio.MIN_CURRENT_SOURCES


def test_the_plan_card_offers_the_fill_period_only_when_none_is_named():
    opts = {o["key"]: o for o in plan._evidence_options("start_research_report", {"goal": "AI tutors"}, "research AI tutors")}
    assert opts["period"]["value"] == plan.FILL_CHOICE and opts["period"]["choices"][0]["label"] == "30 days, more if thin"
    named = {o["key"]: o for o in plan._evidence_options("start_research_report", {"goal": "AI tutors"},
                                                       "research AI tutors over the last 90 days")}
    assert named["period"]["value"] == "90" and plan.FILL_CHOICE not in {c["value"] for c in named["period"]["choices"]}


def test_picking_last_30_days_keeps_the_strict_window():
    args = plan.apply_options("start_research_report", {"goal": "AI tutors", "request": "research AI tutors"}, {"period": "30"})
    assert args["period"] == "30" and args["period"] in currency.PERIOD_CHOICES          # a window the brief will use exactly
    fill = plan.apply_options("start_research_report", {"goal": "AI tutors", "request": "research AI tutors"}, {"period": "30+"})
    assert fill["period"] == "30+" and fill["period"] not in currency.PERIOD_CHOICES       # no window: the run fills
