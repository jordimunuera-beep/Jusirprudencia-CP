name: enlaces Andalucia
on:
  workflow_dispatch:
jobs:
  cargar:
    runs-on: ubuntu-latest
    timeout-minutes: 150
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -r requirements.txt
      - run: python enlaces_andalucia.py
        env:
          DATABASE_URL_RESOLUCIONES: ${{ secrets.DATABASE_URL_RESOLUCIONES }}
