import { useId } from 'react';
import type { Station, Reading } from '../content/aaa';
import { number } from '../content/aaa';

export function StationPlot({stations, current, select}: {stations: Station[]; current: Station; select: (id: string) => void}) {
  const grid = useId();
  const west = Math.min(...stations.map(s => s.longitude)), east = Math.max(...stations.map(s => s.longitude));
  const south = Math.min(...stations.map(s => s.latitude)), north = Math.max(...stations.map(s => s.latitude));
  const aspect = Math.cos((south + north) / 2 * Math.PI / 180);
  const scale = Math.min(312 / ((east - west) * aspect || 1), 216 / (north - south || 1));
  function position(s: Station) {
    return {cx: 180 + (s.longitude - (east + west) / 2) * scale * aspect, cy: 132 - (s.latitude - (north + south) / 2) * scale};
  }
  return <figure className="aaa-plot"><figcaption>Stočių išsidėstymas</figcaption>
    <svg viewBox="0 0 360 264" role="group" aria-label="Stočių koordinatės. Stotį taip pat galite pasirinkti sąraše.">
      <defs><pattern id={grid} width="36" height="33" patternUnits="userSpaceOnUse"><path d="M36 0H0V33" fill="none" stroke="#88ac99" strokeWidth=".7"/></pattern></defs>
      <rect width="360" height="264" fill={'url(#' + grid + ')'}/>
      <text x="12" y="20">↑ Š</text>
      {[...stations.filter(s => s !== current), current].map(s =>
        <g key={s.station_id} role="button" tabIndex={0} aria-label={'Pasirinkti stotį ' + s.station_id}
          aria-pressed={s === current} onClick={() => select(s.station_id)}
          onKeyDown={e => {if (e.key === 'Enter' || e.key === ' ') {e.preventDefault(); select(s.station_id);}}}>
          <title>{s.station_id} · {s.water_body}</title><circle {...position(s)} r="8" fill="transparent"/>
          <circle {...position(s)} r={s === current ? 6 : 3.5} fill={s === current ? '#381776' : '#385e4e'} stroke="white"/>
        </g>)}
    </svg>
    <p><strong>{current.station_id}</strong> · {number(current.latitude)}° š. pl. · {number(current.longitude)}° r. ilg.</p>
  </figure>;
}

export function ReadingPlot({rows, active, onPick}: {rows: Reading[]; active: string; onPick: (id: string) => void}) {
  const values = rows.filter((r): r is Reading & {value: number} => r.value !== null && r.value_qualifier === '=');
  if (!values.length) return null;
  const time = (r: Reading) => Date.parse(r.sample_date + 'T00:00:00Z');
  const first = time(values[0]), last = time(values[values.length - 1]);
  const min = Math.min(0, ...values.map(r => r.value)), max = Math.max(1, ...values.map(r => r.value));
  const x = (r: Reading) => last === first ? 296 : 56 + (time(r) - first) / (last - first) * 504;
  const y = (v: number) => 180 - (v - min) / (max - min) * 146;
  return <figure className="aaa-plot aaa-series"><figcaption>Chlorofilo a koncentracija <small>µg/L</small></figcaption>
    <svg viewBox="0 0 596 218" role="group" aria-label="Matavimai pagal datą. Mėginį taip pat galite pasirinkti lentelėje.">
      {[min, (max + min) / 2, max].map(v => <g key={v}><line x1="56" x2="560" y1={y(v)} y2={y(v)} stroke="#9aa993"/>
        <text x="48" y={y(v) + 4} textAnchor="end">{number(v)}</text></g>)}
      <text x="56" y="208">{values[0].sample_date}</text>
      {first !== last && <text x="560" y="208" textAnchor="end">{values[values.length - 1].sample_date}</text>}
      {[...values.filter(r => r.observation_id !== active), ...values.filter(r => r.observation_id === active)].map(r =>
        <circle key={r.observation_id} cx={x(r)} cy={y(r.value)} r={r.observation_id === active ? 6 : 4}
          tabIndex={0} role="button" aria-label={r.sample_date + ' · ' + r.value_raw + ' µg/L'}
          onClick={() => onPick(r.observation_id)} onKeyDown={e => {if (e.key === 'Enter' || e.key === ' ') {e.preventDefault(); onPick(r.observation_id);}}}
          fill={r.observation_id === active ? '#381776' : '#406959'} stroke="white">
          <title>{r.sample_date} · {r.value_raw} µg/L · {r.horizon}</title>
        </circle>)}
    </svg>
    <p>Vienas taškas žymi vieną kiekybinį matavimą. Pasirinkite tašką mėginio informacijai peržiūrėti.</p>
  </figure>;
}
