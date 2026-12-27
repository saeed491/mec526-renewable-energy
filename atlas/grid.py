"""One grid per country: a metric map projection with square cells."""
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import reproject
from scipy.ndimage import distance_transform_edt


@dataclass
class Grid:
    crs: object
    transform: object
    height: int
    width: int
    cell_m: float
    inside: np.ndarray            # True inside the country

    @property
    def cell_km2(self):
        return (self.cell_m / 1000) ** 2

    @property
    def bbox_wgs84(self):
        from rasterio.warp import transform_bounds
        b = rasterio.transform.array_bounds(self.height, self.width, self.transform)
        return transform_bounds(self.crs, "EPSG:4326", *b)


def make_grid(boundary, cell_m=500):
    """Grid that covers the country. The UTM zone is chosen from the position of the country."""
    crs = boundary.estimate_utm_crs()
    b = boundary.to_crs(crs)
    x0, y0, x1, y1 = b.total_bounds
    x0, y1 = np.floor(x0 / cell_m) * cell_m - cell_m, np.ceil(y1 / cell_m) * cell_m + cell_m
    w, h = int(np.ceil((x1 - x0) / cell_m)) + 1, int(np.ceil((y1 - y0) / cell_m)) + 1
    t = from_origin(x0, y1, cell_m, cell_m)
    inside = rasterize(((g, 1) for g in b.geometry), (h, w), transform=t, dtype="uint8").astype(bool)
    return Grid(crs, t, h, w, cell_m, inside)


def to_grid(src, grid, band=1, how="average"):
    """Read a raster file (or a list of tiles) and put it on the country grid. Missing cells are NaN."""
    out = np.full((grid.height, grid.width), np.nan, "float32")
    for f in ([src] if isinstance(src, (str, Path)) else src):
        with rasterio.open(f) as s:
            tmp = np.full_like(out, np.nan)
            how_ = dict(dst_transform=grid.transform, dst_crs=grid.crs, src_nodata=s.nodata, dst_nodata=np.nan, resampling=Resampling[how])
            if s.crs is None:        # some files (Weibull k of the Global Wind Atlas) forget their map system: it is longitude and latitude
                b = s.bounds
                if not (-180.1 <= b.left < b.right <= 180.1 and -90.1 <= b.bottom < b.top <= 90.1):
                    raise ValueError(f"{Path(f).name} does not say its map system.")
                reproject(s.read(band), tmp, src_transform=s.transform, src_crs="EPSG:4326", **how_)
            else:
                reproject(rasterio.band(s, band), tmp, **how_)
        out = np.where(np.isnan(out), tmp, out)
    if np.isnan(out).all():
        name = Path(src).name if isinstance(src, (str, Path)) else "The map"
        raise ValueError(f"{name} is empty for this country. Delete the file in your data folder and load it again.")
    return out


def mask_from(shapes, grid, buffer_m=0):
    """True where a cell touches one of the shapes (lines or areas)."""
    if shapes is None or len(shapes) == 0:
        return np.zeros((grid.height, grid.width), bool)
    g = shapes.to_crs(grid.crs).geometry
    g = g[g.notna() & ~g.is_empty]
    if buffer_m:
        g = g.buffer(buffer_m)
    if len(g) == 0:
        return np.zeros((grid.height, grid.width), bool)
    return rasterize(((x, 1) for x in g), (grid.height, grid.width), transform=grid.transform,
                     all_touched=True, dtype="uint8").astype(bool)


def distance_km(shapes, grid):
    """Distance of every cell to the nearest shape, in km. NaN everywhere if there are no shapes."""
    m = mask_from(shapes, grid)
    if not m.any():
        return np.full(m.shape, np.nan, "float32")
    return (distance_transform_edt(~m) * grid.cell_m / 1000).astype("float32")


def read_boundary(path):
    return gpd.read_file(path).to_crs("EPSG:4326")
