// filepath: app/static/app.js
'use strict';
const $ = id => document.getElementById(id);
const paths = {
  search: 'M17 17l5 5M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0',
  refresh: 'M21 5v6h-6M3 19v-6h6M4 8a9 9 0 0 1 16 1l1 2M3 13l1 2a9 9 0 0 0 16 1',
  moon: 'M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11Z',
  sun: 'M17 12a5 5 0 1 0-10 0 5 5 0 0 0 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
  drop: 'M12 2C10 6 5 10 5 15a7 7 0 1 0 14 0c0-5-5-9-7-13Z',
  wind: 'M3 8h10a3 3 0 1 0-3-3M2 12h17a3 3 0 1 0-3-3M4 16h10a3 3 0 1 1-3 3',
  level: 'm2 19 8-14 5 9 3-5 5 10H2Zm5-9 3 2 3-2',
  cloud: 'M6 19a5 5 0 0 1-1-10 7 7 0 0 1 13 1 4.5 4.5 0 1 1 0 9Z',
  calendar: 'M5 5H19Q21 5 21 7V19Q21 21 19 21H5Q3 21 3 19V7Q3 5 5 5M3 10H21M8 3V7M16 3V7M8 15H9M13 15H14',
  spark: 'M10 3Q10 12 2 13Q10 14 10 22Q11 14 19 13Q11 12 10 3ZM19 2V8M16 5H22',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  play: 'M6 4v16l13-8Z',
  pause: 'M8 4v16M16 4v16'
};
const ico = name =>
`<svg class="ico" aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`;
document.querySelectorAll('[data-icon]').forEach(e => e.innerHTML = ico(e.dataset.icon));
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
} [c]));
const fmt = (n, unit = '', digits = 1) => Number.isFinite(n) ? n.toLocaleString('it-IT', {
  maximumFractionDigits: digits
}) + unit : '–';
const dayName = (s, long = false) => new Date(s + 'T12:00:00Z').toLocaleDateString('it-IT', {
  timeZone: 'Europe/Rome',
  weekday: long ? 'long' : 'short',
  day: 'numeric',
  month: long ? 'long' : undefined
});
const clock = d => new Date(d).toLocaleTimeString('it-IT', {
  timeZone: 'Europe/Rome',
  hour: '2-digit',
  minute: '2-digit'
});
const vars = key => getComputedStyle(document.documentElement).getPropertyValue('--' + key).trim();
const names = {
  icon_2i: 'ICON-2I',
  meteoswiss_ch2: 'ICON-CH2',
  ecmwf: 'ECMWF IFS',
  meteoblue: 'Meteoblue',
  icon_eu: 'ICON-EU',
  metno: 'MET Norway'
};
const coverage = {
  icon_2i: 'Italia · griglia di circa 2,2 km',
  meteoswiss_ch2: 'Alpi, Prealpi e Pianura Padana · circa 2,1 km · fino a 120 h',
  ecmwf: 'Copertura globale · riferimento per la tendenza a 5 giorni',
  meteoblue: 'Previsione locale · dati orari e giornalieri',
  icon_eu: 'DWD tramite Open-Meteo · griglia europea · dati orari',
  metno: 'MET Norway · modello globale, dati orari'
};
const units = {
  temperature: '°C',
  apparent: '°C',
  humidity: '%',
  wind_kmh: 'km/h',
  freezing_m: 'm',
  probability: '%',
  cloud_cover: '%',
  precipitation_mm: 'mm',
  rain_mm: 'mm',
  snow_cm: 'cm'
};
const color = p => vars('c' + Object.keys(names).indexOf(p.id));
const valid = r => r && !r.partial;
let point = null,
  data, chart, seq = 0,
  controller, active = [],
  hidden = new Set();
let map, marker, layer, frames = [],
  host, timer, radarSeq = 0;

function median(rows, k) {
  const vals = rows.filter(valid).map(r => r[k]).filter(Number.isFinite).sort((a, b) => a - b);
  const i = Math.floor(vals.length / 2);
  return vals.length ? (vals[i] + vals[vals.length - 1 - i]) / 2 : null;
}

function sky(rows) {
  const list = rows.filter(r => valid(r) && r.icon);
  const score = r => list.filter(x => x.icon === r.icon).length;
  return list.sort((a, b) => score(b) - score(a))[0] || {};
}

function weather(r) {
  if (!r.icon) return '<span>–</span>';
  const k = r.icon;
  let s = '';
  if (['clear', 'partly_cloudy'].includes(k))
    s +=
    `<g transform="${k==='clear'?'translate(6 5)':'translate(0 0)'}"><circle cx="14" cy="13" r="7" fill="#ffb534"/><path d="M14 2v2m0 18v2M3 13h2m18 0h2M6 5l2 2m12 12 2 2M6 21l2-2M20 7l2-2" stroke="#f8a324" stroke-width="2.2"/></g>`;
  if (k !== 'clear') s +=
    `<path d="M11 24a6 6 0 1 1 0-12 9 9 0 0 1 17 2 5 5 0 1 1 1 10Z" fill="${k==='partly_cloudy'?'#c3d6e0':k==='heavy_rain'?'#657e94':'#91acbf'}"/>`;
  if (k === 'fog') s += '<path d="M5 27h27M9 32h19" stroke="#8ba9bd" stroke-width="2.5"/>';
  if (['drizzle', 'rain', 'sleet', 'heavy_rain'].includes(k))
    s +=
    `<path d="M13 27l-2 4m9-4-2 4${k==='heavy_rain'?'m9-4-2 4':''}" stroke="#3b9cde" stroke-width="${k==='drizzle'?1.5:3}"/>`;
  if (k === 'snow' || k === 'sleet') s +=
    '<path d="M27 26v8m-4-6 8 4m-8 0 8-4" stroke="#52bce0" stroke-width="2"/>';
  if (k === 'thunderstorm') s += '<path d="M18 19h8l-5 6h4l-10 10 3-8h-5Z" fill="#ffb51f"/>';
  return `<svg class="wx" viewBox="0 0 40 36" stroke-linecap="round" role="img" aria-label="${esc(r.label)}"><title>${esc(r.label)}</title>${s}</svg>`;
}
async function api(url, options = {}) {
  const response = await fetch(url, options);
  if (!response.ok) throw Error('Servizio temporaneamente non disponibile');
  return response.json();
}

function overview() {
  const current = active.map(p => p.current).filter(Boolean);
  const temp = median(current, 'temperature');
  $('temp').innerHTML = fmt(temp) + '<sup>°C</sup>';
  $('date').textContent = dayName(data.dates[0], true);
  const condition = sky(current);
  window.IsobaraSky?.update(condition.icon, point.lat, point.lon);
  $('sky').textContent = condition.label || 'Condizioni non disponibili';
  $('feel').textContent = 'Percepita ' + fmt(median(current, 'apparent'), ' °C');
  const thisHour = data.updated_at.slice(0, 13);
  const levels = active.map(p => {
    const matches = p.hourly.filter(h => h.time.startsWith(thisHour));
    return matches.length > 1 && data.updated_at.endsWith('+01:00') ? matches.at(-1) : matches[0];
  });
  const metrics = [
    ['drop', 'Umidità', fmt(median(current, 'humidity'), '%', 0)],
    ['wind', 'Vento', fmt(median(current, 'wind_kmh'), ' km/h', 0)],
    ['cloud', 'Nuvolosità', fmt(median(current, 'cloud_cover'), '%', 0)],
    ['level', 'Zero termico', fmt(median(levels, 'freezing_m'), ' m', 0)]
  ];
  $('metrics').innerHTML = metrics.map(([icon, k, v]) =>
    `<div class="metric"><div>${ico(icon)}${k}</div><b>${v}</b></div>`).join('');
  const rows = data.dates.map((date, i) => {
    const ds = active.map(p => p.daily[i]).filter(valid);
    const probs = ds.filter((r, i) => !r.probability_source || i === ds.findIndex(x => x
      .probability_source));
    return {
      date,
      lo: median(ds, 'temp_min'),
      hi: median(ds, 'temp_max'),
      prob: median(probs, 'probability'),
      fallback: probs.some(r => r.probability_source),
      sky: sky(ds)
    };
  });
  const vals = rows.flatMap(r => [r.lo, r.hi]).filter(Number.isFinite);
  const min = Math.min(...vals),
    span = Math.max(...vals) - min || 1;
  $('days').innerHTML = rows.map(({
    date,
    lo,
    hi,
    prob,
    fallback,
    sky
  }, i) => {
    const range = lo != null && hi != null ?
      `<i style="left:${100*(lo-min)/span}%;width:${100*(hi-lo)/span}%"></i>` : '';
    const dateLabel = i ? dayName(date).replace(/^./, x => x.toUpperCase()) : 'Oggi';
    return `<button class="day" data-date="${date}" title="${esc(sky.label||'Dati assenti')} · Mostra il grafico del giorno"><b>${dateLabel}</b>${weather(sky)}
   <span class="pop" title="Probabilità di precipitazioni${fallback?' · include Best Match':''}">${ico('drop')}${fmt(prob,'%',0)}${fallback?'*':''}</span>
   <span class="min">${fmt(lo,'°',0)}</span><span class="range">${range}</span><b>${fmt(hi,'°',0)}</b></button>`;
  }).join('');
  const opts = data.dates.map(d => `<option value="${d}">${dayName(d)}</option>`).join('');
  const period = $('period').value;
  $('period').innerHTML = '<option value="all">5 giorni</option>' + opts;
  if (data.dates.includes(period)) $('period').value = period;
  $('detailDay').innerHTML = opts;
  $('availability').innerHTML = `<i class="dot"></i>${active.length} modelli disponibili su 5`;
}

function draw() {
  if (!data || $('panoramica').hidden) return;
  chart?.destroy();
  const key = $('measure').value,
    period = $('period').value,
    unit = units[key];
  document.querySelectorAll('.day').forEach(e => e.classList.toggle('selected', e.dataset.date === period));
  const indices = data.timeline.map((t, i) => i).filter(i => period === 'all' || data.timeline[i].startsWith(
    period));
  const sums = ['precipitation_mm', 'rain_mm', 'snow_cm'].includes(key);
  const models = active.filter(p => indices.some(i => p.hourly[i][
    key] != null));
  $('legend').innerHTML = models.map(p =>
    `<button data-id="${p.id}" aria-pressed="${!hidden.has(p.id)}"><i style="background:${color(p)}"></i>${names[p.id]}</button>`
    ).join('');
  const notes = [];
  if (active.some(p => p.id === 'icon_2i')) notes.push('ICON-2I · Orizzonte max 72h');
  if (key === 'probability' && models.some(p => indices.some(i => p.hourly[i].probability_source))) notes
    .push('* Integrazione Open-Meteo Best Match');
  if (!models.length) notes.unshift('Nessun campione per la selezione');
  if (!window.Chart) notes.unshift('Grafico non disponibile. Consulta le tabelle in Modelli.');
  $('chartNote').textContent = notes.join(' · ');
  $('plot').hidden = !window.Chart || !models.length;
  if ($('plot').hidden) return;
  const datasets = models.map(p => ({
    label: names[p.id],
    data: indices.map(i => p.hourly[i][key]),
    hidden: hidden.has(p.id),
    borderColor: color(p),
    backgroundColor: color(p),
    borderWidth: 2.4,
    pointRadius: 0,
    pointHoverRadius: 4,
    spanGaps: false,
    cubicInterpolationMode: 'monotone',
    tension: .25
  }));
  const labels = indices.map(i => data.timeline[i]),
    small = innerWidth < 600;
  chart = new Chart($('chart'), {
    type: 'line',
    data: {
      labels,
      datasets
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: {
        mode: 'index',
        intersect: false
      },
      plugins: {
        legend: {
          display: false
        },
        tooltip: {
          callbacks: {
            title: items => dayName(items[0].label.slice(0, 10)) + ' · ' + items[0].label.slice(11),
            label: c => c.dataset.label + '  ' + fmt(c.raw, ' ' + unit, 2) + (key === 'probability' &&
              models[c.datasetIndex].hourly[indices[c.dataIndex]].probability_source ? ' *' : '')
          }
        }
      },
      scales: {
        x: {
          border: {
            display: false
          },
          grid: {
            display: false
          },
          ticks: {
            color: vars('muted'),
            autoSkip: false,
            maxRotation: 0,
            callback: (_, i) => {
              const t = labels[i];
              if (period === 'all') return t.endsWith('T12:00') ? dayName(t.slice(0, 10)) : '';
              return i % (small ? 6 : 3) === 0 ? t.slice(11) : ''
            }
          }
        },
        y: {
          border: {
            display: false
          },
          beginAtZero: sums || unit === '%',
          max: unit === '%' ? 100 : undefined,
          grid: {
            color: vars('edge')
          },
          ticks: {
            color: vars('muted'),
            maxTicksLimit: 6,
            callback: n => fmt(n, ' ' + unit, 2)
          }
        }
      }
    }
  });
}
$('measure').onchange = $('period').onchange = draw;
$('days').onclick = e => {
  const b = e.target.closest('button');
  if (!b) return;
  $('period').value = $('period').value === b.dataset.date ? 'all' : b.dataset.date;
  draw();
  if (innerWidth < 831) $('graph').scrollIntoView({
    block: 'nearest'
  });
};
$('legend').onclick = e => {
  const id = e.target.closest('button')?.dataset.id;
  if (!id) return;
  if (hidden.has(id)) hidden.delete(id);
  else hidden.add(id);
  draw();
};
const commonCols = [
  ['Precip. mm', 'precipitation_mm'],
  ['Pioggia mm', 'rain_mm'],
  ['Neve cm', 'snow_cm'],
  ['Prob. %', 'probability']
];
const dayCols = [
  ['Min °C', 'temp_min'],
  ['Max °C', 'temp_max'], ...commonCols, ['Vento max km/h', 'wind_max_kmh']
];
const hourCols = [
  ['Temp. °C', 'temperature'],
  ['Perc. °C', 'apparent'],
  ['UR %', 'humidity'], ...commonCols,
  ['Vento km/h', 'wind_kmh'],
  ['Da °', 'wind_deg'],
  ['Raffica km/h', 'gust_kmh'],
  ['Nubi %', 'cloud_cover'],
  ['Zero termico m', 'freezing_m']
];

function table(rows, daily = false) {
  const cols = daily ? dayCols : hourCols;
  return `<div class="scroll"><table><thead><tr><th>${daily?'Giorno':'Ora'}</th><th>Cielo</th>${cols.map(([name])=>'<th>'+name+'</th>').join('')}</tr></thead>
  <tbody>${rows.map(r=>`<tr><td>${daily?dayName(r.time)+(r.partial?' · parziale':''):r.time.slice(11)}</td><td>${esc(r.label||'–')}</td>
   ${cols.map(([,key])=>'<td>'+fmt(r[key],'',2)+(key==='probability'&&r.probability_source?'*':'')+'</td>').join('')}</tr>`).join('')}</tbody></table></div>`;
}

function details() {
  if (!data) return;
  const date = $('detailDay').value;
  const opened = [...document.querySelectorAll('#providers details[open]')].map(e => e.id);
  $('providers').innerHTML = data.providers.map(p => {
    const ok = p.status === 'ok';
    const fallback = ok && [...p.hourly, ...p.daily].some(r => r.probability_source);
    return `<article><div class="line"><h2><i class="dot" style="background:${color(p)}"></i>${esc(p.name)}</h2>
   <span class="badge ${ok?'':'problem'}">${({ok:'Disponibile',unconfigured:'Da configurare',error:'Errore',out_of_domain:'Fuori dominio'})[p.status]}</span></div>
   <small>${coverage[p.id]}</small><small>${esc(p.status_message)}${fallback?' · * Probabilità integrata da Open-Meteo Best Match':''}</small>
   ${ok?`${p.current?`<details id="c-${p.id}" ${opened.includes('c-'+p.id)?'open':''}><summary>Condizioni alle ${p.current.time.slice(11)} · ${fmt(p.current.temperature,' °C')} · accumulo su ${fmt(p.current.period_hours,' h',2)}</summary>${table([p.current])}</details>`:''}
    ${table(p.daily,true)}<details id="h-${p.id}" ${opened.includes('h-'+p.id)?'open':''}><summary>Dettaglio orario · ${dayName(date,true)}</summary>${table(p.hourly.filter(r=>r.time.startsWith(date)))}</details>`:''}</article>`;
  }).join('');
}
$('detailDay').onchange = details;

function setTheme(dark) {
  document.documentElement.classList.toggle('dark', dark);
  $('theme').innerHTML = ico(dark ? 'sun' : 'moon');
  draw();
}
setTheme(matchMedia('(prefers-color-scheme: dark)').matches);
$('theme').onclick = () => setTheme(!document.documentElement.classList.contains('dark'));

function stop() {
  clearTimeout(timer);
  timer = null;
  $('play').innerHTML = ico('play');
  $('play').setAttribute('aria-label', 'Riproduci radar');
}

function frame() {
  const f = frames[Number($('frame').value)];
  if (!f) return;
  const url = host + f.path + '/512/{z}/{x}/{y}/2/1_1.png';
  $('radarTime').textContent = clock(f.time * 1000);
  if (layer) layer.setUrl(url);
  else layer = L.tileLayer(url, {
      opacity: $('opacity').value / 100,
      tileSize: 512,
      zoomOffset: -1,
      maxNativeZoom: 8,
      maxZoom: 18,
      updateWhenIdle: true,
      attribution: '<a href="https://www.rainviewer.com/">RainViewer</a>'
    })
    .on('tileerror', () => {
      $('radarStatus').textContent = 'Alcune immagini radar non sono disponibili.';
    }).addTo(map);
}
async function radar() {
  if (!window.L) {
    $('radarStatus').textContent = 'Impossibile caricare Leaflet. Verifica la connessione al CDN.';
    return;
  }
  const id = ++radarSeq;
  if (!map) {
    map = L.map('map', {
      scrollWheelZoom: false,
      minZoom: 1
    }).setView(point ? [point.lat, point.lon] : [42.5, 12.5], point ? 7 : 5);
    L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
        maxZoom: 18,
        attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
      })
      .on('tileerror', () => {
        $('radarStatus').textContent = 'Mappa di base parzialmente indisponibile.';
      }).addTo(map);
    marker = L.circleMarker(point ? [point.lat, point.lon] : [42.5, 12.5], {
      radius: 8,
      color: 'white',
      weight: 3,
      fillColor: '#00796c',
      fillOpacity: point ? 1 : 0,
      opacity: point ? 1 : 0,
      interactive: false
    }).addTo(map);
    map.on('click', e => {
      const ll = e.latlng.wrap();
      load({
        lat: +ll.lat.toFixed(5),
        lon: +ll.lng.toFixed(5)
      }, 'Punto sulla mappa', ll.lat.toFixed(4) + '°, ' + ll.lng.toFixed(4) + '°');
    });
  }
  map.invalidateSize();
  stop();
  $('play').disabled = $('frame').disabled = true;
  $('radarStatus').textContent = 'Caricamento radar…';
  try {
    const result = await api('api/radar');
    if (id !== radarSeq) return;
    if (!result.frames.length) throw Error();
    frames = result.frames;
    host = result.host;
    $('frame').max = frames.length - 1;
    $('frame').value = frames.length - 1;
    $('play').disabled = $('frame').disabled = frames.length < 2;
    $('radarStatus').textContent =
      'Radar osservato · orari di generazione dei fotogrammi, ora di Roma. Ultimo alle ' + clock(frames.at(-
        1).time * 1000) + '.';
    frame();
  } catch {
    if (id !== radarSeq) return;
    if (layer) layer.remove();
    layer = null;
    frames = [];
    $('radarTime').textContent = '';
    $('radarStatus').textContent = 'Radar non disponibile. La selezione sulla mappa resta attiva.';
  }
}
$('frame').oninput = () => {
  stop();
  frame();
};
$('opacity').oninput = () => layer?.setOpacity($('opacity').value / 100);
$('newRadar').onclick = radar;
$('play').onclick = () => {
  if (timer) {
    stop();
    return;
  }
  $('play').innerHTML = ico('pause');
  $('play').setAttribute('aria-label', 'Pausa radar');
  // Una sola sequenza. Non cambiare fotogramma finché le tessere sono in arrivo.
  const advance = () => {
    if (layer?.isLoading()) {
      timer = setTimeout(advance, 250);
      return;
    }
    const index = (Number($('frame').value) + 1) % frames.length;
    $('frame').value = index;
    frame();
    if (index === frames.length - 1) {
      stop();
      return;
    }
    const size = map.getSize();
    const tiles = (Math.ceil(size.x / 512) + 1) * (Math.ceil(size.y / 512) + 1);
    timer = setTimeout(advance, Math.max(1000, tiles * 700));
  };
  timer = setTimeout(advance, 50);
};
window.addEventListener('resize', () => {
  if (chart && !$('panoramica').hidden) draw();
});

function navigate() {
  const tab = ['modelli', 'radar', 'uso'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'panoramica';
  document.querySelectorAll('nav a').forEach(a => {
    const id = a.hash.slice(1);
    $(id).hidden = id !== tab;
    if (id === tab) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });
  document.querySelector('main > .heading').hidden = tab==='uso';
  $('searchBox').hidden=tab==='uso';
  document.body.classList.toggle('usagePage',tab==='uso');
  if (tab==='uso') refreshLog(true);
  else if (point && !data && !seq) load(point,lastName,lastRegion);
  if (tab === 'radar') radar();
  else stop();
  if (tab === 'panoramica') draw();
  window.scrollTo(0, 0);
}
window.onhashchange = navigate;
let snapshot, logBusy = false,
  logAgain = false,
  nextAccountCheck = 0;
const reasons = {
  ok: 'Completata',
  pending: 'In corso',
  reused: 'Nessuna chiamata',
  timeout: 'Timeout',
  access: 'Accesso negato',
  quota: 'Limite OpenRouter',
  unavailable: 'Servizio non disponibile',
  incomplete: 'Risposta incompleta',
  error: 'Errore',
  limit: 'Limite locale'
};
const eventNames = {
  request: 'Chiamata API',
  cache: 'Cache',
  shared: 'Condivisa',
  blocked: 'Blocco locale'
};
const logTime = time => new Date(time).toLocaleString('it-IT', {
  timeZone: 'Europe/Rome',
  day: '2-digit',
  month: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit'
});
function renderLog() {
  if (!snapshot) return;
  const filter = $('logFilter').value;
  const rows = snapshot.events.filter(r => {
    if (filter === 'cache') return ['cache', 'shared'].includes(r.kind);
    if (filter === 'problem') return !['ok', 'pending', 'reused'].includes(r.status);
    return filter === 'all' || r.kind === filter;
  });
  $('logEmpty').hidden = rows.length > 0;
  $('events').innerHTML = rows.map(r => {
    const tone = r.status === 'ok' ? 'success' : ['pending', 'reused'].includes(r.status) ? 'neutral' :
      'problem';
    const where = Number(r.lat).toFixed(2) + '°, ' + Number(r.lon).toFixed(2) + '°';
    return `<tr><td>${logTime(r.time)}</td><td>${eventNames[r.kind]}</td>
      <td><span class="badge ${tone}">${reasons[r.status]||'–'}${r.http?' · '+Number(r.http):''}</span></td>
      <td>${where}</td><td>${esc(r.model||'–')}</td><td>${fmt(r.input)}</td>
      <td>${fmt(r.output)}</td><td>${fmt(r.tokens)}</td><td>${fmt(r.duration_ms,' ms')}</td>
      <td>${fmt(r.cost,'',8)}</td></tr>`;
  }).join('');
  const headers = [...document.querySelectorAll('.log th')].map(e => e.textContent);
  for (const row of $('events').rows) {
    for (const cell of row.cells) cell.dataset.label = headers[cell.cellIndex];
  }
}

function meter(prefix, used, limit) {
  const valid = Number.isFinite(used) && Number.isFinite(limit);
  $(prefix + 'Used').textContent = valid ? fmt(used) + ' / ' + fmt(limit) : '–';
  const bar = $(prefix + 'Bar');
  bar.max = limit > 0 ? limit : 1;
  bar.value = valid ? used : 0;
  bar.hidden = !valid || !limit;
}

function renderUsage(s) {
  snapshot = s;
  const t = s.totals;
  meter('local', t.request, s.limit);
  $('localDetail').textContent = !s.configured ? 'Chiave assente' : s.limit === 0 ? 'Analisi disattivata' :
    fmt(s.remaining) + ' tentativi disponibili';
  $('tokenCount').textContent = t.missing && !t.tokens ? '–' : fmt(t.tokens);
  $('tokenDetail').textContent = fmt(t.input) + ' in ingresso · ' + fmt(t.output) + ' in uscita' +
    (t.missing ? ' · dati parziali' : '');
  $('logStats').textContent =
    `Riuscite ${t.ok} · Fallite ${t.failed} · Cache ${t.cache} · Condivise ${t.shared} · Bloccate ${t.blocked}`;
  $('logInfo').textContent = 'Orari di Roma · Avvio del servizio ' + logTime(s.started) +
    ' · Controlli della quota oggi ' + t.checks + ' · Registro ogni 10 s · Quota account ogni minuto';
  $('usageMessage').textContent = (s.configured ? 'Contatori di oggi · Prossimo azzeramento alle ' + clock(s
        .reset) +
      ' (00:00 UTC).' : 'Configura OPENROUTER_API_KEY nel file .env e riavvia Isobara.') +
    (s.cooldown ? ' Chiamate in pausa per altri ' + s.cooldown + ' s.' : '');
  renderLog();
}

function renderAccount(a) {
  meter('remote', a.used, a.limit);
  $('keyState').textContent = ({
    ok: 'OpenRouter · Chiave valida',
    unconfigured: 'Chiave assente',
    access: 'Accesso negato',
    quota: 'Verifica sospesa'
  })[a.status] || 'Verifica non riuscita';
  $('remoteDetail').textContent = a.status === 'ok' ?
    (a.remaining == null ? 'Quota non comunicata' : fmt(a.remaining) + ' rimanenti') + ' · alle ' + clock(a
      .checked) :
    a.status === 'unconfigured' ? 'Chiave non configurata' : 'Quota non disponibile';
}
async function refreshLog(account = false) {
  if ($('uso').hidden) return;
  if (logBusy) {
    logAgain = logAgain || account;
    return;
  }
  logBusy = true;
  $('refreshUsage').disabled = true;
  try {
    const read = async () => renderUsage(await api('api/usage', {
      cache: 'no-store'
    }));
    await read();
    if (account || Date.now() >= nextAccountCheck) {
      nextAccountCheck = Date.now() + 60000;
      try {
        renderAccount(await api('api/usage/key', {
          cache: 'no-store'
        }));
      } catch {
        renderAccount({
          status: 'error'
        });
      }
      await read();
    }
  } catch {
    $('usageMessage').textContent = 'Aggiornamento del registro non riuscito. Riprova.';
  } finally {
    logBusy = false;
    $('refreshUsage').disabled = false;
    if (logAgain) {
      logAgain = false;
      refreshLog(true);
    }
  }
}
$('refreshUsage').onclick = () => refreshLog(true);
$('logFilter').onchange = renderLog;
setInterval(() => {
  if (!document.hidden && !$('uso').hidden) refreshLog();
}, 10000);

let lastName = '',
  lastRegion = '';
async function load(coords, name, region, refresh = false) {
  const id = ++seq;
  controller?.abort();
  controller = new AbortController();
  const signal = controller.signal;
  $('refresh').disabled = true;
  $('status').textContent = 'Aggiornamento…';
  $('warning').hidden = true;
  $('summary').textContent = 'In attesa dei modelli…';
  $('source').textContent = '';
  $('summaryNote').textContent = '';
  try {
    const params = new URLSearchParams(coords);
    if (refresh) params.set('refresh', 'true');
    const current = await api('api/forecast?' + params, {
      signal
    });
    if (id !== seq) return;
    data = current;
    point = coords;
    lastName = name;
    lastRegion = region;
    active = data.providers.filter(p => p.status === 'ok');
    $('place').textContent = name;
    document.title = name + ' · Isobara';
    $('region').textContent = [region, data.elevation == null ? '' : fmt(data.elevation, ' m s.l.m.', 0)]
      .filter(Boolean).join(' · ');
    $('status').textContent = 'Aggiornato alle ' + clock(data.updated_at);
    if (map) {
      marker.setStyle({
        opacity: 1,
        fillOpacity: 1
      });
      marker.setLatLng([point.lat, point.lon]);
      map.panTo([point.lat, point.lon]);
    }
    hidden.clear();
    overview();
    details();
    draw();
    $('refresh').disabled = false;
    if (!active.length) {
      $('warning').textContent = 'Nessuna previsione disponibile. Controlla lo stato dei singoli modelli.';
      $('warning').hidden = false;
      $('summary').textContent = 'Dati insufficienti per la sintesi.';
      return;
    }
    $('summary').textContent = data.openrouter_configured ? 'OpenRouter sta confrontando le previsioni…' :
      'Calcolo della sintesi…';
    try {
      const summary = await api('api/summary', {
        method: 'POST',
        signal,
        headers: {
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          ...point,
          name: name === 'Punto sulla mappa' ? undefined : name,
          region: name === 'Punto sulla mappa' ? undefined : region
        })
      });
      if (id !== seq) return;
      $('summary').textContent = summary.text;
      $('source').textContent = summary.source === 'openrouter' ? 'OpenRouter Free' : 'Numerica';
      const reason = ({
        limit: 'Raggiunto il limite giornaliero di Isobara.',
        quota: 'Chiamate in pausa per il limite di OpenRouter.',
        access: 'Accesso negato. Controlla la chiave OpenRouter.',
        unavailable: 'Nessun modello gratuito disponibile al momento.',
        incomplete: 'Risposta incompleta del modello.',
        error: 'OpenRouter temporaneamente non disponibile.',
        timeout: 'Tempo di attesa esaurito.',
        unconfigured: 'OpenRouter non configurato.',
        ok: summary.model
      })[summary.status] || '';
      $('summaryNote').textContent = reason + (summary.reused?' · Risposta riutilizzata':'');
      refreshLog(true);
    } catch {
      if (id === seq) $('summary').textContent = 'Sintesi temporaneamente non disponibile.';
    }
  } catch {
    if (id !== seq) return;
    $('refresh').disabled = !point;
    $('warning').hidden = false;
    $('warning').textContent = 'Aggiornamento non riuscito.' + (data ?
      ' Restano visibili i dati precedenti.' : ' Riprova tra poco.');
    $('summary').textContent = 'Sintesi non disponibile.';
    $('status').textContent = data ? 'Dati delle ' + clock(data.updated_at) : 'Offline';
  }
}
$('refresh').onclick = () => {
  if (point) load(point, lastName, lastRegion, true);
  else $('query').focus();
};
let searchSeq = 0,
  debounce;

function closeSearch() {
  ++searchSeq;
  clearTimeout(debounce);
  $('results').hidden = true;
}
async function search() {
  const q = $('query').value.trim(),
    id = ++searchSeq;
  if (q.length < 2) {
    closeSearch();
    return;
  }
  const box = $('results');
  box.hidden = false;
  box.textContent = 'Ricerca…';
  try {
    const suggestions = await api('api/geocode?q=' + encodeURIComponent(q));
    if (id !== searchSeq) return;
    box.textContent = suggestions.length ? '' : 'Nessuna località trovata';
    for (const item of suggestions) {
      const b = document.createElement('button');
      const region = [item.admin2, item.admin1, item.country_code].filter(Boolean).join(' · ');
      b.innerHTML = '<b>' + esc(item.name) + '</b><small>' + esc(region) + ' · ' + fmt(item.elevation, ' m',
        0) + '</small>';
      b.onclick = () => {
        closeSearch();
        $('query').value = '';
        load({
          lat: item.latitude,
          lon: item.longitude,
          elevation: item.elevation
        }, item.name, region);
      };
      box.append(b);
    }
  } catch {
    if (id === searchSeq) box.textContent = 'Ricerca non disponibile. Usa il radar.';
  }
}
$('query').oninput = () => {
  closeSearch();
  debounce = setTimeout(search, 400);
};
$('search').onsubmit = e => {
  e.preventDefault();
  clearTimeout(debounce);
  if (!$('results').hidden && $('results').firstElementChild) $('results').firstElementChild.click();
  else search();
};
$('searchBox').onkeydown = e => {
  if (e.key === 'Escape') {
    closeSearch();
    $('query').focus();
  }
  if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
    e.preventDefault();
    const next = e.target === $('query') ? $('results').firstElementChild : e.key === 'ArrowDown' ? e.target
      .nextElementSibling : e.target.previousElementSibling;
    (next || $('query')).focus();
  }
};
document.addEventListener('click', e => {
  if (!$('searchBox').contains(e.target)) closeSearch();
});
navigate();
