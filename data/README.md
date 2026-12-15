# Data

The data files are not included in this repository. They were exported from my own fund database, which is built from a commercial market data provider whose terms do not allow redistribution.

To run the notebooks, place the following two files in this folder.

```
data/
├── Fondos.csv
└── Precios.csv
```

Both files use a semicolon (`;`) as separator and a dot (`.`) as decimal mark, and include a header row.

## Fondos.csv

One row per fund, with general information about it.

| Column      | Description                                                        | Example        |
|-------------|--------------------------------------------------------------------|----------------|
| `ISIN`      | International Securities Identification Number of the fund         | `AT0000765599` |
| `Entidad`   | Platform or bank through which the fund is offered                 | `myInvestor`   |
| `Categoria` | Fund category (asset class, region or sector)                      | `Renta Fija`   |
| `CCY`       | Currency of the fund                                               | `EUR`          |
| `Clase`     | Type of product, `Fondo` (mutual fund) or `ETF`                    | `Fondo`        |

Notes

- `Categoria` and `CCY` can be empty.
- Category names are not fully consistent (for example `Europe` and `Europa`) and are cleaned in the notebooks.
- Each ISIN appears only once, so `ISIN` can be used as a unique key to join both files.

## Precios.csv

One row per fund and month, with the price history.

| Column        | Description                                         | Example        |
|---------------|-----------------------------------------------------|----------------|
| `ISIN`        | ISIN of the fund, links to `Fondos.csv`             | `AT0000765599` |
| `Date`        | Date of the last available price in the month (`YYYY-MM-DD`) | `2000-01-31` |
| `PClose_Last` | Last closing price of the month                     | `103.77`       |
| `PClose_Max`  | Highest closing price during the month              | `103.77`       |
| `PClose_Min`  | Lowest closing price during the month               | `102.35`       |
| `Peso`        | Proprietary buy/sell signal (see below)             | `-0.0806225`   |

Notes
 
- Prices are in the currency of the fund (`CCY` in `Fondos.csv`).
- `Date` is the last trading day of each month, so it can differ between funds for the same month (for example the 29th or the 30th). The notebooks use year and month to align funds.
- The most recent row of each fund can belong to a month that has not finished yet.
- Each fund starts at a different date, depending on when it was launched or when data became available.
- `Peso` is only available from a later date than the prices, so it is empty for the earlier part of each fund's history (about half of the rows).
 
## About `Peso`
 
`Peso` is a signal I calculate with my own function, which is not published in this repository. Higher values point towards buying the fund and lower values towards selling it. In this project it is used as an input feature and as a reference to compare the machine learning models against.

## Note

The data only includes funds that were still available when the database started to be updated. Almost all funds that were closed or merged before 2022 are missing, so results for older periods are biased upwards (survivorship bias). Funds closed since then are included, with their history up to the last available price.
