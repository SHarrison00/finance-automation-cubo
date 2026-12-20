# AFC Cubo Finance Automation

![Python](https://img.shields.io/static/v1?label=Python&message=3.11&color=3776AB&logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white) ![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white) ![Google Cloud Run](https://img.shields.io/badge/Cloud_Run-4285F4?logo=googlecloud&logoColor=white) ![Google Cloud Storage](https://img.shields.io/badge/Cloud_Storage-4285F4?logo=googlecloud&logoColor=white) ![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white) ![Google Sheets](https://img.shields.io/badge/Google_Sheets-34A853?logo=googlesheets&logoColor=white) ![Apps Script](https://img.shields.io/badge/Apps_Script-4285F4?logo=googleappsscript&logoColor=white) [![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

**Author:** Samuel Harrison — Club Treasurer & Goalkeeper, AFC Cubo (2025/26 season)

---

## Background

**AFC Cubo** is an amateur grassroots football club competing in the **Surrey County Premier League** (Step 7 of the English Football Pyramid). The club has around 50 active players across two squads and celebrated its **25th anniversary** in 2025.

Like many grassroots clubs, Cubo relies entirely on volunteers. The treasurer role — responsible for tracking income, expenses, and the club's overall financial health — changes hands most seasons. In practice, this has meant inconsistent records, limited visibility of cash flow during the season, and uncertainty about whether the club is operating sustainably.

Rising costs, particularly pitch hire following a move to a new home ground, indicated a more structured approach was needed. As the current treasurer, I built this system for the club to **improve financial visibility throughout the season** and to leave behind something any future treasurer can pick up with minimal friction.

---

## What It Does

The system automates one of the repetitive parts of treasurer work: taking raw bank transaction exports and feeding them into a structured financial model for reporting.

At the click of a button in **Google Sheets**, the pipeline:

1. Reads all raw transaction CSVs uploaded to **Google Cloud Storage**
2. Cleans, validates, and deduplicates transactions using a **Python/Flask** service running on **Google Cloud Run** (containerised with **Docker**)
3. Writes the cleaned dataset back to Cloud Storage, with the treasurer's existing categories attached, as both a latest version and a timestamped snapshot. This means the bucket holds a full backup of every transaction and its category
4. Pushes the transactions into the *'Bank Transactions'* tab in **Google Sheets**, preserving any categories the treasurer has already assigned
5. The categorised transactions feed automatically into a **cash flow model**, showing actuals month-by-month and projecting the club's cash position through to the end of the season

The button is run by **Google Apps Script**, which sends a `POST /update-transactions` request to the Cloud Run endpoint. Before anything changes, it asks the service for a preview and shows a plain-English message: how many new transactions were found, or a warning if the update would remove transactions already in the sheet. The service also refuses to remove rows unless that is confirmed.

All of the Google Cloud infrastructure (bucket, image repository, service account and Cloud Run service) is defined in **Terraform**, so it can be recreated in a new project with a few commands.

---

## Architecture

![Architecture Diagram](img/architecture.png)

<p align="center"><em>Figure 1: The treasurer uploads the latest bank exports (CSV) to Google Cloud Storage, then clicks 'Update Transactions' in Google Sheets. The Apps Script first asks the Cloud Run service for a preview of what would change, and the update only runs once the treasurer confirms. The service (1) reads, cleans and deduplicates the bank exports, (2) reads the existing categories from the 'Bank Transactions' tab and compares, (3) writes a categorised backup to Cloud Storage, and (4) rewrites the tab with every transaction and its category. All of the Google Cloud infrastructure is defined in Terraform. The diagram's source is in <a href="img/architecture.drawio">img/architecture.drawio</a>.</em></p>

---

## Output

![Cash Flow Model Outputs](img/cash_flow_model_outputs.png)

<p align="center"><em>Figure 2: Example outputs from the cash flow model. Sensitive financial figures have been blurred.</em></p>

---

## Design Principles

The architecture prioritises simplicity and long-term maintainability:

- **Google Sheets** keeps the model accessible so that any future treasurer can update and maintain it
- **Cloud Run** keeps all processing logic in one place, versioned, and straightforward to redeploy
- **Cloud Storage** provides an immutable audit trail of raw bank transaction CSV exports, with timestamped, categorised snapshots for recovery so nothing is lost
- The pipeline runs entirely on demand with no scheduled jobs or extra moving parts

---

## Tech Stack

| Component | Technology |
|---|---|
| Data processing | [Python](main.py), [Flask](main.py) |
| Container | [Docker](Dockerfile) |
| Cloud hosting | Google Cloud Run |
| Image registry | Google Artifact Registry |
| Data storage | Google Cloud Storage |
| Trigger | [Google Apps Script](apps_script/) |
| Financial model & reporting | Google Sheets |
| Infrastructure as code | [Terraform](terraform/) |

---

**20/12 Update.** Amendments made:

- Preview before each update, so rows are never removed without confirmation
- Categorised backups in Cloud Storage
- Infrastructure defined in [Terraform](terraform/)
- [Apps Script](apps_script/) and [treasurer instructions](docs/TREASURER_INSTRUCTIONS.md) added
- Code tidied with Ruff, and the architecture diagram updated
