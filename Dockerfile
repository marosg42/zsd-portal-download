# Use Python 3.12 base image
FROM python:3.12-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

# Install system dependencies including Chrome
RUN apt update && apt install -y     wget     gnupg     unzip     curl     ca-certificates     apt-transport-https     && wget -q -O - https://dl.google.com/linux/linux_signing_key.pub | gpg --dearmor -o /usr/share/keyrings/googlechrome-linux-keyring.gpg     && echo "deb [arch=amd64 signed-by=/usr/share/keyrings/googlechrome-linux-keyring.gpg] http://dl.google.com/linux/chrome/deb/ stable main" > /etc/apt/sources.list.d/google-chrome.list     && apt update     && apt install -y google-chrome-stable     && rm -rf /var/lib/apt/lists/*

# Get Chrome version and install matching ChromeDriver
RUN CHROME_VERSION=$(google-chrome --version | grep -oP '(?<=Chrome )[0-9]+')     && echo "Chrome version: $CHROME_VERSION"     && wget -O /tmp/chromedriver-linux64.zip "https://storage.googleapis.com/chrome-for-testing-public/${CHROME_VERSION}.0.7258.68/linux64/chromedriver-linux64.zip"     && unzip /tmp/chromedriver-linux64.zip -d /tmp/     && mv /tmp/chromedriver-linux64/chromedriver /usr/local/bin/chromedriver     && chmod +x /usr/local/bin/chromedriver     && rm -rf /tmp/chromedriver*

# Install uv
RUN pip install uv

# Set working directory
WORKDIR /app

# Copy project files
COPY pyproject.toml uv.lock ./

# Install Python dependencies
RUN uv sync --frozen

# Copy source code
COPY download_data.py ./

# Create downloads directory
RUN mkdir -p /app/downloads

# Set proper permissions
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Set environment variables for headless Chrome
ENV DISPLAY=:99

# Default to bash shell for interactive use
CMD ["/bin/bash"]
