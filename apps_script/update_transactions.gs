// Cloud Run service URL. Set the real value in the Sheet's copy of this script only.
// The API key is not in this code: it is the API_KEY Script Property
// (Project Settings > Script Properties), the same value as api_key in Terraform.
const SERVICE_URL = "https://CLOUD_RUN_URL";

function onOpen() {
  const ui = SpreadsheetApp.getUi();
  ui.createMenu('AFC Cubo Finance')
    .addItem('Update Transactions', 'updateTransactions')
    .addToUi();
}

function updateTransactions() {
  const ui = SpreadsheetApp.getUi();
  try {
    // Ask the service what would change. This changes nothing.
    const preview = callService("?preview=true");
    const removed = preview.removed_rows;
    let query = "";

    if (removed.count > 0) {
      const answer = ui.alert(
        "This update would remove " + removed.count + " transactions from the sheet (" +
        removed.first_date + " to " + removed.last_date + "), " + removed.categorised +
        " of them already categorised. They aren't in any bank export in the bucket. " +
        "This could happen if a bank export is missing, or if transactions were typed into the sheet by hand. " +
        "Click No.\n\nRemove them anyway?",
        ui.ButtonSet.YES_NO);
      if (answer !== ui.Button.YES) return;
      query = "?force=true";
    } else if (preview.new_rows.count === 0) {
      ui.alert("No new transactions found. The bank exports in the bucket only contain " +
        "transactions already in the sheet. Have you uploaded the latest bank export?");
      return;
    } else {
      const answer = ui.alert("Found " + preview.new_rows.count + " new transactions. Update the sheet?",
        ui.ButtonSet.YES_NO);
      if (answer !== ui.Button.YES) return;
    }

    const result = callService(query);
    ui.alert("Done. " + result.new_rows.count + " new transactions added. Remember to categorise them.");
  } catch (e) {
    ui.alert("Something went wrong: " + e.message);
  }
}

function callService(query) {
  const url = SERVICE_URL + "/update-transactions" + query;
  const apiKey = PropertiesService.getScriptProperties().getProperty("API_KEY");
  const response = UrlFetchApp.fetch(url, {
    method: "post",
    headers: { "X-API-Key": apiKey },
    muteHttpExceptions: true,
  });
  const body = JSON.parse(response.getContentText());
  if (response.getResponseCode() !== 200) {
    throw new Error(body.message);
  }
  return body;
}
