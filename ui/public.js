let publishedWarnings = [], googleMap, circles = [], firstRefresh = true, refreshing = false, configured = false;
const planner = new RoutePlanner(() => googleMap);

function renderMap() {
  if (!googleMap) return;
  circles.forEach(circle => circle.setMap(null));
  circles = publishedWarnings.map(warning => new google.maps.Circle({map: googleMap,
    center: {lat: warning.lat, lng: warning.lng}, radius: warning.radius_m,
    strokeColor: '#c53a3a', strokeWeight: 2, fillColor: '#d84444', fillOpacity: .25}));
}

function renderWarnings(warnings) {
  const previousIds = new Set(publishedWarnings.map(warning => warning.incident_id));
  const changed = JSON.stringify(warnings) !== JSON.stringify(publishedWarnings);
  planner.setWarnings(warnings);
  publishedWarnings = warnings;
  if (changed || firstRefresh) {
    const container = byId('publicWarnings');
    container.replaceChildren();
    if (!warnings.length) {
      const empty = document.createElement('p'); empty.className = 'empty';
      empty.textContent = 'No active published demo warnings. This does not guarantee safe road conditions.';
      container.append(empty);
    }
    for (const warning of warnings) {
      const item = document.createElement('article'); item.className = 'warning';
      const title = document.createElement('h3'); title.textContent = warning.name;
      const text = document.createElement('p'); text.textContent = warning.message;
      const time = document.createElement('small'); time.textContent = 'Published ' + singaporeTime(warning.published_at);
      item.append(title, text, time); container.append(item);
    }
    const newWarnings = warnings.filter(warning => !previousIds.has(warning.incident_id));
    if (!firstRefresh && newWarnings.length) byId('newAlert').textContent = 'New demo warning: ' + newWarnings.map(warning => warning.name).join(', ');
    else if (!firstRefresh && changed) byId('newAlert').textContent = 'Warning list updated. ' + warnings.length + ' active demo warnings.';
    renderMap();
  }
  firstRefresh = false;
  planner.setFeedAvailable(true);
  byId('connection').dataset.state = 'ready';
  byId('refreshStatus').textContent = warnings.length + ' active · checked ' + singaporeTime(new Date().toISOString());
}

async function refreshWarnings() {
  if (refreshing) return;
  refreshing = true; byId('retry').disabled = true;
  try {
    // Retry bootstrap too: a first-load outage must not permanently stop polling.
    const state = await requestApi('public');
    renderWarnings(state.warnings);
    if (!configured) {
      configured = true;
      loadGoogleMaps(state.map_key, async () => {
        const {Map} = await google.maps.importLibrary('maps');
        byId('map').replaceChildren();
        googleMap = new Map(byId('map'), {center: {lat: 1.3521, lng: 103.8198}, zoom: 11, mapTypeId: 'roadmap',
          restriction: {latLngBounds: {north: 1.49, south: 1.16, west: 103.59, east: 104.10}, strictBounds: false}});
        byId('mapNote').textContent = 'Google Maps · published demo warning zones only.';
        planner.setMapReady(true); renderMap();
      }, () => planner.setMapReady(false));
    }
  } catch (error) {
    planner.setFeedAvailable(false);
    byId('connection').dataset.state = 'error';
    byId('refreshStatus').textContent = 'Warning feed unavailable. Displayed warnings may be outdated. ' + error.message;
  } finally { refreshing = false; byId('retry').disabled = false; }
}
byId('retry').onclick = refreshWarnings;
setInterval(() => { if (!document.hidden) refreshWarnings(); }, 5000);
refreshWarnings();
