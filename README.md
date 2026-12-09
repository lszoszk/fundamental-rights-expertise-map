# Fundamental-rights research output of UAM and INP PAN, 2021–2026

This repository maps the research output of **Adam Mickiewicz University in Poznań (UAM)** and the **Institute of Law Studies of the Polish Academy of Sciences (INP PAN)** in fundamental-rights areas used by the European Union Agency for Fundamental Rights (FRA). It contains the code, the taxonomy, the decisions of the manual review and aggregated, anonymised results. Raw data are not included (see *Data and privacy*).

![Research output of UAM and INP PAN in FRA thematic areas](figures/expertise_coverage.png)

## Results (snapshot of 25 November 2026)

- **509 publications** on fundamental rights in 2021–2026 (UAM 307, INP PAN 204, 2 joint);
- **185 researchers** with such publications (105 in law, 80 in the social sciences and humanities);
- **84 research projects** registered in POL-on/RAD-on, active or completed in the period.

| Thematic area | Publications | UAM | INP PAN | Researchers | Projects |
| --- | ---: | ---: | ---: | ---: | ---: |
| EU Charter & international human rights | 138 | 64 | 75 | 56 | 36 |
| Non-discrimination, equality & diversity | 83 | 47 | 36 | 60 | 17 |
| Civic space, democracy & rule of law | 83 | 58 | 25 | 51 | 27 |
| New technologies, AI, data protection & platforms | 82 | 46 | 37 | 36 | 16 |
| Migration, asylum, borders & internal security | 75 | 41 | 34 | 41 | 17 |
| Justice, victims' rights & procedural safeguards | 54 | 35 | 19 | 28 | 20 |
| Socio-economic rights & vulnerable groups | 38 | 28 | 10 | 26 | 6 |
| Rights of the child | 26 | 12 | 14 | 17 | 10 |
| Hate crime & hate speech | 15 | 9 | 6 | 12 | 1 |
| Business, environment & sustainability rights | 12 | 11 | 1 | 10 | 3 |

A work may belong to more than one area, so the rows add up to more than the total. Researchers and projects are counted once per area. Full results: [`results/areas_summary.csv`](results/areas_summary.csv), [`results/summary.json`](results/summary.json); list of counted works: [`results/publications.csv`](results/publications.csv).

## Method

1. **Staff in scope** (POL-on/RAD-on open data): all 98 employees of INP PAN and 487 employees of UAM in five disciplines (law; political science and public administration; education; sociology; cultural and religious studies).
2. **Publications 2021–2026**: works of these researchers with an explicit UAM or INP PAN affiliation in POL-on/RAD-on, complemented by OpenAlex and by UAM's institutional Scopus export; deduplicated by DOI, or by normalised title and year (±1 year). Corpus after deduplication: 7,198 works.
3. **Classification**: a bilingual (Polish and English) keyword taxonomy of ten thematic areas based on section 1 of FRA's Technical Specifications for the FRANET framework contract, FRA's Single Programming Document 2026–2028 and typical FRANET assignments ([`results/taxonomy.csv`](results/taxonomy.csv)). Matching uses titles, titles of the book (for chapters and commentaries), keywords and abstracts, within one sentence; works on history, natural sciences and similar topics are filtered out by title.
4. **Variant B**: only works linked to at least one researcher of UAM or INP PAN are counted (99 classified works without such a link were dropped).
5. **Manual review**: all remaining titles and all classified projects were reviewed; 88 works and a number of projects outside fundamental rights were excluded and five area assignments were corrected. Every decision, with its reason, is listed in [`config/review_overrides.csv`](config/review_overrides.csv).
6. **Law and social sciences**: the share of publications by the declared discipline of the authors; all INP PAN works count as law (91 of its 98 employees declare this discipline); interdisciplinary works are counted with the social sciences.

## Limitations

- Keyword classification is approximate. A random check of 60 classified works before the manual review found about three quarters clearly relevant, one in six borderline and one in twelve wrong; the manual review removed the clear errors, but borderline cases remain.
- POL-on/RAD-on depends on reporting by the institutions, so works from 2026 are incomplete.
- The Scopus layer covers UAM only. In this snapshot the OpenAlex layer for INP PAN contains the first 200 records returned by the API; INP PAN output is covered in full by POL-on/RAD-on.
- The counts show institutional capacity, not the number of experts who agreed to take part in a specific assignment.

## Data and privacy

`data/` (not in the repository) holds the raw downloads: staff records with names from POL-on/RAD-on and licensed Scopus metadata. The results contain no personal data. Titles are published only for works found in POL-on/RAD-on or OpenAlex; for works known only from Scopus, the list gives the DOI.

## Reproducing

```bash
pip install -r requirements.txt
python src/collect.py        # downloads into data/; optional: FREM_SCOPUS_XLSX, FREM_UAM_OPENALEX_CSV, OPENALEX_MAILTO
python src/analyze.py        # writes results/
python src/render_chart.py   # writes figures/expertise_coverage.svg
```

The PNG chart above was redrawn in Times New Roman (without the title and the summary boxes) from the same numbers as the SVG produced by `src/render_chart.py`. A new download will give slightly different numbers, as the registries change daily.

## Licence and credits

Code: MIT. Results, taxonomy and review decisions: CC BY 4.0. Data sources: POL-on/RAD-on open data (Ministry of Science and Higher Education), OpenAlex (CC0), Scopus (Elsevier; used under UAM's licence, not redistributed).

The first version of the pipeline was written with Google Antigravity; it was revised, verified and extended (variant B, manual review, aggregated outputs) with Claude Code.
