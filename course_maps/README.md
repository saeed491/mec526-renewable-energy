# Course copy of the map lines

One folder per class country: power lines, main roads, pipelines and protected areas. The notebooks load these files first, because the public map servers are often busy.

- **Source:** OpenStreetMap contributors, https://www.openstreetmap.org/copyright. The date is in `date.txt` of each folder.
- **Licence of these files:** Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/. If you publish a changed copy of the data, use the same licence.
- **Changes:** only the shapes are kept (and the substance of a pipeline). Lines are simplified by about 20 m, which is small next to a grid cell of 500 m.
- **Fresh data:** use `dl.osm("roads", BOX, DATA, RESULTS, course_copy=False)` after you delete the old file.

- **Power plants** (`osm_plants`): OpenStreetMap, power=plant, 28 December 2026: source, method, name, output and one point for each plant. ODbL.
- **Hot springs** (`osm_hot_springs`): OpenStreetMap, natural=hot_spring, 27 December 2026, in the country and about 30 km around it. ODbL.

## Folder `region` (longitude 3 to 64, latitude 14 to 48)

- `heatflow.csv.gz`: Global Heat Flow Data Assessment Group and others (2024), The Global Heat Flow Database: Release 2024, version 2026.03, GFZ Data Services, https://doi.org/10.5880/fidgeo.2024.014. **CC BY 4.0.** Only a part of the area and of the columns.
- `crops.csv.gz`: FAO, production of wheat, barley, maize and rice, 2015 to 2024, processed by Our World in Data, https://ourworldindata.org/grapher/wheat-production. **CC BY 4.0.**
- `coast.geojson.gz`: Natural Earth 1:10m coastline, https://www.naturalearthdata.com, public domain. Simplified.
