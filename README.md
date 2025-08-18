# ZSD Data Downloader

Automated Docker-based solution for downloading electricity interval data from the Slovak electricity distributor portal (diportal.sk).

Not a single line of code was written by a meatbag. This file was lightly edited by a human.

## Features

- **🐳 Docker-ready**: Run anywhere with Docker - no browser installation needed
- **🤖 Anti-detection**: Headless Chrome stealth mode
- **⚡ Fully automated**: Login, EIC selection, calendar navigation, and data export
- **📊 Multi-EIC support**: Automatically processes all available EIC codes
- **📅 Smart navigation**: Calendar traversal with Slovak month names
- **🍪 Cookie handling**: Automatic cookie consent rejection
- **📁 Proper naming**: Downloads as `export-YYYY-MM-EIC.xls`

## Requirements

**Docker Only** (Recommended):

- Docker
- Valid credentials for diportal.sk
- **No browser or Python installation required on host**

*Alternative - Local Development:*

- Python 3.12+ with uv
- Chrome browser
- Valid credentials for diportal.sk

## Quick Start

### 1. Configure Credentials

Create a `.env` file:

```bash
PORTAL_USER=your_email@example.com
PORTAL_PASSWORD=your_password
```

### 2. Build & Run

```bash
# Build the image
docker build -t zsd-downloader .

# Download data (creates ./downloads directory)
docker run --rm \
  -v $(pwd)/downloads:/app/downloads \
  -v ./.env:/app/.env:ro \
  zsd-downloader \
  uv run download_data.py <YYYY> <MM>
```

### 3. Check Results

```bash
ls -la downloads/
# Should show: export-2025-01-<EIC>*.xls files
```

## Usage Examples

```bash
docker run --rm -v $(pwd)/downloads:/app/downloads -v ./.env:/app/.env:ro zsd-downloader uv run download_data.py 2025 02
```

## Local Development (Alternative)

```bash
uv run download_data.py YYYY MM
```

In this case:

- existing Chrome installation is used and all screens are visible
- files are downloaded to the current directory.

## Expected Output

The script downloads Excel files for each EIC code in your account:

```bash
downloads/
├── export-2025-01-<EIC1>.xls  (369KB)
├── export-2025-01-<EIC2>.xls  (369KB)
└── export-2025-02-<EIC1>.xls  (if multiple months)
```

Each file contains electricity interval data for the specific EIC and time period.

## Troubleshooting

### Known Issues

**"Warning: Still on login page after 15 seconds"**

- The portal uses anti-bot detection and sometimes it prevents login
- **Solution**: Simply run the command again - usually succeeds on 2nd attempt


### Success Indicators

```
✅ Login successful, redirected to: https://www.diportal.sk/portal/#/verejne/vitajte
✅ Found rows with EIC data
✅ Navigated to correct month
✅ Successfully downloaded and renamed 'export.xls' to 'export-2025-01-<EIC>.xls'
✅ Completed downloading data
```

## How It Works

1. **🚀 Launches** headless Chrome in Docker container
2. **🔐 Authenticates** with diportal.sk using your credentials
3. **🔍 Discovers** all EIC codes in your account table
4. **📅 Navigates** calendar to requested month/year
5. **📥 Downloads** interval data for each EIC
6. **📝 Renames** files to `export-YYYY-MM-EIC.xls` format

## Technical Details

- **Container**: Python 3.12 + Chrome 139 + ChromeDriver
- **Anti-detection**: Stealth mode, custom user agents, automation masking
- **Localization**: Slovak month names (`Január`, `Február`, etc.)
- **File management**: Automatic download and renaming
- **Security**: Runs as non-root user in container

## Special thanks to Claude Code 🤖

I have never worked with Selenium and after this project it is still true but I have a working project using Selenium. 😀
