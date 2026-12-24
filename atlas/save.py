"""Save the results of one layer in the form that the atlas map and the check need."""
import json
from pathlib import Path

import matplotlib
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.warp import calculate_default_transform, reproject, transform, transform_bounds

NODATA, EXCLUDED = 255, 254


def save_layer(folder, tech, score, excluded, grid, summary, sites, cmap="viridis"):
    """score 0-100, NaN outside the country; excluded: True where building is not possible."""
    d = Path(folder) / tech
    d.mkdir(parents=True, exist_ok=True)
    a = np.full(score.shape, NODATA, "uint8")
    ok = grid.inside & np.isfinite(score)
    a[ok] = np.clip(np.round(score[ok]), 0, 100).astype("uint8")
    a[grid.inside & excluded] = EXCLUDED
    prof = dict(driver="GTiff", height=grid.height, width=grid.width, count=1, dtype="uint8", crs=grid.crs,
                transform=grid.transform, nodata=NODATA, compress="deflate")
    with rasterio.open(d / "score.tif", "w", **prof) as f:
        f.write(a, 1)
    # picture for the web map (web Mercator)
    b = rasterio.transform.array_bounds(grid.height, grid.width, grid.transform)
    t, w, h = calculate_default_transform(grid.crs, "EPSG:3857", grid.width, grid.height, *b)
    m = np.full((h, w), NODATA, "uint8")
    reproject(a, m, src_transform=grid.transform, src_crs=grid.crs, dst_transform=t, dst_crs="EPSG:3857",
              src_nodata=NODATA, dst_nodata=NODATA, resampling=Resampling.nearest)
    rgba = matplotlib.colormaps[cmap](np.clip(m, 0, 100) / 100.0)
    rgba[m == EXCLUDED] = (0.6, 0.6, 0.6, 0.55)
    rgba[m == NODATA] = 0
    matplotlib.image.imsave(d / "map.png", rgba)
    W, S, E, N = transform_bounds("EPSG:3857", "EPSG:4326", *rasterio.transform.array_bounds(h, w, t))
    json.dump({"bounds": [[S, W], [N, E]]}, open(d / "map.json", "w"))
    json.dump(summary, open(d / "summary.json", "w"), indent=1)
    json.dump({"type": "FeatureCollection", "features": sites}, open(d / "sites.geojson", "w"), indent=1)
    print("saved in", d, "|", round(sum(p.stat().st_size for p in d.iterdir()) / 1e6, 2), "MB")


def best_sites(score, excluded, grid, layers, n=5, block_km=5, apart_km=25):
    """The n best blocks of land, at least apart_km from each other, with the mean of every layer."""
    k = max(1, int(round(block_km * 1000 / grid.cell_m)))
    h, w = grid.height // k, grid.width // k
    cut = lambda a: a[:h * k, :w * k].reshape(h, k, w, k).swapaxes(1, 2).reshape(h, w, k * k)
    free = cut(grid.inside & ~excluded & np.isfinite(score))
    s = np.where(free, cut(np.nan_to_num(score)), 0).sum(2) / np.maximum(free.sum(2), 1)
    s[free.mean(2) < 0.7] = -1                               # at least 70 % of the block must be usable
    out, used = [], []
    for i in np.argsort(-s, axis=None):
        r, c = divmod(int(i), w)
        if s[r, c] < 0 or len(out) == n:
            break
        x, y = grid.transform * ((c + .5) * k, (r + .5) * k)
        if any(np.hypot(x - a, y - b) < apart_km * 1000 for a, b in used):
            continue
        used.append((x, y))
        lon, lat = transform(grid.crs, "EPSG:4326", [x], [y])
        p = {"rank": len(out) + 1, "score": round(float(s[r, c]), 1),
             "usable_km2": round(float(free[r, c].sum() * grid.cell_km2), 1)}
        for name, a in layers.items():
            v = cut(a)[r, c][free[r, c]]
            v = v[np.isfinite(v)]
            p[name] = round(float(v.mean()), 2) if v.size else None
        out.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon[0], 5), round(lat[0], 5)]},
                    "properties": p})
    return out
