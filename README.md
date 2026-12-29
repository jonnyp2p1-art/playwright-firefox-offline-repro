# Firefox offline reload with Playwright routing

Requires Python 3.13 and Playwright Python 1.66.1. The fixture uses only a local loopback HTTP server.

```sh
python -m pip install playwright==1.66.1
python -m playwright install firefox
python reproduce.py
```

The script creates two fresh contexts with a controlling service worker and a cached document. The first uses no routing. The second registers `context.route("**/*")`. Both call `set_offline(True)` before reloading.

Observed with Firefox 162.0.1, revision 1589, on Windows:

```text
Firefox 162.0.1
routed: False status: 200 worker: True
routed: True Page.reload: NS_ERROR_OFFLINE
```

`results.json` records additional routing variants and controls from the same stock browser and driver, including active worker and Cache Storage checks. These are separate measurements from the two-case script.
