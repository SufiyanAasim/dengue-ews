# Data research report: provincial data

Which dengue, weather, population and map data exists for Pakistan, what was used, and why.
Checked in December 2026. The list of all sources is in
[dataset_inventory.csv](../../data/metadata/dataset_inventory.csv); the sources of the older
national study are described in [data-sources.md](data-sources.md).

## Result

The best current public source is the **weekly bulletin of the National Institute of Health
(NIH)**. 209 bulletins were downloaded and read. They give an unbroken weekly series from
29 May 2023 for four areas. The project therefore moved from one national series that ends in
2017 to provincial forecasts that start from the newest bulletin.

A weekly series for Karachi that is long enough for a forecast was **not found**.

## Dengue data

| Source | Finding | Decision |
| :--- | :--- | :--- |
| NIH weekly bulletins | Official. Province table every week; Sindh and Khyber Pakhtunkhwa by district in some weeks; laboratory results for Sindh | **Used** |
| OpenDengue V1.4 | Checked and documented. National by week to 2017, by month since June 2023 | **Used** for the national study and as a cross-check |
| Kaggle, `aamir28/pakistan-dengue-surveillance-data-2016-2020` | All 420 counts are multiples of 5. Sindh in 2019 is 23,950 against 2,937 in OpenDengue | Rejected: cannot be real counts |
| Kaggle, `z0halb/10-year-pakistan-disease-dataset-synthetic` | Generated data, as its title says | Rejected |
| Kaggle, `junaidaslam00/pakistan-dengue-cases-1994-2025` | Copy of OpenDengue | Original used |
| Kaggle, `tehreemriaz/dengue-test-results-2022-2023-lhr-pakistan` | Test results of patients in Lahore | Not a series of cases |
| WHO | No dengue indicator for Pakistan in the Global Health Observatory; the dengue dashboard has no weekly download | Not usable |
| Humanitarian Data Exchange | No dengue data for Pakistan | Only boundaries used |
| Sindh Health Department | Figures only in newspapers, with changing definitions | Not used |

### Punjab and Islamabad

- **Punjab** has a figure in 50 of 182 weeks. The last is for the week of 31 March 2025. One season
  is not enough to fit or test a model, and nothing in the bulletins shows the present level.
  The app shows the counts of the same weeks of 2024–25 and says that they are no forecast.
- Those counts may say little about 2026. A news report gives 57 confirmed cases for the whole
  province in September 2026 ([ARY News](https://arynews.tv/punjab-reports-57-dengue-cases-in-september-rawalpindi-most-affected)).
  Confirmed cases in the news and suspected cases in the bulletins are different things, so the
  two are not joined.
- **Islamabad** is complete but has 291 cases in all, more than half of them in September 2024. It
  has a trial forecast, clearly marked.

### Karachi and Sindh

- **Sindh**: a complete weekly series since May 2023, so it has a forecast.
- **Karachi**: the bulletins list its districts in 11 weeks, 10 of them between October 2025 and
  January 2026. That is a part of one season. A model needs several seasons to learn the usual
  course of a year, and a test needs seasons that the model has not seen.
- Karachi's share of the Sindh total moved between about 2% and 24% in those weeks. Splitting the
  provincial forecast by a fixed share or by population would invent numbers, so it is not done.

The most useful addition would be weekly counts for Karachi from the Sindh Health Department for
at least three seasons. They can be added as another region; see
[development guide](../development/development.md#adding-a-region).

## Weather

| Source | Use |
| :--- | :--- |
| NASA POWER, daily since 2010, six cities | Observed weather and the 2010–2022 average |
| NOAA station at Karachi airport | Cross-check |
| Open-Meteo, 16 days ahead | Weather forecast on the Weather page, fetched live |

Normal values use 2010–2022, before the case series starts, so that they contain nothing from the
period in which forecasts are tested.

**Rainfall is the weak point.** NASA POWER shows heavy rain in Karachi on 17 and 18 May 2020,
when the airport station recorded none. Of 10 days with 50 mm or more since 2010 on which both
have a value, the station recorded no rain on 3. Temperature agrees well with the station
(r = 0.987 by week).

## Does weather help the forecast?

It was tested in three ways: past weather up to the start week, weather of the whole forecast
period as if it were known in advance, and without rainfall. None gave a
meaningful gain over the three provinces together. The likely reason is that the time of year already contains the usual course
of the weather. In Khyber Pakhtunkhwa past weather did reduce the error at 1 to 4 weeks. Four
seasons are too few to decide this for good. The figures are in the
[evaluation report](../guides/regional-evaluation.md).

This says nothing against the well-known link between temperature and dengue. It says that, with
this data, weather adds little to the season and to the recent case counts.

## Population and boundaries

- Population: Census 2023, Pakistan Bureau of Statistics. The national report gives provinces
  other than Sindh as shares of the total, so their numbers are rounded.
- Boundaries: OCHA HDX, `cod-ab-pak`, simplified for the map. They are older than the split of
  Keamari from Karachi West, so the two share one shape.

## What is not available

- Confirmed cases by week for provinces since 2023.
- A complete weekly series for Punjab: 50 of 182 weeks have a figure.
- Mosquito counts, virus types and hospital beds as open data.
- A programming interface for the bulletins. They are PDF files, and the project reads their
  tables.
