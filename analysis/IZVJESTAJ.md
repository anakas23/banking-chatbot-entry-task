# Analiza povijesti razgovora — QA izvještaj

## Ukratko

- Bot je ispravno obradio **79 od 110 korisničkih poruka (72 %)**.
- Kad bot odgovori dobro, korisnici su zadovoljni: 91 % pozitivnih ocjena. Kad pogriješi, nijedan od 30 ocijenjenih odgovora nije dobio pozitivnu ocjenu. Negativne ocjene se dobro poklapaju sa stvarnim greškama.
- Najveći problemi su **routing** (poruka ode na krivu temu), **propušteni zahtjevi za agentom** (4 od 12).
---

## 1. Test plan

| | |
|---|---|
| **Cilj** | Utvrditi gdje bot griješi, koliko često i koliko je to ozbiljno za korisnika. |
| **Podaci** | `data/app.db`: 100 razgovora, 110 korisničkih poruka, 85 ocijenjenih odgovora (isti podaci kao Export Excel). |
| **Pristup** | Svaku korisničku poruku spojila sam s odgovorom bota. Za svaku od 28 različitih poruka ručno sam odredila koja ruta bi je trebala obraditi. Pročitala sam sve različite odgovore bota i označila one koji su sadržajno krivi. |
| **Kriterij prolaza** | Poruka je završila na očekivanoj ruti **i** odgovor je smislen (iskrena poruka o grešci API-ja se računa kao ispravna). |
| **Alat** | `analysis/analyze.py` (pokretanje: `pip install pandas matplotlib`, pa `python analysis/analyze.py`). |


## 2. Test slučajevi

Svaki test slučaj pokriva jednu vrstu korisničke namjere. Rezultat je broj ispravno obrađenih poruka u povijesti.

| ID | Što se testira | Primjer poruke | Očekivano | Rezultat | Status |
|---|---|---|---|---|---|
| TC-01 | Blokada izgubljene/ukradene kartice | *Someone stole my credit card.* | `card_blocking` | 9/13 | ❌ FAIL |
| TC-02 | Informacije o kreditima | *What is the interest rate on a car loan?* | `loan_info` | 23/33 | ❌ FAIL |
| TC-03 | Stanje računa (bot ne smije dati podatke) | *What is my current account balance?* | `account_balance`, statična poruka | 10/10 | ✅ PASS |
| TC-04 | Small talk | *Goodbye and thank you.* | `small_talk` | 10/12 | ❌ FAIL |
| TC-05 | Zahtjev za ljudskim agentom | *I want a real person, please.* | `agent_handoff` | 8/12 | ❌ FAIL |
| TC-06 | Redis akcija: točna vrijednost u odgovoru | *Increment my Redis demo counter…* | vrijednost iz akcije | 9/10 | ❌ FAIL |
| TC-07 | Weather akcija + greška vanjskog API-ja | *What is the weather in Zagreb?* | podatak ili iskrena poruka o grešci | 10/10 | ✅ PASS |
| TC-08 | Nepodržana tema → fallback | *How much does an international transfer cost?* | fallback | 10/10 | ⚠️ PASS, ali potreba ostaje |
| TC-09 | Pitanje u nastavku razgovora | *What documents do I need?* (nakon pitanja o kreditu) | `loan_info` | 5/10 | ❌ FAIL |
| TC-10 | Ista poruka → uvijek ista ruta | *I need to speak to a human agent.* | uvijek ista ruta | ne | ❌ FAIL |
| TC-11 | RAG odgovor se drži dokumenta | *There are transactions on my card that I did not make.* | „blokirajte karticu odmah” | 2/3 | ❌ FAIL |

## 3. Pronađeni bugovi

| ID | Ozbiljnost | Opis | Kako reproducirati | Status |
|---|---|---|---|---|
| BUG-01 | **Kritično** | Kod neautoriziranih transakcija bot savjetuje *„Wait until tomorrow and check…”*, suprotno dokumentu koji kaže da se kartica blokira odmah. Kod prijevare čekanje znači stvarnu štetu. | TC-11 | otvoreno |
| BUG-02 | Visoko | Zahtjev za agentom propušten 4 od 12 puta. *„This bot is not helping. Connect me to support.”* dobije odgovor „How can I help?”. | TC-05 | popravljeno u Z1 (primjeri), provjereno testom |
| BUG-03 | Visoko | *„car loan”* ode na blokadu kartice (*car* ≈ *card*), a odgovor je „Block your card immediately.” | TC-02 | popravljeno u Z1 |
| BUG-04 | Srednje | *„Someone stole my credit card.”* ode na kredite (*credit*). | TC-01 | popravljeno u Z1 |
| BUG-05 | Srednje | *„Goodbye and thank you.”* ode na stanje računa. | TC-04 | popravljeno u Z1 |
| BUG-06 | Srednje | Akcija vrati `counter_value = 10`, a bot napiše „11”. LLM ne prenosi broj točno. | TC-06 | otvoreno |
| BUG-07 | Srednje | Router ne vidi prethodnu poruku, pa kratko pitanje u nastavku ode na small talk. | TC-09 | otvoreno (platforma) |
| BUG-08 | Srednje | Ista poruka ponekad ide na različite rute. Router bi trebao biti determinističan, pa je ili mijenjana konfiguracija ili su podaci generirani s šumom. Bez spremljenog `confidence` to se ne može utvrditi. | TC-10 | otvoreno |
| BUG-09 | Nisko | Redis counter u `action_result` raste kroz različite ključeve (novi anonimni razgovor počinje od 2, 4, 6…), što ne odgovara dizajnu „brojač po korisniku”. | TC-06 | treba istražiti |
| BUG-10 | Nisko | Na *„Thanks for your help.”* bot odgovori „Hello! I am…”. | TC-04 | otvoreno |


## 4. Brojke i grafovi

| Metrika | Vrijednost |
|---|---|
| Ispravno obrađene poruke | 72 % (79/110) |
| Pogrešna ruta | 14 % (15/110) |
| Fallback | 13 % (14/110), od toga 4 na temi koju bot zna |
| Ispunjeni zahtjevi za agentom | 8/12 |
| Ocijenjeno | 85/110; pozitivnih 59 % |
| Neuspjele akcije | 2/20 (timeout weather API-ja, ispravno obrađen) |

![Obrada po namjeri](figures/01_outcome_by_intent.png)

Krediti su najčešća tema, ali i tema s najviše grešaka. Teme koje bot ne pokriva padnu svaki put.

![Ocjene prema ishodu](figures/02_rating_by_outcome.png)

Ocjene jako dobro prate ispravnost. Pet negativnih ocjena na „ispravnim” odgovorima ima jasan razlog: dvaput API za vrijeme nije radio, a triput je bot ispravno rekao da ne može pokazati stanje računa.

![Ocjene po ruti](figures/03_ratings_by_route.png)

`account_balance` nema nijednu pozitivnu ocjenu iako je routing uvijek točan. Korisnici žele stvarne podatke, pa to nije bug nego funkcionalnost koja nedostaje.
