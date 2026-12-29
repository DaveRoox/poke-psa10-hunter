# PSA 10 Hunter

Cerca carte Pokémon PSA 10 in vendita, controlla il seriale nella foto su PSA e confronta il prezzo con le vendite recenti.

App: https://daveroox.github.io/poke-psa10-hunter/

## Come funziona

1. La pagina (GitHub Pages) avvia il workflow `scan.yml` su GitHub Actions.
2. `scan/scan.py` cerca su eBay gli annunci PSA 10 a prezzo fisso, con foto e venditore affidabile.
3. Abbina ogni annuncio a una carta e parte dalle offerte con il margine più alto.
4. Legge il seriale dalle foto (QR, codice a barre, poi OCR) e lo cerca su PSA: deve esistere, essere un 10 e riguardare quel Pokémon. Lo stesso seriale venduto da più venditori viene segnalato.
5. Calcola la mediana delle vendite PSA 10: ultime 100 o ultimi 90 giorni, il limite che arriva prima.
6. Salva i risultati nel branch `data`. La pagina li copia nel browser.

Una carta è un'occasione se il valore PSA 10 supera la soglia (200 €) e un'offerta costa almeno il 20% in meno, spese incluse. Le soglie si cambiano nelle impostazioni.

Fonti automatiche: eBay e CardTrader, ognuna attiva se la sua chiave è presente. CardTrader non fornisce feedback né foto: l'app accetta solo venditori professionali o ammessi a CardTrader Zero e PSA 10 dichiarati nella descrizione. I suoi dati si aggiornano circa una volta al giorno. Per ogni Pokémon si controllano fino a 40 carte: ogni valore usa una o due richieste PokeInvest e viene riusato per 14 giorni. Per un'offerta conveniente viene ricalcolato se ha più di un giorno.

## Configurazione

1. **Pages**: Settings → Pages → Deploy from a branch → `main`, cartella `/ (root)`.
2. **Secrets**: Settings → Secrets and variables → Actions.

   | Nome | Dove si ottiene |
   |---|---|
   | `EBAY_CLIENT_ID`, `EBAY_CLIENT_SECRET` | https://developer.ebay.com/my/keys (Production) |
   | `CARDTRADER_TOKEN` | Impostazioni del profilo CardTrader (https://www.cardtrader.com/docs/api/full/reference) |
   | `PSA_API_KEY` | Chiave dell'app su https://developer.collectors.com (25 richieste al giorno) |
   | `PSA_CONFIG` | Indirizzo e nomi dei campi della Cert API, vedi sotto |
   | `POKEINVEST_KEY` | https://www.pokeinvest.io/developers (1.000 richieste al mese) |

3. **Token GitHub** da incollare nelle impostazioni dell'app: fine-grained, solo questo repository, permesso *Actions: Read and write*.

### PSA_CONFIG

La documentazione PSA è riservata, quindi indirizzo e nomi dei campi non stanno nel codice. Il secret è un JSON: a destra va il nome del campo nella risposta PSA. Se un campo è dentro un altro, separali con un punto (`gruppo.campo`); in un elenco usa la posizione (`elenco.0.campo`).

```json
{
  "url": "INDIRIZZO/{cert}",
  "number": "campo del seriale",
  "valid": "campo vero/falso sulla validità",
  "subject": "campo del nome della carta",
  "card_number": "campo del numero della carta",
  "set": "campo del set o brand",
  "grade": "campo del voto",
  "year": "campo dell'anno",
  "variety": "campo della variante"
}
```

`number`, `valid`, `year` e `variety` sono facoltativi: se la risposta non li contiene, togli la riga. Se un nome è sbagliato, nessun seriale viene dato per valido.

## Costi di importazione

Con consegna in Svizzera ogni offerta dall'estero include IVA 8,1% e sdoganamento della Posta (13 CHF dall'UE o 16 CHF da altri paesi, più 3% del valore, massimo 70 CHF, IVA esclusa). Se il paese del venditore non è noto si presume estero. Corrieri privati possono costare di più.

## Limiti

- **Cardmarket** blocca gli accessi automatici e non accetta nuove richieste per la sua API. Le sue offerte non vengono quindi cercate.
- **Prezzi PSA**: l'API non li fornisce e la pagina dei prezzi richiede l'accesso, quindi c'è solo il link. Il valore usato è la mediana delle vendite. La pagina PSA di ogni seriale è collegata.
- Un seriale valido può essere copiato su una custodia falsa. Confronta le foto prima di comprare.
- Il repository è pubblico, quindi lo sono anche i risultati nel branch `data`.
- I dati PSA servono solo a controllare che un seriale sia valido e corrisponda all'annuncio. Si conserva l'esito, non i dati.
- Il token è salvato nel browser per `daveroox.github.io`, dominio condiviso con le altre pagine dello stesso account.

## Test

```
pip install -r scan/requirements.txt pytest "qrcode[pil]"
python version.py   # dopo ogni modifica ad app.js o style.css
pytest tests
```

Prezzi: [Prices by PokeInvest](https://www.pokeinvest.io). Elenco Pokémon: PokeAPI. Progetto non affiliato a The Pokémon Company, PSA, eBay o Cardmarket.
