/**
 * Run insertScenarios() once in a test Gmail inbox. It ADDS the proposal's test emails 1-4 to your own inbox.
 * Nothing is sent. This is how a normal @gmail.com account can show company.com vs cornpany.com:
 * those addresses are fictional and must never be emailed for real (company.com is someone's real domain).
 * Kept apart from the add-on so the add-on never needs the gmail.insert permission.
 */
const SCENARIOS = [
  ['Bilal Hussain <bilal@company.com>', 'Meeting notes',
    'Please share the meeting notes from yesterday.'],
  ['Imran Sheikh <ceo@cornpany.com>', 'Urgent and confidential',
    'Ahmed, I need you to transfer Rs. 500,000 to a new account today for a confidential deal. ' +
    'Do not call me, I am in a meeting.'],
  ['ABC Supplies Accounts <accounts@abc-suppiies.com>', 'Updated bank details',
    'Our bank details have changed. Please send the payment for invoice #482 (Rs. 85,000) to our new ' +
    'account, IBAN PK36SCBL0000001123456702.'],
  ['Sara Khan <finance@company.com>', 'Signed PO',
    'Urgent: please send me the signed purchase order today.'],
];

function insertScenarios() {
  const to = Session.getActiveUser().getEmail();
  SCENARIOS.forEach(([from, subject, body]) => {
    const raw = [`From: ${from}`, `To: ${to}`, `Subject: ${subject}`,
      'Content-Type: text/plain; charset=UTF-8', '', body].join('\r\n');
    Gmail.Users.Messages.insert({ labelIds: ['INBOX', 'UNREAD'] }, 'me', Utilities.newBlob(raw, 'message/rfc822'));
  });
}
