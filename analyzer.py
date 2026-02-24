#!/usr/bin/env python3
"""
Fitness Tracker Data Analyzer
Parses exports from Garmin, Whoop, Polar, Suunto, Apple Health,
Fitbit, Coros, Amazfit, Samsung Health, Oura Ring.
Returns compact JSON ~2KB for Claude to generate a fitness report.

Usage: python3 analyzer.py <PATH> <DEVICE>
  DEVICE: garmin|whoop|polar|suunto|apple|fitbit|coros|amazfit|samsung|oura
"""

import sys
import os
import json
import csv
import math
import glob
import datetime
from collections import defaultdict
from statistics import mean, median

def err(msg):
    print(json.dumps({"error": msg}))
    sys.exit(1)

# ─── UTILITIES ────────────────────────────────────────────────────────────────

def parse_date(s):
    if s is None:
        return None
    # Unix timestamp in milliseconds (Garmin uses this)
    if isinstance(s, (int, float)) and s > 1e11:
        try:
            return datetime.datetime.utcfromtimestamp(s / 1000)
        except:
            return None
    # Unix timestamp in seconds
    if isinstance(s, (int, float)) and s > 1e8:
        try:
            return datetime.datetime.utcfromtimestamp(s)
        except:
            return None
    for fmt in ("%Y-%m-%dT%H:%M:%S.%f", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(str(s)[:19], fmt[:len(str(s)[:19])])
        except:
            pass
    return None

def fmt_pace(sec_per_km):
    if not sec_per_km or sec_per_km <= 0:
        return "—"
    m, s = divmod(int(sec_per_km), 60)
    return f"{m}:{s:02d}"

def fmt_time(seconds):
    if not seconds:
        return "—"
    h, rem = divmod(int(seconds), 3600)
    m, s = divmod(rem, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"

def vo2max_daniels(dist_km, time_sec):
    """VDOT by Daniels formula. Returns None if data insufficient."""
    if dist_km < 1 or time_sec < 60:
        return None
    v = dist_km * 1000 / (time_sec / 60)  # m/min (NOT km/min!)
    vo2 = -4.60 + 0.182258 * v + 0.000104 * v ** 2
    t = time_sec / 60
    frac = 0.8 + 0.1894393 * math.exp(-0.012778 * t) + 0.2989558 * math.exp(-0.1932605 * t)
    if frac <= 0:
        return None
    return round(vo2 / frac, 1)

def vo2max_uth(hr_max, hr_rest):
    """Uth-Sørensen formula."""
    if hr_max and hr_rest and hr_rest > 0:
        return round(15 * hr_max / hr_rest, 1)
    return None

def monthly_histogram(monthly_km, n=12):
    """ASCII bar chart, last n months."""
    if not monthly_km:
        return ""
    items = sorted(monthly_km.items())[-n:]
    if not items:
        return ""
    max_v = max(v for _, v in items) or 1
    bars = []
    for ym, v in items:
        bar_len = round(v / max_v * 20)
        bars.append(f"{ym} {'█'*bar_len} {v:.0f}км")
    return "\n".join(bars)

# ─── PARSERS ──────────────────────────────────────────────────────────────────

def parse_garmin(path):
    """Parse Garmin full export (DI_CONNECT folder structure or file path)."""
    # Locate summarizedActivities JSON
    candidates = (
        glob.glob(os.path.join(path, "**/*summarizedActivities.json"), recursive=True) +
        glob.glob(os.path.join(path, "*summarizedActivities.json"))
    )
    if not candidates and path.endswith(".json"):
        candidates = [path]
    if not candidates:
        err("Не найден файл *summarizedActivities.json в указанной папке. "
            "Убедись, что путь ведёт к распакованному архиву Garmin (папка DI_CONNECT).")

    acts_raw = []
    for fp in candidates[:1]:
        with open(fp, encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list) and data and "summarizedActivitiesExport" in data[0]:
            acts_raw = data[0]["summarizedActivitiesExport"]
        elif isinstance(data, list):
            acts_raw = data

    # Garmin units: distance=centimeters, duration=milliseconds
    # HR fields: avgHr, maxHr (not averageHR/maxHR)
    # hrTimeInZone_0..5 available in ms for zone distribution
    activities = []
    for a in acts_raw:
        raw_dist = a.get("distance", 0) or 0
        raw_dur  = a.get("duration",  0) or 0
        dist_km  = raw_dist / 100000   # cm → km
        dur_min  = raw_dur  / 60000    # ms → min
        dt = parse_date(a.get("beginTimestamp") or a.get("startTimeLocal", ""))
        atype = a.get("activityType", "unknown")
        if isinstance(atype, dict):
            atype = atype.get("typeKey", "unknown")
        # Zone time in ms (0=below Z1, 1=Z1, 2=Z2, 3=Z3, 4=Z4, 5=Z5)
        zone_times = {
            f"z{i}": (a.get(f"hrTimeInZone_{i}") or 0) / 60000  # ms → min
            for i in range(6)
        }
        activities.append({
            "date": dt,
            "type": str(atype),
            "dist_km": round(dist_km, 2),
            "dur_min": round(dur_min, 1),
            "avg_hr":  a.get("avgHr"),
            "max_hr":  a.get("maxHr"),
            "calories": a.get("calories"),
            "elev_gain": a.get("elevationGain"),
            "zone_times": zone_times,
        })

    # Biometrics from wellness folder
    bio = {}
    bio_files = glob.glob(os.path.join(path, "**/*userBioMetricProfile*.json"), recursive=True)
    if bio_files:
        with open(bio_files[0], encoding="utf-8") as f:
            bd = json.load(f)
        if isinstance(bd, list) and bd:
            bd = bd[0]
        # height is already in cm in Garmin export (e.g., 178.0)
        bio["height_cm"] = round(bd.get("height", 0), 1) if bd.get("height") else None
        # weight is in grams
        bio["weight_kg"] = round(bd.get("weight", 0) / 1000, 1) if bd.get("weight") else None
        bio["vo2max_garmin"] = bd.get("vo2Max")
        bio["ftp"] = bd.get("functionalThresholdPower")

    # HR zones
    hz_files = glob.glob(os.path.join(path, "**/*heartRateZones*.json"), recursive=True)
    if hz_files:
        with open(hz_files[0], encoding="utf-8") as f:
            hz = json.load(f)
        if isinstance(hz, list) and hz:
            hz = hz[0]
        bio["hr_rest"] = hz.get("restingHeartRateUsed")
        bio["hr_max"]  = hz.get("maxHeartRateUsed")
        bio["zones"]   = {
            "z1": hz.get("zone1Floor"),
            "z2": hz.get("zone2Floor"),
            "z3": hz.get("zone3Floor"),
            "z4": hz.get("zone4Floor"),
            "z5": hz.get("zone5Floor"),
        }

    # Personal records
    prs = {}
    pr_files = glob.glob(os.path.join(path, "**/*personalRecord*.json"), recursive=True)
    if pr_files:
        with open(pr_files[0], encoding="utf-8") as f:
            pr_data = json.load(f)
        for item in (pr_data if isinstance(pr_data, list) else []):
            dist = item.get("prDistanceKilometers") or (item.get("distance", 0) / 100000)
            secs = item.get("value", 0)
            if dist and secs and 1 <= dist <= 43:
                prs[f"{dist:.0f}км"] = {"time": fmt_time(secs), "pace": fmt_pace(secs / dist)}

    return activities, bio, prs


def parse_whoop(path):
    """Parse Whoop CSV export."""
    activities = []
    bio = {}
    prs = {}

    # workouts.csv
    wf = glob.glob(os.path.join(path, "**/workouts.csv"), recursive=True) or \
         glob.glob(os.path.join(path, "workouts.csv"))
    if wf:
        with open(wf[0], newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                dt = parse_date(row.get("created_at") or row.get("start") or "")
                dur = float(row.get("duration_in_minutes") or row.get("total_in_minutes") or 0)
                activities.append({
                    "date": dt,
                    "type": row.get("activity_name", "workout").lower().replace(" ", "_"),
                    "dist_km": 0,
                    "dur_min": dur,
                    "avg_hr": _safe_float(row.get("average_heart_rate")),
                    "max_hr": _safe_float(row.get("max_heart_rate")),
                    "calories": _safe_float(row.get("kilojoules")),
                    "elev_gain": None,
                })

    # physiological_cycles.csv for HRV/HRrest
    pc = glob.glob(os.path.join(path, "**/physiological_cycles.csv"), recursive=True) or \
         glob.glob(os.path.join(path, "physiological_cycles.csv"))
    if pc:
        with open(pc[0], newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        hrs = [_safe_float(r.get("Resting Heart Rate (bpm)") or r.get("resting_heart_rate")) for r in rows]
        hrs = [h for h in hrs if h]
        if hrs:
            bio["hr_rest"] = round(mean(hrs[-30:]), 0)

    return activities, bio, prs


def parse_polar(path):
    activities = []
    bio = {}
    prs = {}

    # training-session JSON
    tf = glob.glob(os.path.join(path, "**/training-session*.json"), recursive=True) or \
         glob.glob(os.path.join(path, "training-session*.json"))
    for fp in tf[:1]:
        with open(fp, encoding="utf-8") as f:
            data = json.load(f)
        sessions = data if isinstance(data, list) else [data]
        for s in sessions:
            dt = parse_date(s.get("start_time") or s.get("startTime") or "")
            dur = _safe_float(s.get("duration"))  # seconds
            dist = _safe_float(s.get("distance"))  # meters
            activities.append({
                "date": dt,
                "type": (s.get("sport") or "workout").lower().replace(" ", "_"),
                "dist_km": round(dist / 1000, 2) if dist else 0,
                "dur_min": round(dur / 60, 1) if dur else 0,
                "avg_hr": _safe_float(s.get("heart_rate", {}).get("average") if isinstance(s.get("heart_rate"), dict) else s.get("avgHeartRate")),
                "max_hr": _safe_float(s.get("heart_rate", {}).get("maximum") if isinstance(s.get("heart_rate"), dict) else s.get("maxHeartRate")),
                "calories": _safe_float(s.get("calories")),
                "elev_gain": _safe_float(s.get("ascent")),
            })

    # physical-info for biometrics
    pi = glob.glob(os.path.join(path, "**/physical-info*.json"), recursive=True)
    if pi:
        with open(pi[0], encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, list) and d:
            d = d[-1]  # most recent
        bio["height_cm"] = _safe_float(d.get("height"))
        bio["weight_kg"] = _safe_float(d.get("weight"))
        bio["hr_max"] = _safe_float(d.get("maximum-heart-rate") or d.get("maximumHeartRate"))
        bio["vo2max_garmin"] = _safe_float(d.get("vo2-max") or d.get("vo2Max"))

    return activities, bio, prs


def parse_apple(path):
    activities = []
    bio = {}
    prs = {}

    xml_files = glob.glob(os.path.join(path, "**/export.xml"), recursive=True) or \
                glob.glob(os.path.join(path, "export.xml"))
    if not xml_files:
        err("Не найден export.xml. Убедись, что путь ведёт к папке apple_health_export.")

    # Parse XML lazily (large files)
    import xml.etree.ElementTree as ET
    context = ET.iterparse(xml_files[0], events=("end",))
    monthly_km = defaultdict(float)
    monthly_dur = defaultdict(float)
    hr_values = []

    for event, elem in context:
        if elem.tag == "Workout":
            dt = parse_date(elem.get("startDate", ""))
            wtype = elem.get("workoutActivityType", "").replace("HKWorkoutActivityType", "").lower()
            dist = _safe_float(elem.get("totalDistance"))  # km
            dur = _safe_float(elem.get("duration"))  # min
            activities.append({
                "date": dt,
                "type": wtype,
                "dist_km": round(dist, 2) if dist else 0,
                "dur_min": round(dur, 1) if dur else 0,
                "avg_hr": None,
                "max_hr": None,
                "calories": _safe_float(elem.get("totalEnergyBurned")),
                "elev_gain": None,
            })
            elem.clear()
        elif elem.tag == "Record":
            rtype = elem.get("type", "")
            if "HeartRate" in rtype and "Resting" not in rtype:
                hr_values.append(_safe_float(elem.get("value")))
            elif "RestingHeartRate" in rtype:
                bio["hr_rest"] = _safe_float(elem.get("value"))
            elif "VO2Max" in rtype:
                bio["vo2max_garmin"] = _safe_float(elem.get("value"))
            elif "BodyMass" in rtype:
                bio["weight_kg"] = _safe_float(elem.get("value"))
            elif "Height" in rtype:
                bio["height_cm"] = round((_safe_float(elem.get("value")) or 0) * 100, 1)
            elem.clear()

    if hr_values:
        bio.setdefault("hr_max", round(max(hr_values), 0))

    return activities, bio, prs


def parse_fitbit(path):
    activities = []
    bio = {}
    prs = {}

    ex_files = glob.glob(os.path.join(path, "**/exercise.csv"), recursive=True) or \
               glob.glob(os.path.join(path, "exercise.csv"))
    for fp in ex_files[:1]:
        with open(fp, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                dt = parse_date(row.get("Date") or row.get("Start Time") or "")
                dist_mi = _safe_float(row.get("Distance"))
                activities.append({
                    "date": dt,
                    "type": (row.get("Activity Type") or "workout").lower().replace(" ", "_"),
                    "dist_km": round((dist_mi or 0) * 1.60934, 2),
                    "dur_min": _safe_float(row.get("Duration (ms)") or 0) / 60000 if row.get("Duration (ms)") else _safe_float(row.get("Minutes")) or 0,
                    "avg_hr": _safe_float(row.get("Average Heart Rate")),
                    "max_hr": _safe_float(row.get("Peak Heart Rate")),
                    "calories": _safe_float(row.get("Calories Burned")),
                    "elev_gain": None,
                })

    rhr = glob.glob(os.path.join(path, "**/resting_heart_rate.csv"), recursive=True)
    if rhr:
        with open(rhr[0], newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        hrs = [_safe_float(r.get("Resting Heart Rate")) for r in rows if r.get("Resting Heart Rate")]
        if hrs:
            bio["hr_rest"] = round(mean(hrs[-30:]), 0)

    return activities, bio, prs


def parse_samsung(path):
    activities = []
    bio = {}
    prs = {}

    ex_files = glob.glob(os.path.join(path, "**/exercise.json"), recursive=True) or \
               glob.glob(os.path.join(path, "exercise.json"))
    for fp in ex_files[:1]:
        with open(fp, encoding="utf-8") as f:
            data = json.load(f)
        for a in (data if isinstance(data, list) else data.get("data", [])):
            dt = parse_date(a.get("start_time") or a.get("time") or "")
            activities.append({
                "date": dt,
                "type": (a.get("exercise_type") or a.get("type") or "workout").lower().replace(" ", "_"),
                "dist_km": round((_safe_float(a.get("distance")) or 0) / 1000, 2),
                "dur_min": round((_safe_float(a.get("duration")) or 0) / 60, 1),
                "avg_hr": _safe_float(a.get("mean_heart_rate") or a.get("avg_heart_rate")),
                "max_hr": _safe_float(a.get("max_heart_rate")),
                "calories": _safe_float(a.get("calorie")),
                "elev_gain": _safe_float(a.get("altitude_gain")),
            })

    return activities, bio, prs


def parse_amazfit(path):
    activities = []
    bio = {}
    prs = {}

    sport = glob.glob(os.path.join(path, "**/sport_data.csv"), recursive=True) or \
            glob.glob(os.path.join(path, "sport_data.csv"))
    for fp in sport[:1]:
        with open(fp, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                dt = parse_date(row.get("date") or row.get("start_time") or "")
                activities.append({
                    "date": dt,
                    "type": (row.get("type") or row.get("sport_type") or "workout").lower().replace(" ", "_"),
                    "dist_km": round((_safe_float(row.get("distance")) or 0) / 1000, 2),
                    "dur_min": round((_safe_float(row.get("active_time")) or _safe_float(row.get("duration")) or 0) / 60, 1),
                    "avg_hr": _safe_float(row.get("avg_heart_rate")),
                    "max_hr": _safe_float(row.get("max_heart_rate")),
                    "calories": _safe_float(row.get("calorie")),
                    "elev_gain": _safe_float(row.get("ascent")),
                })

    return activities, bio, prs


def parse_suunto(path):
    activities = []
    bio = {}
    prs = {}

    # Suunto exports CSV summary
    csv_files = glob.glob(os.path.join(path, "**/*.csv"), recursive=True)
    for fp in csv_files[:3]:
        try:
            with open(fp, newline="", encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            if not rows:
                continue
            cols = list(rows[0].keys())
            if not any(k in " ".join(cols).lower() for k in ["duration", "distance", "activity"]):
                continue
            for row in rows:
                dt = parse_date(row.get("Date") or row.get("Timestamp") or row.get("Time") or "")
                dist = _safe_float(row.get("Distance") or row.get("distance"))
                dur_str = row.get("Duration") or row.get("Moving time") or ""
                dur_min = _parse_duration_str(dur_str) if dur_str else 0
                activities.append({
                    "date": dt,
                    "type": (row.get("Activity type") or row.get("Sport") or "workout").lower().replace(" ", "_"),
                    "dist_km": round(dist or 0, 2),
                    "dur_min": round(dur_min, 1),
                    "avg_hr": _safe_float(row.get("Avg HR") or row.get("Avg heart rate")),
                    "max_hr": _safe_float(row.get("Max HR") or row.get("Max heart rate")),
                    "calories": _safe_float(row.get("Calories") or row.get("Energy")),
                    "elev_gain": _safe_float(row.get("Ascent") or row.get("Elevation gain")),
                })
        except Exception:
            continue

    return activities, bio, prs


def parse_coros(path):
    # Coros exports similar CSV structure to Suunto
    activities, bio, prs = parse_suunto(path)
    return activities, bio, prs


def parse_oura(path):
    activities = []
    bio = {}
    prs = {}

    act_files = glob.glob(os.path.join(path, "**/oura_activity_*.csv"), recursive=True) or \
                glob.glob(os.path.join(path, "oura_activity_*.csv"))
    for fp in act_files[:1]:
        with open(fp, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                dt = parse_date(row.get("summary_date") or row.get("date") or "")
                activities.append({
                    "date": dt,
                    "type": "daily_activity",
                    "dist_km": round((_safe_float(row.get("steps")) or 0) * 0.00075, 2),
                    "dur_min": round((_safe_float(row.get("high")) or 0) + (_safe_float(row.get("medium")) or 0), 1),
                    "avg_hr": None,
                    "max_hr": None,
                    "calories": _safe_float(row.get("cal_active")),
                    "elev_gain": None,
                })

    read_files = glob.glob(os.path.join(path, "**/oura_readiness_*.csv"), recursive=True) or \
                 glob.glob(os.path.join(path, "oura_readiness_*.csv"))
    if read_files:
        with open(read_files[0], newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        hrs = [_safe_float(r.get("resting_heart_rate")) for r in rows if r.get("resting_heart_rate")]
        if hrs:
            bio["hr_rest"] = round(mean(hrs[-30:]), 0)

    return activities, bio, prs


def _safe_float(v):
    try:
        return float(v) if v not in (None, "", "—") else None
    except:
        return None


def _parse_duration_str(s):
    """Parse 'HH:MM:SS' or 'MM:SS' to minutes."""
    parts = str(s).split(":")
    try:
        if len(parts) == 3:
            return int(parts[0]) * 60 + int(parts[1]) + int(parts[2]) / 60
        elif len(parts) == 2:
            return int(parts[0]) + int(parts[1]) / 60
    except:
        pass
    return 0


# ─── ANALYSIS ─────────────────────────────────────────────────────────────────

RUNNING_TYPES = {"running", "run", "treadmill_running", "trail_running", "track_running",
                 "indoor_running", "virtual_run", "street_running"}
STRENGTH_TYPES = {"strength_training", "strength", "weight_training", "functional_training",
                  "hiit", "crossfit", "circuit_training", "hiit_training", "indoor_cardio"}
SWIM_TYPES = {"swimming", "lap_swimming", "open_water_swimming", "pool_swimming"}
CYCLING_TYPES = {"cycling", "road_cycling", "mountain_biking", "indoor_cycling", "virtual_ride"}
YOGA_TYPES = {"yoga", "pilates", "stretching", "flexibility"}


def classify(atype):
    t = str(atype).lower()
    if any(k in t for k in ["run", "jog", "treadmill"]):
        return "running"
    if any(k in t for k in ["strength", "hiit", "weight", "functional", "crossfit", "circuit"]):
        return "strength"
    if any(k in t for k in ["swim", "pool", "open_water"]):
        return "swimming"
    if any(k in t for k in ["cycl", "bike", "ride", "veloc"]):
        return "cycling"
    if any(k in t for k in ["yoga", "pilates", "stretch"]):
        return "yoga"
    if any(k in t for k in ["walk", "hike", "hiking"]):
        return "walking"
    return "other"


def analyze(activities, bio, prs):
    if not activities:
        return {"error": "Нет данных об активностях. Проверь путь и формат файлов."}

    # Filter valid, sort by date
    acts = [a for a in activities if a.get("date")]
    acts.sort(key=lambda a: a["date"])

    if not acts:
        return {"error": "Не удалось распознать даты активностей."}

    date_first = acts[0]["date"].strftime("%Y-%m-%d")
    date_last  = acts[-1]["date"].strftime("%Y-%m-%d")
    total_days = max((acts[-1]["date"] - acts[0]["date"]).days, 1)
    total_weeks = total_days / 7

    # By category
    by_cat = defaultdict(list)
    for a in acts:
        by_cat[classify(a["type"])].append(a)

    # Monthly volumes (last 24 months)
    monthly_km = defaultdict(float)
    monthly_dur = defaultdict(float)
    monthly_count = defaultdict(int)
    for a in acts:
        ym = a["date"].strftime("%Y-%m")
        monthly_km[ym]    += a.get("dist_km") or 0
        monthly_dur[ym]   += a.get("dur_min") or 0
        monthly_count[ym] += 1

    # Last 4 weeks stats
    cutoff_4w = acts[-1]["date"] - datetime.timedelta(weeks=4)
    cutoff_3m = acts[-1]["date"] - datetime.timedelta(days=90)
    last4w = [a for a in acts if a["date"] >= cutoff_4w]
    last3m = [a for a in acts if a["date"] >= cutoff_3m]

    runs = by_cat["running"]
    runs_with_dist = [r for r in runs if r["dist_km"] > 0.5 and r["dur_min"] > 5]

    # Best efforts for VO2max via Daniels
    vo2_estimates = []
    best_by_dist = {}  # key: round(km) → fastest
    for r in runs_with_dist:
        dk = round(r["dist_km"])
        t_sec = r["dur_min"] * 60
        if dk not in best_by_dist or t_sec < best_by_dist[dk]["t"]:
            best_by_dist[dk] = {"t": t_sec, "dist": r["dist_km"], "date": r["date"].strftime("%Y-%m-%d")}

    for dk, bd in best_by_dist.items():
        if 3 <= bd["dist"] <= 42.3:
            v = vo2max_daniels(bd["dist"], bd["t"])
            if v:
                vo2_estimates.append(v)

    # VO2max via Uth-Sørensen if HR data available
    vo2_uth = None
    hr_max  = bio.get("hr_max")
    hr_rest = bio.get("hr_rest")
    if not hr_max:
        all_max_hrs = [a["max_hr"] for a in acts if a.get("max_hr")]
        hr_max = max(all_max_hrs) if all_max_hrs else None
    if not hr_rest:
        all_avg_hrs = [a["avg_hr"] for a in acts if a.get("avg_hr")]
        # estimate rest as min of avg HR (rough)
        hr_rest = min(all_avg_hrs) if all_avg_hrs else None
    if hr_max and hr_rest:
        vo2_uth = vo2max_uth(hr_max, hr_rest)
        if vo2_uth:
            vo2_estimates.append(vo2_uth * 0.85)  # Uth overestimates ~15%

    vo2max_est = round(median(vo2_estimates), 1) if vo2_estimates else None

    # Weekly averages
    act_per_week = round(len(acts) / total_weeks, 1) if total_weeks else 0
    km_per_week  = round(sum(a["dist_km"] or 0 for a in acts) / total_weeks, 1) if total_weeks else 0
    last4w_pw    = round(len(last4w) / 4, 1)
    last4w_km_pw = round(sum(a["dist_km"] or 0 for a in last4w) / 4, 1)

    # Type distribution
    type_counts = {k: len(v) for k, v in by_cat.items()}
    type_km = {k: round(sum(a["dist_km"] or 0 for a in v), 0) for k, v in by_cat.items()}
    type_dur = {k: round(sum(a["dur_min"] or 0 for a in v) / 60, 1) for k, v in by_cat.items()}

    # HR zone distribution
    # Prefer per-activity zone_times if available (Garmin exports hrTimeInZone_N)
    zone_min = {"z1": 0.0, "z2": 0.0, "z3": 0.0, "z4": 0.0, "z5": 0.0}
    has_zone_times = any(a.get("zone_times") for a in acts)
    if has_zone_times:
        for a in acts:
            zt = a.get("zone_times", {})
            zone_min["z1"] += zt.get("z1", 0)
            zone_min["z2"] += zt.get("z2", 0)
            zone_min["z3"] += zt.get("z3", 0)
            zone_min["z4"] += zt.get("z4", 0)
            zone_min["z5"] += zt.get("z5", 0)
        zone_counts = {k: round(v / 60, 1) for k, v in zone_min.items()}  # → hours
        zone_unit = "hours"
    else:
        zone_counts = {"z1": 0, "z2": 0, "z3": 0, "z4": 0, "z5": 0, "unknown": 0}
        zone_unit = "count"
        zones_cfg = bio.get("zones", {})
        if zones_cfg and hr_max:
            for a in acts:
                hr = a.get("avg_hr")
                if not hr:
                    zone_counts["unknown"] += 1
                    continue
                if zones_cfg.get("z5") and hr >= zones_cfg["z5"]:
                    zone_counts["z5"] += 1
                elif zones_cfg.get("z4") and hr >= zones_cfg["z4"]:
                    zone_counts["z4"] += 1
                elif zones_cfg.get("z3") and hr >= zones_cfg["z3"]:
                    zone_counts["z3"] += 1
                elif zones_cfg.get("z2") and hr >= zones_cfg["z2"]:
                    zone_counts["z2"] += 1
                else:
                    zone_counts["z1"] += 1

    # Flags
    flags = []
    months_no_strength = _months_without(by_cat.get("strength", []), acts[-1]["date"], 3)
    if months_no_strength:
        flags.append(f"Нет силовых тренировок {months_no_strength} мес.")
    if type_counts.get("running", 0) > 0:
        high_int = zone_counts.get("z4", 0) + zone_counts.get("z5", 0)
        low_int  = zone_counts.get("z1", 0) + zone_counts.get("z2", 0)
        total_hr_known = high_int + low_int + zone_counts.get("z3", 0)
        if total_hr_known > 10:
            hi_pct = high_int / total_hr_known * 100
            if hi_pct > 40:
                flags.append(f"Слишком много высокоинт. тренировок ({hi_pct:.0f}% Z4-Z5) — риск перетрена")
            if total_hr_known > 0 and low_int / total_hr_known < 0.5:
                flags.append("Мало аэробного объёма (Z1-Z2 < 50%) — риск плато VO2max")

    # Volume drop
    mths = sorted(monthly_km.keys())
    if len(mths) >= 3:
        prev3 = mean([monthly_km[m] for m in mths[-4:-1]])
        curr  = monthly_km[mths[-1]]
        if prev3 > 0 and curr < prev3 * 0.6:
            flags.append(f"Объём упал на {(1 - curr/prev3)*100:.0f}% в {mths[-1]}")
        if prev3 > 0 and curr > prev3 * 1.5:
            flags.append(f"Объём вырос на {(curr/prev3-1)*100:.0f}% в {mths[-1]} — риск перегрузки")

    # Histogram last 12 months
    hist = monthly_histogram(monthly_km, 12)

    # PRs from data
    if not prs and runs_with_dist:
        # Build from activities
        for dk, bd in best_by_dist.items():
            if 1 <= bd["dist"] <= 42.5:
                prs[f"{dk}км"] = {
                    "time": fmt_time(bd["t"]),
                    "pace": fmt_pace(bd["t"] / bd["dist"] / 60 if bd["dist"] else None),
                    "date": bd["date"],
                }

    # Recent 3m trend (run km vs prior 3m)
    prev3m_cutoff = acts[-1]["date"] - datetime.timedelta(days=180)
    prev3m = [a for a in acts if prev3m_cutoff <= a["date"] < cutoff_3m]
    trend_note = ""
    if prev3m and last3m:
        prev_km = sum(a["dist_km"] or 0 for a in prev3m) / 3
        curr_km = sum(a["dist_km"] or 0 for a in last3m) / 3
        if prev_km:
            delta = (curr_km - prev_km) / prev_km * 100
            trend_note = f"Объём за последние 3 мес: {curr_km:.0f} км/мес ({'+' if delta >= 0 else ''}{delta:.0f}% к предыдущим 3 мес)"

    result = {
        "period": {"from": date_first, "to": date_last, "days": total_days},
        "bio": {k: v for k, v in bio.items() if v is not None},
        "summary": {
            "total_activities": len(acts),
            "avg_per_week": act_per_week,
            "avg_km_week": km_per_week,
            "last4w_per_week": last4w_pw,
            "last4w_km_week": last4w_km_pw,
        },
        "by_type": {
            "count": type_counts,
            "km": type_km,
            "hours": type_dur,
        },
        "vo2max": {
            "device": bio.get("vo2max_garmin"),
            "estimated": vo2max_est,
            "method": "VDOT(Daniels)+Uth-Sørensen" if vo2_estimates else None,
        },
        "hr": {
            "rest": hr_rest,
            "max":  hr_max,
            "zone_unit": zone_unit if has_zone_times else "count",
            "zones_dist": {k: round(v, 1) for k, v in zone_counts.items() if v > 0},
        },
        "prs": prs,
        "monthly_hist": hist,
        "trend": trend_note,
        "flags": flags,
    }
    return result


def _months_without(activity_list, reference_date, threshold_months):
    if not activity_list:
        # never done this type
        return 99
    last = max(a["date"] for a in activity_list)
    delta = (reference_date - last).days / 30
    return round(delta, 0) if delta >= threshold_months else 0


# ─── MAIN ─────────────────────────────────────────────────────────────────────

PARSERS = {
    "garmin":  parse_garmin,
    "whoop":   parse_whoop,
    "polar":   parse_polar,
    "suunto":  parse_suunto,
    "apple":   parse_apple,
    "fitbit":  parse_fitbit,
    "coros":   parse_coros,
    "amazfit": parse_amazfit,
    "zepp":    parse_amazfit,
    "samsung": parse_samsung,
    "oura":    parse_oura,
}

if __name__ == "__main__":
    if len(sys.argv) < 3:
        err("Использование: analyzer.py <ПУТЬ> <УСТРОЙСТВО>")

    path   = os.path.expanduser(sys.argv[1])
    device = sys.argv[2].lower().strip()

    if not os.path.exists(path):
        err(f"Путь не найден: {path}")

    parser_fn = PARSERS.get(device)
    if not parser_fn:
        err(f"Неизвестное устройство: {device}. Допустимые: {', '.join(PARSERS)}")

    try:
        activities, bio, prs = parser_fn(path)
    except Exception as e:
        err(f"Ошибка парсинга ({device}): {e}")

    result = analyze(activities, bio, prs)

    # Compact output — no indent, no extra whitespace
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
