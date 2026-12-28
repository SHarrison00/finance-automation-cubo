# Treasurer Instructions

## How to update the transactions

1. **Download a bank export.** Download a CSV export of the club account from the bank. Name it something useful, e.g. `transactions_up_to_nov_22_2026.csv`. Pick dates that start on or before the last transaction already in the sheet, so nothing is missed. Overlapping dates are fine, because duplicates are removed automatically.
2. **Upload it to the bucket.** In the Google Cloud console, select the `afc-cubo-finance` project, open *Cloud Storage > Buckets*, open the `afc-cubo-finance` bucket, go into `raw/transactions/`, and click *Upload*.
3. **Click the button.** In the *Cubo Treasury* sheet, choose *AFC Cubo Finance > Update Transactions*.
4. **Read the message.**
   - *"Found N new transactions. Update the sheet?"* Click **Yes**. When it finishes, you'll see *"Done. N new transactions added."*
   - *"No new transactions found."* The export only has transactions you already have. Check you uploaded the latest one.
   - *"This update would remove X transactions..."* Click **No**. The sheet has transactions that aren't in any bank export in the bucket. This could happen if a bank export was deleted or uploaded to the wrong folder, or if someone typed transactions into the sheet by hand. Contact Sam.
   - *"Something went wrong: ..."* Contact Sam with the message shown.
5. **Categorise the new rows.** New transactions have an empty *Category* in the *Bank Transactions* tab. Fill them in. Existing categories are kept on every update.

**Only ever fill in the Category column.** Don't add, delete or edit transactions in the *Bank Transactions* tab by hand. Each update rebuilds the tab from the bank exports, so any change made by hand would be undone, and an edited transaction could lose its category.

**Never delete bank exports from the bucket.** The tab is rebuilt from every export in `raw/transactions/` each time, so a deleted export means missing transactions. If one is deleted by mistake, a copy is kept for a year: contact Sam.

## Where the backups live

All in the `afc-cubo-finance` bucket, unless noted.

- **Raw bank exports:** `raw/transactions/`.
- **Categorised copies:** `processed/transactions/snapshots/`. Every update saves a dated copy of all transactions with their categories. The newest is also in `processed/transactions/latest/`. These are only backups: the categories you work with are always the ones in the sheet.
- **The sheet itself:** *File > Version history* in Google Sheets can restore an earlier version.

If anything is unclear or goes wrong, contact Sam Harrison.
