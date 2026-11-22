function onOpen() {
  const ui = SpreadsheetApp.getUi();
  ui.createMenu('AFC Cubo Finance')
    .addItem('Update Transactions', 'updateTransactions')
    .addToUi();
}

function updateTransactions() {
  const url = "https://YOUR-CLOUD-RUN-URL/update-transactions";
  const response = UrlFetchApp.fetch(url, { method: "post" });
  if (response.getResponseCode() === 200) {
    SpreadsheetApp.getUi().alert("Transactions updated successfully.");
  } else {
    SpreadsheetApp.getUi().alert("Something went wrong. Status: " + response.getResponseCode());
  }
}