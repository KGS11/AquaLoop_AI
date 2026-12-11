"""
SYNTHETIC TEST SUITE — AquaLoop AI Smart Water Notification Engine.
All sensor inputs below are SYNTHETIC test fixtures clearly labelled as synthetic.
Tests all 10 required notification scenarios without modifying production data.
"""
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import tempfile

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from notification_engine import MESSAGES, NotificationStore, evaluate_decision_with_safety

# Exact deterministic rules copied from 05_streamlit_app.py (same configured limits)
PARAMS = {"ph": ("pH", ""), "tds": ("TDS", "mg/L"), "turb": ("Turbidity", "NTU"),
          "temp": ("Temperature", "°C"), "ec": ("Conductivity", "µS/cm")}

DEFAULT_LIMITS = dict(
    tds_reuse=1000, tds_treat=3000,
    turb_reuse=10, turb_treat=50,
    ph_min=6.5, ph_max=8.5,
    temp_max=40, ec_max=2300,
    water_price=50.0, treat_opex=30.0,
    treat_kwh=0.8, tariff=8.0,
    ro_recovery=0.70, scarcity=1.3,
    permit=True,
)


def violations(v, L):
    out = []
    if v["tds"] > L["tds_reuse"]:
        out.append(f"TDS {v['tds']:.0f} > {L['tds_reuse']} mg/L")
    if v["turb"] > L["turb_reuse"]:
        out.append(f"Turbidity {v['turb']:.1f} > {L['turb_reuse']} NTU")
    if not L["ph_min"] <= v["ph"] <= L["ph_max"]:
        out.append(f"pH {v['ph']:.2f} outside {L['ph_min']}–{L['ph_max']}")
    if v.get("temp", 0) > L["temp_max"]:
        out.append(f"Temperature {v['temp']:.1f} > {L['temp_max']} °C")
    if v.get("ec", 0) > L["ec_max"]:
        out.append(f"EC {v['ec']:.0f} > {L['ec_max']} µS/cm")
    return out


def sensor_issues(v, prev=None):
    out = [f"{PARAMS[p][0]} reading missing" for p in ("ph", "tds", "turb") if pd.isna(v[p])]
    if v.get("ec", 0) > 0 and not .4 <= v["tds"] / v["ec"] <= .9:
        out.append("TDS and conductivity disagree")
    if prev is not None:
        out += [f"Sudden {PARAMS[p][0]} jump (>50%)" for p in ("tds", "turb", "ph")
                if prev[p] > 0 and abs(v[p] - prev[p]) / prev[p] > .5 and abs(v[p] - prev[p]) > 1]
    return out


def treat_economics(L):
    value = L["water_price"] * L["scarcity"] * L["ro_recovery"]
    cost = L["treat_opex"] + L["treat_kwh"] * L["tariff"]
    return value, cost


def decide(v, L, fc=None, prev=None, uncertain=False):
    faults = sensor_issues(v, prev)
    if faults or uncertain:
        why = faults or ["Model uncertainty is high"]
        return dict(action="HOLD / VERIFY", issues=why, why="; ".join(why),
                    rejected="Routing cannot be trusted until verified.",
                    next="Check and recalibrate sensors, then re-evaluate.")
    worst = dict(v)
    if fc:
        for p in ("tds", "turb", "temp", "ec"):
            worst[p] = max(v[p], fc[p][0])
        mid = (L["ph_min"] + L["ph_max"]) / 2
        worst["ph"] = max(v["ph"], fc["ph"][0], key=lambda x: abs(x - mid))
    issues = violations(worst, L)
    value, cost = treat_economics(L)
    recoverable = (worst["tds"] <= L["tds_treat"] and worst["turb"] <= L["turb_treat"]
                   and 5.5 <= worst["ph"] <= 9.5)
    if not issues:
        return dict(action="REUSE", issues=[], why="All parameters are within reuse limits.",
                    rejected="Treatment adds cost with no need; discharge wastes water.",
                    next="Recirculate to the cooling tower loop.")
    if recoverable and value >= cost:
        return dict(action="TREAT", issues=issues, why="; ".join(issues),
                    rejected="Reuse breaches a limit; discharge would waste recoverable water.",
                    next="Route through Filtration / RO / Carbon / UV, then retest.")
    reason = "outside the treatable range" if not recoverable else "uneconomic to treat"
    if not L["permit"]:
        return dict(action="HOLD / VERIFY", issues=issues, why="Discharge permit is unverified.",
                    rejected=f"Reuse unsafe; treatment {reason}.",
                    next="Verify the discharge permit before releasing water.")
    return dict(action="DISCHARGE", issues=issues, why="; ".join(issues),
                rejected=f"Reuse unsafe; treatment {reason}.",
                next="Blow down within permitted environmental limits.")


def _fc_from(v):
    return {k: (val, val, val) for k, val in v.items()}


def run_all_tests():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "test_notifications.db"
        store = NotificationStore(db)
        base_ts = datetime(2026, 12, 12, 2, 0, 0, tzinfo=timezone.utc)

        # ---- Scenario 1: Synthetic good-quality valid water -> REUSE notification ----
        good = {"ph": 7.2, "tds": 420.0, "turb": 2.0, "temp": 26.0, "ec": 650.0}
        ev1 = evaluate_decision_with_safety(
            good, DEFAULT_LIMITS, _fc_from(good), good, False,
            decide_fn=decide, violations_fn=violations, sensor_issues_fn=sensor_issues,
            is_live=True, reading_ts=base_ts, now_ts=base_ts + timedelta(seconds=2),
        )
        # Stability window = 2: first reading buffers, second emits
        assert store.process_evaluation(ev1, data_source="Simulated", reading_key="syn-1a", stability_window=2, now_ts=base_ts) is None
        n1 = store.process_evaluation(ev1, data_source="Simulated", reading_key="syn-1b", stability_window=2, now_ts=base_ts + timedelta(seconds=2))
        assert n1 is not None and n1["event_type"] == "REUSE_READY" and n1["authorised_route"] == "REUSE"
        assert n1["message"] == MESSAGES["REUSE_READY"]
        print("PASS [01]: Synthetic good-quality valid water -> REUSE_READY")

        # ---- Scenario 10 (early check): Unchanged readings & decision -> NO duplicate ----
        dup = store.process_evaluation(ev1, data_source="Simulated", reading_key="syn-1c", stability_window=2, now_ts=base_ts + timedelta(seconds=4))
        assert dup is None, "Duplicate notification was emitted for unchanged decision!"
        rerun_dup = store.process_evaluation(ev1, data_source="Simulated", reading_key="syn-1b", stability_window=2, now_ts=base_ts + timedelta(seconds=4))
        assert rerun_dup is None, "Duplicate notification was emitted on Streamlit rerun!"
        print("PASS [10]: Unchanged readings & Streamlit rerun -> no duplicate notification")

        # ---- Scenario 2: Synthetic moderate-quality water -> TREATMENT notification ----
        moderate = {"ph": 7.4, "tds": 1650.0, "turb": 18.0, "temp": 30.0, "ec": 2200.0}
        ev2 = evaluate_decision_with_safety(
            moderate, DEFAULT_LIMITS, _fc_from(moderate), moderate, False,
            decide_fn=decide, violations_fn=violations, sensor_issues_fn=sensor_issues,
        )
        assert store.process_evaluation(ev2, data_source="Simulated", reading_key="syn-2a", stability_window=2, now_ts=base_ts + timedelta(seconds=10)) is None
        n2 = store.process_evaluation(ev2, data_source="Simulated", reading_key="syn-2b", stability_window=2, now_ts=base_ts + timedelta(seconds=12))
        assert n2 is not None and n2["event_type"] == "TREATMENT_REQUIRED" and n2["authorised_route"] == "TREAT"
        assert MESSAGES["TREATMENT_REQUIRED"] in n2["message"]
        print("PASS [02]: Synthetic moderate-quality water -> TREATMENT_REQUIRED")

        # ---- Scenario 3: Synthetic unsuitable for reuse, discharge permitted -> DISCHARGE ----
        bad = {"ph": 7.5, "tds": 4200.0, "turb": 75.0, "temp": 34.0, "ec": 6000.0}
        ev3 = evaluate_decision_with_safety(
            bad, DEFAULT_LIMITS, _fc_from(bad), bad, False,
            decide_fn=decide, violations_fn=violations, sensor_issues_fn=sensor_issues,
        )
        assert store.process_evaluation(ev3, data_source="Simulated", reading_key="syn-3a", stability_window=2, now_ts=base_ts + timedelta(seconds=20)) is None
        n3 = store.process_evaluation(ev3, data_source="Simulated", reading_key="syn-3b", stability_window=2, now_ts=base_ts + timedelta(seconds=22))
        assert n3 is not None and n3["event_type"] == "DISCHARGE_AUTHORISED" and n3["authorised_route"] == "DISCHARGE"
        assert n3["message"] == MESSAGES["DISCHARGE_AUTHORISED"]
        print("PASS [03]: Synthetic unsuitable water (permit valid) -> DISCHARGE_AUTHORISED")

        # ---- Scenario 4: Synthetic sensor failure (TDS/EC mismatch + DS18B20 error) -> IMMEDIATE HOLD ----
        sensor_fail = {"ph": 7.2, "tds": 900.0, "turb": 2.0, "temp": 25.0, "ec": 5000.0}
        ev4 = evaluate_decision_with_safety(
            sensor_fail, DEFAULT_LIMITS, _fc_from(sensor_fail), good, False,
            decide_fn=decide, violations_fn=violations, sensor_issues_fn=sensor_issues,
            extra_diagnostics={"temperature_status": "ERROR"},
        )
        # Must fire IMMEDIATELY on reading 1 (bypasses stability_window=2!)
        n4 = store.process_evaluation(ev4, data_source="Live ESP32", reading_key="syn-4a", stability_window=2, now_ts=base_ts + timedelta(seconds=30))
        assert n4 is not None and n4["event_type"] == "HOLD_VERIFY" and n4["authorised_route"] == "HOLD / VERIFY"
        assert n4["category"] == "Sensor alerts" and n4["data_source"] == "LIVE"
        print("PASS [04]: Synthetic sensor failure -> immediate HOLD / VERIFY (no debounce delay)")

        # ---- Scenario 5: Synthetic missing sensor data -> IMMEDIATE HOLD ----
        missing = {"ph": np.nan, "tds": 400.0, "turb": 2.0, "temp": 25.0, "ec": 615.0}
        ev5 = evaluate_decision_with_safety(
            missing, DEFAULT_LIMITS, _fc_from(good), good, False,
            decide_fn=decide, violations_fn=violations, sensor_issues_fn=sensor_issues,
        )
        n5 = store.process_evaluation(ev5, data_source="Historical", reading_key="syn-5a", stability_window=2, now_ts=base_ts + timedelta(seconds=40))
        assert n5 is not None and n5["event_type"] == "HOLD_VERIFY" and "pH reading missing" in n5["validation_result"]
        print("PASS [05]: Synthetic missing sensor data -> immediate HOLD / VERIFY")

        # ---- Scenario 6: Synthetic AI prediction conflicts with safety rules -> safe decision & warning ----
        # Current water is good (REUSE by safety rules), but AI forecast predicts extreme discharge-level TDS
        extreme_fc = {"ph": (7.2, 7.0, 7.4), "tds": (4500.0, 4000.0, 5000.0), "turb": (80.0, 70.0, 90.0), "temp": (30.0, 29.0, 31.0), "ec": (6900.0, 6200.0, 7500.0)}
        ev6 = evaluate_decision_with_safety(
            good, DEFAULT_LIMITS, extreme_fc, good, False,
            decide_fn=decide, violations_fn=violations, sensor_issues_fn=sensor_issues,
        )
        assert ev6["ai_conflict"] is True
        assert ev6["authorised_route"] == "HOLD / VERIFY", "AI must NEVER auto-discharge when safety rules pass!"
        n6 = store.process_evaluation(ev6, data_source="Simulated", reading_key="syn-6a", stability_window=2, now_ts=base_ts + timedelta(seconds=50))
        assert n6 is not None and "Automatic discharge blocked" in n6["ai_explanation"]
        print("PASS [06]: Synthetic AI vs safety conflict -> auto-discharge blocked, HOLD / VERIFY & conflict warning")

        # ---- Scenario 7: Treatment completed -> RETEST REQUIRED notification ----
        n7 = store.record_treatment_completed(data_source="Live ESP32", sensor_readings=moderate, ai_prediction=_fc_from(good), now_ts=base_ts + timedelta(seconds=60))
        assert n7["event_type"] == "TREATMENT_RETEST_REQUIRED"
        assert n7["message"] == MESSAGES["TREATMENT_RETEST_REQUIRED"]
        print("PASS [07]: Treatment completed -> TREATMENT_RETEST_REQUIRED")

        # ---- Scenario 8: Post-treatment retest passes -> TREATED WATER APPROVED ----
        n8 = store.record_post_treatment_retest(
            data_source="Live ESP32", v=good, L=DEFAULT_LIMITS,
            violations_fn=violations, sensor_issues_fn=sensor_issues,
            ai_prediction=_fc_from(good), now_ts=base_ts + timedelta(seconds=70),
        )
        assert n8["event_type"] == "TREATED_WATER_APPROVED" and n8["authorised_route"] == "REUSE"
        assert n8["message"] == MESSAGES["TREATED_WATER_APPROVED"]
        print("PASS [08]: Post-treatment retest passes -> TREATED_WATER_APPROVED")

        # ---- Scenario 9: Post-treatment retest fails -> TREATMENT RETEST FAILED ----
        n9 = store.record_post_treatment_retest(
            data_source="Live ESP32", v=moderate, L=DEFAULT_LIMITS,
            violations_fn=violations, sensor_issues_fn=sensor_issues,
            ai_prediction=_fc_from(moderate), now_ts=base_ts + timedelta(seconds=80),
        )
        assert n9["event_type"] == "TREATMENT_RETEST_FAILED" and n9["authorised_route"] == "HOLD / VERIFY"
        assert n9["message"] == MESSAGES["TREATMENT_RETEST_FAILED"]
        print("PASS [09]: Post-treatment retest fails -> TREATMENT_RETEST_FAILED")

        # Verify persistent store & filters
        all_rows = store.list_notifications(category="All")
        assert len(all_rows) == 9, f"Expected 9 unique notifications, got {len(all_rows)}"
        assert store.unread_count() == 9
        store.mark_read(n1["event_id"])
        assert store.unread_count() == 8
        store.archive_event(n2["event_id"])
        assert len(store.list_notifications(category="All")) == 8
        print("PASS [STORE]: Persistent SQLite audit, unread counter, mark-read & archive verified.")


if __name__ == "__main__":
    run_all_tests()
    print("\nALL 10 SYNTHETIC NOTIFICATION SCENARIOS PASSED.")
