"""
AquaLoop AI (HydroCortex) — Smart Water Notification Engine & Persistent Audit Store.
Integrates with the existing sensor pipeline, AI forecast, and deterministic safety rules.
Uses SQLite (data/notifications.db) without altering any existing sensor CSV structures.
"""
from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import pandas as pd

DEFAULT_DB_PATH = Path("data/notifications.db")

# Exact required notification messages (A-G)
MESSAGES = {
    "REUSE_READY": "Water quality checks passed. Water is authorised for the configured reuse application.",
    "TREATMENT_REQUIRED": "Water requires treatment before reuse. Please check the recommended treatment route.",
    "DISCHARGE_AUTHORISED": "Water is not approved for reuse. The configured discharge route has been authorised.",
    "HOLD_VERIFY": "Water routing is on hold. Please verify sensor readings before proceeding.",
    "TREATMENT_RETEST_REQUIRED": "Treatment cycle completed. Please perform the required post-treatment water-quality retest.",
    "TREATED_WATER_APPROVED": "Post-treatment retest passed. Water is authorised for the configured reuse application.",
    "TREATMENT_RETEST_FAILED": "Post-treatment retest failed. Do not reuse this water. Further treatment or verification is required.",
}

EVENT_META = {
    "REUSE_READY": ("Reuse", "INFO"),
    "TREATMENT_REQUIRED": ("Treatment", "WARNING"),
    "DISCHARGE_AUTHORISED": ("Discharge", "WARNING"),
    "HOLD_VERIFY": ("Hold / Verify", "CRITICAL"),
    "TREATMENT_RETEST_REQUIRED": ("Treatment", "WARNING"),
    "TREATED_WATER_APPROVED": ("Reuse", "INFO"),
    "TREATMENT_RETEST_FAILED": ("Hold / Verify", "CRITICAL"),
}

FILTER_CATEGORIES = ["All", "Reuse", "Treatment", "Discharge", "Sensor alerts", "Hold / Verify"]


def normalize_source(source: str) -> str:
    s = str(source).strip().upper()
    if "ESP32" in s or "LIVE" in s:
        return "LIVE"
    if "HIST" in s:
        return "HISTORICAL"
    return "SIMULATED"


def _safe_float(val: Any) -> float | None:
    try:
        if val is None or pd.isna(val):
            return None
        return round(float(val), 3)
    except (TypeError, ValueError):
        return None


def _sensor_snapshot(v: dict[str, Any]) -> dict[str, float | None]:
    return {
        "ph": _safe_float(v.get("ph")),
        "tds": _safe_float(v.get("tds")),
        "turb": _safe_float(v.get("turb")),
        "temp": _safe_float(v.get("temp")),
        "ec": _safe_float(v.get("ec")),
    }


def _forecast_snapshot(fc: dict[str, tuple] | None) -> dict[str, float | None]:
    if not fc:
        return {}
    return {k: _safe_float(val[0]) for k, val in fc.items() if val is not None}


def validate_sensor_data(
    v: dict[str, Any],
    prev: Any,
    sensor_issues_fn: Callable,
    *,
    is_live: bool = False,
    reading_ts: Any = None,
    now_ts: datetime | None = None,
    stale_seconds: int = 120,
    extra_diagnostics: dict[str, Any] | None = None,
) -> list[str]:
    """
    Validates current readings using existing sensor_issues() plus range,
    staleness (for live ESP32), and hardware diagnostic checks.
    """
    faults = list(sensor_issues_fn(v, prev))

    # Range / physical validity checks
    ph = _safe_float(v.get("ph"))
    if ph is not None and not (0.0 <= ph <= 14.0):
        faults.append(f"Invalid pH value ({ph})")
    for key, label in (("tds", "TDS"), ("turb", "Turbidity"), ("ec", "Conductivity")):
        val = _safe_float(v.get(key))
        if val is not None and val < 0:
            faults.append(f"Invalid negative {label} ({val})")
    temp = _safe_float(v.get("temp"))
    if temp is not None and not (-5.0 <= temp <= 100.0):
        faults.append(f"Invalid Temperature ({temp} °C)")

    # Hardware diagnostics (e.g., ESP32 DS18B20 ERROR)
    if extra_diagnostics:
        t_stat = str(extra_diagnostics.get("temperature_status", "")).strip().upper()
        if t_stat and t_stat != "OK":
            faults.append(f"DS18B20 temperature probe status: {t_stat}")

    # Stale reading check for LIVE data
    if is_live and reading_ts is not None and stale_seconds > 0:
        try:
            r_dt = pd.to_datetime(reading_ts)
            ref_dt = pd.Timestamp(now_ts) if now_ts is not None else pd.Timestamp.now()
            if r_dt.tzinfo is not None and ref_dt.tzinfo is None:
                ref_dt = ref_dt.tz_localize(r_dt.tzinfo)
            elif r_dt.tzinfo is None and ref_dt.tzinfo is not None:
                ref_dt = ref_dt.tz_localize(None)
            age_s = (ref_dt - r_dt).total_seconds()
            if age_s > stale_seconds:
                faults.append(f"Live sensor reading is stale ({int(age_s)}s old > {stale_seconds}s limit)")
        except Exception:
            pass

    # Preserve order while deduplicating
    return list(dict.fromkeys(faults))


def recommend_treatment_pathway(v: dict[str, Any], L: dict[str, Any]) -> str:
    """Identifies the treatment stage supported by the existing AquaLoop AI modules."""
    stages = []
    turb = _safe_float(v.get("turb"))
    tds = _safe_float(v.get("tds"))
    ph = _safe_float(v.get("ph"))
    if turb is not None and turb > L["turb_reuse"]:
        stages.append("Filtration / UF")
    if tds is not None and tds > L["tds_reuse"]:
        stages.append("Reverse Osmosis (RO)")
    if ph is not None and not (L["ph_min"] <= ph <= L["ph_max"]):
        stages.append("pH Conditioning")
    if not stages:
        stages.append("Filtration / RO / Carbon / UV")
    return " + ".join(stages)


def evaluate_decision_with_safety(
    v: dict[str, Any],
    L: dict[str, Any],
    fc: dict[str, tuple] | None,
    prev: Any,
    uncertain: bool,
    *,
    decide_fn: Callable,
    violations_fn: Callable,
    sensor_issues_fn: Callable,
    is_live: bool = False,
    reading_ts: Any = None,
    now_ts: datetime | None = None,
    stale_seconds: int = 120,
    extra_diagnostics: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Runs data validation -> AI prediction comparison -> existing hard safety rules
    and returns a structured notification evaluation record.
    Hard safety rules ALWAYS take priority over AI predictions.
    """
    validation_faults = validate_sensor_data(
        v,
        prev,
        sensor_issues_fn,
        is_live=is_live,
        reading_ts=reading_ts,
        now_ts=now_ts,
        stale_seconds=stale_seconds,
        extra_diagnostics=extra_diagnostics,
    )

    # 1. Hard safety-rule evaluation on measured current readings (no ML)
    safety_decision = decide_fn(v, L, fc=None, prev=prev, uncertain=False)
    safety_issues = violations_fn(v, L)

    # 2. AI prediction-only evaluation (30-min forecast)
    fc_vals = {p: fc[p][0] for p in fc} if fc else None
    ai_decision = decide_fn(fc_vals, L, fc=None, prev=None, uncertain=False) if fc_vals else None
    ai_issues = violations_fn(fc_vals, L) if fc_vals else []

    # 3. Combined existing decision engine
    combined = decide_fn(v, L, fc=fc, prev=prev, uncertain=uncertain)

    # 4. Enforce strict safety priority over AI
    ai_conflict = False
    conflict_note = ""
    if validation_faults:
        final_route = "HOLD / VERIFY"
        event_type = "HOLD_VERIFY"
        category = "Sensor alerts"
        severity = "CRITICAL"
        ai_explanation = "Validation failed; AI output suspended pending sensor verification."
        safety_summary = f"HOLD / VERIFY ({'; '.join(validation_faults)})"
    else:
        if ai_decision is not None and ai_decision["action"] != safety_decision["action"]:
            ai_conflict = True
            conflict_note = (
                f"AI forecast suggests {ai_decision['action']} "
                f"({'; '.join(ai_issues) if ai_issues else 'within limits'}), "
                f"while hard safety rules evaluate {safety_decision['action']} "
                f"({'; '.join(safety_issues) if safety_issues else 'all limits pass'}). "
                f"Hard safety policy takes priority."
            )

        # Never auto-discharge merely because AI prediction is poor
        if combined["action"] == "DISCHARGE" and safety_decision["action"] != "DISCHARGE":
            final_route = "HOLD / VERIFY"
            event_type = "HOLD_VERIFY"
            category = "Hold / Verify"
            severity = "CRITICAL"
            conflict_note = (
                f"AI forecast predicted discharge-level deterioration ({'; '.join(ai_issues)}), "
                f"but current safety rules are {safety_decision['action']}. "
                f"Automatic discharge blocked; routed to HOLD / VERIFY."
            )
            ai_conflict = True
        elif combined["action"] == "HOLD / VERIFY":
            final_route = "HOLD / VERIFY"
            event_type = "HOLD_VERIFY"
            category = "Hold / Verify"
            severity = "CRITICAL"
        elif combined["action"] == "REUSE":
            # AI cannot override failed safety rules
            if safety_decision["action"] != "REUSE":
                final_route = safety_decision["action"]
                event_type = "TREATMENT_REQUIRED" if final_route == "TREAT" else "HOLD_VERIFY"
                category, severity = EVENT_META[event_type]
            else:
                final_route = "REUSE"
                event_type = "REUSE_READY"
                category, severity = EVENT_META[event_type]
        elif combined["action"] == "TREAT":
            final_route = "TREAT"
            event_type = "TREATMENT_REQUIRED"
            category, severity = EVENT_META[event_type]
        else:
            final_route = "DISCHARGE"
            event_type = "DISCHARGE_AUTHORISED"
            category, severity = EVENT_META[event_type]

        if ai_conflict:
            ai_explanation = conflict_note
            if severity == "INFO":
                severity = "WARNING"
        elif ai_decision is not None:
            ai_explanation = (
                f"30-min AI forecast aligns with safety rules ({ai_decision['action']}). "
                + (f"Predicted issues: {'; '.join(ai_issues)}." if ai_issues else "No predicted limit breaches.")
            )
        else:
            ai_explanation = "No AI forecast available; evaluated by deterministic safety rules."

        safety_summary = (
            f"{safety_decision['action']}: "
            + ("; ".join(safety_issues) if safety_issues else "All configured reuse limits passed.")
        )

    message = MESSAGES[event_type]
    if event_type == "TREATMENT_REQUIRED":
        pathway = recommend_treatment_pathway(v, L)
        message = f"{MESSAGES['TREATMENT_REQUIRED']} Recommended pathway: {pathway}."

    return {
        "event_type": event_type,
        "category": category,
        "severity": severity,
        "authorised_route": final_route,
        "message": message,
        "validation_result": "PASS" if not validation_faults else "; ".join(validation_faults),
        "has_sensor_fault": bool(validation_faults),
        "ai_conflict": ai_conflict,
        "ai_explanation": ai_explanation,
        "safety_rule_result": safety_summary,
        "sensor_readings": _sensor_snapshot(v),
        "ai_prediction": _forecast_snapshot(fc),
    }


# ================= PERSISTENT SQLITE STORE & DEBOUNCE ENGINE =================
class NotificationStore:
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.db_path), timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _init_db(self) -> None:
        with self._conn() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS notifications (
                    event_id TEXT PRIMARY KEY,
                    timestamp TEXT NOT NULL,
                    data_source TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    category TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    sensor_readings_json TEXT NOT NULL,
                    validation_result TEXT NOT NULL,
                    ai_prediction_json TEXT NOT NULL,
                    ai_explanation TEXT NOT NULL,
                    safety_rule_result TEXT NOT NULL,
                    authorised_route TEXT NOT NULL,
                    message TEXT NOT NULL,
                    is_read INTEGER NOT NULL DEFAULT 0,
                    is_archived INTEGER NOT NULL DEFAULT 0,
                    dedupe_key TEXT NOT NULL
                )
                """
            )
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS engine_state (
                    state_key TEXT PRIMARY KEY,
                    state_json TEXT NOT NULL
                )
                """
            )

    def _get_state(self, key: str) -> dict[str, Any]:
        with self._conn() as conn:
            row = conn.execute("SELECT state_json FROM engine_state WHERE state_key = ?", (key,)).fetchone()
            return json.loads(row["state_json"]) if row else {}

    def _set_state(self, key: str, state: dict[str, Any]) -> None:
        with self._conn() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO engine_state (state_key, state_json) VALUES (?, ?)",
                (key, json.dumps(state)),
            )

    def insert_event(
        self,
        *,
        data_source: str,
        event_type: str,
        category: str,
        severity: str,
        sensor_readings: dict[str, Any],
        validation_result: str,
        ai_prediction: dict[str, Any],
        ai_explanation: str,
        safety_rule_result: str,
        authorised_route: str,
        message: str,
        dedupe_key: str,
        ts: datetime | None = None,
    ) -> dict[str, Any]:
        now = ts or datetime.now(timezone.utc).astimezone()
        event_id = f"NTF-{now.strftime('%Y%m%d-%H%M%S')}-{uuid.uuid4().hex[:5].upper()}"
        iso_ts = now.strftime("%Y-%m-%d %H:%M:%S")
        src_norm = normalize_source(data_source)
        record = {
            "event_id": event_id,
            "timestamp": iso_ts,
            "data_source": src_norm,
            "event_type": event_type,
            "category": category,
            "severity": severity,
            "sensor_readings_json": json.dumps(sensor_readings),
            "validation_result": validation_result,
            "ai_prediction_json": json.dumps(ai_prediction),
            "ai_explanation": ai_explanation,
            "safety_rule_result": safety_rule_result,
            "authorised_route": authorised_route,
            "message": message,
            "is_read": 0,
            "is_archived": 0,
            "dedupe_key": dedupe_key,
        }
        with self._conn() as conn:
            conn.execute(
                """
                INSERT INTO notifications (
                    event_id, timestamp, data_source, event_type, category, severity,
                    sensor_readings_json, validation_result, ai_prediction_json, ai_explanation,
                    safety_rule_result, authorised_route, message, is_read, is_archived, dedupe_key
                ) VALUES (
                    :event_id, :timestamp, :data_source, :event_type, :category, :severity,
                    :sensor_readings_json, :validation_result, :ai_prediction_json, :ai_explanation,
                    :safety_rule_result, :authorised_route, :message, :is_read, :is_archived, :dedupe_key
                )
                """,
                record,
            )
        return record

    def process_evaluation(
        self,
        eval_res: dict[str, Any],
        *,
        data_source: str,
        reading_key: str,
        stability_window: int = 2,
        cooldown_seconds: int = 120,
        now_ts: datetime | None = None,
    ) -> dict[str, Any] | None:
        """
        Applies smart timing rules:
        - Prevents duplicate records on Streamlit reruns (same reading_key).
        - Sends critical HOLD / sensor-failure alerts IMMEDIATELY (bypasses stability debounce).
        - Requires `stability_window` consecutive valid readings for ordinary decision changes.
        - Suppresses duplicate notifications for an unchanged decision.
        - Enforces `cooldown_seconds` for repeated alerts of the same event_type.
        """
        src_norm = normalize_source(data_source)
        state_key = f"stream::{src_norm}"
        st_state = self._get_state(state_key)
        now = now_ts or datetime.now(timezone.utc).astimezone()
        now_epoch = now.timestamp()

        # Ignore identical Streamlit rerun on the same reading timestamp/index
        if st_state.get("last_reading_key") == reading_key and st_state.get("last_evaluated_type") == eval_res["event_type"]:
            return None

        event_type = eval_res["event_type"]
        route = eval_res["authorised_route"]
        is_critical = eval_res["has_sensor_fault"] or route == "HOLD / VERIFY" or eval_res["ai_conflict"]

        # Update consecutive stability counter
        if st_state.get("candidate_type") == event_type:
            streak = int(st_state.get("candidate_streak", 0)) + 1
        else:
            streak = 1

        st_state["last_reading_key"] = reading_key
        st_state["last_evaluated_type"] = event_type
        st_state["candidate_type"] = event_type
        st_state["candidate_streak"] = streak

        last_emitted_type = st_state.get("last_emitted_type")
        last_emitted_route = st_state.get("last_emitted_route")
        last_emitted_at = float(st_state.get("last_emitted_at", 0.0))

        # Suppress unchanged decision (no spam on unchanged readings/decision)
        if last_emitted_type == event_type and last_emitted_route == route:
            # Allow critical alert re-notification ONLY after cooldown expires AND validation text changed
            if not (is_critical and (now_epoch - last_emitted_at) >= cooldown_seconds and st_state.get("last_validation") != eval_res["validation_result"]):
                self._set_state(state_key, st_state)
                return None

        # Ordinary decisions wait for stability_window consecutive readings; critical HOLD fires immediately
        required_streak = 1 if is_critical else max(1, int(stability_window))
        if streak < required_streak:
            self._set_state(state_key, st_state)
            return None

        # Cooldown check for repeated same event_type
        last_type_ts = float(st_state.get("type_cooldowns", {}).get(event_type, 0.0))
        if last_emitted_type == event_type and (now_epoch - last_type_ts) < cooldown_seconds:
            self._set_state(state_key, st_state)
            return None

        dedupe_key = f"{src_norm}|{reading_key}|{event_type}|{route}"
        created = self.insert_event(
            data_source=src_norm,
            event_type=event_type,
            category=eval_res["category"],
            severity=eval_res["severity"],
            sensor_readings=eval_res["sensor_readings"],
            validation_result=eval_res["validation_result"],
            ai_prediction=eval_res["ai_prediction"],
            ai_explanation=eval_res["ai_explanation"],
            safety_rule_result=eval_res["safety_rule_result"],
            authorised_route=route,
            message=eval_res["message"],
            dedupe_key=dedupe_key,
            ts=now,
        )

        st_state["last_emitted_type"] = event_type
        st_state["last_emitted_route"] = route
        st_state["last_emitted_at"] = now_epoch
        st_state["last_validation"] = eval_res["validation_result"]
        cooldowns = dict(st_state.get("type_cooldowns", {}))
        cooldowns[event_type] = now_epoch
        st_state["type_cooldowns"] = cooldowns
        self._set_state(state_key, st_state)
        return created

    def record_treatment_completed(
        self,
        *,
        data_source: str,
        sensor_readings: dict[str, Any],
        ai_prediction: dict[str, Any] | None = None,
        now_ts: datetime | None = None,
    ) -> dict[str, Any]:
        """Event E: Treatment completed -> Retest required."""
        now = now_ts or datetime.now(timezone.utc).astimezone()
        cat, sev = EVENT_META["TREATMENT_RETEST_REQUIRED"]
        return self.insert_event(
            data_source=data_source,
            event_type="TREATMENT_RETEST_REQUIRED",
            category=cat,
            severity=sev,
            sensor_readings=_sensor_snapshot(sensor_readings),
            validation_result="Awaiting post-treatment retest",
            ai_prediction=_forecast_snapshot(ai_prediction),
            ai_explanation="Treatment stage finished. Post-treatment quality verification is mandatory before reuse.",
            safety_rule_result="RETEST REQUIRED (Reuse locked until retest passes)",
            authorised_route="HOLD / VERIFY",
            message=MESSAGES["TREATMENT_RETEST_REQUIRED"],
            dedupe_key=f"retest_req|{now.isoformat()}",
            ts=now,
        )

    def record_post_treatment_retest(
        self,
        *,
        data_source: str,
        v: dict[str, Any],
        L: dict[str, Any],
        violations_fn: Callable,
        sensor_issues_fn: Callable,
        ai_prediction: dict[str, Any] | None = None,
        now_ts: datetime | None = None,
    ) -> dict[str, Any]:
        """
        Evaluates post-treatment retest against existing hard safety rules.
        Emits Event F (TREATED_WATER_APPROVED) if valid & passes all reuse limits,
        otherwise Event G (TREATMENT_RETEST_FAILED).
        """
        now = now_ts or datetime.now(timezone.utc).astimezone()
        faults = validate_sensor_data(v, None, sensor_issues_fn)
        issues = violations_fn(v, L)
        passed = (not faults) and (not issues)

        if passed:
            event_type = "TREATED_WATER_APPROVED"
            cat, sev = EVENT_META[event_type]
            route = "REUSE"
            val_res = "PASS"
            safety_res = "POST-TREATMENT RETEST PASSED: All reuse limits satisfied."
            ai_exp = "Post-treatment verification passed hard safety rules; reuse authorised."
        else:
            event_type = "TREATMENT_RETEST_FAILED"
            cat, sev = EVENT_META[event_type]
            route = "HOLD / VERIFY"
            val_res = "; ".join(faults) if faults else "PASS"
            reasons = faults + issues
            safety_res = f"POST-TREATMENT RETEST FAILED: {'; '.join(reasons)}"
            ai_exp = "Post-treatment sample failed safety rules. Reuse is strictly blocked."

        return self.insert_event(
            data_source=data_source,
            event_type=event_type,
            category=cat,
            severity=sev,
            sensor_readings=_sensor_snapshot(v),
            validation_result=val_res,
            ai_prediction=_forecast_snapshot(ai_prediction),
            ai_explanation=ai_exp,
            safety_rule_result=safety_res,
            authorised_route=route,
            message=MESSAGES[event_type],
            dedupe_key=f"retest_res|{event_type}|{now.isoformat()}",
            ts=now,
        )

    def list_notifications(self, category: str = "All", include_archived: bool = False, limit: int = 100) -> list[dict[str, Any]]:
        clauses = []
        params: list[Any] = []
        if not include_archived:
            clauses.append("is_archived = 0")
        if category and category != "All":
            clauses.append("category = ?")
            params.append(category)
        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM notifications {where} ORDER BY timestamp DESC, rowid DESC LIMIT ?"
        params.append(limit)
        with self._conn() as conn:
            rows = conn.execute(sql, params).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["sensor_readings"] = json.loads(d.get("sensor_readings_json") or "{}")
                d["ai_prediction"] = json.loads(d.get("ai_prediction_json") or "{}")
                out.append(d)
            return out

    def unread_count(self) -> int:
        with self._conn() as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM notifications WHERE is_read = 0 AND is_archived = 0").fetchone()
            return int(row["c"]) if row else 0

    def mark_read(self, event_id: str) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE notifications SET is_read = 1 WHERE event_id = ?", (event_id,))

    def mark_all_read(self) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE notifications SET is_read = 1 WHERE is_archived = 0")

    def archive_event(self, event_id: str) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE notifications SET is_archived = 1, is_read = 1 WHERE event_id = ?", (event_id,))

    def archive_read(self) -> None:
        with self._conn() as conn:
            conn.execute("UPDATE notifications SET is_archived = 1 WHERE is_read = 1")

    def clear_all(self) -> None:
        with self._conn() as conn:
            conn.execute("DELETE FROM notifications")
            conn.execute("DELETE FROM engine_state")
