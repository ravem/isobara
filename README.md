# Isobara 1.2.0

Applicazione web self-hosted per il confronto delle previsioni meteo a cinque giorni, da oggi al quarto giorno successivo, secondo l'ora di Roma. Il punto iniziale è Padova; la località si può cambiare dalla ricerca o dalla mappa.

Isobara non produce dati meteo: interroga più fonti, le normalizza in un formato comune e le mostra affiancate (senza "scegliere" un modello vincente), con una sintesi numerica in Python e una sintesi discorsiva opzionale tramite IA.

- **Licenza del codice**: MIT — vedi [LICENSE](LICENSE)
- **Titolarità e licenze dei dati**: vedi [ATTRIBUTION.md](ATTRIBUTION.md)

---

## Come funziona

### Architettura

```
Browser  ──HTTP──▶  Backend FastAPI (Python)  ──HTTPS──▶  Fonti esterne
  │                   │
  │                   ├─ Open-Meteo (4 modelli + Best Match + geocoding + quota)
  │                   ├─ Meteoblue (opzionale, richiede chiave)
  │                   ├─ MET Norway
  │                   ├─ Photon/Komoot (geocodifica)
  │                   ├─ RainViewer (radar)
  │                   └─ OpenRouter Free (sintesi IA, opzionale)
  │
  └── CDN (Chart.js, Leaflet), tessere OpenStreetMap e RainViewer
```

Tutta l'applicazione gira sul server: il browser non riceve mai le chiavi API. Il frontend è statico (`app/static/`) servito dallo stesso processo FastAPI.

### Flusso di una richiesta

1. **Geocodifica** — `GET /api/geocode?q=...` interroga Open-Meteo Geocoding e Photon/Komoot, unisce e deduplica i risultati, dà priorità all'Italia e recupera le quote in batch.
2. **Previsioni** — `GET /api/forecast?lat=...&lon=...` chiama in parallelo i provider con scadenza individuale di 10 s. Ogni fonte è indipendente: un guasto lascia la risposta a HTTP 200 e riporta lo stato della singola fonte.
3. **Normalizzazione** — le risposte eterogenee vengono ricondotte a un'unica sequenza oraria e a valori giornalieri (vedi [Normalizzazione e limiti](#normalizzazione-e-limiti)).
4. **Cache** — previsioni e sintesi sono tenute in memoria, senza storico su disco.
5. **Sintesi** — `POST /api/summary` produce un riepilogo numerico; se `OPENROUTER_API_KEY` è configurata, tenta anche la sintesi IA tramite `openrouter/free`.

### Struttura del repository

| Percorso | Contenuto |
|---|---|
| `app/main.py` | Applicazione FastAPI, configurazione, endpoint, cache, geocodifica, radar |
| `app/providers.py` | Client HTTP verso i provider meteo e parser/normalizzatori |
| `app/models.py` | Modelli Pydantic e calcoli comuni |
| `app/codes.py` | Mappatura dei codici meteo e dei pittogrammi |
| `app/summary.py` | Sintesi numerica e integrazione OpenRouter Free |
| `app/usage.py` | Registro locale e conteggio dei consumi |
| `app/static/` | Frontend (HTML, CSS, JS, SVG, sfondi) |
| `tests/test_app.py` | Test con unittest e trasporti httpx simulati |
| `SFONDI.md` | Documentazione degli sfondi alpini e della pagina `anteprima.html` |

---

## Requisiti

- Debian o altro Linux con Python **3.11+**
- `python3-venv`, `ca-certificates`, `tzdata`, `git`
- Connettività in uscita verso i provider meteo (HTTPS)
- Per l'interfaccia: un browser con accesso a Internet (CDN e tessere mappa)

---

## Installazione

I comandi per i pacchetti di sistema richiedono privilegi amministrativi; il resto va eseguito come utente normale.

```bash
sudo apt update
sudo apt install python3 python3-venv ca-certificates tzdata git
cd ~
git clone https://github.com/ravem/isobara.git
cd isobara
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
install -m 600 .env.example .env
```

Prima di avviare, inserisci le chiavi in `.env` con il tuo editor (vedi [Configurazione](#configurazione)).

Verifica l'installazione con i test (non richiedono chiavi né rete):

```bash
.venv/bin/python -m unittest discover -s tests -v
```

---

## Avvio

```bash
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Apri [http://127.0.0.1:8000](http://127.0.0.1:8000). Per fermare il processo premi Ctrl+C. Agli avvii successivi ripeti solo il comando Uvicorn.

> Usa **un solo worker**: cache, registro e contatori sono in memoria nel processo. Con più worker ogni processo avrebbe i propri limiti e la propria cache.

### Accesso da un altro computer

Senza aprire porte sulla LAN, esegui dal tuo computer:

```bash
ssh -N -L 8000:127.0.0.1:8000 utente@server
```

Poi apri `http://127.0.0.1:8000` in locale. In alternativa sostituisci `127.0.0.1` con l'indirizzo LAN del server e limita l'accesso alla rete fidata.

Chiunque raggiunga il servizio può usare le quote dei servizi meteo e di OpenRouter e vedere le coordinate arrotondate nel registro. **L'app non gestisce utenti**: mantieni il servizio privato o dietro autenticazione.

### Avvio come servizio (systemd, opzionale)

```ini
[Unit]
Description=Isobara
After=network-online.target
Wants=network-online.target

[Service]
User=tuoutente
WorkingDirectory=/home/tuoutente/isobara
EnvironmentFile=/home/tuoutente/isobara/.env
ExecStart=/home/tuoutente/isobara/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
Restart=on-failure
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=full
ProtectHome=read-only

[Install]
WantedBy=multi-user.target
```

Per l'esposizione pubblica metti davanti un reverse proxy (es. nginx) con HTTPS; il backend resta in ascolto solo su `127.0.0.1`.

---

## Configurazione

La configurazione avviene tramite variabili d'ambiente o file `.env` (le variabili d'ambiente hanno precedenza). Proteggi `.env` con permessi `600` e non versionarlo mai. Il repository contiene solo `.env.example` con valori vuoti.

| Variabile | Obbligatoria | Descrizione |
|---|---|---|
| `CACHE_TTL` | No | Validità in secondi di previsioni e sintesi. Predefinito `1200`. Con `0` le chiamate non riutilizzano la cache. |
| `METEOBLUE_API_KEY` | No | Chiave Meteoblue Basic per la quinta fonte. Se assente, Meteoblue risulta `unconfigured`. |
| `OPENROUTER_API_KEY` | No | Chiave dedicata alla sintesi e alla lettura dei consumi. Se assente resta la sola sintesi numerica. |
| `OPENROUTER_DAILY_LIMIT` | No | Da `0` a `40` tentativi di generazione al giorno per processo. Predefinito `40`. Con `0` la generazione è disattivata ma la quota resta consultabile. |
| `OPENROUTER_MODEL` | No | Modello OpenRouter. Predefinito `openrouter/free`. |
| `SUMMARY_TTL` | No | Validità in secondi della cache delle sintesi. Predefinito `3600`. |
| `MET_NO_USER_AGENT` | Consigliata | Header `User-Agent` identificativo richiesto da MET Norway (deve contenere un contatto o un link). |

### Chiavi e sicurezza

- Crea una [chiave OpenRouter dedicata](https://openrouter.ai/settings/keys) e inseriscila solo sul server. Una chiave condivisa con altre applicazioni registra anche le loro spese: conservala in modo riservato e non abilitare la ricarica automatica.
- La chiave Meteoblue è facoltativa; senza di essa restano disponibili le altre fonti.
- Nessuna chiave meteo viene inviata all'IA.

### Sintesi con OpenRouter Free

Isobara usa soltanto `openrouter/free` tramite `POST https://openrouter.ai/api/v1/chat/completions`, con prezzo massimo di ingresso e uscita pari a zero. Il servizio sceglie un modello gratuito, che può cambiare fra richieste. Nessuno strumento esterno, nessun modello a pagamento e nessun secondo tentativo automatico.

Il modello riceve istruzioni, coordinate arrotondate a un decimale, quota, orario e riepilogo delle fonti. I dati sono trattati anche dal fornitore del modello selezionato.

Comportamento in caso di problemi:

- attesa massima 60 s;
- se l'IA è disattivata, risponde con errore o il testo è troncato, la scheda mostra la sintesi numerica calcolata in Python;
- anche gli errori contano fra i tentativi giornalieri;
- una risposta HTTP 429 sospende le chiamate per il tempo indicato da `Retry-After` (predefinito 5 minuti);
- richieste concorrenti o ripetute per la stessa previsione condividono la sintesi;
- un aggiornamento forzato delle previsioni può comportare una nuova chiamata.

### Registro e consumi

La scheda **Uso API** (`/#uso`) mostra i consumi senza generare previsioni.

- **Richieste di Isobara**: tentativi locali di generazione dall'inizio della giornata UTC o dall'avvio del processo, se più recente. Il limite locale è indipendente dal limite del fornitore.
- **Quota gratuita account**: utilizzo e limite restituiti da OpenRouter, compreso l'eventuale uso di altre chiavi dello stesso account. Gli aggiornamenti possono arrivare in ritardo.
- **Token di Isobara**: somma di ingresso, uscita e totale, incluse le risposte troncate. Se mancano dati i totali sono parziali; un trattino indica un dato non comunicato.
- **Spesa della chiave**: crediti in USD per giorno e mese comunicati da OpenRouter.
- **Registro di Isobara**: ultimi 100 eventi in RAM. Mostra data e ora di Roma, evento, esito, codice HTTP, coordinate a due decimali, modello effettivo, token, durata e costo. I filtri distinguono chiamate API, riuso ed errori. "Condivisa", "Cache" e "Blocco locale" non consumano una nuova generazione.

Dettagli operativi: il registro si aggiorna ogni 10 secondi mentre la scheda è visibile; il controllo quota usa `GET /api/v1/key` all'apertura e circa ogni minuto; i metadati possono essere riutilizzati per 60 secondi. La giornata dei contatori termina alle 00:00 UTC. Registro e totali locali si azzerano al riavvio; nessun log è scritto su disco. Per le attività registrate dal fornitore consulta [OpenRouter Activity](https://openrouter.ai/activity).

---

## Come leggere la pagina

- **Panoramica** — condizioni attuali simulate dai modelli. Temperatura e altre misure sono mediane sui dati disponibili; l'icona è la categoria più frequente (a parità prevale il primo modello dell'elenco). Il disegno alpino è decorativo e cambia con la condizione meteo e l'ora.
- **Previsioni a 5 giorni** — minime, massime e probabilità giornaliere. I giorni parziali restano in Modelli ed esclusi dalle mediane. Clicca su un giorno per filtrare il grafico, di nuovo per tornare a cinque giorni; clicca sui nomi della legenda per nascondere o riattivare le serie.
- **Modelli** — ogni fonte separatamente, con stato, condizioni attuali, dati giornalieri e tabelle orarie. UR = umidità relativa; vento in km/h; direzione di provenienza in gradi da nord; zero termico in metri sul livello del mare (può differire dalla quota neve).
- **Radar** — Leaflet, OpenStreetMap e immagini osservate di RainViewer. Il cursore seleziona un fotogramma delle ultime due ore; il tasto di riproduzione avanza di un passo. Richiede copertura radar locale e accesso a Internet; lo zoom dei dati è limitato al livello 7. Clicca su un punto per cambiare località. Il tasto in alto aggiorna le previsioni saltando la cache, quello nella scheda ricarica il radar.
- **Sintesi** — distingue l'analisi OpenRouter dal riepilogo numerico. La concordanza fra modelli è indicativa; non viene stimato un punteggio di accuratezza storica.

---

## Normalizzazione e limiti

1. Quattro richieste all'endpoint gratuito `https://api.open-meteo.com/v1/forecast` consultano ItaliaMeteo ARPAE ICON-2I, MeteoSwiss ICON-CH2, ECMWF IFS 0,25° e DWD ICON-EU. Una quinta richiesta leggera recupera le probabilità da Open-Meteo Best Match e sostituisce solo i valori assenti entro la copertura del singolo modello. L'asterisco segnala il dato integrato; la mediana della panoramica conta l'integrazione una sola volta.
2. ICON-2I ha un orizzonte indicativo di 60–72 ore dall'emissione: si conservano solo i campioni forniti e le ore mancanti valgono `null`. Per ICON-CH2 una risposta 400 o una serie termica vuota produce lo stato `out_of_domain`. L'intervallo civile di cinque giorni può includere 119, 120 o 121 ore; le due ore con lo stesso orario autunnale sono mantenute in ordine quando la fonte le espone.
3. Per Meteoblue si usano due dizionari distinti di pittogrammi. La quota nota viene inviata con `asl` intero; se si clicca sulla mappa senza quota, la richiesta a Meteoblue lascia al servizio la determinazione della quota. Pagina e riepilogo usano la prima quota valida dei payload Open-Meteo. Le griglie dei provider possono rappresentare altitudini diverse nei rilievi.
4. Per Meteoblue, con `P` in mm e frazione nevosa `f`, la pioggia è `P × (1 − f)` mm e la neve fresca stimata è `P × f` cm. Il rapporto 10:1 è una semplificazione. Open-Meteo fornisce già la neve in cm; il campo `rain` di Open-Meteo può escludere i rovesci, quindi per il confronto complessivo va usato il totale delle precipitazioni.
5. DWD ICON-EU si ottiene con `models=icon_eu` (identificativo interno `icon_eu`), usa le stesse unità degli altri modelli Open-Meteo e partecipa ai grafici orari. Le serie orarie possono includere interpolazioni; se il modello termina prima dei cinque giorni gli intervalli scoperti restano vuoti.
6. La cache per processo è un dizionario indicizzato da latitudine e longitudine arrotondate a due decimali, con al massimo 128 celle. Alla lettura e all'inserimento vengono eliminate le voci scadute e quelle del giorno precedente; a capacità piena esce la voce più vecchia. Coordinate molto vicine possono condividere quota e dati della prima richiesta: usa l'aggiornamento manuale per ricalcolare la cella. Le richieste contemporanee per la stessa cella condividono l'operazione in corso.

---

## API locali

| Metodo | Percorso | Risposta |
|---|---|---|
| GET | `/api/geocode?q=Trento` | Fino a dieci risultati, Italia per prima. Un guasto della ricerca restituisce 503; la selezione sulla mappa resta utilizzabile. |
| GET | `/api/forecast?lat=45.4064&lon=11.8768` | Coordinate, quota, orario, date, sequenza oraria e cinque provider. Parametri facoltativi: `elevation` (metri), `refresh=true`. |
| POST | `/api/summary` | Corpo JSON con `lat`, `lon` e facoltativamente `elevation`. Restituisce `source`, `text`, `status`, `reused` ed eventualmente `model`. |
| GET | `/api/usage` | Registro locale, contatori e limite del processo in RAM. |
| GET | `/api/usage/key` | Quota gratuita dell'account e spesa della chiave. Nessuna etichetta o credenziale. |
| GET | `/api/radar` | Host e fotogrammi disponibili oppure indicazione di indisponibilità. |
| GET | `/openapi.json` | Schema generato da FastAPI. |

Per coordinate valide un guasto meteo lascia la risposta forecast a HTTP 200. Ogni fonte riporta `status` e `status_message`; i valori ammessi sono `ok`, `error`, `unconfigured`, `out_of_domain`. Errori di validazione delle coordinate producono 422. Le chiamate ai provider partono insieme con scadenza individuale di 10 s; il risultato della previsione è disponibile prima della sintesi.

---

## Test

I **31 test** usano `unittest` e trasporti `httpx` simulati: non richiedono chiavi né connessioni esterne. Coprono conversioni, cache, concorrenza, richieste duplicate, mancata copertura, timeout, chiavi rifiutate, cambio dell'ora, radar, sintesi e fallback.

```bash
.venv/bin/python -m unittest discover -s tests -v
```

Verifica con i servizi reali: apri la scheda **Modelli**, controlla i cinque stati e verifica che la scheda di sintesi riporti "OpenRouter Free" dopo una risposta valida; controlla **Uso API** e ricarica la panoramica entro il TTL per verificare il riuso della risposta.

---

## Fonti e dipendenze esterne

- [Open-Meteo Forecast](https://open-meteo.com/en/docs) e [ricerca località](https://open-meteo.com/en/docs/geocoding-api) — dati CC BY 4.0
- [ItaliaMeteo ARPAE](https://open-meteo.com/en/docs/italia-meteo-arpae-api), [MeteoSwiss](https://open-meteo.com/en/docs/meteoswiss-api) ed [ECMWF](https://open-meteo.com/en/docs/ecmwf-api)
- [Pittogrammi Meteoblue](https://docs.meteoblue.com/en/meteo/variables/pictograms) e [variabili](https://docs.meteoblue.com/en/meteo/variables/weather-variables)
- [DWD ICON-EU](https://open-meteo.com/en/docs/dwd-api) e [piano gratuito Open-Meteo](https://open-meteo.com/en/pricing)
- [MET Norway](https://api.met.no/) — NLOD 2.0 / CC BY 4.0
- [OpenRouter Free](https://openrouter.ai/docs/guides/routing/routers/free-router), [limiti](https://openrouter.ai/docs/api/reference/limits) e [consumi](https://openrouter.ai/docs/cookbook/administration/usage-accounting)
- [RainViewer Weather Maps](https://www.rainviewer.com/api/weather-maps-api.html), [limiti del servizio](https://www.rainviewer.com/api/transition-faq.html) e [OpenStreetMap](https://www.openstreetmap.org/copyright)

Il browser scarica Chart.js e Leaflet da unpkg e cdnjs, oltre alle tessere di OpenStreetMap e RainViewer, e comunica l'area visualizzata ai servizi cartografici. Verifica quote e condizioni d'uso, in particolare prima di usi professionali: il radar pubblico RainViewer è destinato a usi personali e didattici.

---

## Licenza e attribuzione

- **Codice di Isobara**: licenza **MIT**, © 2026 ravem. Vedi [LICENSE](LICENSE).
- **Dati meteo, radar, geocodifica, mappa e sintesi IA**: non sono di proprietà di Isobara e **non sono coperti dalla licenza MIT del codice**. Appartengono ai rispettivi fornitori e sono soggetti alle loro licenze e condizioni d'uso. L'elenco completo con licenze e obblighi di attribuzione è in [ATTRIBUTION.md](ATTRIBUTION.md).

In sintesi: Open-Meteo e i modelli ItaliaMeteo–ARPAE, MeteoSwiss, ECMWF e DWD sono in genere **CC BY 4.0** (attribuzione obbligatoria, uso gratuito non commerciale con limiti); MET Norway è **NLOD 2.0 / CC BY 4.0**; OpenStreetMap è **ODbL 1.0**; RainViewer è gratuito per **uso personale e didattico** con attribuzione obbligatoria; meteoblue e OpenRouter hanno **termini propri**. Mantenere visibili i crediti e i link nelle pagine dell'app.
