/**
 * BEC-Guard AI Gmail add-on.
 * Script Properties (Project Settings): API_URL = backend https URL without trailing slash, API_KEY = backend key.
 */
const COLORS = { low: '#188038', medium: '#e37400', high: '#d93025', critical: '#a50e0e' };

function onHomepage() {
  return simpleCard_('Open an email to check it for Business Email Compromise risk.');
}

function onGmailMessage(e) {
  const id = e.gmail.messageId;
  try {
    GmailApp.setCurrentMessageAccessToken(e.gmail.accessToken);
    const m = GmailApp.getMessageById(id);
    const r = call_('/analyze', {
      message_id: id,
      sender: m.getFrom(),
      reply_to: m.getReplyTo(),
      subject: m.getSubject(),
      body: m.getPlainBody().slice(0, 100000),
      date: m.getDate().toISOString(),
    });
    return resultCard_(r, id);
  } catch (err) {
    console.error(err);
    return simpleCard_('Could not analyze this email right now. ' + esc_(err.message));
  }
}

function onReport(e) {
  call_('/report', { message_id: e.parameters.id });
  return CardService.newActionResponseBuilder()
    .setNotification(CardService.newNotification().setText('Reported. Thank you.'))
    .build();
}

function resultCard_(r, id) {
  const head = CardService.newCardSection().addWidget(CardService.newDecoratedText()
    .setTopLabel('Risk score (indicator, not proof)')
    .setText(`<font color="${COLORS[r.level]}"><b>${r.level.toUpperCase()} BEC RISK</b></font>  ${r.score}/100`)
    .setWrapText(true));
  // Reasons can contain attacker-controlled text (display names, domains), so always escape.
  const why = CardService.newCardSection().setHeader('Why this score?');
  r.reasons.forEach((t) => why.addWidget(CardService.newTextParagraph().setText('• ' + esc_(t))));
  if (r.chain.length) {
    why.addWidget(CardService.newTextParagraph().setText('<b>Attack chain:</b> ' + r.chain.map(esc_).join(' → ')));
  }
  why.addWidget(CardService.newTextParagraph().setText('<b>Recommended action:</b> ' + esc_(r.action)));
  const report = CardService.newTextButton()
    .setText(r.reported ? 'Reported' : 'Report suspicious')
    .setDisabled(r.reported)
    .setOnClickAction(CardService.newAction().setFunctionName('onReport').setParameters({ id: id }));
  return CardService.newCardBuilder()
    .setHeader(CardService.newCardHeader().setTitle('BEC-Guard AI'))
    .addSection(head)
    .addSection(why)
    .addSection(CardService.newCardSection().addWidget(report))
    .build();
}

function simpleCard_(text) {
  return CardService.newCardBuilder()
    .setHeader(CardService.newCardHeader().setTitle('BEC-Guard AI'))
    .addSection(CardService.newCardSection().addWidget(CardService.newTextParagraph().setText(text)))
    .build();
}

function call_(path, payload) {
  const p = PropertiesService.getScriptProperties();
  const res = UrlFetchApp.fetch(p.getProperty('API_URL') + path, {
    method: 'post',
    contentType: 'application/json',
    // ngrok-skip-browser-warning: only matters when the backend runs behind free ngrok during development
    headers: { 'X-Api-Key': p.getProperty('API_KEY'), 'ngrok-skip-browser-warning': '1' },
    payload: JSON.stringify(Object.assign({ user: Session.getActiveUser().getEmail() }, payload)),
    muteHttpExceptions: true,
  });
  if (res.getResponseCode() !== 200) throw new Error('Server replied ' + res.getResponseCode());
  return JSON.parse(res.getContentText());
}

function esc_(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}
