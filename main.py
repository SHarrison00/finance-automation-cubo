"""AFC Cubo finance API, called by the 'Update Transactions' button in the Sheet.

The treasurer downloads bank exports (CSV files) from the bank, uploads them to the
bucket, and categorises each transaction by hand in the Sheet's 'Bank Transactions'
tab.

This module is a small web API (Flask, running on Cloud Run) that sits between the
Sheet and the bucket. The button's Apps Script sends it an HTTP request with an API
key and gets JSON back, which keeps the data processing in Python rather than in
the Sheet. Its
main endpoint, POST /update-transactions:

- Rebuilds the tab from every bank export in the bucket, dropping the duplicates
  where exports overlap
- Keeps the categories the treasurer has already assigned, so only new
  transactions are left to categorise
- Saves a copy of the categorised transactions to the bucket, as a backup

The service keeps no state between runs. Transactions come from the bank exports,
and categories come from the Sheet, where the treasurer edits them. The copies in
the bucket are only a backup for recovery and are never read back. The button asks
for a preview first, and an update that would remove rows from the tab is refused
unless confirmed.
"""

import hmac
import io
import logging
import os
from datetime import UTC, datetime, timedelta

import gspread
import pandas as pd
from flask import Flask, jsonify, request
from google.auth import default
from google.cloud import storage
from gspread.utils import ValueRenderOption

app = Flask(__name__)

# Cloud Run sends anything logged here to Cloud Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

API_KEY = os.environ.get("API_KEY")
BUCKET_NAME = os.environ.get("BUCKET_NAME", "afc-cubo-finance")
RAW_PREFIX = "raw/transactions/"
LATEST_PATH = "processed/transactions/latest/bank_transactions_clean.csv"
SNAPSHOTS_PREFIX = "processed/transactions/snapshots/"

SHEET_NAME = os.environ.get("SHEET_NAME", "Cubo Treasury")
BANK_TAB = "Bank Transactions"

REQUIRED_COLUMNS = [
    "Transaction Date",
    "Transaction Description",
    "Debit Amount",
    "Credit Amount",
    "Balance",
]

SHEETS_SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/drive",
]


def get_storage_client():
    """Returns a Cloud Storage client using the default credentials."""
    return storage.Client()


def get_sheets_client():
    """Returns a Google Sheets client using the default credentials.

    On Cloud Run these are the service account's, so the Sheet must be shared with
    its email as an Editor.
    """
    creds = default(scopes=SHEETS_SCOPES)[0]
    return gspread.authorize(creds)


def list_raw_csvs(storage_client):
    """Returns the bank export blobs (CSV files) in the bucket's raw folder."""
    bucket = storage_client.bucket(BUCKET_NAME)
    blobs = bucket.list_blobs(prefix=RAW_PREFIX)
    blob_csvs = [blob for blob in blobs if blob.name.endswith(".csv")]
    return blob_csvs


def read_blob_csv(blob):
    """Returns the transactions in one bank export blob as a DataFrame."""
    # Handle BOM character
    content = blob.download_as_text(encoding="utf-8-sig")
    return pd.read_csv(io.StringIO(content))


def validate_schema(raw, filename):
    """Raises a ValueError if the bank export is missing a required column."""
    missing = set(REQUIRED_COLUMNS) - set(raw.columns)
    if missing:
        raise ValueError(f"Bank export {filename} is missing columns: {missing}")


def clean_transactions(raw):
    """Returns the transactions from one bank export, cleaned.

    Keeps the required columns, fills empty amounts with 0, collapses repeated
    spaces in descriptions, and replaces Transaction Date with a Datetime column.
    """
    df = raw[list(REQUIRED_COLUMNS)].copy()
    amounts = ["Debit Amount", "Credit Amount"]
    df[amounts] = df[amounts].fillna(0)

    # Collapse runs of spaces to one, e.g. "185008     10" becomes "185008 10". A CSV
    # that has been through Google Sheets can have them squashed already, so the same
    # transaction could otherwise appear with two different descriptions
    df["Transaction Description"] = (
        df["Transaction Description"].str.split().str.join(" ")
    )

    # Extract time from transaction description
    pattern = r"\d{2}[A-Z]{3}\d{2}\s+(\d{2}:\d{2})"
    df["Time"] = df["Transaction Description"].str.extract(pattern)
    # No time means a bank service charge, which happens at about 5pm
    df["Time"] = df["Time"].fillna("17:00")

    df["Transaction Date"] = pd.to_datetime(df["Transaction Date"], format="%d/%m/%Y")
    df["Datetime"] = pd.to_datetime(
        df["Transaction Date"].dt.strftime("%Y-%m-%d") + " " + df["Time"]
    )
    df["Datetime"] = df["Datetime"].dt.strftime("%Y-%m-%d %H:%M")

    # Datetime replaces Transaction Date as the first column
    other_columns = [
        column for column in REQUIRED_COLUMNS if column != "Transaction Date"
    ]
    df = df[["Datetime"] + other_columns]

    return df


def write_to_gcs(storage_client, path, csv_content):
    """Writes CSV content (a string) to a file at the given path in the bucket."""
    bucket = storage_client.bucket(BUCKET_NAME)
    blob = bucket.blob(path)
    blob.upload_from_string(csv_content, content_type="text/csv")


def transaction_key(balance, description):
    """Returns the key that identifies a transaction, wherever it appears.

    Each transaction appears twice: in the bank exports, and as a row in the Sheet.
    The key recognises the two copies as the same transaction, to carry its category
    across and to spot new and removed rows. The bank gives no ID, so the key is the
    balance after the transaction plus the description. Spaces are collapsed and the
    balance is rounded to 2dp, so the copies match however they were formatted.

    The functions sheet_key and transaction_keys build this same key from a Sheet
    row and from a DataFrame of transactions.
    """
    return (round(float(balance), 2), " ".join(str(description).split()))


def sheet_key(row):
    """Returns the transaction key for one row read from the Sheet."""
    return transaction_key(row["Balance"], row["Transaction Description"])


def transaction_keys(transactions):
    """Returns the transaction key for each row of a transactions DataFrame."""
    return [
        transaction_key(balance, description)
        for balance, description in zip(
            transactions["Balance"],
            transactions["Transaction Description"],
            strict=True,
        )
    ]


def parse_sheet_datetime(value):
    """Returns a Datetime cell from the Sheet as a Python datetime.

    Used to show the date range of rows an update would remove. The Sheets API
    returns the cell as a number or as text, depending on what the cell holds.
    """
    # A date cell (as in the Sheet today) comes back as days since 30/12/1899,
    # e.g. 46153.66 is 11/05/2026 15:48 (the fraction is the time of day)
    if isinstance(value, (int, float)):
        return datetime(1899, 12, 30) + timedelta(days=value)
    # A text cell (as this service writes) comes back as e.g. "2026-05-11 15:48"
    return datetime.strptime(value, "%Y-%m-%d %H:%M")


def compare_with_sheet(transactions, sheet_rows):
    """Returns what an update would change in the Sheet, without changing it.

    Compares the transaction keys from the bank exports with the keys of the rows in
    the Sheet. A key only in the exports is a new row. A key only in the Sheet is a
    row the update would remove, because no bank export contains it.
    """
    export_keys = set(transaction_keys(transactions))
    sheet_keys = {sheet_key(row) for row in sheet_rows}

    removed = [row for row in sheet_rows if sheet_key(row) not in export_keys]
    removed_dates = [parse_sheet_datetime(row["Datetime"]) for row in removed]

    return {
        "total_rows": len(transactions),
        "new_rows": {"count": len(export_keys - sheet_keys)},
        "removed_rows": {
            "count": len(removed),
            "categorised": sum(1 for row in removed if row.get("Category")),
            "first_date": min(removed_dates).strftime("%d/%m/%Y") if removed else None,
            "last_date": max(removed_dates).strftime("%d/%m/%Y") if removed else None,
        },
    }


def add_categories(transactions, sheet_rows):
    """Returns a copy of the transactions with a Category column added.

    Each category is the one the treasurer already assigned in the Sheet, matched by
    transaction key. New transactions are left blank.
    """
    categories = {
        sheet_key(row): row["Category"] for row in sheet_rows if row.get("Category")
    }
    categorised_transactions = transactions.copy()
    categorised_transactions["Category"] = [
        categories.get(key, "") for key in transaction_keys(transactions)
    ]
    return categorised_transactions


def write_to_sheet(worksheet, transactions):
    """Wipes the tab and writes the transactions to it, with a header row."""
    worksheet.clear()
    worksheet.update([transactions.columns.tolist()] + transactions.values.tolist())


def error_response(message, status):
    """Returns a JSON error response. Every error from the API has this shape."""
    return jsonify({"status": "error", "message": message}), status


@app.route("/health")
def health():
    """Returns 200 if the service is running."""
    return jsonify({"status": "ok"}), 200


@app.route("/update-transactions", methods=["POST"])
def update_transactions():
    """Rebuilds the tab from the bank exports, keeping existing categories.

    The tab is wiped and rewritten each time, so it mirrors the bank exports. To keep
    the categories, the tab is read before it is wiped, and each category is copied
    onto the matching transaction from the bank exports. Transactions are matched by
    their transaction key (balance and description).
    A row that is in no bank export (an export is missing, or the row was typed by
    hand) would be lost, so removing rows needs force=true.

    Writes a categorised backup to the bucket before updating the Sheet. Requests
    must send the API key in an X-API-Key header.

    Query parameters:
        preview=true  Report what would change, without changing anything.
        force=true    Allow rows that are in no bank export to be removed.
    """
    # Only the button, which sends the API key, may use this endpoint
    sent_key = request.headers.get("X-API-Key", "").encode()
    if not API_KEY or not hmac.compare_digest(sent_key, API_KEY.encode()):
        logger.warning("Update refused: missing or wrong API key")
        return error_response("Unauthorised: missing or wrong API key.", 401)

    preview = request.args.get("preview", "false").lower() == "true"
    force = request.args.get("force", "false").lower() == "true"

    try:
        # Connect to the bucket and to Google Sheets
        storage_client = get_storage_client()
        sheets_client = get_sheets_client()

        # Find the bank exports the treasurer has uploaded to the bucket
        blobs = list_raw_csvs(storage_client)
        if not blobs:
            raise ValueError(
                f"No bank exports found in gs://{BUCKET_NAME}/{RAW_PREFIX}"
            )

        # Read, validate and clean each bank export
        cleaned_exports = []
        for blob in blobs:
            raw = read_blob_csv(blob)
            validate_schema(raw, blob.name)
            cleaned_exports.append(clean_transactions(raw))

        # Combine bank exports, dropping transactions that appear in more than one
        transactions = pd.concat(cleaned_exports).drop_duplicates()
        transactions = transactions.sort_values("Datetime", ascending=False)

        # Read the tab, and work out what an update would change
        worksheet = sheets_client.open(SHEET_NAME).worksheet(BANK_TAB)
        sheet_rows = worksheet.get_all_records(
            value_render_option=ValueRenderOption.unformatted
        )
        changes = compare_with_sheet(transactions, sheet_rows)
        logger.info("Update (preview=%s, force=%s): %s", preview, force, changes)

        # A preview stops here, having changed nothing
        if preview:
            return jsonify({"status": "ok", **changes}), 200

        # Refuse to remove rows from the tab unless confirmed with force=true
        removed_count = changes["removed_rows"]["count"]
        if removed_count and not force:
            logger.warning("Update refused: would remove %s rows", removed_count)
            return error_response(
                "Update refused: it would remove rows. Nothing was changed.",
                409,
            )

        # Copy the treasurer's existing categories onto the transactions
        categorised_transactions = add_categories(transactions, sheet_rows)

        # Back up the categorised transactions to the bucket, as the latest copy
        csv_content = categorised_transactions.to_csv(index=False)
        write_to_gcs(storage_client, LATEST_PATH, csv_content)

        # ...and as a timestamped snapshot, so earlier versions are kept too
        timestamp = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")
        snapshot_path = f"{SNAPSHOTS_PREFIX}{timestamp}_bank_transactions_clean.csv"
        write_to_gcs(storage_client, snapshot_path, csv_content)

        # Wipe the tab and write the categorised transactions to it
        write_to_sheet(worksheet, categorised_transactions)

        return jsonify({"status": "ok", **changes}), 200

    except Exception as e:
        logger.exception("Update failed")
        return error_response(str(e), 500)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8080"))
    app.run(host="0.0.0.0", port=port, debug=False)
