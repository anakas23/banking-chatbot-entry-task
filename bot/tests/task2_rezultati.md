# Rezultati provjere Zadatka 2

Igra `najbrzi_prst_2026_01`, testni korisnici `qa-3b7f76-*` · ukupno 27/28 prolazi

| | Scenarij | Korak | Detalji |
|---|---|---|---|
| ✅ | 1 | anonimni korisnik | ruta=giveaway_entry, outcome=rejected_anonymous, odgovor: Only signed-in (known) users can take part in the "Najbrži prst" giveaway, because each participant must be identifiable |
| ✅ | 1 | anonimni pokušaj nije zapisan u Redis | nema ključeva igre |
| ✅ | 2 | prvi korisnik osvaja 1. nagradu | outcome=won, position=1, prize=car |
| ✅ | 3 | isti korisnik, isti razgovor | outcome=duplicate, original=car |
| ✅ | 4 | isti korisnik, novi razgovor | outcome=duplicate, original_position=1 |
| ✅ | 5 | korisnik b osvaja 2. nagradu | position=2, prize=laptop, preostalo=4 |
| ✅ | 5 | korisnik c osvaja 3. nagradu | position=3, prize=mobile_phone, preostalo=3 |
| ✅ | 5 | korisnik d osvaja 4. nagradu | position=4, prize=keychain, preostalo=2 |
| ✅ | 5 | korisnik e osvaja 5. nagradu | position=5, prize=keychain, preostalo=1 |
| ✅ | 5 | korisnik f osvaja 6. nagradu | position=6, prize=keychain, preostalo=0 |
| ✅ | 6 | sedmi korisnik — fond iscrpljen | outcome=exhausted, odgovor: Thank you for your interest, but all prizes in the "Najbrži prst" giveaway have already been awarded. The prize fund is  |
| ✅ | 7 | Redis: točno 6 dobitnika, točan redoslijed nagrada | ['car', 'laptop', 'mobile_phone', 'keychain', 'keychain', 'keychain'] |
| ✅ | 7 | Redis: dobitnici su korisnici a-f tim redom | ['a', 'b', 'c', 'd', 'e', 'f'] |
| ✅ | 7 | Redis: log pokušaja (6 won, 2 duplicate, 1 exhausted) | ['won', 'duplicate', 'duplicate', 'won', 'won', 'won', 'won', 'won', 'exhausted'] |
| ✅ | 8 | pitanje o pravilima → giveaway_rules, bez prijave | ruta=giveaway_rules |
| ✅ | 8 | postojeća ruta: I lost my debit card. | očekivano card_blocking, dobiveno card_blocking |
| ✅ | 8 | postojeća ruta: What is the interest rate for a personal loan? | očekivano loan_info, dobiveno loan_info |
| ✅ | 8 | postojeća ruta: How much does an international transfer cost? | očekivano payments_transfers, dobiveno payments_transfers |
| ✅ | 8 | postojeća ruta: What's today's GBP rate? | očekivano exchange_rates, dobiveno exchange_rates |
| ✅ | 8 | postojeća ruta: What is my current account balance? | očekivano account_balance, dobiveno account_balance |
| ✅ | 8 | postojeća ruta: Hello! | očekivano small_talk, dobiveno small_talk |
| ✅ | 8 | postojeća ruta: I want to talk to a human | očekivano agent_handoff, dobiveno agent_handoff |
| ✅ | 8 | postojeća ruta: What's the best recipe for pancakes? | očekivano fallback, dobiveno fallback |
| ❌ | 9 | formulacija: Please enter me into the prize game | ruta=giveaway_entry, outcome=None |
| ✅ | 9 | formulacija: I'd like to take part in the Najbrži prst giveaway | ruta=giveaway_entry, outcome=exhausted |
| ✅ | 9 | formulacija: Can I join the fastest finger competition? | ruta=giveaway_entry, outcome=exhausted |
| ✅ | 9 | formulacija: Sign me up for the giveaway please | ruta=giveaway_entry, outcome=exhausted |
| ✅ | 9 | Redis: i dalje točno 6 dobitnika | 6 |

Rezultati jedinica: `bot/tests/test_giveaway.py` (konkurentnost, nedostupan Redis).
