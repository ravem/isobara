// filepath: app/static/sfondi.js
(() => {
  'use strict';
  const base = new URL('sfondi/', document.currentScript.src);
  const names = Object.freeze({
    clear: 'sereno',
    partly_cloudy: 'parzialmente-nuvoloso',
    cloudy: 'cielo-coperto',
    fog: 'nebbia',
    drizzle: 'pioviggine',
    rain: 'pioggia',
    heavy_rain: 'pioggia-intensa',
    sleet: 'pioggia-mista-a-neve',
    snow: 'neve',
    thunderstorm: 'temporale'
  });
  const body = document.querySelector('.hero-body');
  if (!body) return;

  // Posizione apparente del Sole, approssimata per un orizzonte libero.
  // Giorni da J2000, ora UTC e longitudini positive verso est.
  function isDay(lat, lon, date = new Date()) {
    const rad = Math.PI / 180;
    const days = date.getTime() / 86400000 - 10957.5;
    const anomaly = (357.529 + 0.98560028 * days) * rad;
    const lambda = (280.459 + 0.98564736 * days +
      1.915 * Math.sin(anomaly) + 0.020 * Math.sin(2 * anomaly)) * rad;
    const tilt = (23.439 - 0.00000036 * days) * rad;
    const dec = Math.asin(Math.sin(tilt) * Math.sin(lambda));
    const ra = Math.atan2(Math.cos(tilt) * Math.sin(lambda), Math.cos(lambda));
    const angle = (280.46061837 + 360.98564736629 * days + Number(lon)) * rad - ra;
    const sinHeight = Math.sin(lat * rad) * Math.sin(dec) +
      Math.cos(lat * rad) * Math.cos(dec) * Math.cos(angle);
    return sinHeight >= Math.sin(-0.833 * rad);
  }

  function url(icon, day) {
    const suffix = Object.hasOwn(names, icon)
      ? names[icon] + (day ? '-giorno' : '-notte') : 'dati-non-disponibili';
    return new URL('alpi-' + suffix + '.svg', base).href + (motion.matches ? '#fermo' : '');
  }

  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  let last;
  let pending = '', current, place;
  function show(icon, day) {
    last = {icon, day};
    const src = url(icon, day);
    if (pending === src) return;
    pending = src;
    const image = new Image();
    image.alt = '';
    image.className = 'paesaggio';
    image.onload = () => {
      if (pending !== src) return;
      const previous = current;
      current = image;
      body.classList.toggle('notte', !day && Object.hasOwn(names, icon));
      body.prepend(image);
      if (previous) setTimeout(() => previous.remove(), 650);
    };
    image.onerror = () => {
      if (pending !== src) return;
      if (Object.hasOwn(names, icon)) return show(null, true);
      body.querySelectorAll('.paesaggio').forEach(el => el.remove());
      body.classList.remove('notte');
      current = null;
      pending = '';
    };
    image.src = src;
  }

  function checkTime() {
    if (place && !document.hidden) show(place.icon, isDay(place.lat, place.lon));
  }
  function update(icon, lat, lon) {
    place = {icon, lat, lon};
    checkTime();
  }
  window.IsobaraSky = Object.freeze({names, url, isDay, show, update});
  motion.addEventListener('change', () => { if (last) show(last.icon, last.day); });
  document.addEventListener('visibilitychange', checkTime);
  setInterval(checkTime, 60000);
})();
