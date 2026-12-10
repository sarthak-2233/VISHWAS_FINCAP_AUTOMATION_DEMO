# CDSL Login & Report Setup Automation

<p align="center">

  **End-to-End Desktop & Web Automation using Python**

  Automating the CDSL Secureapp login workflow, CAPTCHA handling, and CDAS Report Setup process through Windows UI Automation and Selenium.

  ![Python](https://img.shields.io/badge/Python-3.11%2B-blue?logo=python&logoColor=white)
  ![Platform](https://img.shields.io/badge/Platform-Windows-0078D6?logo=windows&logoColor=white)
  ![Automation](https://img.shields.io/badge/Desktop-pywinauto-orange)
  ![Web](https://img.shields.io/badge/Web-Selenium-green?logo=selenium)
  ![OCR](https://img.shields.io/badge/OCR-Tesseract-blue)
  ![Status](https://img.shields.io/badge/Status-Development-yellow)

</p>

---

## Overview

**CDSL Login & Report Setup Automation** is a portfolio-grade Python automation project that demonstrates how native Windows desktop applications and browser-based workflows can be integrated into a single, continuous automation pipeline.

The project automates the complete workflow:

1. Connects to a running CDSL Secureapp mock application.
2. Navigates through the password verification screens.
3. Captures and processes the CAPTCHA image using OCR.
4. Automatically attempts CAPTCHA recognition using Tesseract.
5. Falls back to manual CAPTCHA entry when OCR fails.
6. Detects successful authentication using a persistent login flag.
7. Sends Telegram notifications at important execution stages.
8. Opens the CDAS web interface using Selenium.
9. Navigates to Report Setup and fills the required parameters.
10. Selects the BO option and completes the Commit workflow.

The entire process runs through a single entry-point script.

> **Important:** This project uses a locally hosted mock CDSL application and demo CDAS pages. It is intended for learning, testing, and demonstrating automation concepts. It is not an official CDSL integration and does not bypass real authentication or CAPTCHA security.

---

## Key Features

| Feature | Description | Technology |
|---|---|---|
| Desktop automation | Interacts with native Windows application controls | `pywinauto` |
| UI Automation | Uses the Windows UI Automation tree | UIA Backend |
| CAPTCHA recognition | Extracts CAPTCHA text from screenshots | Tesseract OCR |
| Image preprocessing | Upscaling and thresholding for better recognition | Pillow |
| Manual fallback | Waits for user-assisted CAPTCHA completion | Python |
| Login detection | Detects authentication independently of popups | Flag file |
| Telegram alerts | Sends execution updates and screenshots | Telegram Bot API |
| Web automation | Navigates CDAS pages and completes Report Setup | Selenium |
| Modular architecture | Separates desktop, OCR, notification, and web logic | Python modules |

---

## Architecture

The project follows a modular architecture, separating desktop automation, CAPTCHA processing, notifications, and browser automation.

### High-Level Architecture

```mermaid
flowchart TD
    A([Start Automation]) --> B[Connect to Mock CDSL App]
    B --> C[Verify Password]
    C --> D[Open CDAS New]
    D --> E[Capture CAPTCHA Image]
    E --> F[Image Preprocessing]
    F --> G[Tesseract OCR]
    G --> H{OCR Successful?}

    H -->|Yes| I[Submit CAPTCHA]
    H -->|No| J[Telegram Failure Alert]
    J --> K[Wait for Manual Login]
    K --> L{Login Flag Detected?}

    I --> L
    L -->|No| K
    L -->|Yes| M[Telegram Login Success Alert]

    M --> N[Launch Selenium]
    N --> O[Open CDAS Home]
    O --> P[Open Report Setup]
    P --> Q[Fill Module and Report ID]
    Q --> R[Click OK]
    R --> S[Select BO]
    S --> T[Commit and Confirm]
    T --> U[Return to CDAS Home]
    U --> V([Automation Completed])
```

### Component Interaction

```mermaid
flowchart LR
    subgraph Desktop["Desktop Layer"]
        A[automateapp.py]
        B[screens.py]
        C[ui.py]
        D[cdsl_qt.py]
    end

    subgraph OCR["CAPTCHA Layer"]
        E[captcha.py]
        F[Tesseract]
    end

    subgraph Notifications["Notification Layer"]
        G[notifier.py]
        H[Telegram Bot]
    end

    subgraph Browser["Web Automation Layer"]
        I[web_report.py]
        J[Selenium]
        K[CDAS HTML Pages]
    end

    L[config.py]

    A --> B
    B --> C
    C --> D
    B --> E
    E --> F
    B --> G
    G --> H
    A --> I
    I --> J
    J --> K

    L -.-> A
    L -.-> B
    L -.-> I
```

---

## Automation Workflow

### 1. Native Desktop Application Automation

The automation connects to an already-running PySide6 mock application using `pywinauto` with the UI Automation backend.

It handles three application screens:

| Screen | Action |
|---|---|
| Screen 1 – Verify Password | Enters the verification password |
| Screen 2 – Dashboard | Navigates to CDAS New |
| Screen 3 – Secure Login | Enters password and processes CAPTCHA |

The automation uses UI Automation controls rather than relying entirely on mouse coordinates or screen positions.

### 2. CAPTCHA OCR Engine

The CAPTCHA module captures the displayed image and processes it before passing it to Tesseract.

**Processing pipeline:**

```mermaid
flowchart LR
    A[CAPTCHA Screenshot] --> B[Image Upscaling]
    B --> C[Grayscale Conversion]
    C --> D[Thresholding]
    D --> E[Tesseract OCR]
    E --> F[Extracted Text]
    F --> G[Submit to Mock App]
```

Main function:

```python
solve_captcha_image(img)
```

The OCR module is designed to be reusable and independent of the desktop automation logic.

### 3. Intelligent Manual Fallback

OCR recognition is not guaranteed to succeed every time.

Instead of terminating the entire automation, the system switches to a manual fallback mechanism.

**Execution logic:**

| Condition | Action |
|---|---|
| OCR succeeds | Submit CAPTCHA automatically |
| OCR fails | Send Telegram alert with screenshot |
| Manual login required | Wait for user interaction |
| Login succeeds | Detect login flag |
| Login timeout | Report failure and stop |

The default manual waiting period is **2 hours**.

The user can enter the CAPTCHA and click Login manually while the automation monitors the login state.

### 4. Durable Login Detection

One of the important design decisions is the use of a login-success flag file.

On successful authentication, the mock application writes:

```text
%TEMP%\cdsl_login_success.flag
```

The automation monitors this file instead of relying exclusively on:

- Success popups
- Window focus
- Browser visibility
- UI control state
- Timing-based assumptions

This allows the automation to detect successful login even when a popup or browser window interferes with the application UI.

### 5. Telegram Notifications

Telegram integration provides execution visibility without requiring continuous monitoring of the terminal.

| Event | Notification |
|---|---|
| CAPTCHA OCR success | Login progress alert |
| CAPTCHA OCR failure | Failure alert with screenshot |
| Manual login success | Authentication confirmation |
| Automation failure | Error notification |
| Report Setup completion | Final execution status |

Telegram configuration is optional. Missing credentials simply disable notifications without preventing the rest of the workflow from running.

### 6. CDAS Web Automation

After successful desktop authentication, Selenium takes over the browser workflow.

**Automated sequence:**

| Step | Action |
|---|---|
| 1 | Open CDAS Home |
| 2 | Locate and click Report Setup |
| 3 | Enter Module ID |
| 4 | Enter Report ID |
| 5 | Use the prefilled current date |
| 6 | Click OK |
| 7 | Select BO checkbox |
| 8 | Click Commit |
| 9 | Accept confirmation dialogs |
| 10 | Verify completion and return to Home |

The Report Setup navigation uses exact text matching to avoid accidentally selecting similarly named options such as Report Download or Reports.

---

## Project Structure

```text
cdsl-login-automation/
│
├── cdsl_qt.py              # PySide6 mock CDSL application
│
├── automateapp.py          # Main automation entry point
│
├── config.py               # Central configuration
│
├── screens.py              # Desktop screen navigation
│
├── ui.py                   # Pywinauto helper functions
│
├── captcha.py              # CAPTCHA OCR and preprocessing
│
├── notifier.py             # Telegram notifications
│
├── web_report.py           # Selenium Report Setup workflow
│
├── cdas_home.html          # Mock CDAS dashboard
│
├── report_setup.html       # Mock Report Setup page
│
├── recovery.py             # Future recovery logic scaffold
│
├── .env                    # Telegram credentials (local only)
│
├── .gitignore              # Excluded files and secrets
│
└── README.md               # Project documentation
```

### Module Responsibilities

| Module | Responsibility |
|---|---|
| `automateapp.py` | Orchestrates the complete automation |
| `cdsl_qt.py` | Simulates the native CDSL Secureapp |
| `config.py` | Stores configurable settings |
| `screens.py` | Implements screen-specific desktop interactions |
| `ui.py` | Provides reusable UI Automation helpers |
| `captcha.py` | Processes CAPTCHA images and performs OCR |
| `notifier.py` | Handles Telegram alerts and screenshots |
| `web_report.py` | Executes the Selenium workflow |
| `recovery.py` | Reserved for future error-recovery functionality |

---

## Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.11+ | Core programming language |
| PySide6 | Mock native desktop application |
| pywinauto | Windows desktop automation |
| Windows UI Automation | Native control interaction |
| Pillow | Image processing |
| Pytesseract | OCR integration |
| Tesseract OCR | CAPTCHA text recognition |
| Selenium | Browser automation |
| Google Chrome | Web automation browser |
| python-dotenv | Environment variable management |
| Requests | Telegram Bot API communication |

---

## Installation & Setup

### Prerequisites

Before running the project, ensure the following are installed:

- Windows 10/11
- Python 3.11 or later
- Google Chrome
- Tesseract OCR
- Required Python dependencies

### 1. Clone the Repository

```bash
git clone https://github.com/YOUR_USERNAME/cdsl-login-automation.git

cd cdsl-login-automation
```

### 2. Create a Virtual Environment

```bash
python -m venv .venv

.venv\Scripts\activate
```

### 3. Install Dependencies

```bash
pip install pyside6 pywinauto pillow pytesseract selenium python-dotenv requests
```

Alternatively, using `uv`:

```bash
uv add pyside6 pywinauto pillow pytesseract selenium python-dotenv requests
```

### 4. Install Tesseract OCR

Download and install Tesseract OCR for Windows.

Default installation path:

```text
C:\Program Files\Tesseract-OCR
```

Ensure the English language data exists:

```text
C:\Program Files\Tesseract-OCR\tessdata\eng.traineddata
```

Configure the executable path inside `captcha.py`:

```python
pytesseract.pytesseract.tesseract_cmd = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe"
)
```

### 5. Configure Environment Variables

Create a `.env` file in the project root:

```ini
TELEGRAM_BOT_TOKEN=your_bot_token
TELEGRAM_CHAT_ID=your_chat_id
```

Telegram notifications are optional.

**Security:** Never commit `.env` or real credentials to GitHub.

### 6. Configure the Application

Update `config.py`:

```python
APP_TITLE = "CDSLSecureapp"

VERIFY_PASSWORD = "cdsl@123"
WEB_PASSWORD = "cdsl@123"

PAUSE = 1.0

MAX_CAPTCHA_TRIES = 1
MANUAL_WAIT_SECONDS = 7200

CDAS_HOME_PATH = (
    r"C:\path\to\cdsl-login-automation\cdas_home.html"
)

WEB_MODULE_ID = "RPT"
WEB_REPORT_ID = "7420"
```

Update `CDAS_HOME_PATH` to the actual location of your local HTML file.

---

## Running the Project

The mock desktop application and automation script run as separate processes.

### Terminal 1 – Start the Mock Application

```bash
python cdsl_qt.py
```

The application should open on:

**Screen 1 – Verify Password**

Keep the application running.

### Terminal 2 – Start Automation

```bash
python automateapp.py
```

Or:

```bash
uv run automateapp.py
```

The automation will connect to the running application and execute the complete workflow.

### Test Credentials

| Field | Demo Value |
|---|---|
| Screen 1 Password | `cdsl@123` |
| Screen 3 Password | `cdsl@123` |
| CAPTCHA | Six-character image CAPTCHA |
| Module ID | `RPT` |
| Report ID | `7420` |

These are mock application test values, not real CDSL credentials.

---

## Expected Execution Output

```text
1. Connecting to the already-open app...

2. Connected to 'CDSLSecureapp'.

   Screen 1: password submitted
   Screen 2: opened CDAS New

   Screen 3: OCR try 1/1 -> 'A9BGGS'

   OCR captcha correct — logged in.

   Login Successful!
   Starting web (Report Setup) automation...

   Web 1: CDAS home opened.
   Web 2: Report Setup opened.
   Web 3: filled Module 'RPT' / Report '7420'.
   Web 4: BO checkbox ticked.
   Web 5: confirmed commit.
   Web 6: committed — back on CDAS home.

   Report Setup completed.

Automation finished successfully.
```

---

## Configuration Reference

| Parameter | Default | Description |
|---|---|---|
| `APP_TITLE` | `CDSLSecureapp` | Mock application window title |
| `VERIFY_PASSWORD` | `cdsl@123` | Screen 1 password |
| `WEB_PASSWORD` | `cdsl@123` | Secure login password |
| `PAUSE` | `1.0` | Delay between desktop actions |
| `MAX_CAPTCHA_TRIES` | `1` | Maximum automatic OCR attempts |
| `MANUAL_WAIT_SECONDS` | `7200` | Manual login timeout |
| `CDAS_HOME_PATH` | Custom path | Local CDAS dashboard path |
| `WEB_MODULE_ID` | `RPT` | Report module identifier |
| `WEB_REPORT_ID` | `7420` | Report identifier |
| `WEB_PAUSE` | `2.0` | Delay between Selenium actions |

---

## Troubleshooting

| Problem | Possible Cause | Solution |
|---|---|---|
| `App is not on Screen 1` | Incorrect application state | Restart `cdsl_qt.py` |
| `cannot import name X from Y` | Missing or incorrect module implementation | Verify the imported function exists |
| OCR fails repeatedly | Poor CAPTCHA image quality | Adjust thresholding and preprocessing |
| Login succeeds but automation waits | Old mock app version without login flag | Restart the updated mock application |
| CAPTCHA field fills but Login does nothing | Incorrect UI interaction method | Use UIA Invoke for button interaction |
| `dotnet: not recognized` | .NET SDK missing | Not required for the PySide6 implementation |
| Two browsers open | Mock app and Selenium launch separate browsers | Close the demo browser if not needed |
| Tesseract executable not found | Incorrect installation path | Update the path in `captcha.py` |
| Selenium cannot locate elements | HTML structure or selectors changed | Verify page elements and selectors |

---

## Engineering Highlights

This project demonstrates several practical automation engineering concepts.

**1. Hybrid automation architecture**

Combines native Windows UI Automation and browser automation in a single execution pipeline.

**2. OCR with graceful degradation**

Implements automated CAPTCHA recognition with a manual fallback rather than treating OCR failure as a fatal error.

**3. Event-based authentication detection**

Uses a durable login flag instead of fragile popup detection or fixed delays.

**4. Modular code organization**

Each major responsibility is isolated into a separate module, making the project easier to maintain and extend.

**5. Remote execution visibility**

Telegram notifications provide visibility into important events and failures.

**6. End-to-end orchestration**

Connects multiple independent automation layers through a single entry point.

---

## Future Enhancements

| Enhancement | Description | Priority |
|---|---|---|
| RAG-based error recovery | Retrieve recovery steps from a knowledge base of known failures | High |
| Telegram CAPTCHA interaction | Allow authorized manual CAPTCHA input through Telegram | Medium |
| Edge browser support | Use Microsoft Edge instead of Chrome | Medium |
| Structured logging | Add timestamped logs and execution IDs | High |
| Retry mechanism | Introduce configurable retries for recoverable failures | High |
| Screenshot reporting | Maintain execution-wise screenshot history | Medium |
| Headless test mode | Support automated testing without manual browser observation | Low |
| Configuration validation | Validate paths, credentials, and dependencies before execution | High |

---

## Security & Limitations

- This repository demonstrates automation against a local mock application.
- It is not affiliated with or endorsed by CDSL.
- The mock CAPTCHA is intentionally simplified for testing OCR functionality.
- Real-world CAPTCHA systems may include additional anti-automation protections.
- The project does not guarantee compatibility with production CDSL interfaces.
- Credentials should be stored securely and never hardcoded into public repositories.
- Telegram bot tokens and sensitive screenshots should be protected.
- The desktop automation implementation requires Windows.

---

## Disclaimer

This project is developed strictly for educational, demonstration, and portfolio purposes.

The mock application and local HTML pages simulate a CDSL-style workflow. The project is not an official CDSL product, does not provide access to real CDSL accounts, and should not be used to circumvent authentication, security controls, or CAPTCHA protections on production systems.

---

## Author

**SARTHAK SHARMA**

Python | Desktop Automation | Selenium | OCR | Workflow Automation

If you find this project interesting, consider giving the repository a ⭐ on GitHub.

**Built with Python. Designed for practical automation engineering.**
