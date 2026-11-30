import { useEffect, useState } from 'react';
import { assets, method, number } from '../content/aaa';
import type { AtlasIndex } from '../content/aaa';
import { pages } from '../navigation';

export function SummerAnalysis({data}: {data: AtlasIndex}) {
  const comparison = data.comparison;
  const years = [...new Set(data.summers.map(s => s.year))];
  const [year, setYear] = useState(() => {
    const linkedYear = Number(new URLSearchParams(window.location.search).get('vasara'));
    return years.includes(linkedYear) ? linkedYear : comparison.target_year;
  });
  useEffect(() => {
    if (window.location.hash === '#vasaros') document.getElementById('vasaros')?.scrollIntoView();
  }, []);
  function selectYear(nextYear: number) {
    const url = new URL(window.location.href);
    url.searchParams.set('vasara', String(nextYear));
    window.history.replaceState(window.history.state, '', url);
    setYear(nextYear);
  }
  const signed = (x: number | null) => (x !== null && x > 0 ? '+' : '') + number(x);
  return <section id="vasaros" className="pilot-section pilot-section--lilac aaa-season"><div className="wrap">
    <p className="label">{comparison.station_id} · Kuršių marios</p>
    <h2 className="display-heading">Kaip skyrėsi vasaros?</h2>
    <p>Lyginami tos pačios stoties paviršinio sluoksnio mėginiai, tirti HELCOM metodu. Kiekvienam vasaros mėnesiui tenka vienodas svoris, net jei vieną mėnesį paimta daugiau mėginių.</p>
    <dl className="aaa-stats">
      <div><dt>{comparison.reference_years[0]}–{comparison.reference_years.at(-1)} m. vidurkis</dt><dd>{number(comparison.reference_mean_ug_l)} <small>µg/L</small></dd><span>{comparison.reference_sample_count} mėginių</span></div>
      <div><dt>{comparison.target_year} m. vasara</dt><dd>{number(comparison.target_mean_ug_l)} <small>µg/L</small></dd><span>Mėginių skaičius · {comparison.target_sample_count}</span></div>
      <div><dt>Skirtumas nuo atskaitos</dt><dd>{signed(comparison.difference_ug_l)} <small>µg/L</small></dd><span>{signed(comparison.difference_percent)} %</span></div>
    </dl>
    <label className="aaa-field">Peržiūrėti vasarą<select value={year} onChange={e => selectYear(Number(e.target.value))}>
      {years.map(y => <option key={y}>{y}</option>)}</select></label>
    {data.summers.filter(s => s.year === year).map(s => <div key={s.method_id ?? 'empty'} className="aaa-year" aria-live="polite">
      <h3>{year} m. · {s.sample_count ? method(s.method_id) : 'Mėginių nėra'}</h3>
      <div className="aaa-scroll"><table><caption>Birželio, liepos ir rugpjūčio mėginių suvestinė</caption>
        <thead><tr><th>Mėnuo</th><th>Analizuoti mėginiai</th><th>Vidurkis, µg/L</th></tr></thead>
        <tbody>{data.months.filter(m => m.year === year && m.method_id === s.method_id).map(m =>
          <tr key={m.month}><th>{['Birželis', 'Liepa', 'Rugpjūtis'][m.month - 6]}</th><td>{m.usable_count}</td><td>{number(m.mean_ug_l)}</td></tr>)}</tbody>
      </table></div>
      <p><strong>{s.summer_complete ? 'Vasaros vidurkis · ' + number(s.summer_mean_ug_l) + ' µg/L' : 'Vasaros vidurkio nėra.'}</strong>{!s.summer_complete && ' Skaičiavimui reikia tinkamų visų trijų mėnesių matavimų.'}
      {s.flags.includes('method_differs_from_reference') && ' Taikytas kitas tyrimo metodas, todėl ši vasara su atskaitos laikotarpiu nelyginama.'}</p>
      {s.method_id && <a href={pages.monitoring + '?' + new URLSearchParams({
        station: comparison.station_id, metai: String(year), sezonas: 'vasara', metodas: s.method_id,
        vasara: String(year),
      }) + '#matavimai'}>Peržiūrėti šios vasaros mėginius</a>}
    </div>)}
    <p>Skirtumas apibūdina šios stoties matavimus. Ekologinės būklės vertinimui reikia ekspertinės peržiūros. Šaltinyje mėginių kokybės žymų nepateikta.</p>
    <a href={assets + 'index.json'} download>Skaičiavimo rezultatai ir mėginių identifikatoriai (JSON)</a>
  </div></section>;
}
