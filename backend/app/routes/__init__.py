"""The API's addresses, one file per part of the website. All of them start with /api.

national_map.py  GET  /meta, /map                       the home page
districts.py     GET  /districts/<code>                 a district's page
points.py        GET  /points/nearest, /points/<id>     monitored points
metrics.py       GET  /model/metrics                    how good the model is
auth.py          POST /auth/register, /auth/login       accounts
                 GET  /auth/me
recommend.py     POST /recommend                        "Check my farm"           (login)
farms.py         GET/POST/PUT/DELETE /farms             "My farms"                (login)
history.py       GET/DELETE /history                    "History"                 (login)
ask.py           GET/POST /ask                          "Get advice"              (login)
"""
from backend.app.routes import ask, auth, districts, farms, history, metrics, national_map, points, recommend

ALL_ROUTES = [national_map.bp, districts.bp, points.bp, metrics.bp, auth.bp,
              recommend.bp, farms.bp, history.bp, ask.bp]
