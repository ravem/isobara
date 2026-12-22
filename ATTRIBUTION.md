# Attribuzione e titolarità dei dati

Isobara è **solo un client**: non produce dati meteo, non possiede i dati e non
li ridistribuisce come propri. Le previsioni, le immagini radar, i risultati di
geocodifica, le tessere cartografiche e i testi generati dall'IA appartengono ai
rispettivi titolari, che ne determinano licenza e condizioni d'uso.

La licenza MIT del codice di Isobara (`LICENSE`) **non si estende** in alcun modo
ai dati di terze parti elencati in questo documento. Isobara non è affiliata,
sponsorizzata né approvata da nessuno dei fornitori elencati.

> Le condizioni d'uso dei servizi possono cambiare. Verificale sempre sui siti
> ufficiali prima di un uso pubblico o professionale.

## Previsioni e dati meteo

| Fonte | Titolare / proprietà dei dati | Licenza / condizioni | Attribuzione richiesta |
| --- | --- | --- | --- |
| **Open-Meteo** (aggregatore, endpoint `api.open-meteo.com`) | Open-Meteo, © Patrick Zippenfenig e collaboratori | Dati API sotto **CC BY 4.0**. API gratuita: uso **non commerciale**, con limiti di chiamate (10.000/giorno, 5.000/ora, 600/minuto). Uso commerciale su licenza dedicata. Il codice di Open-Meteo è AGPLv3 (non incluso in questo repository). | Link a [open-meteo.com](https://open-meteo.com/) con testo tipo “Weather data by Open-Meteo.com”. Citazione: Zippenfenig, P. (2023), Open-Meteo.com Weather API, [doi:10.5281/zenodo.7970649](https://doi.org/10.5281/ZENODO.7970649). |
| **ItaliaMeteo–ARPAE ICON-2I** (via Open-Meteo) | ItaliaMeteo / ARPAE | **CC BY 4.0** | Attribuzione a ItaliaMeteo–ARPAE e link alla licenza. |
| **MeteoSwiss ICON-CH2** (via Open-Meteo) | MeteoSwiss, © Schweizerische Eidgenossenschaft | **CC BY 4.0** | Attribuzione a MeteoSwiss e link alla licenza. |
| **ECMWF IFS 0,25°** (via Open-Meteo) | ECMWF | **CC BY 4.0** (dati aperti ECMWF) | Attribuzione a ECMWF e link alla licenza. |
| **DWD ICON-EU** (via Open-Meteo) | Deutscher Wetterdienst (DWD) | **CC BY** (licenza DWD) | Attribuzione a DWD e link alla licenza. |
| **Open-Meteo Best Match** (probabilità, via Open-Meteo) | Open-Meteo (derivato dalle fonti sopra) | **CC BY 4.0** | Come Open-Meteo. |
| **meteoblue** (endpoint `my.meteoblue.com`) | © meteoblue AG | API gratuita soggetta ai **termini meteoblue** (registrazione, attivazione gratuita a tempo, condizioni proprie; uso commerciale su piano dedicato). Pittogrammi e dati sono di proprietà di meteoblue. | Attribuzione a [meteoblue](https://www.meteoblue.com/) e link al sito. |
| **MET Norway** (endpoint `api.met.no`, modello *locationforecast 2.0 compact*) | © Norwegian Meteorological Institute (*MET Norway*) | **NLOD 2.0** e **CC BY 4.0** | Testo tipo “Data from MET Norway” con link a [api.met.no](https://api.met.no/). Header `User-Agent` identificativo obbligatorio. |

## Geocodifica e altitudini

| Fonte | Titolare / proprietà | Licenza / condizioni | Attribuzione richiesta |
| --- | --- | --- | --- |
| **Open-Meteo Geocoding** (`geocoding-api.open-meteo.com`) | Open-Meteo; dati di località da GeoNames | **CC BY 4.0** (Open-Meteo e GeoNames) | Link a [open-meteo.com](https://open-meteo.com/) e a [GeoNames](https://www.geonames.org/). |
| **Open-Meteo Elevation** (`api.open-meteo.com/v1/elevation`) | Open-Meteo | **CC BY 4.0** | Come Open-Meteo. |
| **Photon** (`photon.komoot.io`) | Servizio e software del progetto Photon (Komoot); dati derivati da OpenStreetMap | Dati OpenStreetMap sotto **ODbL 1.0**; uso del servizio pubblico secondo le condizioni di Komoot/Photon | Attribuzione a OpenStreetMap (vedi sotto) e a [Photon/Komoot](https://photon.komoot.io/). |

## Radar e cartografia

| Fonte | Titolare / proprietà | Licenza / condizioni | Attribuzione richiesta |
| --- | --- | --- | --- |
| **RainViewer Weather Maps API** (`api.rainviewer.com`, `tilecache.rainviewer.com`) | RainViewer e i rispettivi proprietari dei radar nazionali | Gratuita per **uso personale, didattico e piccola comunità**; nessuna garanzia di disponibilità; non pensata per uso commerciale ad alto volume. | Attribuzione obbligatoria tipo “Weather data by [RainViewer](https://www.rainviewer.com/)” con link visibile. |
| **OpenStreetMap** (tessere `tile.openstreetmap.org`) | © OpenStreetMap contributors | **ODbL 1.0**; politica d'uso delle tessere OSM (limiti di volume, User-Agent, caching) | “© [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors” con link alla licenza. |

## Sintesi con intelligenza artificiale

| Fonte | Titolare / proprietà | Condizioni | Note |
| --- | --- | --- | --- |
| **OpenRouter Free** (`openrouter.ai`, router `openrouter/free`) | OpenRouter e il fornitore del modello gratuito di volta in volta selezionato | Le richieste sono soggette ai **termini e all'informativa privacy di OpenRouter** e del modello scelto. Il router gratuito può cambiare modello fra richieste. | Isobara invia coordinate arrotondate a un decimale, quota, orario e riepilogo delle fonti. I testi generati non sono dati di Isobara né del titolare del repository. Nessuna chiave meteo viene inviata all'IA. |

## Librerie e risorse di terze parti

| Risorsa | Licenza | Note |
| --- | --- | --- |
| **Leaflet 1.9.4** (caricato da cdnjs) | **BSD-2-Clause** | Non incluso nel repository. |
| **Chart.js 4.4.7** (caricato da unpkg) | **MIT** | Non incluso nel repository. |
| **Weather Icons** (se usate) | **SIL OFL 1.1** | Vedi licenza Open-Meteo. |

## Titolarità del codice e degli asset originali

- Codice di Isobara (backend, test, JavaScript e CSS originali): © 2026 **ravem**, distribuito con licenza **MIT** (`LICENSE`).
- Asset grafici originali del progetto (`app/static/alpi.svg`, `app/static/mark.svg`, scene SVG/WebP in `app/static/sfondi/`): salvo diversa indicazione, distribuiti con la stessa licenza MIT.
- Eventuali contributori di terze parti mantengono i diritti sui rispettivi contributi.

## Obblighi pratici per chi usa Isobara

1. Mantieni visibili nella pagina i crediti e i link a Open-Meteo, ai modelli meteo
   (ItaliaMeteo–ARPAE, MeteoSwiss, ECMWF, DWD), meteoblue, MET Norway, RainViewer
   e OpenStreetMap.
2. Non presentare i dati come se fossero prodotti o posseduti da Isobara.
3. Se usi il servizio pubblicamente o professionalmente, verifica i limiti e le
   condizioni commerciali di Open-Meteo, meteoblue, RainViewer e delle tessere OSM.
4. Non usare l'API pubblica RainViewer per grandi volumi commerciali senza accordo
   con RainViewer.
5. Per la sintesi IA, rispetta i termini di OpenRouter e del modello selezionato.
6. Non rimuovere gli avvisi di licenza e attribuzione del codice e degli asset.
