# Auction Explorer

A local web app that scrapes bank-auction listings from **ForeclosureIndia** and **Baanknet**
and shows them in one Excel-like page with filters.

## Start it

1. Double-click **`run.bat`** (or run `python app.py` in this folder).
2. Your browser opens **http://localhost:8501**. If it doesn't, open that address yourself.
3. Close the black window to stop the app. It only works while that window is open.

First time on a new computer: install Python 3, then once run:

```
pip install -r requirements.txt
```

## Use it

- **Source** dropdown: ForeclosureIndia (all asset types), Baanknet (vehicles + properties) or OLX Cars (imported file, see below).
- **Location** dropdown: Odisha, Delhi, Bangalore. Each source + location keeps its own saved data.
- **Refresh data**: re-scrapes the selected source + location (all list pages and every detail page).
  ForeclosureIndia Bangalore (~1,100 listings) takes several minutes; Baanknet takes about a minute.
- **Category buttons**: All, New listings, Vehicles, Plots / Land, Buildings, Machinery / Other.
- **Price**: buttons (≤ 3 / 4 / 5 / 10 lakh) or a min-max box in lakh.
- **Vehicle age**: ≤ 3 or ≤ 5 years old (or any max years), from Manufacture Date / Registration Year.
- **Hide completed**: hides auctions whose date has passed (ticked by default).
- **Column filters**: dropdowns where a column has a limited set of values, typed box otherwise.
- **Columns ▾**: choose which columns to show. **Export CSV** saves exactly what you see.
- **✕ on a row**: removes it for good (kept across refreshes). Tick **Show removed** to see/restore (↩).
- **Yellow rows / New column**: listings that were not in the previous refresh. **First Seen** shows when each appeared.
- **✕ Clear all filters**: resets search, buttons, price, age and column filters.
- **Reset view**: clears saved column choices in your browser, then reloads.
- Click a column header to sort.

## OLX cars (one button)

One-time setup:

1. Install the **Tampermonkey** extension in your browser. In Chrome/Edge also open the extension's details and turn on **Allow User Scripts**.
2. Start the app, open **http://localhost:8501/olx.user.js** and click **Install**.

After that: choose **OLX Cars** and click **Refresh OLX** (selected location) or **All 3 locations**. An OLX tab opens, reads the cars and returns to the app with fresh data.
The script does nothing when you browse OLX normally. OLX returns only part of each search (at most about 800 cars). OLX's terms disallow scraping; this is for personal use at your own discretion.

## Files

| File | Purpose |
|---|---|
| `run.bat` | Double-click launcher |
| `app.py` | Local server and refresh logic; the `LOCS` list near the top defines the locations |
| `scrape.py` | ForeclosureIndia scraper (list pages + detail pages) |
| `olx.py` / `olx.user.js` | Converts an OLX browser export into app data / the userscript that does the OLX refresh |
| `baanknet.py` | Baanknet scraper (uses the site's JSON API for vehicles and properties) |
| `template.html` | The page (filters, table, buttons) |
| `data/` | Saved results per source + location (`.json` and `.csv`) and removed-row lists |
| `requirements.txt` | Python packages: requests, beautifulsoup4 |

`auctions.*` and `baanknet.*` in this folder are old copies from before locations were added; the app no longer uses them and they can be deleted.

## Add another location

Edit `LOCS` in `app.py`: `"key": ("Label", "foreclosureindia-slug", baanknet_state_id, baanknet_city_id_or_None)`.
Then add a matching `<option value="key">Label</option>` to the Location dropdown in `template.html`.

- ForeclosureIndia slugs are the last part of its URLs, e.g. `foreclosureindia.com/bank-auctions/odisha` -> `odisha`
  (states and cities both work).
- Baanknet state ids come from `https://baanknet.com/api/v1/common/states?countryId=101` (Odisha 26, Delhi 9, Karnataka 16).
  Use a city id (Bengaluru = 3974) to limit to one city.

## Run from the command line (no browser)

```
python scrape.py odisha        # ForeclosureIndia -> auctions.json / auctions.csv
python baanknet.py 26          # Baanknet Odisha  -> baanknet.json / baanknet.csv
```

The app itself writes to `data/` instead.

## Notes and limits

- Baanknet listing links need a code on the end (a SHA-1 of the page path); the scraper adds it. Plain `/vehicle-detail/<id>` links show a 404 page.
- Baanknet masks parts of registration, chassis and engine numbers; they can't be recovered.
- Many Baanknet listings have no auction date yet ("Not scheduled"); the indicative price is not the final reserve price.
- Manufacture Date comes from Baanknet. ForeclosureIndia vehicles rarely state one.
- Category for Baanknet properties and ForeclosureIndia listings is guessed from names, so a few listings may land in the wrong group.
- If the table looks stale after an update, hard-reload with Ctrl+Shift+R. The page title shows a version stamp (`v <date time>`).
- Be polite to the sites: don't refresh in a tight loop. This is for personal analysis; follow each site's terms of use.
