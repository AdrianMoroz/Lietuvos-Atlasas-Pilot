import { ApiExample } from '../components/ApiExample';
import { ArrowLink } from '../components/ArrowLink';
import { ObservationDownloads } from '../components/ObservationDownloads';
import { PilotIntro } from '../components/PilotIntro';
import { SectionHeading } from '../components/SectionHeading';
import { SiteLayout } from '../components/SiteLayout';
import { allSampleRecords } from '../content/monitoring';
import reproductionGuide from '../../analysis/README.md?url';
import { assets, catalogue } from '../content/aaa';
import { sources } from '../content/sources';
import { pages } from '../navigation';

const fields = [
  { name: 'station_id', description: 'Scheminės stoties kodas (A, B arba C).' },
  { name: 'year', description: 'Metai, kuriems priskiriamas vidurkis.' },
  { name: 'indicator', description: 'Rodiklio kodas: salinity arba temperature.' },
  { name: 'value', description: 'Demonstracinis metinis vidurkis.' },
  { name: 'unit', description: 'Matavimo vienetas: PSU arba °C.' },
  { name: 'is_demo', description: 'Reikšmė true žymi išgalvotą įrašą.' },
];

export function DataPage() {
  return (
    <SiteLayout page="data">
      <PilotIntro
        title="Duomenys ir API"
        description="Atsisiųskite Baltijos jūros ir Kuršių marių chlorofilo a matavimus arba atkurkite LTK10 vasarų palyginimą savo aplinkoje."
      >
        <p className="demo-note">Šaltinis · Aplinkos apsaugos agentūra. Licencija · CC BY 4.0.</p>
      </PilotIntro>

      <section className="pilot-section pilot-section--mint" aria-labelledby="aaa-download">
        <div className="wrap"><SectionHeading id="aaa-download">Chlorofilo a matavimai</SectionHeading>
          <div className="pilot-columns"><div>
            <p>Originaliame CSV išsaugoti AAA laukai, mėginio data, sluoksnis, gylis, metodas ir laboratorijoje užrašytas rezultatas.</p>
            <ul><li><a href="./data/source/ChlorofilasA.csv" download>Visi šaltinio matavimai (CSV)</a></li>
              <li><a href={assets + 'index.json'} download>Stočių katalogas ir sezoniniai skaičiavimai (JSON)</a></li>
              <li><a href="./data/source/download.json" download>Importo data ir SHA-256 kontrolinė suma</a></li>
              <li><a href={pages.monitoring}>Atrinkti ir eksportuoti matavimus pagal stotį</a></li></ul>
            <p><a href={catalogue}>Aplinkos apsaugos agentūros rinkinys data.gov.lt</a> · <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>. Atlasas suvienodino vienetus ir koordinates bei apskaičiavo vasaros vidurkius.</p>
          </div><div><h3 className="pilot-subtitle">Atkurti skaičiavimą</h3>
            <p>Analizės konteineris iš tos pačios CSV kopijos sukuria stočių GeoJSON, mėginių atrankos žurnalą, mėnesių suvestines ir svetainės JSON failus. Skaičiavimą galima paleisti be tinklo.</p>
            <ArrowLink href={reproductionGuide}>Analitiko instrukcija (Markdown)</ArrowLink>
            <p>Vienos stoties įrašus programiškai gausite tokiu keliu:</p>
            <a href={assets + 'stations/LTK10.json'}><code>data/monitoring/stations/LTK10.json</code></a>
          </div></div>
        </div>
      </section>
      <section className="pilot-section" aria-labelledby="download-title">
        <div className="wrap">
          <SectionHeading id="download-title">Demonstraciniai duomenys</SectionHeading>
          <div className="pilot-columns">
            <div>
              <p>{allSampleRecords.length} demonstraciniai įrašai. Trys stotys, du rodikliai ir šešeri metai (2019–2024).</p>
              <p>Vienoje eilutėje pateikiamas vienos stoties vieno rodiklio metinis vidurkis.</p>
              <ObservationDownloads records={allSampleRecords} />
              <ArrowLink href={pages.monitoring + '?demo=1'}>Atsisiųsti tik pasirinktus duomenis</ArrowLink>
            </div>
            <ApiExample record={allSampleRecords[0]} caption="Demonstracinis įrašas · JSON" />
          </div>
        </div>
      </section>

      <section className="pilot-section pilot-section--lilac" aria-labelledby="format-title">
        <div className="wrap">
          <SectionHeading id="format-title">Demonstracinio įrašo laukai</SectionHeading>
          <dl className="field-list">
            {fields.map(({ name, description }) => (
              <div key={name}>
                <dt><code>{name}</code></dt>
                <dd>{description}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="pilot-section pilot-section--mint" id="busimas-api" tabIndex={-1} aria-labelledby="planned-api-title">
        <div className="wrap">
          <SectionHeading id="planned-api-title">Siūlomas API</SectionHeading>
          <div className="pilot-columns">
            <div>
              <p>Pirmoji versija galėtų grąžinti metinių reikšmių sąrašą pagal stotį, rodiklį ir metų intervalą.</p>
              <p>Prie tikrų įrašų reikėtų nurodyti šaltinį, mėginio gylį, agregavimo metodą ir duomenų kokybę.</p>
            </div>
            <figure className="api-example">
              <figcaption className="label" id="planned-request-caption">Būsimos užklausos pavyzdys</figcaption>
              <pre tabIndex={0} aria-describedby="planned-request-caption"><code>GET /v1/observations?station_id=B&amp;indicator=salinity&amp;from_year=2019&amp;to_year=2024</code></pre>
            </figure>
          </div>
        </div>
      </section>

      <section className="pilot-section" aria-labelledby="source-title">
        <div className="wrap">
          <SectionHeading id="source-title">Tikri šaltiniai</SectionHeading>
          <p className="source-intro">Stebėsenos duomenų ir vietovių pasakojimų šaltiniai.</p>
          <ul className="pilot-sources">
            {[sources.monitoring, sources.stations, sources.shore].map(source => (
              <li key={source.href}>
                <span className="label">{source.organization}</span>
                <ArrowLink href={source.href} direction="diagonal">{source.name}</ArrowLink>
                <p>{source.description}</p>
              </li>
            ))}
          </ul>
        </div>
      </section>
    </SiteLayout>
  );
}
