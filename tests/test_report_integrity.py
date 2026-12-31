"""Pure output-layer fixtures; never contacts Google or any remote provider."""
import datetime as dt
from unittest.mock import patch
from src import job as J

class FakeClient:
    def __init__(self, **kw):
        self.reqlog = []
        self.bytes = 0
        self.mode = self.cur = "fixture"
        self.switched_at = None

class FakeScaler:
    series_calls = 0
    def __init__(self, *args):
        pass
    def compare(self, kws, *args, **kw):
        # 168 hours, 30 keywords, no real data.
        start = int(dt.datetime(2026, 12, 1, tzinfo=dt.timezone.utc).timestamp())
        times = [start + i*3600 for i in range(168)]
        return {"times": times, "partial": {times[-1]},
                "values": {k: [i % 100 for i in range(168)] for k in kws},
                "qa": {"method": "fixture"}, "tiers": [kws]}

def run(fmt):
    with patch.object(J, 'Client', FakeClient), patch.object(J, 'Scaler', FakeScaler):
        return J.run_job({"keywords": [f"keyword{i}" for i in range(30)],
                          "geos": ["US"], "timeRange": "2026-12-01 2026-12-07",
                          "outputFormat": fmt}, log=lambda _: None)

def test_wide_hourly_rows_have_distinct_time_and_partial():
    rows, qa = run("wide")
    assert qa["geos"]["US"]["points"] == len(rows) == 168
    assert len({r["date"] for r in rows}) == 168
    assert sum(r["isPartial"] for r in rows) == 1
    assert all(len(r["values"]) == 30 for r in rows)

def test_long_hourly_rows_have_distinct_time_and_partial():
    rows, qa = run("long")
    assert len(rows) == 5040
    assert len({(r["keyword"], r["date"]) for r in rows}) == 5040
    assert sum(r["isPartial"] for r in rows) == 30

def test_daily_output_date_format_unchanged():
    original = FakeScaler.compare
    def daily(self, kws, *args, **kw):
        r = original(self, kws, *args, **kw)
        r["times"] = r["times"][::24]
        r["partial"] = {r["times"][-1]}
        r["values"] = {k: v[::24] for k, v in r["values"].items()}
        return r
    with patch.object(FakeScaler, "compare", daily):
        rows, qa = run("wide")
    assert len(rows) == 7
    assert qa["geos"]["US"]["resolution"] == "daily"
    assert all(len(r["date"]) == 10 for r in rows)
    assert sum(r["isPartial"] for r in rows) == 1
