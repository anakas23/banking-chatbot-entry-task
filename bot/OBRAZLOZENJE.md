# Obrazloženje rješenja

## Zadatak 1


| Ruta | Tip | Zašto taj tip |
|---|---|---|
| `payments_transfers` | `rag` | naknade i rokovi su činjenice iz dokumenta koje se ne smiju izmišljati |
| `card_limits` | `rag` | konkretni limiti i naknade; dokument se mijenja bez izmjene koda |
| `exchange_rates` | `static` | tečaj se mijenja tijekom dana, pa odgovor ne smije sadržavati brojke |
| `complaints` | `handoff` | službeni prigovor mora preuzeti čovjek |


**Primjeri.** Po ruti ima 6–10 različitih formulacija: pitanja, opisi situacije i stvarne poruke iz povijesti. Susjedne namjere odvojila sam riječima, npr. limit/declined za limite, a lost/stolen za blokadu kartice. Postojećim rutama dodala sam primjere za pogrešno usmjerene poruke iz povijesti: *car loan* je išao na blokadu kartice, a *stole my credit card* na kredite.

**Provjera.** `bot/tests/task1_check.py` šalje 42 poruke kroz API. Provjerava:

- parafraze novih ruta;
- susjedne i nepovezane poruke;
- korišteni corpus dokument;
- static/handoff odgovore;
- postojeće rute.

rezultati su u `bot/tests/task1_rezultati.md`.

**Dvojbeni slučajevi.**

- „This bot is not helping” može završiti na `agent_handoff` ili `complaints` -  razgovor preuzima čovje

## Zadatak 2

**Rute.**

- `giveaway_entry` (`static` + akcija `actions/giveaway_entry.py`) služi za prijavu. Svaki ishod vraća fiksnu poruku (`assistant_message_override`), pa model ne može izmisliti nagradu. Ako akcija padne ili istekne, prikazuje se `static_response`: „prijava nije potvrđena, nagrada nije dodijeljena”.
- `giveaway_rules` (`rag`, dokument s pravilima) odgovara na pitanja o igri, tako da pitanje „koje su nagrade?” nikoga ne prijavi.

**Stanje u Redisu.** Svi ključevi jedne igre imaju prefiks `giveaway:{game_id}:`.

| Ključ | Struktura | Namjena |
|---|---|---|
| `prizes` | STRING (JSON) | popis nagrada, zamrznut pri prvoj prijavi |
| `entries` | HASH | korisnik → njegov dobitak; provjera „već sudjelovao” |
| `winners` | LIST | dobitnici redom dodjele; duljina = broj dodijeljenih nagrada |
| `events` | STREAM | log svakog pokušaja (won / duplicate / exhausted) za reviziju |

**Sprječavanje dvostruke prijave i dodjele.** Provjera korisnika, određivanje sljedeće nagrade i upis su **jedna Lua skripta**. Redis je izvršava atomski, pa dvije istodobne prijave ne mogu dobiti istu poziciju, a isti korisnik ne može biti upisan dvaput. Identitet sudionika je `user_id`, a anonimni korisnik odbija se prije pristupa Redisu.

**Dobitnici, reset i nova igra.** Sve to radi se alatom `bot/tools/giveaway_admin.py`:

- `status` – stanje igre;
- `winners --format csv` – popis dobitnika;
- `events` – log svih pokušaja;
- `reset --yes` – brisanje stanja igre.

Nova igra pokreće se promjenom `game_id` u `routes.yaml`, a stara ostaje u Redisu za reviziju.

**Provjera.**
- `bot/tests/test_giveaway.py`: svi scenariji, **40 istodobnih prijava** (točno 6 dobitnika, nitko dvaput) i nedostupan Redis.
- `bot/tests/task2_check.py`: svi scenariji kroz API i usporedba `ActionResult` sa stanjem u Redisu. Rezultati su u `bot/tests/task2_rezultati.md`.
