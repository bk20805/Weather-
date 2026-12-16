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

## Database design

`weather_searches` stores the resolved location name, country, coordinates, requested date range, aggregate temperature metrics, complete daily weather payload as JSON, and timestamps.

- **Create:** submit a location and historical date range.
- **Read:** browse all saved searches or open an individual record.
- **Update:** edit a saved location/date range; the location is re-geocoded and weather data is fetched again before the record is updated.
- **Delete:** remove a saved record after confirmation.
