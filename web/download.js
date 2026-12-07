/** Start a real HTTP attachment download; never fetch video bytes into JS.
 * Only a small authorization response is read by the site. The browser/OS
 * owns transfer progress, disk writes, cancellation and byte-range resume.
 */
import { loadPat } from './core.js';
// New records name their release; older records may only name the asset.
export function downloadableExportAsset(exp, assets) {
  if (exp?.status !== 'done') return null;
  const id = exp.export_id || exp.id;
  const kind = exp.type === 'clips' || id?.endsWith('-clips') ? 'clips' : 'scene';
  const job = exp.job_id || exp.project_id || id?.match(/^exp-(.+)-(?:clips|scene)$/)?.[1];
  const names = exp.asset_name ? [exp.asset_name] : [
    ...(id ? [`castcut-export-${id}.mp4`] : []),
    ...(job && (!id || id === `exp-${job}-${kind}`) ? [`castcut-${kind}-${job}.mp4`] : []),
  ];
  return assets.find(a => a.state === 'uploaded' && a.name?.endsWith('.mp4') &&
    names.includes(a.name) && (!exp.release_tag || exp.release_tag === a.release_tag)) || null;
}

export function exportActionsRunUrl(value) {
  return typeof value === 'string' && /^https:\/\/github\.com\/motionssalt\/castcut\/actions\/runs\/\d+$/.test(value) ? value : '';
}

export async function startNativeDownload(asset) {
  const id = Number(asset?.id);
  if (!Number.isSafeInteger(id) || id < 1 || !String(asset?.name).endsWith('.mp4') || asset.state !== 'uploaded') {
    throw new Error('No completed MP4 release asset available.');
  }
  const endpoint = `/api/release-assets/${id}`;
  const response = await fetch(endpoint, {
    method: 'POST', credentials: 'same-origin',
    headers: { 'x-castcut-pat': loadPat() },
  });
  if (!response.ok) throw new Error(`Cannot start download (${response.status}). Refresh and try again.`);
  const handoff = await response.json();
  // Never navigate to a supplied third-party URL, or put a PAT in the URL.
  if (handoff.url !== `${endpoint}?download=1`) throw new Error('Invalid download handoff');
  window.location.assign(handoff.url);
  return handoff;
}
