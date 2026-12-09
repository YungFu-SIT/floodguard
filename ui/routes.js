class RoutePlanner {
  constructor(getMap) {
    this.getMap = getMap;
    this.warnings = [];
    this.polylines = [];
    this.revision = 0;
    this.mapReady = false;
    this.feedAvailable = false;
    this.busy = false;
    byId('routeButton').onclick = () => this.check();
    for (const id of ['origin', 'destination']) {
      byId(id).addEventListener('input', () => this.clear('Journey changed. Check the route again.'));
    }
  }

  updateButton() {
    byId('routeButton').disabled = !this.mapReady || !this.feedAvailable || this.busy;
    byId('routeButton').setAttribute('aria-busy', String(this.busy));
  }

  setMapReady(ready) {
    this.mapReady = ready;
    if (!ready) this.clear('Route checks are unavailable while the map is disconnected.');
    this.updateButton();
  }

  setFeedAvailable(available) {
    this.feedAvailable = available;
    if (!available) this.clear('Warning feed unavailable. Refresh before checking a route.');
    this.updateButton();
  }

  setWarnings(warnings) {
    if (JSON.stringify(warnings) !== JSON.stringify(this.warnings)) {
      this.clear('Warnings updated. Check your journey again.');
    }
    this.warnings = warnings;
  }

  clear(message) {
    this.revision++;
    this.polylines.forEach(line => line.setMap(null));
    this.polylines = [];
    if (message) byId('routeInfo').textContent = message;
  }

  async check() {
    if (this.busy || !this.mapReady || !this.feedAvailable) return;
    const origin = byId('origin').value.trim();
    const destination = byId('destination').value.trim();
    if (!origin || !destination) {
      byId('routeInfo').textContent = 'Enter both a starting point and destination.';
      byId(!origin ? 'origin' : 'destination').focus();
      return;
    }
    this.busy = true;
    this.updateButton();
    this.clear('Checking driving alternatives against published warning zones…');
    const revision = this.revision;
    try {
      const {Route} = await google.maps.importLibrary('routes');
      const result = await Route.computeRoutes({
        origin, destination, travelMode: 'DRIVING', region: 'sg',
        routeModifiers: {avoidFerries: true}, polylineQuality: 'HIGH_QUALITY',
        computeAlternativeRoutes: true, fields: ['path', 'viewport', 'legs.steps.navigationInstruction']
      });
      const routes = (result.routes || []).filter(route =>
        Array.isArray(route.legs) && route.legs.length > 0 &&
        route.legs.every(leg => Array.isArray(leg.steps) && leg.steps.length > 0 &&
          leg.steps.every(step => step.navigationInstruction &&
            !String(step.navigationInstruction.maneuver || '').includes('FERRY'))) &&
        Array.isArray(route.path) && route.path.length >= 2);
      if (revision !== this.revision) return;
      const paths = routes.map(route => route.path.map(point => [
        typeof point.lat === 'function' ? point.lat() : point.lat,
        typeof point.lng === 'function' ? point.lng() : point.lng
      ]));
      const screening = await requestApi('screen', {paths});
      if (revision !== this.revision) return;
      const warningIds = this.warnings.map(warning => warning.incident_id).sort();
      if (JSON.stringify(screening.warning_ids) !== JSON.stringify(warningIds)) {
        this.clear('Warnings changed during the check. Refresh the warnings and try again.');
        return;
      }
      const index = screening.accepted.indexOf(true);
      if (index < 0) {
        byId('routeInfo').textContent = 'No suitable driving alternative was returned. Avoid published flood zones.';
        return;
      }
      this.polylines.push(new google.maps.Polyline({
        map: this.getMap(), path: routes[index].path, strokeColor: '#146cce', strokeWeight: 6
      }));
      if (routes[index].viewport) this.getMap().fitBounds(routes[index].viewport);
      byId('routeInfo').textContent = 'This candidate avoids the published demo zones. It is not a safety guarantee.';
    } catch (error) {
      if (revision === this.revision) byId('routeInfo').textContent = error.message;
    } finally {
      this.busy = false;
      this.updateButton();
    }
  }
}
