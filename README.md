# Israel Clinic Hours · שעות פעילות קופות החולים

See when your Israeli clinic opens, whether reception is taking patients, and when the pharmacy closes. Add each branch you use as a device in Home Assistant. No account or API key is needed.

The five directory requests returned HTTP 200 from a Mac and HTTP 403 from a GitHub-hosted runner. If your Home Assistant host cannot read a listing, you can import a saved branch page. [Directory access and offline setup](#directory-access-limitations)

[![Tests](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/tests.yaml/badge.svg)](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/tests.yaml)
[![HACS](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/hacs.yaml/badge.svg)](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/hacs.yaml)
[![Hassfest](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/hassfest.yaml/badge.svg)](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/hassfest.yaml)

## Installation

1. In HACS, open the menu and choose **Custom repositories**. Add `https://github.com/ohadbenita/israel-clinic-hours` as an **Integration**, then download **Israel Clinic Hours**.
2. Restart Home Assistant. Open **Settings → Devices & services → Add integration → Israel Clinic Hours**.
3. Choose כללית, מכבי, לאומית, or מאוחדת. Enter a city in Hebrew (for example, `באר שבע`) to select a matching clinic, or paste a supported branch listing URL. To include a separately listed pharmacy, enter its listing URL in the pharmacy field.
4. Repeat for additional branches. To remove a branch, delete its entry under **Devices & services**.

[Open the HACS repository dialog](https://my.home-assistant.io/redirect/hacs_repository/?owner=ohadbenita&repository=israel-clinic-hours&category=integration)

For manual installation, copy `custom_components/israel_clinic_hours` into your Home Assistant configuration's `custom_components` directory, then follow steps 2–4. Requires Home Assistant 2026.11 or newer.

**הגדרה בעברית** — בחרו קופה והזינו שם יישוב בעברית, או הדביקו קישור ישיר לעמוד הסניף בבייסיק או ב־OpeningHours. אם לבית המרקחת יש עמוד נפרד, אפשר לצרף גם אותו. ניתן להוסיף כמה סניפים, גם מקופות שונות.

## Which hours will I see?

| Schedule on the listing | Home Assistant entities |
| --- | --- |
| General opening hours | Branch open, branch hours today, next opening or closing |
| Reception hours (שעות קבלה) | Reception open, reception hours today, next opening or closing |
| Office hours (שירותי משרד / מזכירות) | Separate office status, hours today and next change |
| Pharmacy timetable or dedicated pharmacy listing | Separate pharmacy status, hours today and next change |

The **hours today** sensor displays every shift, for example `07:30–12:30, 16:00–19:00`, or `closed`. Its `weekly_hours` attribute maps Sunday through Saturday to lists of time ranges. An empty list is a closed day. The `source_url` attribute opens the listing supplying that specific schedule.

The open sensor switches off at the beginning of a lunch break and on when the next shift starts. The timestamp sensor gives the next transition in either direction. An always-open or always-closed timetable has no next transition. All calculations use `Asia/Jerusalem` regardless of the Home Assistant time zone.

## Choosing a data source

- **City search** uses the public clinic directory on OpeningHours.co.il. Its seven-day tables usually provide general branch hours. Results depend on the site's city coverage and health fund labels. Use a direct listing when a search misses your branch.
- **Baseek links** expose individual service schedules when the listing includes them. This is the preferred option for detailed Clalit reception hours. For examples, see [Clalit Sharonit in Lehavim](https://baseek.me/service/clalit-marafat-sharonit-lehavim/), [Maccabi Lehavim](https://baseek.me/service/maccabi-merkaz-refui-lehavim/) and [Leumit Maghar](https://baseek.me/service/leumit-snif-majar/).
- A **separate pharmacy URL** should identify your health fund's pharmacy explicitly. It supplies the pharmacy entities for that branch. Check the address when choosing it.
- These are public third-party directories. The integration reads their **regular weekly timetables**. Holiday and emergency changes, one-off closures, appointments and telephone service can differ. Check the health fund's own notice for a particular date.
- Hours refresh once per day. Local opening, closing and midnight updates run without another web request. If an optional service has no published timetable it has no entities.

## Directory access limitations

Home Assistant makes anonymous HTTP GET requests to public HTML pages on Baseek and OpeningHours. It searches by city during setup and refreshes each configured listing daily. Opening a listing in a browser can give a different result from an automated request on the same network.

| Test environment (10 December 2026) | Baseek · Clalit, Maccabi and Leumit branches | OpeningHours · Meuhedet branch and Clalit city search |
| --- | --- | --- |
| Mac · curl, integration user agent | HTTP 200 on all three requests | HTTP 200 on both requests |
| GitHub-hosted Linux runner | HTTP 403 on all three requests | HTTP 403 on both requests |
| Restricted development workspace · integration client | DNS lookup failed before an HTTP response | DNS lookup failed before an HTTP response |

The Mac probe discarded the response bodies, so this result confirms HTTP access only. The cause of the runner’s 403 responses is unconfirmed. To verify both access and parsing on your own connection, run the five live checks from the host or container that runs Home Assistant. They verify that the branch pages contain readable schedules and that the city search returns matches. [Live-check command](#development) · [GitHub-hosted test run](https://github.com/ohadbenita/israel-clinic-hours/actions/runs/48594175381)

<details>
<summary>Check the five HTTP responses on macOS or Linux</summary>

Run this in Terminal on the computer whose network you want to test. It requires Python 3 and curl. It sends GET requests using the integration’s user agent and 20-second timeout, with redirects disabled. It prints a status for each request and discards the response body. HTTP 200 confirms delivery of a page. Use the live checks above to verify the timetable inside it. A status of 000 means curl received no HTTP response. Its error message gives the transport failure.

```sh
python3 - <<'PY'
import subprocess
from urllib.parse import quote

agent = "IsraelClinicHours/0.1 (+https://github.com/ohadbenita/israel-clinic-hours)"
cases = [
    ("Clalit", "https://baseek.me/service/clalit-marafat-sharonit-lehavim/"),
    ("Maccabi", "https://baseek.me/service/maccabi-merkaz-refui-lehavim/"),
    ("Leumit", "https://baseek.me/service/leumit-snif-majar/"),
    ("Meuhedet", "https://openinghours.co.il/" + quote("מאוחדת-עמוס-ירקוני-8-באר-שבע")),
    ("Clalit city search", "https://openinghours.co.il/category/" + quote("מרפאות/באר-שבע")),
]
for label, url in cases:
    subprocess.run(["curl", "-q", "-sS", "--max-time", "20", "-A", agent,
                    "-o", "/dev/null", "-w", label + " HTTP %{http_code}\n", url])
PY
```

</details>

**During setup**, if city search fails, try a direct Baseek listing for your branch. If the branch request also fails, open the public branch listing in a browser, copy its URL and save the page as HTML. Choose **Set up from saved HTML pages** and supply the URL and file. A separately listed pharmacy can use a second URL and file.

**After setup**, a failed refresh leaves the last readable weekly timetable in use, including after a restart. Each entity shows the timetable’s origin (`source_status`: `live`, `cached`, or `saved_page`) and when Home Assistant read it (`schedule_read_at`). Home Assistant retries daily. Reload the entry to retry immediately. **Reconfigure** lets you import a newer copy and keep your entity IDs.

## Development

Use Python 3.14 and run:

```sh
python -m pip install -r requirements_test.txt
ruff check .
ruff format --check .
python -m pytest
```

GitHub Actions runs the same checks, HACS validation and Hassfest. To check representative external listings separately, run `python -m unittest discover -s tests -p live_directory.py -v` or use **Live directory checks** in Actions. The regular test suite uses local fixtures and Home Assistant's test harness.
