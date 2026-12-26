/**
 * Gravel Kompass – Bilder zu Anfragen und Kommentaren annehmen.
 *
 * Eigenes Apps-Script-Projekt „Gravel Kompass Bilder“ (getrennt vom Eingang, kennt den Schlüssel der Routine nicht).
 * Die Website schickt ein verkleinertes JPEG mit Zugangscode; das Skript legt es in Thomas' Google Drive im Ordner
 * „Gravel Kompass Bilder“ ab (privat, nicht freigegeben) und gibt die Datei-ID zurück. Die Website schreibt den Link
 * in die Nachricht, Claude öffnet das Bild beim Abarbeiten über Google Drive.
 *
 * Einrichten: Skripteigenschaft ZUGANGSCODE anlegen (gleicher Code wie beim Eingang), dann Bereitstellen → Web-App,
 * „Ausführen als: Ich“, „Zugriff: Jeder“. Die Web-App-Adresse steht in index.html (UPLOAD_URL).
 */
var ORDNER = 'Gravel Kompass Bilder';
var MAX_ZEICHEN = 3000000;        // ca. 2 MB Bild
var MAX_BILDER_PRO_TAG = 40;
var MAX_FEHLVERSUCHE_PRO_TAG = 50;   // danach ist der Upload bis morgen zu (gegen Durchprobieren des Codes)

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    lock.waitLock(20000);
    var roh = (e && e.postData && e.postData.contents) || '';
    if (!roh || roh.length > MAX_ZEICHEN) return antwort({ fehler: 'groesse' });
    var d = JSON.parse(roh);
    var props = PropertiesService.getScriptProperties();
    if (zaehler(props, 'FEHLVERSUCHE') >= MAX_FEHLVERSUCHE_PRO_TAG) return antwort({ fehler: 'limit' });
    if (!codeOk(props, d.code)) {
      hoch(props, 'FEHLVERSUCHE');
      return antwort({ fehler: 'code' });
    }
    if (zaehler(props, 'BILDER') >= MAX_BILDER_PRO_TAG) return antwort({ fehler: 'limit' });
    var bytes = Utilities.base64Decode(String(d.bild || ''));
    // nur echte JPEG-Dateien (FF D8 FF)
    if (bytes.length < 100 || (bytes[0] & 255) !== 255 || (bytes[1] & 255) !== 216 || (bytes[2] & 255) !== 255) return antwort({ fehler: 'format' });
    var name = Utilities.formatDate(new Date(), 'Europe/Berlin', 'yyyy-MM-dd_HH-mm-ss') + '.jpg';
    var datei = ordner(props).createFile(Utilities.newBlob(bytes, 'image/jpeg', name));
    hoch(props, 'BILDER');
    return antwort({ id: datei.getId() });
  } catch (err) {
    Logger.log(err);
    return antwort({ fehler: 'technik' });
  } finally {
    lock.releaseLock();
  }
}

function antwort(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function codeOk(props, code) {
  var ein = String(code || '').trim().toLowerCase();
  return !!ein && ['ZUGANGSCODE', 'ADMIN_CODE'].some(function (k) {
    return ein === String(props.getProperty(k) || '').trim().toLowerCase();
  });
}

function heute() { return Utilities.formatDate(new Date(), 'Europe/Berlin', 'yyyy-MM-dd'); }
function zaehler(props, k) {
  var t = String(props.getProperty(k) || '').split('|');
  return t[0] === heute() ? Number(t[1]) || 0 : 0;
}
function hoch(props, k) { props.setProperty(k, heute() + '|' + (zaehler(props, k) + 1)); }

function ordner(props) {
  var id = props.getProperty('ORDNER_ID');
  if (id) { try { var o = DriveApp.getFolderById(id); if (!o.isTrashed()) return o; } catch (e) {} }
  var neu = DriveApp.createFolder(ORDNER);
  props.setProperty('ORDNER_ID', neu.getId());
  return neu;
}

/** Einmal von Hand ausführen: fragt die Berechtigung ab und legt den Ordner an. */
function einrichten() { Logger.log(ordner(PropertiesService.getScriptProperties()).getUrl()); }
