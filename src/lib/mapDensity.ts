import L from 'leaflet';
import { defaultHeat } from './geography';

// Accumulate incident weights in viewport pixels. Zoom and pan always reproject the source coordinates.
export function drawDensity(
  map: L.Map,
  points: { lat: number; lon: number; weight: number }[],
  settings = defaultHeat,
) {
  const canvas = document.createElement('canvas');
  canvas.className = 'map-density';
  canvas.setAttribute('aria-hidden', 'true');
  canvas.style.opacity = String(settings.opacity / 100);
  map.getPanes().overlayPane.appendChild(canvas);
  function draw() {
    const size = map.getSize();
    canvas.width = size.x;
    canvas.height = size.y;
    L.DomUtil.setPosition(canvas, map.containerPointToLayerPoint([0, 0]));
    const ctx = canvas.getContext('2d', { willReadFrequently: true });
    if (!ctx || !size.x || !size.y) return;
    const radius = settings.radius;
    for (const p of points) {
      const { x, y } = map.latLngToContainerPoint([p.lat, p.lon]);
      if (x < -radius || y < -radius || x > size.x + radius || y > size.y + radius) continue;
      const gradient = ctx.createRadialGradient(x, y, 0, x, y, radius);
      const alpha = 1 - Math.exp((-p.weight * settings.intensity) / 175);
      gradient.addColorStop(0, 'rgba(0,0,0,' + alpha + ')');
      gradient.addColorStop(1, 'transparent');
      ctx.fillStyle = gradient;
      ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2);
    }
    const bitmap = ctx.getImageData(0, 0, size.x, size.y),
      data = bitmap.data;
    const stops = [
      [66, 160, 97],
      [248, 224, 79],
      [248, 145, 37],
      [198, 30, 61],
    ];
    for (let i = 0; i < data.length; i += 4) {
      const alpha = data[i + 3];
      if (!alpha || alpha < settings.threshold * 2.55) {
        data[i + 3] = 0;
        continue;
      }
      const f = (alpha / 255) * 3,
        low = Math.floor(f),
        high = Math.min(3, low + 1);
      for (let c = 0; c < 3; c++) data[i + c] = stops[low][c] + (stops[high][c] - stops[low][c]) * (f - low);
      data[i + 3] = Math.min(245, alpha + 65);
    }
    ctx.putImageData(bitmap, 0, 0);
  }
  map.on('moveend zoomend resize', draw);
  draw();
  return () => {
    map.off('moveend zoomend resize', draw);
    canvas.remove();
  };
}
