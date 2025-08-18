#!/usr/bin/env python3
"""
Script to download electricity data from Slovak distributor portal.
Usage: python download_data.py YYYY MM
"""

import sys
import os
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Slovak month names mapping
SLOVAK_MONTHS = {
    1: "Január",
    2: "Február",
    3: "Marec",
    4: "Apríl",
    5: "Máj",
    6: "Jún",
    7: "Júl",
    8: "August",
    9: "September",
    10: "Október",
    11: "November",
    12: "December",
}


class ZSDDataDownloader:
    def __init__(self):
        self.driver = None
        self.wait = None
        self.detected_eic_pattern = None
        self.eic_search_text = (
            "24ZZS"  # Default search text, will be updated after detection
        )

    def setup_driver(self):
        """Setup Chrome WebDriver"""
        # Check if running in container/headless environment
        is_container = os.getenv("DISPLAY") == ":99" or os.getenv("CONTAINER") == "true"

        # Set download directory: use /app/downloads in container, current dir locally
        if is_container:
            download_dir = "/app/downloads"
        else:
            download_dir = os.path.abspath(os.getcwd())

        print(f"Chrome download directory set to: {download_dir}")

        chrome_options = ChromeOptions()

        if is_container:
            # Container-specific options - comprehensive for Docker
            chrome_options.add_argument("--headless=new")  # Use new headless mode
            chrome_options.add_argument("--window-size=1920,1080")
            chrome_options.add_argument("--disable-gpu")
            chrome_options.add_argument("--disable-dev-shm-usage")
            chrome_options.add_argument("--disable-extensions")
            chrome_options.add_argument("--disable-plugins")
            chrome_options.add_argument("--disable-images")
            chrome_options.add_argument("--disable-default-apps")
            chrome_options.add_argument("--disable-background-timer-throttling")
            chrome_options.add_argument("--disable-backgrounding-occluded-windows")
            chrome_options.add_argument("--disable-renderer-backgrounding")
            chrome_options.add_argument("--disable-features=TranslateUI")
            chrome_options.add_argument("--disable-ipc-flooding-protection")
            chrome_options.add_argument("--disable-web-security")
            chrome_options.add_argument("--allow-running-insecure-content")
            chrome_options.add_argument("--remote-debugging-port=0")
            # Add user agent to avoid bot detection
            chrome_options.add_argument(
                "--user-agent=Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/139.0.0.0 Safari/537.36"
            )
        else:
            # Local/desktop options
            chrome_options.add_argument("--start-maximized")

        # Common options for both environments
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option("useAutomationExtension", False)

        # Set Chrome download preferences
        prefs = {
            "download.default_directory": download_dir,
            "download.prompt_for_download": False,
            "download.directory_upgrade": True,
            "safebrowsing.enabled": True,
        }
        chrome_options.add_experimental_option("prefs", prefs)

        self.driver = webdriver.Chrome(options=chrome_options)

        # Execute script to remove webdriver property
        self.driver.execute_script(
            "Object.defineProperty(navigator, 'webdriver', {get: () => undefined})"
        )

        # Only maximize window if not in headless mode
        if not is_container:
            self.driver.maximize_window()
        else:
            self.driver.set_window_size(1920, 1080)

        # Increase timeout for container environments
        timeout = 30 if is_container else 10
        self.wait = WebDriverWait(self.driver, timeout)

    def handle_cookies(self):
        """Handle cookie consent dialog"""
        try:
            print("Checking for cookie consent dialog...")
            # Wait longer for cookie dialog to appear in containers
            is_container = (
                os.getenv("DISPLAY") == ":99" or os.getenv("CONTAINER") == "true"
            )
            wait_time = 5 if is_container else 2
            time.sleep(wait_time)

            # Common selectors for cookie rejection buttons
            cookie_selectors = [
                "//button[contains(text(), 'Reject')]",
                "//button[contains(text(), 'Odmietnuť')]",
                "//button[contains(text(), 'Zamietnuť')]",
                "//button[contains(@class, 'reject')]",
                "//button[contains(@id, 'reject')]",
                "//a[contains(text(), 'Reject')]",
                "//a[contains(text(), 'Odmietnuť')]",
                "//div[contains(@class, 'cookie')]//button[2]",  # Often second button is reject
                "//*[@id='cookieChoiceInfo']//button[contains(text(), 'No')]",
                "//*[contains(@class, 'cookie-banner')]//button[contains(text(), 'Decline')]",
            ]

            for selector in cookie_selectors:
                try:
                    reject_button = WebDriverWait(self.driver, 2).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    reject_button.click()
                    print("Cookie consent rejected")
                    time.sleep(2)
                    return
                except (TimeoutException, NoSuchElementException):
                    continue

            print("No cookie consent dialog found or already handled")

        except Exception as e:
            print(f"Note: Could not handle cookies: {e}")

    def login(self, username, password):
        """Login to the portal"""
        print("Navigating to login page...")
        self.driver.get("https://www.diportal.sk/portal/#/verejne/prihlasenie")

        # Handle cookie consent first
        self.handle_cookies()

        try:
            print("Looking for login form...")
            print(f"Current URL: {self.driver.current_url}")
            print(f"Page title: {self.driver.title}")

            # Try multiple selectors for username field
            username_selectors = [
                (By.NAME, "username"),
                (By.ID, "username"),
                (By.XPATH, "//input[@type='text']"),
                (By.XPATH, "//input[contains(@placeholder, 'meno')]"),
                (By.XPATH, "//input[contains(@placeholder, 'email')]"),
                (By.XPATH, "//input[contains(@class, 'username')]"),
                (By.CSS_SELECTOR, "input[name*='user']"),
                (By.CSS_SELECTOR, "input[type='email']"),
            ]

            username_field = None
            for selector_type, selector_value in username_selectors:
                try:
                    username_field = WebDriverWait(self.driver, 3).until(
                        EC.presence_of_element_located((selector_type, selector_value))
                    )
                    print(
                        f"Found username field with selector: {selector_type}='{selector_value}'"
                    )
                    break
                except TimeoutException:
                    continue

            if not username_field:
                # Debug: print page source to see what's available
                print("Available input fields:")
                inputs = self.driver.find_elements(By.TAG_NAME, "input")
                for i, inp in enumerate(inputs):
                    print(
                        f"  Input {i}: type='{inp.get_attribute('type')}', name='{inp.get_attribute('name')}', id='{inp.get_attribute('id')}', placeholder='{inp.get_attribute('placeholder')}'"
                    )

                raise Exception("Username field not found with any selector")

            username_field.clear()
            username_field.send_keys(username)
            print("Username entered")

            # Find password field
            password_selectors = [
                (By.NAME, "password"),
                (By.ID, "password"),
                (By.XPATH, "//input[@type='password']"),
                (By.CSS_SELECTOR, "input[name*='pass']"),
            ]

            password_field = None
            for selector_type, selector_value in password_selectors:
                try:
                    password_field = self.driver.find_element(
                        selector_type, selector_value
                    )
                    print(
                        f"Found password field with selector: {selector_type}='{selector_value}'"
                    )
                    break
                except NoSuchElementException:
                    continue

            if not password_field:
                raise Exception("Password field not found")

            password_field.clear()
            password_field.send_keys(password)
            print("Password entered")

            # Find login button
            login_selectors = [
                "//button[contains(text(), 'Prihlásiť')]",
                "//button[contains(text(), 'Prihlás')]",
                "//button[contains(text(), 'Login')]",
                "//input[@type='submit']",
                "//button[@type='submit']",
                "//button[contains(@class, 'login')]",
                "//form//button",
            ]

            login_button = None
            for selector in login_selectors:
                try:
                    login_button = self.driver.find_element(By.XPATH, selector)
                    print(f"Found login button with selector: {selector}")
                    break
                except NoSuchElementException:
                    continue

            if not login_button:
                # Debug: print available buttons
                print("Available buttons:")
                buttons = self.driver.find_elements(By.TAG_NAME, "button")
                for i, btn in enumerate(buttons):
                    print(
                        f"  Button {i}: text='{btn.text}', type='{btn.get_attribute('type')}', class='{btn.get_attribute('class')}'"
                    )
                raise Exception("Login button not found")

            login_button.click()
            print("Login button clicked")

            print("Login submitted, waiting for redirect...")
            time.sleep(5)

            # Wait for successful login by checking if we're redirected away from login page
            for i in range(15):  # Wait up to 15 seconds for headless mode
                current_url = self.driver.current_url
                if "prihlasenie" not in current_url:
                    print(f"Login successful, redirected to: {current_url}")
                    break
                time.sleep(1)
            else:
                current_url = self.driver.current_url
                if "prihlasenie" in current_url:
                    print("Warning: Still on login page after 15 seconds")
                    # Try to check for error messages
                    try:
                        error_elements = self.driver.find_elements(
                            By.XPATH,
                            "//*[contains(@class, 'error') or contains(@class, 'alert')]",
                        )
                        if error_elements:
                            for elem in error_elements:
                                if elem.text.strip():
                                    print(f"Possible error message: {elem.text}")
                    except Exception:
                        pass

        except TimeoutException as e:
            raise Exception(f"Login form timeout: {e}")
        except Exception as e:
            raise Exception(f"Login error: {e}")

    def navigate_to_table_page(self):
        """Navigate to the table page with EIC data"""
        print("Navigating to table page...")

        # Navigate to the table page
        self.driver.get(
            "https://www.diportal.sk/portal/#/aplikacie/odberne-miesta/zoznam-odbernych-miest"
        )
        time.sleep(3)

        current_url = self.driver.current_url
        print(f"Current URL after navigation: {current_url}")

        if "zoznam-odbernych-miest" in current_url:
            print("Successfully navigated to table page")
        else:
            print(f"Warning: Expected to be on table page, but URL is: {current_url}")

    def detect_eic_pattern(self, table_rows):
        """Auto-detect EIC patterns from table content"""
        print("Auto-detecting EIC patterns...")

        # Common EIC patterns to look for
        eic_patterns = [
            r"\b\d{2}[A-Z]{3}[A-Z0-9]{10,}\b",  # Generic: 2 digits + 3 letters + 10+ alphanumeric
            r"\b24[A-Z]{2,4}[A-Z0-9]{8,}\b",  # Slovakia specific: 24 + 2-4 letters + 8+ alphanumeric
            r"\b[A-Z0-9]{15,18}\b",  # Simple: 15-18 character alphanumeric codes
        ]

        detected_eics = []

        for i, row in enumerate(table_rows):
            try:
                cells = row.find_elements(By.TAG_NAME, "td")
                row_text = " | ".join(
                    [cell.text.strip() for cell in cells if cell.text.strip()]
                )

                # Try each pattern
                import re

                for pattern in eic_patterns:
                    matches = re.findall(pattern, row_text)
                    for match in matches:
                        # Validate that this looks like an EIC (starts with country code, reasonable length)
                        if len(match) >= 15 and match.isalnum() and match[:2].isdigit():
                            # Avoid duplicates
                            if not any(
                                eic["eic_code"] == match for eic in detected_eics
                            ):
                                detected_eics.append(
                                    {
                                        "eic_code": match,
                                        "pattern": pattern,
                                        "row_text": row_text,
                                        "row_index": i,
                                    }
                                )
                                print(
                                    f"  Detected EIC: '{match}' using pattern: {pattern}"
                                )
                            break  # Found with this pattern, move to next pattern

            except Exception as e:
                print(f"  Error analyzing row {i}: {e}")

        if detected_eics:
            # Find the most common pattern
            from collections import Counter

            pattern_counts = Counter([eic["pattern"] for eic in detected_eics])
            best_pattern = pattern_counts.most_common(1)[0][0]
            print(f"Selected EIC pattern: {best_pattern}")
            return best_pattern, detected_eics
        else:
            print("No EIC patterns detected, falling back to default")
            return r"24ZZS\w+", []

    def get_eic_table_rows(self):
        """Get EIC data from table rows on zoznam-odbernych-miest page"""
        print("Looking for EIC data in table...")
        print(f"Current URL: {self.driver.current_url}")

        try:
            # Wait for table to load
            time.sleep(3)

            # Look for table rows that contain EIC data
            table_rows = self.driver.find_elements(
                By.XPATH, "//tr[contains(@class, 'ui-widget-content')]"
            )
            print(f"Found {len(table_rows)} table rows")

            if not table_rows:
                return []

            # Auto-detect EIC patterns
            eic_pattern, detected_eics = self.detect_eic_pattern(table_rows)

            # Store the detected pattern for use in other methods
            self.detected_eic_pattern = eic_pattern

            # Update search text based on detected EICs
            if detected_eics:
                # Use the first few characters of the first detected EIC as search text
                first_eic = detected_eics[0]["eic_code"]
                if len(first_eic) >= 4:
                    self.eic_search_text = first_eic[:4]  # e.g., "24ZZ" from "24ZZ*"
                print(f"Updated EIC search text to: '{self.eic_search_text}'")

            # If auto-detection found EICs, use them
            if detected_eics:
                eic_data = []
                for eic_info in detected_eics:
                    row_index = eic_info["row_index"]
                    eic_data.append(
                        {
                            "row_element": table_rows[row_index],
                            "row_text": eic_info["row_text"],
                            "row_index": row_index,
                            "eic_code": eic_info["eic_code"],
                        }
                    )
                    print(f"  Row {row_index}: {eic_info['row_text']}")
                    print(f"    Found EIC row: {eic_info['eic_code']}")

                print(f"Found {len(eic_data)} rows with EIC data")
                return eic_data

            # Fallback to original EIC detection
            print("Auto-detection failed, using fallback EIC detection...")
            eic_data = []
            for i, row in enumerate(table_rows):
                try:
                    cells = row.find_elements(By.TAG_NAME, "td")
                    row_text = " | ".join(
                        [cell.text.strip() for cell in cells if cell.text.strip()]
                    )
                    print(f"  Row {i}: {row_text}")

                    # Look for EIC codes in the row text (fallback)
                    if self.eic_search_text in row_text:
                        print(f"    Found EIC row: {row_text}")
                        eic_data.append(
                            {"row_element": row, "row_text": row_text, "row_index": i}
                        )

                except Exception as e:
                    print(f"    Error processing row {i}: {e}")

            print(f"Found {len(eic_data)} rows with EIC data")
            return eic_data

        except Exception as e:
            print(f"Error finding table rows: {e}")
            return []

    def navigate_to_month(self, year, month):
        """Navigate calendar to specific year and month"""
        target_month_name = SLOVAK_MONTHS[month]
        print(f"Navigating to {target_month_name} {year}...")

        try:
            # Wait for calendar to load
            time.sleep(2)

            # Get current month and year from the calendar header
            month_year_element = self.wait.until(
                EC.presence_of_element_located(
                    (
                        By.XPATH,
                        "//span[contains(@class, 'heatmap-calendar-header-item')]/span",
                    )
                )
            )
            current_display = month_year_element.text.strip()
            print(f"Current calendar shows: {current_display}")

            # Parse current month and year (format: "August 2025")
            import re

            match = re.search(r"(\w+)\s+(\d+)", current_display)
            if not match:
                raise Exception(
                    f"Could not parse current month/year: {current_display}"
                )

            current_month_name = match.group(1)
            current_year = int(match.group(2))

            # Map English month names back to numbers for calculation
            english_to_num = {
                "January": 1,
                "February": 2,
                "March": 3,
                "April": 4,
                "May": 5,
                "June": 6,
                "July": 7,
                "August": 8,
                "September": 9,
                "October": 10,
                "November": 11,
                "December": 12,
            }

            current_month = english_to_num.get(current_month_name, 1)
            print(
                f"Parsed: Currently on month {current_month}/{current_year}, target: {month}/{year}"
            )

            # Calculate how many months to navigate (can be negative for backwards)
            months_diff = (year - current_year) * 12 + (month - current_month)
            print(f"Need to navigate {months_diff} months")

            if months_diff == 0:
                print("Already on target month!")
                return

            # Navigate month by month
            for i in range(abs(months_diff)):
                if months_diff > 0:
                    # Navigate forward (next month)
                    next_button = self.driver.find_element(
                        By.XPATH,
                        "//a[contains(@class, 'btn-change-month')]//i[contains(@class, 'fa-chevron-right')]/..",
                    )
                    next_button.click()
                    print(f"Clicked next month ({i+1}/{abs(months_diff)})")
                else:
                    # Navigate backward (previous month)
                    prev_button = self.driver.find_element(
                        By.XPATH,
                        "//a[contains(@class, 'btn-change-month')]//i[contains(@class, 'fa-chevron-left')]/..",
                    )
                    prev_button.click()
                    print(f"Clicked previous month ({i+1}/{abs(months_diff)})")

                time.sleep(1)  # Wait for calendar to update

                # Verify the change
                try:
                    updated_element = self.driver.find_element(
                        By.XPATH,
                        "//span[contains(@class, 'heatmap-calendar-header-item')]/span",
                    )
                    updated_display = updated_element.text.strip()
                    print(f"  Calendar now shows: {updated_display}")
                except Exception:
                    pass

            print("Successfully navigated to target month")

        except Exception as e:
            print(f"Warning: Could not navigate calendar automatically: {e}")
            print(
                "Continuing with current calendar view - user may need to manually select the correct month"
            )

    def download_export(self, year, month, eic_code):
        """Click export and download the file"""
        print(f"Downloading export for {eic_code}...")

        try:
            # Wait for page to be ready
            time.sleep(2)

            # Find and click Export button
            export_selectors = [
                "//button[contains(text(), 'Export')]",
                "//button[contains(@class, 'btn-export')]",
                "//*[contains(text(), 'Export') and (name()='button' or @role='button')]",
                "//app-text[contains(.//span, 'Export')]",
                "//*[@class='btn btn-export']",
            ]

            export_button = None
            for selector in export_selectors:
                try:
                    export_button = self.wait.until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    print(f"Found Export button with selector: {selector}")
                    break
                except TimeoutException:
                    continue

            if not export_button:
                # Debug: show available buttons
                print("Could not find Export button. Available buttons:")
                buttons = self.driver.find_elements(By.TAG_NAME, "button")
                for i, btn in enumerate(buttons):
                    if btn.text.strip():
                        print(
                            f"  Button {i}: '{btn.text}' (class: {btn.get_attribute('class')})"
                        )
                raise Exception("Export button not found")

            print("Clicking Export button...")
            export_button.click()

            # Wait for export processing/new window/modal
            time.sleep(5)

            # Check for any modal dialogs that might appear
            try:
                modal_dialog = self.driver.find_element(
                    By.XPATH,
                    "//div[contains(@class, 'ui-dialog') and contains(@style, 'display: block')]",
                )
                if modal_dialog:
                    print("Modal dialog detected after export click")
                    # Look for download links within the modal
                    modal_links = modal_dialog.find_elements(By.TAG_NAME, "a")
                    for link in modal_links:
                        href = link.get_attribute("href")
                        text = link.text
                        if href and (".xls" in href or "export" in text.lower()):
                            print(f"Found download link in modal: '{text}' -> {href}")
                            link.click()
                            filename = f"export-{year:04d}-{month:02d}-{eic_code}.xls"
                            print(f"Clicked download link for {filename}")
                            time.sleep(5)  # Wait for download to complete

                            # Rename the downloaded file
                            self.rename_downloaded_file(filename)
                            return
            except Exception:
                pass

            # Check if a new window/tab opened
            original_window = self.driver.current_window_handle
            all_windows = self.driver.window_handles

            if len(all_windows) > 1:
                print("New window detected, switching to it...")
                # Switch to the new window
                for window in all_windows:
                    if window != original_window:
                        self.driver.switch_to.window(window)
                        break

                # Wait for content to load
                time.sleep(2)

                # Look for download link in the new window
                download_selectors = [
                    "//a[contains(@href, 'export.xls')]",
                    "//a[contains(@href, '.xls')]",
                    "//a[contains(text(), 'export')]",
                    "//a[contains(@download, '.xls')]",
                    "//a[@href and contains(@href, 'download')]",
                ]

                download_link = None
                for selector in download_selectors:
                    try:
                        download_link = self.driver.find_element(By.XPATH, selector)
                        print(f"Found download link with selector: {selector}")
                        break
                    except Exception:
                        continue

                if download_link:
                    download_url = download_link.get_attribute("href")
                    print(f"Download URL: {download_url}")

                    # Navigate to the download URL to trigger download
                    self.driver.get(download_url)
                    filename = f"export-{year:04d}-{month:02d}-{eic_code}.xls"
                    print(f"Download initiated for {filename}")
                    time.sleep(5)  # Wait for download

                    # Rename the downloaded file
                    self.rename_downloaded_file(filename)
                else:
                    print("No download link found in new window")
                    # Print page content for debugging
                    print("Page content:")
                    print(self.driver.page_source[:500])

                # Close the popup window and return to main window
                self.driver.close()
                self.driver.switch_to.window(original_window)

            else:
                print("No new window opened, checking current page for download...")
                # Maybe the download starts automatically or there's a direct link

                # Look for download links on current page
                download_elements = self.driver.find_elements(
                    By.XPATH,
                    "//a[contains(@href, '.xls') or contains(text(), 'download')]",
                )
                if download_elements:
                    print(f"Found {len(download_elements)} potential download links")
                    for elem in download_elements:
                        href = elem.get_attribute("href")
                        text = elem.text
                        print(f"  Link: '{text}' -> {href}")

                        if "export" in text.lower() or ".xls" in href:
                            elem.click()
                            filename = f"export-{year:04d}-{month:02d}-{eic_code}.xls"
                            print(f"Clicked download link for {filename}")
                            time.sleep(5)  # Wait for download
                            self.rename_downloaded_file(filename)
                            break
                else:
                    print(
                        "No download started automatically, checking for other export methods..."
                    )

        except Exception as e:
            print(f"Error during export download: {e}")
            import traceback

            traceback.print_exc()

    def rename_downloaded_file(self, target_filename):
        """Rename the downloaded export.xls file to the target filename"""
        try:
            import glob

            # Use same download directory logic as setup_driver
            is_container = (
                os.getenv("DISPLAY") == ":99" or os.getenv("CONTAINER") == "true"
            )
            if is_container:
                download_dir = "/app/downloads"
            else:
                download_dir = os.getcwd()

            print(f"Looking for downloaded files in: {download_dir}")

            # Wait longer for download to complete in container environments
            wait_time = 5 if is_container else 2
            time.sleep(wait_time)

            # Look for the downloaded file (it's usually named export.xls)
            possible_files = [
                os.path.join(download_dir, "export.xls"),
                os.path.join(download_dir, "export (1).xls"),
                os.path.join(download_dir, "export (2).xls"),
            ]

            # Also check for any recently downloaded .xls files
            xls_files = glob.glob(os.path.join(download_dir, "*.xls"))
            xls_files.sort(
                key=os.path.getmtime, reverse=True
            )  # Sort by modification time, newest first

            source_file = None

            # First try the standard export.xls name
            for file_path in possible_files:
                if os.path.exists(file_path):
                    source_file = file_path
                    break

            # If not found, try the most recently downloaded .xls file
            if not source_file and xls_files:
                # Check if the most recent file was downloaded in the last 30-60 seconds (longer for containers)
                most_recent = xls_files[0]
                timeout_window = 60 if is_container else 30
                if time.time() - os.path.getmtime(most_recent) < timeout_window:
                    source_file = most_recent

            if source_file:
                target_path = os.path.join(download_dir, target_filename)

                # Remove target file if it already exists
                if os.path.exists(target_path):
                    os.remove(target_path)

                os.rename(source_file, target_path)
                print(
                    f"Successfully renamed '{os.path.basename(source_file)}' to '{target_filename}'"
                )
            else:
                print(
                    f"Warning: Could not find downloaded file to rename to '{target_filename}'"
                )

        except Exception as e:
            print(f"Error renaming downloaded file: {e}")

    def process_eic_from_table(self, row_data, year, month):
        """Process single EIC from table row - select row, click Int. dáta, navigate calendar"""
        row_text = row_data["row_text"]
        row_element = row_data["row_element"]

        # Use pre-detected EIC code if available, otherwise extract from row text
        if "eic_code" in row_data:
            eic_code = row_data["eic_code"]
        else:
            # Fallback extraction using detected pattern or default
            import re

            pattern = (
                self.detected_eic_pattern if self.detected_eic_pattern else r"24ZZS\w+"
            )
            eic_match = re.search(pattern, row_text)
            eic_code = eic_match.group(0) if eic_match else "Unknown_EIC"

        print(f"\nProcessing EIC from table row: {eic_code}")
        print(f"Row data: {row_text}")

        try:
            # Step 1: Click on the table row to select it
            print(f"Clicking table row for {eic_code}")
            row_element.click()
            time.sleep(2)

            # Step 2: Find and click the "Int. dáta" button (it's above the table)
            print("Looking for 'Int. dáta' button...")
            int_data_selectors = [
                "//app-text[@key='DP.NAVIGATION.INTERVAL_DATA']",
                "//app-text[contains(.//span, 'Int. dáta')]",
                "//app-text[.//span[contains(text(), 'Int. dáta')]]",
                "//*[@key='DP.NAVIGATION.INTERVAL_DATA']",
                "//button[contains(text(), 'Int. dáta')]",
                "//a[contains(text(), 'Int. dáta')]",
            ]

            int_data_button = None
            for selector in int_data_selectors:
                try:
                    int_data_button = self.wait.until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    print(f"Found 'Int. dáta' button with selector: {selector}")
                    break
                except TimeoutException:
                    continue

            if not int_data_button:
                # Debug: show all available buttons after clicking row
                print("Could not find 'Int. dáta' button. Available buttons:")
                all_buttons = self.driver.find_elements(By.TAG_NAME, "button")
                for i, btn in enumerate(all_buttons):
                    btn_text = btn.text.strip()
                    if btn_text:
                        print(
                            f"  Button {i}: '{btn_text}' (class: {btn.get_attribute('class')})"
                        )

                # Also look for links/anchors
                print("Available links/anchors:")
                links = self.driver.find_elements(By.TAG_NAME, "a")
                for i, link in enumerate(links):
                    link_text = link.text.strip()
                    if link_text:
                        print(
                            f"  Link {i}: '{link_text}' (class: {link.get_attribute('class')})"
                        )

                raise Exception("Could not find 'Int. dáta' button")

            print("Clicking 'Int. dáta' button...")
            int_data_button.click()
            time.sleep(3)

            # Step 3: Verify we're on the intervalove-data page
            current_url = self.driver.current_url
            print(f"After clicking Int. dáta, URL: {current_url}")

            if "intervalove-data" not in current_url:
                print("Warning: Not on intervalove-data page, but continuing...")

            # Step 4: Navigate to the target month in calendar
            self.navigate_to_month(year, month)

            # Step 5: Download the export
            self.download_export(year, month, eic_code)

            # Step 6: Close any modal dialogs that might be open
            try:
                # Look for modal close buttons or overlays
                close_selectors = [
                    "//button[contains(@class, 'ui-dialog-titlebar-close')]",
                    "//span[contains(@class, 'ui-dialog-titlebar-close')]",
                    "//button[contains(@aria-label, 'Close')]",
                    "//div[contains(@class, 'ui-dialog-titlebar-close')]",
                ]

                for selector in close_selectors:
                    try:
                        close_button = self.driver.find_element(By.XPATH, selector)
                        if close_button.is_displayed():
                            print("Closing modal dialog...")
                            close_button.click()
                            time.sleep(1)
                            break
                    except Exception:
                        continue

                # Also try pressing Escape key to close modals
                from selenium.webdriver.common.keys import Keys

                self.driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
                time.sleep(1)

            except Exception as modal_e:
                print(f"Note: Could not close modal: {modal_e}")

            # Step 7: Navigate back to the table for next EIC
            print("Navigating back to table for next EIC...")
            self.driver.get(
                "https://www.diportal.sk/portal/#/aplikacie/odberne-miesta/zoznam-odbernych-miest"
            )
            time.sleep(3)

        except Exception as e:
            print(f"Error processing EIC {eic_code}: {e}")
            import traceback

            traceback.print_exc()

    def cleanup(self):
        """Close the browser"""
        if self.driver:
            self.driver.quit()


def main():
    if len(sys.argv) != 3:
        print("Usage: python download_data.py YYYY MM")
        print("Example: python download_data.py 2024 01")
        print("Example: python download_data.py 2025 04")
        sys.exit(1)

    try:
        year = int(sys.argv[1])
        month = int(sys.argv[2])

        if month < 1 or month > 12:
            raise ValueError("Month must be between 1 and 12")

    except ValueError as e:
        print(f"Error: {e}")
        sys.exit(1)

    # Get credentials from environment
    username = os.getenv("PORTAL_USER")
    password = os.getenv("PORTAL_PASSWORD")

    print(f"Debug - Loaded username: '{username}'")
    print(
        f"Debug - Loaded password: '{password[:3] if password else None}...' (showing first 3 chars)"
    )

    if not username or not password:
        print("Error: PORTAL_USER and PORTAL_PASSWORD must be set in .env file")
        sys.exit(1)

    if username == "your_username_here" or password == "your_password_here":
        print(
            "Error: Please update PORTAL_USER and PORTAL_PASSWORD in .env file with your actual credentials"
        )
        sys.exit(1)

    downloader = ZSDDataDownloader()

    try:
        # Setup browser
        print("Running with Chrome browser...")
        downloader.setup_driver()

        # Login (will redirect to welcome page first)
        downloader.login(username, password)

        # Navigate to the table page (zoznam-odbernych-miest)
        downloader.navigate_to_table_page()

        # Get EIC data from the table on zoznam-odbernych-miest page
        eic_rows = downloader.get_eic_table_rows()

        if not eic_rows:
            print("No EIC rows found in table. Please check the page manually.")
            return

        # Process each EIC using the new approach
        for row_data in eic_rows:
            downloader.process_eic_from_table(row_data, year, month)

        print(f"\nCompleted downloading data for {year}-{month:02d}")

    except Exception as e:
        print(f"Error: {e}")
    finally:
        downloader.cleanup()


if __name__ == "__main__":
    main()
