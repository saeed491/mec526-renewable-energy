# Course copy of the map lines

One folder per class country: power lines, main roads, pipelines and protected areas. The notebooks load these files first, because the public map servers are often busy.

- **Source:** OpenStreetMap contributors, https://www.openstreetmap.org/copyright. The date is in `date.txt` of each folder.
- **Licence of these files:** Open Database License (ODbL) 1.0, https://opendatacommons.org/licenses/odbl/1-0/. If you publish a changed copy of the data, use the same licence.
- **Changes:** only the shapes are kept (and the substance of a pipeline). Lines are simplified by about 20 m, which is small next to a grid cell of 500 m.
- **Fresh data:** use `dl.osm("roads", BOX, DATA, RESULTS, course_copy=False)` after you delete the old file.
