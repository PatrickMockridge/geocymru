import { formatOz, type PreciousIndex } from '../lib/precious';

interface PreciousListProps {
  index: PreciousIndex | null;
  selectedProvince: string | null;
  preciousMode: boolean;
  onSelectProvince: (unitId: string) => void;
  onToggle: () => void;
}

export function PreciousList({
  index,
  selectedProvince,
  preciousMode,
  onSelectProvince,
  onToggle,
}: PreciousListProps) {
  if (!index) return null;
  const regions = new Map(index.regions.map((region) => [region.region_id, region.name]));
  const grouped = new Map<string, typeof index.units>();
  for (const unit of index.units) {
    const list = grouped.get(unit.parent_region) ?? [];
    list.push(unit);
    grouped.set(unit.parent_region, list);
  }
  return (
    <section className="precious-list">
      <div className="section-head">
        <h2>Gold &amp; silver</h2>
        <button className="link-button" onClick={onToggle}>
          {preciousMode ? 'Hide overlay' : 'Show overlay'}
        </button>
      </div>
      <p className="hint">
        Geological screening tracts and documented production units. Tracts are not resource
        estimates; units carry the historical production record.
      </p>
      <div className="precious-totals">
        <div>
          <span>Units</span>
          <strong>{index.counts.units}</strong>
          <small>{index.counts.tracts} screening tracts · {index.counts.grid_cells.toLocaleString()} cells</small>
        </div>
      </div>
      {[...grouped.entries()].map(([regionId, units]) => (
        <details key={regionId} className="precious-region" open={regionId === 'central-wales'}>
          <summary>{regions.get(regionId) ?? regionId}</summary>
          <div className="precious-buttons">
            {units.map((unit) => (
              <button
                key={unit.id}
                className={`precious-button ${selectedProvince === unit.id ? 'active' : ''}`}
                onClick={() => onSelectProvince(unit.id)}
                aria-current={selectedProvince === unit.id ? 'true' : undefined}
              >
                <span>{unit.name}</span>
                <small>
                  {unit.deposit_model.replaceAll('_', ' ')} · {unit.area_km2.toLocaleString()} km²
                  {unit.recorded_oz ? ` · ${formatOz(unit.recorded_oz)} recorded` : ''}
                  {unit.p50_oz != null ? ` · ${formatOz(unit.p50_oz)} P50` : ''}
                </small>
              </button>
            ))}
          </div>
        </details>
      ))}
    </section>
  );
}
