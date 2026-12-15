# Fund Selection with Machine Learning

A personal project to explore whether machine learning methods can help decide which investment funds to invest in.

Status: Early stage. The repository structure and data exploration are being set up, and models will follow.

## About the project

This project uses the monthly price history of several thousand investment funds and ETFs to

- explore and clean the data,
- build features that describe each fund (returns, volatility, drawdowns, trends, category and so on),
- train and compare different machine learning methods, alone and in combination,
- evaluate them in a realistic way, using only information that would have been available at the time of each decision and comparing funds over the same time periods.

The aim is to learn and to compare approaches honestly, not to build a trading system.

## Project structure

```
├── data/          # Input data (not included in the repository, see data/README.md)
├── notebooks/     # Exploration, experiments and results
├── src/           # Reusable code (data loading, features, models, evaluation)
├── requirements.txt
└── README.md
```

## Cloning

Requires Python 3.10 or newer.

```bash
git clone https://github.com/<sandra-mp22>/<fondos>.git
cd <fondos>
python -m venv .venv
```

Activate the virtual environment.

```bash
# Windows
.venv\Scripts\activate

# macOS / Linux
source .venv/bin/activate
```

Install the dependencies.

```bash
pip install -r requirements.txt
```

The data files are not part of the repository. See [data/README.md](data/README.md) for the expected files and format.

## Disclaimer

This is a learning project. Nothing in this repository is financial advice.

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.
