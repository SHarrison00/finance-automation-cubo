# AFC Cubo Finance Automation

![Python](https://img.shields.io/static/v1?label=Python&message=3.11&color=3776AB&logo=python&logoColor=white) ![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white) ![pandas](https://img.shields.io/badge/pandas-150458?logo=pandas&logoColor=white) ![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white) ![Google Cloud Run](https://img.shields.io/badge/Cloud_Run-4285F4?logo=googlecloud&logoColor=white) ![Google Cloud Storage](https://img.shields.io/badge/Cloud_Storage-4285F4?logo=googlecloud&logoColor=white) ![Terraform](https://img.shields.io/badge/Terraform-844FBA?logo=terraform&logoColor=white) ![Google Sheets](https://img.shields.io/badge/Google_Sheets-34A853?logo=googlesheets&logoColor=white) ![Apps Script](https://img.shields.io/badge/Apps_Script-4285F4?logo=googleappsscript&logoColor=white) [![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

**Author:** Samuel Harrison, Club Treasurer and Goalkeeper, AFC Cubo (2025/26 season)

---

## Background

**AFC Cubo** is an amateur football club in the **Surrey County Premier League** (Step 7 of the English football pyramid). It has around 50 players across two squads, and turned 25 in 2025.

The club is run by volunteers, and the treasurer usually changes every season or two. That has meant patchy records, little sight of cash flow during the season, and no clear answer to whether the club is breaking even.

Costs have gone up, mainly pitch hire after moving to a new home ground. As treasurer, I built this so the club can see where its money stands during the season, and so the next treasurer has something they can pick up easily.

---

## What It Does

It takes the bank's transaction exports and loads them into a cash flow model in Google Sheets, which used to be done by hand.

When the treasurer clicks the button in **Google Sheets**:

1. A **Python/Flask** service on **Google Cloud Run** (in a **Docker** container) reads every bank export (CSV) in **Google Cloud Storage**
2. It cleans the transactions and removes duplicates
3. It saves a copy of every transaction, with its category, back to Cloud Storage as a backup
4. It writes the transactions into the *Bank Transactions* tab, keeping any categories already filled in
5. The categorised transactions feed a **cash flow model**, which shows actuals month by month and forecasts the cash position to the end of the season

The button runs a **Google Apps Script**, which calls the Cloud Run service. Before changing anything, it shows how many new transactions it found, or warns if the update would remove any. Rows are only removed if the treasurer confirms.

All the Google Cloud resources (bucket, image repository, service account and Cloud Run service) are defined in **Terraform**, so the setup can be rebuilt in a new project with a few commands.

---

## Architecture

![Architecture Diagram](img/architecture.png)

<p align="center"><em>Figure 1: The treasurer uploads the latest bank export to Cloud Storage and clicks 'Update Transactions'. The Apps Script asks the Cloud Run service for a preview, and only runs the update once the treasurer confirms. The service (1) reads and cleans the bank exports, (2) reads the existing categories from the sheet, (3) saves a categorised backup to Cloud Storage, and (4) rewrites the 'Bank Transactions' tab. The diagram's source is <a href="img/architecture.drawio">img/architecture.drawio</a>.</em></p>

---

## Output

![Cash Flow Model Outputs](img/cash_flow_model_outputs.png)

<p align="center"><em>Figure 2: Example outputs from the cash flow model, with figures blurred.</em></p>

---

## Design Choices

The aim was something simple that a volunteer can keep running:

- **Google Sheets** for the model, as any treasurer can use it
- **Cloud Run** so all the processing code lives in one place and is easy to redeploy
- **Cloud Storage** keeps every bank export and a dated, categorised backup after each update, so nothing is lost
- It only runs when the button is clicked, with no scheduled jobs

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
| Financial model and reporting | Google Sheets |
| Infrastructure as code | [Terraform](terraform/) |

---

**December 2026 update:**

- A preview before each update, so rows are never removed without confirmation
- Categorised backups in Cloud Storage
- Infrastructure defined in [Terraform](terraform/)
- [Apps Script](apps_script/) and [treasurer instructions](docs/TREASURER_INSTRUCTIONS.md) added
- Code tidied with Ruff, and the architecture diagram updated
