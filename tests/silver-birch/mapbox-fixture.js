// The walk template still supplies the coordinates and route paint. Render them
// over a plain background so screenshots are independent of tiles and WebGL.
window.mapboxgl = {
  LngLatBounds: class {
    points = [];
    extend(point) { this.points.push(point); return this; }
  },
  Map: class {
    constructor({ container, style, bounds, fitBoundsOptions }) {
      this.container = document.getElementById(container);
      this.setStyle(style);
      if (bounds) this.container.dataset.fittedPoints = String(bounds.points.length);
      if (fitBoundsOptions) this.container.dataset.routePadding = String(fitBoundsOptions.padding);
    }

    on(event, callback) {
      this.onStyleLoad = callback;
      queueMicrotask(callback);
    }

    setStyle(style) {
      this.container.style.background = style.includes('cmx3aq') || style.includes('dark') ? '#303b33' : '#e2e6d8';
      this.source = undefined;
      this.container.replaceChildren();
      if (this.onStyleLoad) queueMicrotask(this.onStyleLoad);
    }

    getContainer() { return this.container; }
    resize() {}
    getSource() { return this.source; }
    getLayer() { return this.container.querySelector('svg'); }
    addSource(id, { data }) { this.source = data; }

    addLayer({ paint }) {
      const coordinates = this.source.geometry.coordinates;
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
      line.setAttribute('stroke', paint['line-color']);
      line.setAttribute('stroke-width', paint['line-width']);
      svg.append(line);
      this.container.append(svg);
    }
  },
};
