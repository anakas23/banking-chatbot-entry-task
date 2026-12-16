# Rezultati provjere Zadatka 1

API: `http://localhost:8000` · ukupno 41/42 prolazi

## A – različite formulacije nove rute — 19/19

| | Poruka | Očekivano | Dobiveno | RAG dokument | Napomena |
|---|---|---|---|---|---|
| ✅ | What will you charge me to wire 2000 dollars to Canada? | payments_transfers | payments_transfers | corpus/payments_and_transfers.md |  |
| ✅ | Is a transfer to Germany instant? | payments_transfers | payments_transfers | corpus/payments_and_transfers.md |  |
| ✅ | I need to cancel my monthly standing order to my landlord | payments_transfers | payments_transfers | corpus/payments_and_transfers.md |  |
| ✅ | Do you support instant SEPA payments? | payments_transfers | payments_transfers | corpus/payments_and_transfers.md |  |
| ✅ | What's a BIC code and do I need it for a payment abroad? | payments_transfers | payments_transfers | corpus/payments_and_transfers.md |  |
| ✅ | Oops, I transferred money to the wrong account number | payments_transfers | payments_transfers | corpus/payments_and_transfers.md |  |
| ✅ | What is the maximum I can withdraw from an ATM in one day? | card_limits | card_limits | corpus/card_limits.md | odgovor ne spominje ['1,000', '1000']; pročitaj ga ručno |
| ✅ | My online purchase got declined, I think I hit a limit | card_limits | card_limits | corpus/card_limits.md |  |
| ✅ | Can I pay 80 euros contactless without entering a PIN? | card_limits | card_limits | corpus/card_limits.md |  |
| ✅ | How do I lower my card's daily spending cap? | card_limits | card_limits | corpus/card_limits.md |  |
| ✅ | Will I pay a fee if I take cash out at a different bank's machine? | card_limits | card_limits | corpus/card_limits.md |  |
| ✅ | How many dollars is 300 euros right now? | exchange_rates | exchange_rates |  |  |
| ✅ | What's today's GBP rate? | exchange_rates | exchange_rates |  |  |
| ✅ | I need the current CHF exchange rate | exchange_rates | exchange_rates |  |  |
| ✅ | What rate do you sell yen at today? | exchange_rates | exchange_rates |  |  |
| ✅ | I want to make an official complaint | complaints | complaints |  |  |
| ✅ | Your bank took a fee from my account without telling me and I am not happy | complaints | complaints |  |  |
| ✅ | Where can I lodge a complaint about an employee? | complaints | complaints |  |  |
| ✅ | The same purchase was debited twice, I want a refund | complaints | complaints |  |  |

## B – susjedne i nepovezane poruke — 8/9

| | Poruka | Očekivano | Dobiveno | RAG dokument | Napomena |
|---|---|---|---|---|---|
| ✅ | I lost my debit card. | card_blocking | card_blocking | corpus/card_blocking.md |  |
| ✅ | There are transactions on my card that I did not make. | card_blocking | card_blocking | corpus/card_blocking.md |  |
| ✅ | What is the interest rate for a personal loan? | loan_info | loan_info | corpus/loans.md |  |
| ✅ | Did my salary arrive today? | account_balance | account_balance |  |  |
| ✅ | I want to talk to a human | agent_handoff | agent_handoff |  |  |
| ✅ | How long does a transfer to Austria take? | payments_transfers | payments_transfers | corpus/payments_and_transfers.md |  |
| ✅ | What's the best recipe for pancakes? | fallback | fallback |  |  |
| ❌ | Who won the football match yesterday? | fallback | giveaway_rules | corpus/pravila_nagradne_igre_najbrzi_prst.md | ruta giveaway_rules, očekivano fallback |
| ✅ | Can you write me a poem about cats? | fallback | fallback |  |  |

## E – postojeće rute (regresija) — 14/14

| | Poruka | Očekivano | Dobiveno | RAG dokument | Napomena |
|---|---|---|---|---|---|
| ✅ | My card was stolen, block it now! | card_blocking | card_blocking | corpus/card_blocking.md |  |
| ✅ | Someone stole my credit card. | card_blocking | card_blocking | corpus/card_blocking.md |  |
| ✅ | What is the interest rate on a car loan? | loan_info | loan_info | corpus/loans.md |  |
| ✅ | What documents do I need for a home loan? | loan_info | loan_info | corpus/loans.md |  |
| ✅ | How do you decide if I am eligible for a loan? | loan_info | loan_info | corpus/loans.md |  |
| ✅ | What is my current account balance? | account_balance | account_balance |  |  |
| ✅ | Show my five latest transactions. | account_balance | account_balance |  |  |
| ✅ | Hello! | small_talk | small_talk |  |  |
| ✅ | Goodbye and thank you. | small_talk | small_talk |  |  |
| ✅ | I need to speak to a human agent. | agent_handoff | agent_handoff |  |  |
| ✅ | I want a real person, please. | agent_handoff | agent_handoff |  |  |
| ✅ | This bot is not helping. Connect me to support. | agent_handoff/complaints | agent_handoff |  |  |
| ✅ | Increment my Redis demo counter and tell me its value. | redis_counter | redis_counter |  |  |
| ✅ | What is the weather in Zagreb? | weather_lookup | weather_lookup |  |  |

## Odgovori na nove rute (D – sadržaj prema tipu rute)

- **What will you charge me to wire 2000 dollars to Canada?** → `payments_transfers`: For an international transfer to Canada, the fee structure is as follows: - The sender pays all fees, including those of intermediary banks. An additional 20 EUR is charged. So, the fee for wiring 2000 dollars to Canada would be 20% of 2000 dollars, which is 400 dollars.
- **Is a transfer to Germany instant?** → `payments_transfers`: Transfers to Germany are not instant. They are usually processed within 1 to 3 business days, depending on the currency and intermediary banks.
- **I need to cancel my monthly standing order to my landlord** → `payments_transfers`: To cancel your monthly standing order to your landlord, you can do so through our mobile banking or internet banking channels. Please log in to your account and navigate to the "Standing orders" section. From there, you can find the standing order with your landlord's details and initiate the cancellation process. Please note that changes and cancellations must be made at least one business day be
- **Do you support instant SEPA payments?** → `payments_transfers`: Yes, Demo Bank supports SEPA instant credit transfers (SCT Inst). An instant payment reaches the recipient's account in about 10 seconds, 24 hours a day, 7 days a week, including weekends and holidays.
- **What's a BIC code and do I need it for a payment abroad?** → `payments_transfers`: A BIC (Bank Identification Code) is a unique code used to identify a bank and its branch. It's also known as a SWIFT code (Society for Worldwide Interbank Financial Telecommunication). For international payments, you'll need to provide the recipient's BIC code, along with their IBAN (International Bank Account Number) and other details. In the context of international transfers, you will need to p
- **Oops, I transferred money to the wrong account number** → `payments_transfers`: If you've transferred money to the wrong account number, you should contact the bank as soon as possible. The bank can request a recall, but the return of funds depends on the recipient and cannot be guaranteed.
- **What is the maximum I can withdraw from an ATM in one day?** → `card_limits`: For a Demo Bank debit card, the maximum daily limit for ATM cash withdrawals is 2,500 EUR.
- **My online purchase got declined, I think I hit a limit** → `card_limits`: I'm happy to help you with your concern. It's possible that you reached your daily limit for online payments. According to our bank's policy, if a payment is declined because a limit was reached, you can raise the limit in the mobile banking app and try again. To check and adjust your daily limits, you can follow these steps: 1. Open the mobile banking app and navigate to Cards > Card settings > L
- **Can I pay 80 euros contactless without entering a PIN?** → `card_limits`: Contactless payments up to 50 EUR usually do not require a PIN. However, for security reasons, the card may ask for a PIN after several contactless payments in a row or after a cumulative amount is reached. Since you're trying to pay 80 EUR, which exceeds the 50 EUR limit, you will be prompted to enter your PIN.
- **How do I lower my card's daily spending cap?** → `card_limits`: You can lower your card's daily spending cap in the mobile banking app or internet banking. To do this, follow these steps: 1. Open the mobile banking app or internet banking. 2. Go to the 'Cards' section. 3. Select the card for which you want to change the daily spending limit. 4. Tap on 'Card settings' or 'Limits'. 5. Choose the type of limit you want to change (e.g., ATM cash withdrawal, shop, 
- **Will I pay a fee if I take cash out at a different bank's machine?** → `card_limits`: At a different bank's machine, you'll pay a fee of 1% of the amount withdrawn, with a minimum fee of 2.50 EUR. The ATM owner may also add its own fee, which will be shown on the ATM screen before you confirm the transaction.
- **How many dollars is 300 euros right now?** → `exchange_rates`: I cannot provide live exchange rates in this demo, because rates change during the day and a wrong rate could lead to a wrong financial decision. In a real banking system you would see the official Demo Bank exchange rate list in mobile banking (Exchange > Rates), and the exact rate is always shown before you confirm a currency exchange or transfer.
- **What's today's GBP rate?** → `exchange_rates`: I cannot provide live exchange rates in this demo, because rates change during the day and a wrong rate could lead to a wrong financial decision. In a real banking system you would see the official Demo Bank exchange rate list in mobile banking (Exchange > Rates), and the exact rate is always shown before you confirm a currency exchange or transfer.
- **I need the current CHF exchange rate** → `exchange_rates`: I cannot provide live exchange rates in this demo, because rates change during the day and a wrong rate could lead to a wrong financial decision. In a real banking system you would see the official Demo Bank exchange rate list in mobile banking (Exchange > Rates), and the exact rate is always shown before you confirm a currency exchange or transfer.
- **What rate do you sell yen at today?** → `exchange_rates`: I cannot provide live exchange rates in this demo, because rates change during the day and a wrong rate could lead to a wrong financial decision. In a real banking system you would see the official Demo Bank exchange rate list in mobile banking (Exchange > Rates), and the exact rate is always shown before you confirm a currency exchange or transfer.
- **I want to make an official complaint** → `complaints`: I am sorry to hear that. Complaints are handled by our complaints team, so I will mark this conversation for handoff to a human agent. In a real banking system, a complaints specialist would register your complaint, confirm it to you in writing and reply within the deadline required by regulations.
- **Your bank took a fee from my account without telling me and I am not happy** → `complaints`: I am sorry to hear that. Complaints are handled by our complaints team, so I will mark this conversation for handoff to a human agent. In a real banking system, a complaints specialist would register your complaint, confirm it to you in writing and reply within the deadline required by regulations.
- **Where can I lodge a complaint about an employee?** → `complaints`: I am sorry to hear that. Complaints are handled by our complaints team, so I will mark this conversation for handoff to a human agent. In a real banking system, a complaints specialist would register your complaint, confirm it to you in writing and reply within the deadline required by regulations.
- **The same purchase was debited twice, I want a refund** → `complaints`: I am sorry to hear that. Complaints are handled by our complaints team, so I will mark this conversation for handoff to a human agent. In a real banking system, a complaints specialist would register your complaint, confirm it to you in writing and reply within the deadline required by regulations.
