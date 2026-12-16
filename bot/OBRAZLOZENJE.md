# Obrazloženje rješenja

## Zadatak 1

| Ruta | Tip | Zašto taj tip |
|---|---|---|
| `payments_transfers` | `rag` | naknade i rokovi su činjenice iz dokumenta koje se ne smiju izmišljati |
| `card_limits` | `rag` | konkretni limiti i naknade; dokument se mijenja bez izmjene koda |
| `exchange_rates` | `static` | tečaj se mijenja tijekom dana, pa odgovor ne smije sadržavati brojke |
| `complaints` | `handoff` | službeni prigovor mora preuzeti čovjek |

**Primjeri.** Po ruti ima 6–10 različitih formulacija: pitanja, opisi situacije i stvarne poruke iz povijesti. Susjedne namjere odvojila sam riječima, npr. limit/declined za limite, a lost/stolen za blokadu kartice. Postojećim rutama dodala sam primjere za pogrešno usmjerene poruke iz povijesti: npr *car loan* je išao na blokadu kartice

**Provjera.** Skripta `bot/tests/task1_check.py` šalje 42 poruke kroz API. Provjerava:
- parafraze novih ruta;
- susjedne i nepovezane poruke;
- korišteni corpus dokument;
- static/handoff odgovore;
- postojeće rute

Rezultati su u `bot/tests/task1_rezultati.md`

- „This bot is not helping” može završiti na `agent_handoff` ili `complaints` - razgovor preuzima čovjek