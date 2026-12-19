// Google Apps Script: stores comments, feedback and channel suggestions in the sheet this script is attached to.
function sheet_() {
  var ss = SpreadsheetApp.getActiveSpreadsheet(), s = ss.getSheetByName("log");
  if (!s) { s = ss.insertSheet("log"); s.appendRow(["ts", "type", "vid", "name", "text", "extra"]); }
  return s;
}
function doGet(e) {
  var vid = e.parameter.vid, rows = sheet_().getDataRange().getValues().slice(1);
  var out = rows.filter(function (r) { return r[1] === "comment" && r[2] === vid; })
                .map(function (r) { return { ts: r[0], name: r[3], text: r[4] }; });
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}
function doPost(e) {
  var d = JSON.parse(e.postData.contents);
  var extra = d.q || d.link || "";
  var name = d.name || "";
  sheet_().appendRow([Date.now(), String(d.type || "").slice(0, 20), String(d.vid || "").slice(0, 20),
                      String(name).slice(0, 80), String(d.text || "").slice(0, 1000), String(extra).slice(0, 300)]);
  return ContentService.createTextOutput("ok");
}
