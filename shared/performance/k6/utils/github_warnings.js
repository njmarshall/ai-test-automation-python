// shared/performance/k6/utils/github_warnings.js
// GitHub Actions ::warning:: lines for latency limits that were missed.
//
// Return the text as handleSummary's stdout. console.log would prefix it with
// "INFO[0030]", and GitHub reads commands only at the start of a line.

const line = (message) => `::warning title=k6 FHIR latency::${message}\n`;

// requestLimits: { metric name: ms limit for one request, as in fhirChecks }
export function latencyWarnings(data, requestLimits = {}) {
  let out = '';
  const reported = new Set();

  for (const [name, metric] of Object.entries(data.metrics)) {
    if (metric.contains !== 'time') continue;
    for (const [expression, { ok }] of Object.entries(metric.thresholds || {})) {
      const parts = expression.match(/^(.+?)\s*<=?\s*([\d.]+)$/);
      if (ok || !parts) continue;
      const measured = metric.values[parts[1]];
      out += line(`${name} ${parts[1]} was ${measured?.toFixed(0)} ms, limit ${parts[2]} ms`);
      reported.add(name);
    }
  }

  // One slow request fails its check, and so the error rate, even when p95 is fine.
  const errorThresholds = Object.values(data.metrics.fhir_error_rate?.thresholds || {});
  if (errorThresholds.some(({ ok }) => !ok)) {
    for (const [name, limit] of Object.entries(requestLimits)) {
      const max = data.metrics[name]?.values?.max;
      if (max >= limit && !reported.has(name)) {
        out += line(`${name} slowest request was ${max.toFixed(0)} ms, limit ${limit} ms`);
      }
    }
  }
  return out;
}
