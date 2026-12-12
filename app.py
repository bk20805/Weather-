import csv
import io
import json
import os
import re
import sqlite3
from datetime import date, datetime
from urllib.parse import quote
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, Response
import requests

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key")
DATABASE = os.environ.get("DATABASE_PATH", "weather.db")
GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
WEATHER_URL = "https://api.open-meteo.com/v1/forecast"
ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
TIMEOUT = 12

WEATHER_CODES = {
    0: "Clear sky", 1: "Mainly clear", 2: "Partly cloudy", 3: "Overcast",
    45: "Fog", 48: "Depositing rime fog", 51: "Light drizzle", 53: "Drizzle",
    55: "Dense drizzle", 56: "Freezing drizzle", 57: "Dense freezing drizzle",
    61: "Slight rain", 63: "Moderate rain", 65: "Heavy rain",
    66: "Light freezing rain", 67: "Heavy freezing rain", 71: "Slight snow",
    73: "Moderate snow", 75: "Heavy snow", 77: "Snow grains",
    80: "Rain showers", 81: "Moderate rain showers", 82: "Violent rain showers",
    85: "Snow showers", 86: "Heavy snow showers", 95: "Thunderstorm",
    96: "Thunderstorm with hail", 99: "Thunderstorm with heavy hail"
}

def db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with db() as conn:
        conn.execute("""
        CREATE TABLE IF NOT EXISTS weather_searches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            location_name TEXT NOT NULL,
            country TEXT,
            latitude REAL NOT NULL,
            longitude REAL NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            average_temp REAL,
            min_temp REAL,
            max_temp REAL,
            weather_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        )
        """)
        conn.commit()

def api_get(url, params):
    try:
        response = requests.get(url, params=params, timeout=TIMEOUT)
        response.raise_for_status()
        return response.json()
    except requests.Timeout:
        raise RuntimeError("The weather service took too long to respond. Please try again.")
    except requests.HTTPError:
        raise RuntimeError("The weather service could not process that request. Check the location and dates.")
    except requests.RequestException:
        raise RuntimeError("Could not connect to the weather service. Check your internet connection.")
    except ValueError:
        raise RuntimeError("The weather service returned an unreadable response.")

def geocode_location(query):
    query = (query or "").strip()
    if len(query) < 2 or len(query) > 120:
        raise ValueError("Enter a location between 2 and 120 characters.")
    # Accept decimal GPS coordinates directly (latitude, longitude).
    coordinate_match = re.fullmatch(r"\s*(-?\d{1,2}(?:\.\d+)?)\s*[,; ]\s*(-?\d{1,3}(?:\.\d+)?)\s*", query)
    if coordinate_match:
        latitude, longitude = map(float, coordinate_match.groups())
        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise ValueError("GPS coordinates must be within latitude −90 to 90 and longitude −180 to 180.")
        return {"name": f"{latitude:.4f}, {longitude:.4f}", "country": "GPS coordinates",
                "latitude": latitude, "longitude": longitude, "admin1": ""}
    data = api_get(GEOCODING_URL, {"name": query, "count": 1, "language": "en", "format": "json"})
    results = data.get("results") or []
    if not results:
        raise ValueError(f"We couldn't find “{query}”. Try a city, town, postal code or landmark.")
    place = results[0]
    return {
        "name": place.get("name", query),
        "country": place.get("country", ""),
        "latitude": float(place["latitude"]),
        "longitude": float(place["longitude"]),
        "admin1": place.get("admin1", "")
    }

def validate_dates(start, end):
    try:
        start_d = date.fromisoformat(start)
        end_d = date.fromisoformat(end)
    except (TypeError, ValueError):
        raise ValueError("Choose valid start and end dates.")
    if start_d > end_d:
        raise ValueError("The start date must be on or before the end date.")
    if (end_d - start_d).days > 365:
        raise ValueError("Choose a date range of 366 days or less.")
    if end_d >= date.today():
        raise ValueError("Historical searches must end before today. Use the live weather panel for current conditions.")
    if start_d < date(1940, 1, 1):
        raise ValueError("Historical weather is available from 1940 onward.")
    return start_d, end_d

def fetch_historical_weather(place, start, end):
    data = api_get(ARCHIVE_URL, {
        "latitude": place["latitude"], "longitude": place["longitude"],
        "start_date": start, "end_date": end,
        "daily": "temperature_2m_max,temperature_2m_min,temperature_2m_mean,precipitation_sum",
        "timezone": "auto"
    })
    daily = data.get("daily", {})
    dates = daily.get("time", [])
    if not dates:
        raise RuntimeError("No historical weather data was returned for this location and date range.")
    rows = []
    for i, day in enumerate(dates):
        rows.append({
            "date": day,
            "max": daily.get("temperature_2m_max", [None] * len(dates))[i],
            "min": daily.get("temperature_2m_min", [None] * len(dates))[i],
            "mean": daily.get("temperature_2m_mean", [None] * len(dates))[i],
            "precipitation": daily.get("precipitation_sum", [None] * len(dates))[i]
        })
    means = [r["mean"] for r in rows if r["mean"] is not None]
    mins = [r["min"] for r in rows if r["min"] is not None]
    maxs = [r["max"] for r in rows if r["max"] is not None]
    summary = {
        "average_temp": round(sum(means) / len(means), 1) if means else None,
        "min_temp": round(min(mins), 1) if mins else None,
        "max_temp": round(max(maxs), 1) if maxs else None
    }
    return rows, summary

def get_live_weather(place):
    data = api_get(WEATHER_URL, {
        "latitude": place["latitude"], "longitude": place["longitude"],
        "current": "temperature_2m,relative_humidity_2m,apparent_temperature,is_day,precipitation,weather_code,wind_speed_10m",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min",
        "forecast_days": 5, "timezone": "auto"
    })
    current = data.get("current", {})
    daily = data.get("daily", {})
    return {
        "temperature": current.get("temperature_2m"),
        "feels_like": current.get("apparent_temperature"),
        "humidity": current.get("relative_humidity_2m"),
        "wind": current.get("wind_speed_10m"),
        "precipitation": current.get("precipitation"),
        "description": WEATHER_CODES.get(current.get("weather_code"), "Weather unavailable"),
        "time": current.get("time", ""),
        "forecast": [
            {"date": d, "code": WEATHER_CODES.get(c, "Unknown"),
             "max": hi, "min": lo}
            for d, c, hi, lo in zip(
                daily.get("time", []), daily.get("weather_code", []),
                daily.get("temperature_2m_max", []), daily.get("temperature_2m_min", [])
            )
        ]
    }

def record_to_dict(row):
    item = dict(row)
    item["weather"] = json.loads(item.pop("weather_json"))
    return item

@app.route("/", methods=["GET", "POST"])
def index():
    live = None
    place = None
    map_url = None
    youtube_url = None
    if request.method == "POST":
        query = request.form.get("location", "")
        try:
            place = geocode_location(query)
            live = get_live_weather(place)
            map_url = f"https://www.openstreetmap.org/?mlat={place['latitude']}&mlon={place['longitude']}#map=11/{place['latitude']}/{place['longitude']}"
            youtube_url = "https://www.youtube.com/results?search_query=" + quote(place["name"] + " " + place["country"] + " travel")
        except (ValueError, RuntimeError, KeyError) as exc:
            flash(str(exc), "error")
    with db() as conn:
        recent = conn.execute("SELECT * FROM weather_searches ORDER BY created_at DESC LIMIT 5").fetchall()
    return render_template("index.html", live=live, place=place, map_url=map_url,
                           youtube_url=youtube_url, recent=recent)

@app.route("/searches", methods=["GET", "POST"])
def searches():
    if request.method == "POST":
        try:
            place = geocode_location(request.form.get("location", ""))
            start, end = validate_dates(request.form.get("start_date"), request.form.get("end_date"))
            rows, summary = fetch_historical_weather(place, start.isoformat(), end.isoformat())
            payload = {"daily": rows, "units": {"temperature": "°C", "precipitation": "mm"}}
            with db() as conn:
                cursor = conn.execute("""
                    INSERT INTO weather_searches
                    (location_name,country,latitude,longitude,start_date,end_date,average_temp,min_temp,max_temp,weather_json)
                    VALUES (?,?,?,?,?,?,?,?,?,?)
                """, (place["name"], place["country"], place["latitude"], place["longitude"],
                      start.isoformat(), end.isoformat(), summary["average_temp"],
                      summary["min_temp"], summary["max_temp"], json.dumps(payload)))
                conn.commit()
                new_id = cursor.lastrowid
            flash("Historical weather search saved successfully.", "success")
            return redirect(url_for("detail", record_id=new_id))
        except (ValueError, RuntimeError, KeyError, sqlite3.Error) as exc:
            flash(str(exc), "error")
    with db() as conn:
        records = conn.execute("SELECT * FROM weather_searches ORDER BY created_at DESC").fetchall()
    return render_template("searches.html", records=records, today=date.today().isoformat())

@app.route("/searches/<int:record_id>")
def detail(record_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM weather_searches WHERE id=?", (record_id,)).fetchone()
    if not row:
        flash("That saved search could not be found.", "error")
        return redirect(url_for("searches"))
    record = record_to_dict(row)
    return render_template("detail.html", record=record)

@app.route("/searches/<int:record_id>/edit", methods=["GET", "POST"])
def edit(record_id):
    with db() as conn:
        row = conn.execute("SELECT * FROM weather_searches WHERE id=?", (record_id,)).fetchone()
    if not row:
        flash("That saved search could not be found.", "error")
        return redirect(url_for("searches"))
    record = record_to_dict(row)
    if request.method == "POST":
        try:
            place = geocode_location(request.form.get("location", ""))
            start, end = validate_dates(request.form.get("start_date"), request.form.get("end_date"))
            rows, summary = fetch_historical_weather(place, start.isoformat(), end.isoformat())
            payload = {"daily": rows, "units": {"temperature": "°C", "precipitation": "mm"}}
            with db() as conn:
                conn.execute("""
                    UPDATE weather_searches SET location_name=?,country=?,latitude=?,longitude=?,
                    start_date=?,end_date=?,average_temp=?,min_temp=?,max_temp=?,weather_json=?,
                    updated_at=CURRENT_TIMESTAMP WHERE id=?
                """, (place["name"], place["country"], place["latitude"], place["longitude"],
                      start.isoformat(), end.isoformat(), summary["average_temp"],
                      summary["min_temp"], summary["max_temp"], json.dumps(payload), record_id))
                conn.commit()
            flash("Saved search updated.", "success")
            return redirect(url_for("detail", record_id=record_id))
        except (ValueError, RuntimeError, KeyError, sqlite3.Error) as exc:
            flash(str(exc), "error")
    return render_template("edit.html", record=record, today=date.today().isoformat())

@app.route("/searches/<int:record_id>/delete", methods=["POST"])
def delete(record_id):
    with db() as conn:
        cursor = conn.execute("DELETE FROM weather_searches WHERE id=?", (record_id,))
        conn.commit()
    flash("Search deleted." if cursor.rowcount else "Record was not found.", "success" if cursor.rowcount else "error")
    return redirect(url_for("searches"))

@app.route("/export/<fmt>")
def export(fmt):
    if fmt not in ("csv", "json"):
        return "Unsupported export format", 400
    with db() as conn:
        rows = conn.execute("SELECT * FROM weather_searches ORDER BY created_at DESC").fetchall()
    records = [record_to_dict(row) for row in rows]
    if fmt == "json":
        return Response(json.dumps(records, indent=2), mimetype="application/json",
                        headers={"Content-Disposition": "attachment; filename=skyscope-weather.json"})
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["id", "location", "country", "latitude", "longitude", "start_date",
                     "end_date", "average_temp_c", "min_temp_c", "max_temp_c", "created_at"])
    for r in records:
        writer.writerow([r["id"], r["location_name"], r["country"], r["latitude"], r["longitude"],
                         r["start_date"], r["end_date"], r["average_temp"], r["min_temp"],
                         r["max_temp"], r["created_at"]])
    return Response("\ufeff" + output.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=skyscope-weather.csv"})

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="We couldn't find that page."), 404

@app.errorhandler(500)
def server_error(_):
    return render_template("error.html", code=500, message="Something went wrong. Please try again."), 500

init_db()

if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=int(os.environ.get("PORT", 5000)))
