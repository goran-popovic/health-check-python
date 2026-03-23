# Python Health Check

A lightweight uptime monitor written in Python. It periodically checks a list of URLs and reports whether each one is up or down, how long it took to respond, and what HTTP status code was returned.

## Features

- Checks multiple URLs **concurrently** using threads
- Configurable check interval via environment variables
- Per-request **timeout** so a hanging server never blocks the whole checker
- Results printed to the terminal with timestamps

## Requirements

- Python 3.12+

## Setup

1. Clone the repository:
   ```
   git clone <repo-url>
   cd python-health-check
   ```

2. Create and activate a virtual environment:
   ```
   python -m venv venv

   # Windows
   venv\Scripts\activate

   # Mac/Linux
   source venv/bin/activate
   ```

3. Install dependencies:
   ```
   pip install -r requirements.txt
   ```

4. Copy the example env file and configure it:
   ```
   cp .env.example .env
   ```

5. Edit `.env` with your targets and preferred interval.

## Configuration

All configuration is done via the `.env` file:

| Variable | Description | Example |
|---|---|---|
| `CHECK_INTERVAL_SECONDS` | How often to run checks | `30` |
| `TARGETS` | Comma-separated list of `Name=URL` pairs | `Google=https://www.google.com,GitHub=https://github.com` |

## Running

```
python main.py
```

Example output:
```
Python Health Check starting...
Monitoring 2 targets every 30s

--- Checking at 12:00:00 ---
[OK]   Google (https://www.google.com) |200 |312ms
[OK]   GitHub (https://github.com) |200 |451ms
```

Stop with `Ctrl+C`.

## Running Tests

```
pytest -v
```

## Project Structure

```
python-health-check/
    main.py              — entry point, main loop
    requirements.txt     — dependencies (dotenv, requests, pytest)
    .env.example         — configuration template
    checker/
        checker.py       — Target and Result dataclasses, check() and check_all()
        test_checker.py
    config/
        config.py        — loads and parses environment variables
        test_config.py
```
