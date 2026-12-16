# Payments and Transfers

> Demo document. Fees, limits and times below are illustrative values for the Demo Bank chatbot and do not describe a real bank's price list.

## Types of transfers

Demo Bank supports three kinds of outgoing credit transfers:

- **Domestic transfers** in euro to another account in Croatia.
- **SEPA transfers** in euro to an account in any SEPA country (EU/EEA countries, Switzerland, the United Kingdom and several other European countries).
- **International (non-SEPA) transfers** in other currencies or to countries outside the SEPA area. These are sent through the SWIFT network.

Transfers can be made in mobile banking, internet banking or at a branch.

## SEPA instant payments

Demo Bank supports SEPA instant credit transfers (SCT Inst).

- An instant payment reaches the recipient's account in about 10 seconds, 24 hours a day, 7 days a week, including weekends and holidays.
- The recipient's bank must also support instant payments. If it does not, the payment is sent as a regular SEPA transfer.
- An instant payment cannot be recalled once it has been executed.
- Before sending, the app shows the name registered to the recipient's IBAN ("verification of payee"). If the name does not match, the customer is warned before confirming.

## Fees

| Transfer type | Mobile / internet banking | Branch |
|---|---|---|
| Domestic and SEPA transfer in euro (regular or instant) | free | 2.00 EUR |
| International (non-SEPA) transfer | 0.3% of the amount, min. 10 EUR, max. 50 EUR | 0.5% of the amount, min. 15 EUR, max. 80 EUR |

For international transfers the customer chooses who pays the fees:

- **SHA** (shared) — the sender pays Demo Bank's fee, the recipient pays their bank's fee. This is the default option.
- **OUR** — the sender pays all fees, including those of intermediary banks. An additional 20 EUR is charged.
- **BEN** — the recipient pays all fees; they are deducted from the transferred amount.

Intermediary or recipient banks may charge their own fees, which Demo Bank cannot know in advance.

For transfers in a currency other than the euro, Demo Bank's exchange rate valid at the moment of execution is applied. The exact rate and the converted amount are shown in the app before the customer confirms the transfer.

## Execution times

- Instant payment: about 10 seconds, at any time.
- Regular domestic and SEPA transfer submitted on a business day before 15:00: credited to the recipient's bank on the same day. Submitted later: the next business day.
- International (non-SEPA) transfer: usually 1 to 3 business days, depending on the currency and intermediary banks.

## What is needed for a transfer

- Recipient's name and IBAN.
- For international transfers: the recipient bank's BIC/SWIFT code, and sometimes the recipient's address and a payment purpose.
- Amount and currency.

## Standing orders

A standing order is a regular payment of a fixed amount to the same recipient (for example rent or savings) on a chosen date.

- A standing order can be created, changed or cancelled in mobile banking (Payments > Standing orders), internet banking or at a branch.
- Changes and cancellations must be made at least one business day before the next execution date.
- If there are not enough funds on the execution date, the bank retries for up to 3 business days. After that the payment for that period is skipped.
- Creating or changing a standing order is free in digital channels.

## Wrong or rejected transfers

- If money was sent to a wrong IBAN, the customer should contact the bank as soon as possible. The bank can request a recall, but the return of funds depends on the recipient and cannot be guaranteed.
- A rejected transfer is returned to the sender's account. Fees for a rejected international transfer may not be refunded.
