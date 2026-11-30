function csvField(value: unknown) {
  const text = value == null ? '' : typeof value === 'object' ? JSON.stringify(value) : String(value);
  return /[",\r\n]/.test(text) ? '"' + text.replaceAll('"', '""') + '"' : text;
}

function download<T extends object>(records: readonly T[], format: 'csv' | 'json', filename: string) {
  const fields = Object.keys(records[0]) as (keyof T & string)[];
  const content = format === 'csv'
    ? [fields.join(','), ...records.map(row => fields.map(key => csvField(row[key])).join(','))].join('\r\n') + '\r\n'
    : JSON.stringify(records, null, 2) + '\n';
  const type = format === 'csv' ? 'text/csv;charset=utf-8' : 'application/json;charset=utf-8';
  const url = URL.createObjectURL(new Blob([content], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename + '.' + format;
  document.body.append(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function ObservationDownloads<T extends object>({ records, filename = 'atlasas-stebesena-demo' }: {
  records: readonly T[]; filename?: string;
}) {
  return <div className="button-row">{(['csv', 'json'] as const).map(format =>
    <button className="outline-button" type="button" key={format} disabled={!records.length}
      onClick={() => download(records, format, filename)}>Atsisiųsti {format.toUpperCase()}</button>
  )}</div>;
}
