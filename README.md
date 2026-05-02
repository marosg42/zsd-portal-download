# ZSD Data Downloader

Downloads electricity interval data from the Slovak electricity distributor portal (diportal.sk).

Not a single line of code was written by a meatbag. This file was lightly edited by a human.

## Requirements

- Python 3.12+ with [uv](https://docs.astral.sh/uv/)
- Chrome browser
- Valid credentials for diportal.sk

## Setup

### 1. Configure credentials

Create a `.env` file:

```bash
PORTAL_USER=your_email@example.com
PORTAL_PASSWORD=your_password
```

### 2. Run

```bash
uv run download_data.py YYYY MM
```

Example:

```bash
uv run download_data.py 2026 04
```

Files are saved to `./downloads/` as `export-YYYY-MM-<EIC>.xls`.

## Notes

- A browser window will open. If a CAPTCHA appears, solve it — the script waits up to 2 minutes.
- The portal defaults to the current month in its calendar, so navigating far back takes a moment.

## How It Works

1. Authenticates with diportal.sk using your credentials
2. Discovers all EIC codes in your account table
3. Navigates the calendar to the requested month/year
4. Downloads interval data for each EIC
5. Renames files to `export-YYYY-MM-EIC.xls`

## Special thanks to Claude Code 🤖

I have never worked with Selenium and after this project it is still true but I have a working project using Selenium. 😀
