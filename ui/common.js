/* Small shared helpers; the server remains the authority for warnings. */
const byId = id => document.getElementById(id);
const singaporeTime = timestamp => timestamp
  ? new Date(timestamp).toLocaleString('en-SG', {timeZone: 'Asia/Singapore'}) + ' SGT'
  : '-';

async function requestApi(action, payload) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), action === 'import' ? 120000 : 30000);
  try {
    const response = await fetch('/api/' + action, {
      signal: controller.signal,
      cache: 'no-store',
      ...(payload === undefined ? {} : {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
      })
    });
    const result = await response.json();
    if (response.status === 401 && action !== 'login') {
      if (document.body.dataset.page === 'operator') location.href = '/admin';
      throw Error('Your session expired. Sign in again.');
    }
    if (!response.ok) throw Error(result.error || 'Request failed. Please retry.');
    return result;
  } catch (error) {
    if (error.name === 'AbortError') throw Error('The request timed out. Refresh to check whether it completed before retrying.');
    if (error instanceof TypeError) throw Error('Cannot reach FloodWatch. Check that the local server is running.');
    throw error;
  } finally {
    clearTimeout(timeout);
  }
}

function loadGoogleMaps(key, onReady, onFailure) {
  if (!key) {
    byId('mapNote').textContent = 'Basic map only. Add a Google Maps browser key to enable warning overlays and route checks.';
    byId('routeInfo').textContent = 'Route checks are unavailable until Google Maps is configured.';
    return;
  }
  let completed = false;
  const fail = message => {
    completed = true;
    clearTimeout(timeout);
    byId('mapNote').textContent = message;
    onFailure();
  };
  const timeout = setTimeout(() => fail('Google Maps did not load. Check your connection and reload.'), 20000);
  window.gm_authFailure = () => fail('Google Maps authorisation failed. Check the browser key and enabled APIs.');
  window.initMap = async () => {
    if (completed) return;
    try {
      await onReady();
      completed = true;
      clearTimeout(timeout);
    } catch (error) {
      fail('Interactive map unavailable. Check configuration and reload.');
    }
  };
  const script = document.createElement('script');
  script.src = 'https://maps.googleapis.com/maps/api/js?key=' + encodeURIComponent(key) + '&loading=async&callback=initMap&v=weekly';
  script.async = true;
  script.onerror = () => fail('Google Maps could not load. Check your connection and reload.');
  document.head.append(script);
}
