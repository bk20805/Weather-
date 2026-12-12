# SkyScope Weather

A weather exploration app built with Flask, SQLite and the Open-Meteo APIs. It demonstrates live weather lookup, historical weather searches, full CRUD persistence, validation, error handling and CSV/JSON exports.

## Features

- Search current weather by city, town, postal code or landmark.
- Current temperature, feels-like temperature, humidity, wind, precipitation and a five-day outlook.
- Historical daily weather searches with start/end date validation.
- SQLite persistence for every historical search.
- Read, update and delete saved searches.
- CSV and JSON exports of saved database records.
- OpenStreetMap location link and YouTube location-video search.
- API timeout, HTTP and connection error handling.
- Responsive interface.

## Tech stack

- Python 3 and Flask
- SQLite (Python standard library)
- Open-Meteo Geocoding API, Forecast API and Historical Weather API
- OpenStreetMap and YouTube search links
- HTML, CSS and Jinja templates

## Run locally

1. Install Python 3.10 or newer.
2. Clone this repository and open its directory.
3. Create and activate a virtual environment:

   **Windows**
   ```powershell
   py -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

   **macOS/Linux**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

4. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
5. Start the application:
   ```bash
   python app.py
   ```
6. Open http://127.0.0.1:5000

The SQLite database (`weather.db`) is created automatically on first run.

## Database design

`weather_searches` stores the resolved location name, country, coordinates, requested date range, aggregate temperature metrics, complete daily weather payload as JSON, and timestamps.

- **Create:** submit a location and historical date range.
- **Read:** browse all saved searches or open an individual record.
- **Update:** edit a saved location/date range; the location is re-geocoded and weather data is fetched again before the record is updated.
- **Delete:** remove a saved record after confirmation.

## Validation and error handling

- Location input is trimmed and length-checked, then verified through Open-Meteo geocoding.
- Dates must be valid ISO dates, start must not exceed end, the range is limited to 366 days, historical data must begin in 1940 or later and end before today.
- External API calls have a 12-second timeout and handle connection, HTTP and malformed-response errors.
- SQL statements use parameterized queries.

## API integrations

- [Open-Meteo Geocoding](https://open-meteo.com/en/docs/geocoding-api)
- [Open-Meteo Forecast](https://open-meteo.com/en/docs)
- [Open-Meteo Historical Weather](https://open-meteo.com/en/docs/historical-weather-api)
- OpenStreetMap map link generated from the geocoded coordinates.
- YouTube location-video search link generated from the selected place.

Open-Meteo is used without an API key for this project. Check its current terms and attribution requirements before public deployment.

## Export

Use the CSV and JSON links on the Weather History page. Exports include all saved records and their summary fields; the full daily weather payload is included in JSON.

## Before submitting

- Replace `[Your Name]` in `templates/base.html` and `templates/index.html`.
- Confirm the PM Accelerator description/link against the company's current LinkedIn page and adjust the wording if needed.
- Test both current weather and historical search using a location with available historical data.
- Record a 1–2 minute demo showing current weather, creating a historical search, viewing/editing/deleting a record and downloading an export.
- Set the GitHub repository public for evaluation (or invite the addresses listed in the assessment).
- Do not commit `weather.db`, `.env` or secret keys.

## Suggested demo flow

1. Search Toronto on the Today page and point out live conditions and the five-day outlook.
2. Open Weather History and create a historical search for a past date range.
3. Open the saved record and show the daily breakdown.
4. Edit the record, then demonstrate deletion on a test record.
5. Download CSV and JSON exports.
6. Briefly show `app.py`, the SQLite schema and the API helper/error handling.
