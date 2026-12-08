// The walk template still supplies the coordinates and route paint. Render them
// over a plain background so screenshots are independent of tiles and WebGL.
window.mapboxgl = {
  LngLatBounds: class {
    points = [];
    extend(point) { this.points.push(point); return this; }
  },
  Map: class {
    constructor({ container, style, bounds, fitBoundsOptions }) {
      this.container = typeof container === 'string' ? document.getElementById(container) : container;
      this.sources = new window.Map();
      this.layers = new window.Map();
      this.handlers = [];
      this.scrollZoom = { disable() {} };
      this.setStyle(style);
      if (bounds) this.container.dataset.fittedPoints = String(bounds.points.length);
      if (fitBoundsOptions) this.container.dataset.routePadding = String(fitBoundsOptions.padding);
    }

    on(event, layerOrCallback, maybeCallback) {
      const callback = typeof layerOrCallback === 'function' ? layerOrCallback : maybeCallback;
      if (event === 'style.load') {
        this.onStyleLoad = callback;
        queueMicrotask(callback);
      } else if (event === 'load') {
        queueMicrotask(callback);
      } else {
        this.handlers.push({ event, layer: typeof layerOrCallback === 'string' ? layerOrCallback : null });
      }
    }

    setStyle(style) {
      this.container.style.background = style.includes('cmx3aq') || style.includes('dark') ? '#303b33' : '#e2e6d8';
      this.sources.clear();
      this.layers.clear();
      this.container.replaceChildren();
      if (this.onStyleLoad) queueMicrotask(this.onStyleLoad);
    }

    getContainer() { return this.container; }
    getCanvas() { return this.container; }
    resize() {}
    getSource(id) { return this.sources.get(id); }
    getLayer(id) { return this.layers.get(id); }
    addSource(id, source) { this.sources.set(id, source); }
    setLayoutProperty() {}

    addLayer(layer) {
      this.layers.set(layer.id, layer);
      if (layer.type === 'line') this.container.dataset.lineColor = layer.paint['line-color'];
      if (layer.type === 'circle') this.container.dataset.pointColor = layer.paint['circle-color'];
      if (layer.type !== 'line') return;
      const source = this.sources.get(layer.source);
      const data = source?.data;
      const coordinates = data?.geometry?.coordinates || data?.features?.flatMap(feature => feature.geometry?.coordinates || []) || [];
      if (!coordinates.length || !Array.isArray(coordinates[0])) return;
      const lng = coordinates.map(([x]) => x);
      const lat = coordinates.map(([, y]) => y);
      const west = Math.min(...lng);
      const north = Math.max(...lat);
      const span = Math.max(Math.max(...lng) - west, north - Math.min(...lat));
      const points = coordinates.map(([x, y]) => `${20 + (x - west) / span * 160},${20 + (north - y) / span * 160}`);
      const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
      const line = document.createElementNS(svg.namespaceURI, 'polyline');
      svg.setAttribute('viewBox', '0 0 200 200');
      svg.style.cssText = 'display:block;width:100%;height:100%';
      line.setAttribute('points', points.join(' '));
      line.setAttribute('fill', 'none');
      line.setAttribute('stroke', layer.paint['line-color']);
      line.setAttribute('stroke-width', layer.paint['line-width']);
      svg.append(line);
      this.container.append(svg);
    }
  },
  Popup: class {
    setLngLat() { return this; }
    setHTML() { return this; }
    addTo() { return this; }
    remove() { return this; }
  },
};
