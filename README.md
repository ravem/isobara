<!-- filepath: README.md -->
# Isobara 1.2.0

Confronto meteo a cinque giorni per Debian, da oggi al quarto giorno successivo, secondo l’ora di Roma. Il punto iniziale è Padova. Seleziona un’altra località dalla ricerca o direttamente nella scheda Radar.

## Installazione su Debian

Usa Python 3.11 o successivo. Apri un terminale nella cartella in cui vuoi scaricare il progetto. I comandi per i pacchetti di sistema richiedono privilegi amministrativi. Esegui il resto come utente normale.

```bash
sudo apt update
sudo apt install python3 python3-venv ca-certificates tzdata git
cd ~
git clone https://github.com/ravem/isobara.git
cd isobara
python3 --version
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
install -m 600 .env.example .env
# Prima di avviare, inserisci le chiavi in .env con il tuo editor.
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1 --no-access-log
```

Apri [http://127.0.0.1:8000](http://127.0.0.1:8000) sul server. Per fermare il processo premi Ctrl+C. Agli avvii successivi ripeti solo il comando Uvicorn dalla cartella Isobara. Evita di ricreare il file `.env` se contiene già le tue chiavi.

Per consultare l’app dal tuo computer senza aprire una porta sulla LAN, esegui da quel computer `ssh -N -L 8000:127.0.0.1:8000 utente@server` sostituendo il nome utente e il nome del server. Apri lo stesso indirizzo locale. In alternativa sostituisci 127.0.0.1 nel comando Uvicorn con l’indirizzo LAN del server e consenti l’accesso solo dalla rete fidata. Chiunque raggiunga il servizio può utilizzare le quote dei servizi meteo e di OpenRouter e vedere le coordinate arrotondate nel registro. L’app non gestisce utenti. Mantieni il servizio privato.

## Configurazione su Debian

Tutta l’applicazione gira sul server Debian. La sintesi automatica opzionale viene elaborata tramite OpenRouter Free. Le chiamate partono dal backend. Il browser non riceve le chiavi.

Se aggiorni da una versione precedente, esegui il pull in una nuova directory. Trasferisci solo il valore di METEOBLUE_API_KEY e l’eventuale CACHE_TTL nel nuovo file `.env`. Inserisci la chiave OpenRouter, riavvia Uvicorn e ricarica la pagina. Le variabili d’ambiente hanno precedenza sul file `.env`. Proteggilo con permessi 600. Il repository contiene solo un esempio vuoto (`.env.example`).

| Variabile | Valore |
|---|---|
| CACHE_TTL | Validità in secondi di previsioni e sintesi. Predefinito 1200. Con 0 le chiamate non riutilizzano la cache. |
| METEOBLUE_API_KEY | Chiave Meteoblue Basic per la quinta fonte, facoltativa. |
| OPENROUTER_API_KEY | Chiave dedicata alla sintesi e alla lettura dei consumi. Se assente rimane la sintesi numerica. |
| OPENROUTER_DAILY_LIMIT | Da 0 a 40 tentativi di generazione al giorno per processo. Predefinito 40. Con 0 la generazione è disattivata e puoi ancora consultare la quota. |

### Analisi OpenRouter Free

Crea una [chiave dedicata](https://openrouter.ai/settings/keys) e inseriscila sul server senza inviarla in chat. Puoi controllarne i consumi dalla scheda **Uso API**. Una chiave condivisa con altre applicazioni può registrare anche le loro spese. Per evitare spese da altri usi conserva la chiave in modo riservato e non abilitare la ricarica automatica.

Isobara usa soltanto `openrouter/free` tramite POST HTTPS a `https://openrouter.ai/api/v1/chat/completions`, con prezzo massimo di ingresso e uscita pari a zero. Il servizio sceglie un modello gratuito, che può cambiare fra richieste. Nessuno strumento esterno, modello a pagamento o secondo tentativo automatico. Il modello riceve istruzioni, coordinate arrotondate a un decimale, quota, orario e riepilogo delle fonti. I dati sono trattati anche dal fornitore del modello selezionato. Nessuna chiave meteo viene inviata all’IA.

Il limite di attesa è 60 secondi. Se l’IA è disattivata, il servizio risponde con un errore oppure il testo è troncato, la scheda mostra la sintesi numerica calcolata in Python. Anche gli errori contano fra i tentativi. Una risposta HTTP 429 sospende le chiamate per il tempo indicato da Retry-After in secondi, con 5 minuti predefiniti. La prima visita alla panoramica genera una sintesi se la chiave è configurata e i dati sono disponibili. Le richieste concorrenti o ripetute per la stessa previsione condividono la sintesi. Un aggiornamento forzato delle previsioni può comportare una nuova chiamata.

### Registro e consumi

Apri [Uso API](http://127.0.0.1:8000/#uso) direttamente per controllare i consumi senza generare previsioni oppure clicca su “Registro OpenRouter” nella scheda della sintesi.

- **Richieste di Isobara** conta i tentativi locali di generazione dall’inizio della giornata UTC o dall’avvio del processo, se più recente. Il limite locale è indipendente dal limite del fornitore. Usa un solo worker.
- **Quota gratuita account** mostra l’utilizzo e il limite delle richieste gratuite restituiti da OpenRouter, compreso l’eventuale uso da altre chiavi dell’account. Gli aggiornamenti del servizio possono arrivare in ritardo. Il limite corrente dipende dal piano. L’ora indicata è quella di lettura.
- **Token di Isobara** somma i valori restituiti per ingresso, uscita e totale, inclusi quelli di risposte troncate. Se mancano dati, i totali sono parziali. Un trattino indica un dato non comunicato.
- **Spesa della chiave** mostra i crediti in USD per giorno e mese comunicati da OpenRouter. È possibile avere molte chiamate con spesa zero.
- **Registro di Isobara** contiene gli ultimi 100 eventi in RAM, anche dei giorni precedenti se ancora in memoria. Mostra data e ora di Roma, evento, esito, codice HTTP se disponibile, coordinate a due decimali, modello effettivo, token, durata e costo. I filtri distinguono le chiamate API, il riuso e gli errori. “Condivisa” indica che una richiesta ha atteso un’analisi già in corso. “Cache” indica il riutilizzo di un risultato già pronto. “Blocco locale” indica che il server non ha inviato la richiesta. Nessuna di queste tre categorie consuma una nuova generazione.

Il registro locale viene aggiornato ogni 10 secondi mentre la scheda è visibile. Il controllo della quota usa GET /api/v1/key, distinto dalla generazione. Avviene all’apertura e circa ogni minuto con la scheda visibile. “Aggiorna registro” rilegge i dati senza chiedere una sintesi. Le letture dei metadati possono essere riutilizzate per 60 secondi. Il numero di controlli è indicato sotto la tabella.

La giornata dei contatori termina alle 00:00 UTC. Il registro e i totali locali si azzerano al riavvio del processo. Nessun log di Isobara è scritto su disco. Il riavvio non modifica la quota remota. Per le attività registrate dal fornitore consulta [OpenRouter Activity](https://openrouter.ai/activity). Se il controllo remoto fallisce, il registro locale resta accessibile.

## Come leggere la pagina

- **Panoramica** mostra le condizioni attuali simulate dai modelli. La temperatura e le altre misure sono mediane sui dati disponibili. L’icona indica la categoria più frequente. A parità prevale il primo modello nell’elenco. Il disegno alpino è decorativo.
- **Previsioni a 5 giorni** mostra minime, massime e probabilità giornaliere. I giorni parziali restano consultabili in Modelli e vengono esclusi dalle mediane. Clicca su un giorno per filtrare il grafico e di nuovo per tornare ai cinque giorni. Clicca sui nomi della legenda per nascondere o riattivare le serie.
- **Modelli** riporta le fonti separatamente, con stato, condizioni attuali, dati giornalieri e tabelle orarie. Le tabelle ampie scorrono orizzontalmente. UR indica l’umidità relativa. Il vento è espresso in km/h e la direzione è quella di provenienza in gradi da nord. Lo zero termico è in metri sul livello del mare e può differire dalla quota neve.
- **Radar** usa Leaflet, OpenStreetMap e le immagini osservate di RainViewer. Il cursore seleziona un fotogramma delle ultime due ore. Il tasto di riproduzione avanza una volta nella sequenza. Il radar richiede copertura locale e accesso a Internet. Lo zoom dei dati radar è limitato al livello 7, oltre il quale le immagini si ingrandiscono. Clicca sul punto di interesse, attendi il cambio di località e apri Panoramica. Il tasto in alto aggiorna le previsioni saltando la cache, quello dentro la scheda ricarica il radar.
- **Sintesi** distingue l’analisi ottenuta tramite OpenRouter dal riepilogo numerico. La concordanza fra modelli è indicativa. Non viene stimato un punteggio di accuratezza storica.

## Normalizzazione e limiti

1. Quattro richieste distinte all’endpoint gratuito https://api.open-meteo.com/v1/forecast consultano ItaliaMeteo ARPAE ICON-2I, MeteoSwiss ICON-CH2, ECMWF IFS 0,25° e DWD ICON-EU. Una quinta richiesta leggera recupera le probabilità da Open-Meteo Best Match. Sostituisce solo valori assenti entro la copertura del singolo modello. L’asterisco segnala il dato integrato. La mediana della panoramica conta questa integrazione una sola volta.
2. ICON-2I ha un orizzonte indicativo di 60–72 ore dall’emissione. Si conservano solo i campioni forniti. Le ore mancanti, anche nel quarto e quinto giorno, valgono null. Per ICON-CH2 una risposta 400 o una serie termica vuota produce lo stato out_of_domain. L’intervallo civile è di cinque giorni e può includere 119, 120 o 121 ore. Le due eventuali ore con lo stesso orario autunnale sono mantenute in ordine quando la fonte le espone.
3. Per Meteoblue vengono usati due dizionari distinti di pittogrammi. La quota nota viene inviata con asl intero. Se si clicca sulla mappa senza quota, la richiesta parallela a Meteoblue lascia al servizio la determinazione della quota. La pagina e il riepilogo usano la prima quota valida dei payload Open-Meteo. Le griglie dei provider possono rappresentare altitudini diverse nei rilievi.
4. Per Meteoblue, con P in mm e frazione nevosa f, la pioggia è P × (1 − f) mm e la neve fresca stimata è P × f cm. Il rapporto 10:1 è una semplificazione, la densità della neve varia. Open-Meteo fornisce già la neve in cm. Il campo rain di Open-Meteo può escludere i rovesci. Usa il totale delle precipitazioni per il confronto complessivo.
5. DWD ICON-EU si ottiene con `models=icon_eu`. L’identificativo interno è `icon_eu`. Usa le stesse unità degli altri modelli Open-Meteo e partecipa ai grafici orari di pioggia, neve e precipitazioni totali. Le serie orarie fornite dal servizio possono comprendere interpolazioni. Se il modello termina prima dei cinque giorni, gli intervalli scoperti rimangono vuoti.
6. La cache per processo è un dizionario indicizzato da latitudine e longitudine arrotondate a due decimali, con al massimo 128 celle. Alla lettura e all’inserimento vengono eliminate le voci scadute e quelle del giorno precedente. A capacità piena esce la voce più vecchia. Coordinate molto vicine possono condividere quota e dati della prima richiesta. Usa l’aggiornamento manuale per ricalcolare la cella. Nessuno storico su disco. Le richieste contemporanee per la stessa cella condividono l’operazione in corso.

## API locali

| Metodo | Percorso | Risposta |
|---|---|---|
| GET | /api/geocode?q=Trento | Fino a dieci risultati, Italia per prima. Un guasto della ricerca restituisce 503, la selezione sulla mappa rimane utilizzabile. |
| GET | /api/forecast?lat=45.4064&lon=11.8768 | Coordinate, quota, orario, date, sequenza oraria e cinque provider. Parametri aggiuntivi facoltativi elevation in metri e refresh=true. |
| POST | /api/summary | Corpo JSON con lat, lon e facoltativamente elevation. Restituisce source, text, status, reused ed eventualmente model. |
| GET | /api/usage | Registro locale, contatori e limite del processo in RAM. |
| GET | /api/usage/key | Quota gratuita dell’account e spesa della chiave. Nessuna etichetta o credenziale. |
| GET | /api/radar | Host e fotogrammi disponibili oppure indicazione di indisponibilità. |
| GET | /openapi.json | Schema generato da FastAPI. |

Per coordinate valide un guasto meteo lascia la risposta forecast a HTTP 200. Ogni fonte riporta status e status_message. I valori ammessi sono ok, error, unconfigured e out_of_domain. Errori di validazione delle coordinate producono 422. Le chiamate ai provider partono insieme con scadenza individuale di 10 s. Il risultato della previsione è disponibile prima della sintesi.

## Verifica e fonti

I 27 test usano unittest e trasporti simulati httpx. Non richiedono chiavi o connessioni esterne. Coprono conversioni, cache, concorrenza, richieste duplicate, mancata copertura, timeout, chiavi rifiutate, cambio dell’ora, radar, sintesi e fallback. Per verificare l’installazione con i servizi reali apri la scheda Modelli, controlla i cinque stati e verifica che la scheda di sintesi riporti “OpenRouter Free” dopo una risposta valida. Controlla “Uso API” e ricarica la panoramica entro il TTL per verificare il riuso della risposta.

L’installazione è locale. Il server richiede connettività verso i provider e il browser scarica Chart.js e Leaflet da unpkg e cdnjs, oltre alle tessere di OpenStreetMap e RainViewer. Il browser comunica l’area visualizzata ai servizi cartografici. Verifica quote e condizioni d’uso dei servizi, in particolare prima di usi professionali. Il radar pubblico RainViewer è destinato a usi personali e didattici.

- [Open-Meteo Forecast](https://open-meteo.com/en/docs) e [ricerca località](https://open-meteo.com/en/docs/geocoding-api)
- [ItaliaMeteo ARPAE](https://open-meteo.com/en/docs/italia-meteo-arpae-api), [MeteoSwiss](https://open-meteo.com/en/docs/meteoswiss-api) ed [ECMWF](https://open-meteo.com/en/docs/ecmwf-api)
- [Pittogrammi Meteoblue](https://docs.meteoblue.com/en/meteo/variables/pictograms) e [variabili](https://docs.meteoblue.com/en/meteo/variables/weather-variables)
- [DWD ICON-EU](https://open-meteo.com/en/docs/dwd-api) e [piano gratuito Open-Meteo](https://open-meteo.com/en/pricing)
- [OpenRouter Free](https://openrouter.ai/docs/guides/routing/routers/free-router), [limiti](https://openrouter.ai/docs/api/reference/limits) e [consumi](https://openrouter.ai/docs/cookbook/administration/usage-accounting)
- [RainViewer Weather Maps](https://www.rainviewer.com/api/weather-maps-api.html), [limiti del servizio](https://www.rainviewer.com/api/transition-faq.html) e [OpenStreetMap](https://www.openstreetmap.org/copyright)

## Licenza e attribuzione

- **Codice di Isobara**: licenza **MIT**, © 2026 ravem. Vedi [LICENSE](LICENSE).
- **Dati meteo, radar, geocodifica, mappa e sintesi IA**: non sono di proprietà di Isobara e **non sono coperti dalla licenza MIT del codice**. Appartengono ai rispettivi fornitori e sono soggetti alle loro licenze e condizioni d’uso. L’elenco completo con licenze e obblighi di attribuzione è in [ATTRIBUTION.md](ATTRIBUTION.md).

In sintesi: Open-Meteo e i modelli ItaliaMeteo–ARPAE, MeteoSwiss, ECMWF e DWD sono in genere **CC BY 4.0** (attribuzione obbligatoria, uso gratuito non commerciale con limiti); MET Norway è **NLOD 2.0 / CC BY 4.0**; OpenStreetMap è **ODbL 1.0**; RainViewer è gratuito per **uso personale e didattico** con attribuzione obbligatoria; meteoblue e OpenRouter hanno **termini propri**. Mantenere visibili i crediti e i link nelle pagine dell’app.
