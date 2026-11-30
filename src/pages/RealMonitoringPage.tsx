import { useEffect, useState } from 'react';
import { ObservationDownloads } from '../components/ObservationDownloads';
import { PilotIntro } from '../components/PilotIntro';
import { SiteLayout } from '../components/SiteLayout';
import { ReadingPlot, StationPlot } from '../components/StationPlot';
import { SummerAnalysis } from '../components/SummerAnalysis';
import { assets, catalogue, method, number } from '../content/aaa';
import type { AtlasIndex, Reading, Station } from '../content/aaa';
import { pages } from '../navigation';
import './RealMonitoringPage.css';

function useAsset<T>(path: string) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{path: string; attempt: number; value?: T; failed?: boolean}>();
  useEffect(() => {
    const controller = new AbortController();
    fetch(path, {signal: controller.signal}).then(response => {
      if (!response.ok) throw new Error(String(response.status));
      return response.json();
    }).then(value => {
      if (!controller.signal.aborted) setResult({path, attempt, value});
    }).catch(() => {
      if (!controller.signal.aborted) setResult({path, attempt, failed: true});
    });
    return () => controller.abort();
  }, [path, attempt]);
  const current = result?.path === path && result.attempt === attempt ? result : undefined;
  return {value: current?.value, failed: current?.failed, retry: () => setAttempt(v => v + 1)};
}
function LoadState({failed, retry}: {failed?: boolean; retry: () => void}) {
  return <div className="aaa-message" role="status">{failed
    ? <>Nepavyko įkelti duomenų. <button type="button" className="outline-button" onClick={retry}>Bandyti dar kartą</button></>
    : 'Įkeliami matavimų duomenys…'}</div>;
}

function Records({rows, station}: {rows: Reading[]; station: Station}) {
  const [picked, pick] = useState('');
  const chosen = rows.find(r => r.observation_id === picked) ?? rows.at(-1);
  return <section className="aaa-results" aria-label="Atrinkti mėginiai">
    <p role="status" className="aaa-count">Atrinkti mėginiai <strong>{rows.length}</strong> iš {station.observation_count} stotyje {station.station_id}</p>
    {chosen ? <>
      <ReadingPlot rows={rows} active={chosen.observation_id} onPick={pick}/>
      <div className="aaa-specimen" aria-live="polite">
        <h3>Pasirinktas mėginys · {chosen.sample_date}</h3>
        <p><strong>{chosen.value_raw || '—'} {chosen.unit}</strong> · {chosen.horizon} · {chosen.method_raw}</p>
        <p>Šaltinio gylio laukai (m) · nuo {chosen.depth_start_raw || '—'}, iki {chosen.depth_end_raw || '—'}. Registracijos Nr. {chosen.source_registration_number || '—'}</p>
        <details><summary>Šaltinio įrašas ir versija</summary><p><a href={chosen.source_model_url + '/' + chosen.observation_id}>{chosen.observation_id}</a><br/>Versija · {chosen.source_revision}</p></details>
      </div>
      <details className="aaa-rows"><summary>Visi atrinkti mėginiai ({rows.length})</summary>
        <div className="aaa-scroll"><table><caption>Chlorofilo a matavimai · {station.station_id}</caption>
          <thead><tr><th>Data</th><th>Rezultatas, µg/L</th><th>Sluoksnis</th><th>Gylis nuo / iki, m</th><th>Metodas</th></tr></thead>
          <tbody>{rows.map(r => <tr key={r.observation_id}><td><button type="button" aria-pressed={r === chosen} onClick={() => pick(r.observation_id)}>{r.sample_date}</button></td>
            <td>{r.value_raw || '—'}</td><td>{r.horizon}</td><td>{r.depth_start_raw || '—'} / {r.depth_end_raw || '—'}</td><td>{method(r.method_id)}</td></tr>)}</tbody>
        </table></div>
      </details>
    </> : <p className="aaa-message">Pagal pasirinktus filtrus mėginių nėra. Pakeiskite metus, metodą arba imtį.</p>}
    <ObservationDownloads records={rows} filename={'atlasas-chlorofilas-' + station.station_id}/>
  </section>;
}

function Explorer({data}: {data: AtlasIndex}) {
  const [query, setQuery] = useState(() => new URLSearchParams(window.location.search));
  function update(changes: Record<string, string>) {
    const url = new URL(window.location.href);
    const next = url.searchParams;
    for (const [k, value] of Object.entries(changes)) {
      if (value) next.set(k, value); else next.delete(k);
    }
    window.history.replaceState(window.history.state, '', url);
    setQuery(next);
  }
  useEffect(() => {
    if (window.location.hash === '#matavimai') document.getElementById('matavimai')?.scrollIntoView();
  }, []);
  const sel = data.selection;
  const station = data.stations.find(s => s.station_id === query.get('station')) ?? data.stations.find(s => s.station_id === sel.station_id)!;
  const isPilot = station.station_id === sel.station_id;
  const protocol = isPilot && query.get('imtis') !== 'visi';
  const lastYear = Number(data.snapshot.imported_at_utc.slice(0, 4)), firstYear = Number(data.first_sample.slice(0, 4));
  const years = Array.from({length: lastYear - firstYear + 1}, (_, i) => String(lastYear - i));
  const year = years.find(y => y === query.get('metai')) || '';
  const summerOnly = query.get('sezonas') === 'vasara';
  const selectedMethod = station.methods.find(m => m === query.get('metodas')) || '';
  const readings = useAsset<Reading[]>(assets + 'stations/' + station.station_id + '.json');
  const rows = readings.value?.filter(r =>
    (!protocol || (r.horizon === sel.horizon && r.depth_start_m === sel.depth_start_m && r.depth_end_m === sel.depth_end_m))
    && (!year || r.year === Number(year)) && (!summerOnly || (r.month >= 6 && r.month <= 8))
    && (!selectedMethod || r.method_id === selectedMethod));
  function selectStation(id: string) { update({station: id, metodas: '', imtis: ''}); }
  return <>
    <section id="matavimai" className="pilot-section aaa"><div className="wrap">
      <p className="label">Aplinkos apsaugos agentūra · CC BY 4.0</p>
      <h2 className="display-heading">Matavimų stotys</h2>
      <p>{number(data.rows)} mėginiai · {data.stations.length} stotys · {data.first_sample} – {data.last_sample}. Rinkinio kopija išsaugota {data.snapshot.imported_at_utc.slice(0, 10)}.</p>
      <div className="aaa-browser">
        <StationPlot stations={data.stations} current={station} select={selectStation}/>
        <div className="aaa-controls">
          <label className="aaa-field">Matavimų stotis<select value={station.station_id} onChange={e => selectStation(e.target.value)}>
            {data.stations.map(s => <option key={s.station_id} value={s.station_id}>{s.station_id} · {s.water_body}</option>)}</select></label>
          <p>Stoties mėginiai · {station.first_sample_date} – {station.last_sample_date}</p>
          {isPilot && <label className="aaa-field">Mėginių imtis<select value={protocol ? 'pilotas' : 'visi'} onChange={e => update({imtis: e.target.value})}>
            <option value="pilotas">Piloto paviršinio sluoksnio mėginiai ({data.pilot_rows})</option>
            <option value="visi">Visi stoties mėginiai ({station.observation_count})</option></select></label>}
          {isPilot && protocol && <p>Šaltinyje „gylis nuo“ yra {number(sel.depth_start_m)} m, „gylis iki“ – {number(sel.depth_end_m)} m. Atrenkamos tik šios tikslios reikšmės.</p>}
          <div className="aaa-filters">
            <label className="aaa-field">Matavimo metai<select value={year} onChange={e => update({metai: e.target.value})}>
              <option value="">Visi metai</option>{years.map(y => <option key={y}>{y}</option>)}</select></label>
            <label className="aaa-field">Sezonas<select value={summerOnly ? 'vasara' : ''} onChange={e => update({sezonas: e.target.value})}>
              <option value="">Visi mėnesiai</option><option value="vasara">Birželis–rugpjūtis</option></select></label>
            <label className="aaa-field">Tyrimo metodas<select value={selectedMethod} onChange={e => update({metodas: e.target.value})}>
              <option value="">Visi metodai</option>{station.methods.map(m => <option value={m} key={m}>{method(m)}</option>)}</select></label>
          </div>
          <button className="aaa-clear" type="button" onClick={() => update({metai: '', sezonas: '', metodas: '', imtis: ''})}>Atkurti stoties filtrus</button>
        </div>
      </div>
      {rows ? <Records rows={rows} station={station}/> : <LoadState failed={readings.failed} retry={readings.retry}/>}
      <p className="aaa-source">Naršyklės nuorodoje išsaugomi pasirinkti filtrai. <a href={pages.data}>Šaltiniai, licencija ir atkūrimo instrukcijos</a></p>
    </div></section>
    <SummerAnalysis data={data}/>
  </>;
}
export function RealMonitoringPage() {
  const index = useAsset<AtlasIndex>(assets + 'index.json');
  return <SiteLayout page="monitoring">
    <PilotIntro title="Chlorofilo a stebėsena" description="Tyrinėkite, kur ir kada Baltijos jūroje bei Kuršių mariose matuota chlorofilo a koncentracija.">
      <div className="button-row"><a href="#vasaros">LTK10 vasarų palyginimas</a>
        <a href={pages.monitoring + '?demo=1'}>Druskingumo ir temperatūros demonstracija</a></div>
    </PilotIntro>
    {index.value ? <Explorer data={index.value}/> : <div className="wrap"><LoadState failed={index.failed} retry={index.retry}/></div>}
    <div className="wrap aaa-credit"><a href={catalogue}>AAA · Valstybinio monitoringo duomenys</a></div>
  </SiteLayout>;
}
