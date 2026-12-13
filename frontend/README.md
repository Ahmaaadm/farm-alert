# Farm Alert, the website

This folder is the whole website. It runs on its own: you don't need the back end, Python
or a database.

## How to run it

1. Install Node.js (version 20 or newer) from https://nodejs.org
2. Open a terminal in this folder and run:

   ```
   npm install
   npm run dev
   ```

3. Open http://localhost:5180 in your browser.

`npm install` is only needed the first time.

## What works without the back end

Everything except "Get advice": the map, the district pages, the charts, "Check my farm",
accounts, "My farms" and "History". "Get advice" asks the AI, which lives on the back end, so
without it that page just says the back end is needed.

- The forecasts for all 287 farm points and all 24 districts are saved inside the folder,
  in `public/data/`. They are the same numbers the back end gives.
- The district map is in `public/lebanon_districts.geojson`, so the districts always show.
  Only the street background behind them comes from OpenStreetMap, so that part
  needs internet.
- Accounts, saved farms and history are kept in your browser. They stay there after you close
  it, but they're only on that computer and that browser.
- The farm advice uses the crop guidance rules, the same ones the back end uses when the
  AI assistant is not available.

## With the back end

If the Flask back end is running (see the README one folder up), the website finds it by
itself and uses it instead: live data, accounts in the database and the AI advice.
Nothing to change.

To refresh the saved data after the model is retrained, start the back end and run this
from the main project folder:

```
python -m backend.export_frontend_data
```

## Other commands

```
npm run build     # makes the final website in dist/
npm test          # a few quick tests
```
