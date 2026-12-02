# Places to visit and best neighbourhoods -- July

**Sources:** OpenStreetMap Overpass API (attractions, retrieved 2026-11-27T18:32:23+00:00); Task 4 hotel prices (retrieved 2026-11-28T05:08:29+00:00); incident averages from Task 2's `outputs/t2_outlook_july.csv` (falls back to Task 1's `data/processed/neighbourhood_month.parquet` for months Task 2 has not produced), excluding precinct 116. Map data (c) OpenStreetMap contributors, ODbL.

## Top 10 places to visit

| rank | osm_type | osm_id | name | category | precinct | incidents_avg | hotels_within_1km | cheapest_hotel_name | cheapest_hotel_nightly | has_wikipedia | score |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | way | 546663191 | Gapstow Bridge | attraction | 22 | 37.7 | 50 | West Side YMCA | 101.0 | True | 5.0 |
| 2 | way | 585788256 | Central Park Carousel | attraction | 22 | 37.7 | 37 | West Side YMCA | 101.0 | True | 5.0 |
| 3 | way | 354587586 | Central Park Zoo | zoo | 22 | 37.7 | 37 | West Side YMCA | 101.0 | True | 5.0 |
| 4 | node | 3278932286 | Delacorte Musical Clock | attraction | 22 | 37.7 | 33 | West Side YMCA | 101.0 | True | 5.0 |
| 5 | way | 580516390 | Bow Bridge | attraction | 22 | 37.7 | 4 | West Side YMCA | 101.0 | True | 5.0 |
| 6 | way | 958635828 | Bethesda Fountain | attraction | 22 | 37.7 | 3 | West Side YMCA | 101.0 | True | 5.0 |
| 7 | way | 39243913 | Blockhouse No. 1 | attraction | 22 | 37.7 | 2 | HI New York City Hostel | 70.0 | True | 5.0 |
| 8 | way | 427818536 | Central Park | park | 22 | 37.7 | 2 | voco the Franklin New York by IHG | 346.0 | True | 5.0 |
| 9 | way | 179685272 | Cleopatra's Needle | attraction | 22 | 37.7 | 2 | voco the Franklin New York by IHG | 346.0 | True | 5.0 |
| 10 | relation | 3698894 | Metropolitan Museum of Art | museum | 22 | 37.7 | 2 | voco the Franklin New York by IHG | 346.0 | True | 5.0 |

## Top 5 neighbourhoods to stay in or explore

| rank | precinct | n_attractions | incidents_avg | hotels_in_budget | median_nightly | score |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 10 | 138 | 394.0 | 3 | 134.0 | 3.96 |
| 2 | 5 | 76 | 415.3 | 7 | 163.0 | 3.54 |
| 3 | 1 | 129 | 761.0 | 1 | 196.0 | 3.06 |
| 4 | 90 | 56 | 553.7 | 2 | 173.0 | 2.34 |
| 5 | 20 | 29 | 349.7 | 3 | 174.0 | 2.33 |

## Summary

In July, visitors can enjoy a cluster of attractions in precinct 22, including Gapstow Bridge, Central Park Carousel, Central Park Zoo, Delacorte Musical Clock, Bow Bridge, Bethesda Fountain, Blockhouse No. 1, Central Park, Cleopatra’s Needle, and the Metropolitan Museum of Art. These sites share a reported‑incidents average of 37.7, which is lower than the precinct‑wide averages listed for other areas. Accommodation near these attractions ranges from 2 hotels within 1 km of Central Park and the museum to 50 hotels near Gapstow Bridge, with the cheapest nightly rate at $70.0 for Blockhouse No. 1 and $101.0 for most others. Among the precincts highlighted for staying, precinct 10 offers 138 attractions, a reported‑incidents average of 394.0, 3 budget‑friendly hotels and a median nightly rate of $134.0. Precinct 5 provides 76 attractions, an incidents average of 415.3, 7 budget hotels and a median nightly of $163.0, while precinct 20 has 29 attractions, an incidents average of 349.7, 3 budget hotels and a median nightly of $174.0. For travelers who prefer a higher concentration of attractions despite a higher incidents average, precinct 1 presents 129 attractions, an incidents average of 761.0, 1 budget hotel and a median nightly of $196.0.
