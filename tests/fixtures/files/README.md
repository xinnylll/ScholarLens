# Public and synthetic file fixtures

* [Penguin measurements](https://github.com/allisonhorst/palmerpenguins/blob/main/inst/extdata/penguins.csv) from the palmerpenguins package by Allison Horst, Alison Hill and Kristen Gorman. Palmer Station LTER, 2007–2009. See the [data credit, license and citations](https://github.com/allisonhorst/palmerpenguins#license). CC0 data. Git blob `25b46d384bf81f8399188500ea54917bb49d8890`.
* [Mauna Loa atmospheric CO₂ annual means](https://github.com/datasets/co2-ppm/blob/main/data/co2-annmean-mlo.csv) from NOAA Global Monitoring Laboratory via datasets/co2-ppm, following the [source and US public domain notice](https://github.com/datasets/co2-ppm/blob/main/datapackage.json). Values are in parts per million. Git blob `03abe83523dab0d1f599cb117ea5baa6416caa57`.
* The legacy `readings.xls` file contains synthetic observations only. A hidden sheet checks visibility handling. The workbook was written using xlwt 1.3.0.

The CSV bytes are unchanged and their SHA-256 digests are asserted in `tests/test_file_design.py`. Neither the planner nor the application reads this fixture directory. The analysis tests also use the Zachary karate club graph from the pinned NetworkX distribution. Its node numbers represent anonymized individuals. See [NetworkX’s data description](https://github.com/networkx/networkx/blob/networkx-3.5/networkx/generators/social.py).
