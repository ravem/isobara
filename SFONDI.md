<!-- filepath: SFONDI.md -->
# Isobara · Gli sfondi di Adesso

Apri **anteprima.html** nella cartella del progetto. Puoi provare tutte le condizioni con dati di esempio, cambiare la luce sul paesaggio e scegliere il tema dell’interfaccia. La pagina funziona offline.

## Aggiornare Isobara 1.2.0

Aggiorna i file direttamente nella cartella del progetto. Conserva una copia dei file che hai personalizzato.

- `app/static/sfondi/` contiene i 21 SVG.
- `app/static/sfondi.js` seleziona l’immagine e calcola la luce diurna.
- `app/static/sfondi.css` regola il ritaglio, il contrasto e la dissolvenza.
- `app/static/index.html` carica i due nuovi file.
- `app/static/app.js` passa la condizione prevalente e le coordinate al selettore.

Ricarica la pagina con Ctrl+F5 o Cmd+Maiusc+R. Il backend e il file `.env` rimangono invariati. Per una nuova installazione segui [README.md](README.md).

## Come cambia il paesaggio

All’apertura, al cambio di località e a ogni aggiornamento delle previsioni, lo sfondo usa la stessa categoria meteo della scritta in Adesso. In caso di parità fra i modelli vale l’ordine già usato dalla scheda. Se manca una condizione valida, compare `alpi-dati-non-disponibili.svg`.

Il browser ricontrolla ogni minuto e al ritorno sulla pagina la posizione stimata del Sole in base alle coordinate e all’orologio del dispositivo. L’orizzonte è considerato libero, quindi il calcolo può differire dalla luce effettiva in una valle. Il tema chiaro o scuro è indipendente. Il paesaggio è illustrativo e la luna è decorativa.

Gli sfondi sono locali. Nessuna chiamata meteo o AI aggiuntiva. L’app carica solo la scena necessaria. Ogni SVG contiene una delle cinque illustrazioni alpine in WebP e gli elementi grafici della scena. Le animazioni rispettano la preferenza di sistema per la riduzione del movimento. Aprendo uno sfondo con il suffisso `#fermo` puoi vederne una versione statica.

## Immagini

I file sono in `app/static/sfondi/`. Per sostituire una scena, conserva il nome e usa un SVG autonomo in formato panoramico 13∶5. La parte sinistra ospita il testo. Su schermi stretti il browser ritaglia i lati.

| Condizione | Giorno | Notte |
| --- | --- | --- |
| Sereno | `alpi-sereno-giorno.svg` | `alpi-sereno-notte.svg` |
| Parzialmente nuvoloso | `alpi-parzialmente-nuvoloso-giorno.svg` | `alpi-parzialmente-nuvoloso-notte.svg` |
| Cielo coperto | `alpi-cielo-coperto-giorno.svg` | `alpi-cielo-coperto-notte.svg` |
| Nebbia | `alpi-nebbia-giorno.svg` | `alpi-nebbia-notte.svg` |
| Pioviggine | `alpi-pioviggine-giorno.svg` | `alpi-pioviggine-notte.svg` |
| Pioggia | `alpi-pioggia-giorno.svg` | `alpi-pioggia-notte.svg` |
| Pioggia intensa | `alpi-pioggia-intensa-giorno.svg` | `alpi-pioggia-intensa-notte.svg` |
| Pioggia mista a neve | `alpi-pioggia-mista-a-neve-giorno.svg` | `alpi-pioggia-mista-a-neve-notte.svg` |
| Neve | `alpi-neve-giorno.svg` | `alpi-neve-notte.svg` |
| Temporale | `alpi-temporale-giorno.svg` | `alpi-temporale-notte.svg` |

Per cambiare i nomi, aggiorna anche la tabella `names` in `app/static/sfondi.js`. Il precedente disegno `app/static/alpi.svg` resta disponibile per compatibilità.
