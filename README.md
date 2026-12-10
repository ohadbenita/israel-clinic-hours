# Israel Clinic Hours · שעות פעילות קופות החולים

See when your Israeli clinic opens, whether reception is taking patients, and when the pharmacy closes. Add each branch you use as a device in Home Assistant. No account or API key is needed.

Clalit uses its official NearMe feed, and Maccabi uses the public service guide. Baseek and OpeningHours.co.il supply additional listings. A dated Clalit catalogue and saved HTML imports support installations with restricted network access. [Data sources and reliability](#data-sources-and-reliability) · [Directory access test results](#directory-access-limitations)

[![Tests](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/tests.yaml/badge.svg)](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/tests.yaml)
[![HACS](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/hacs.yaml/badge.svg)](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/hacs.yaml)
[![Hassfest](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/hassfest.yaml/badge.svg)](https://github.com/ohadbenita/israel-clinic-hours/actions/workflows/hassfest.yaml)

## Installation

1. In HACS, open the menu and choose **Custom repositories**. Add `https://github.com/ohadbenita/israel-clinic-hours` as an **Integration**, then download **Israel Clinic Hours**.
2. Restart Home Assistant. Open **Settings → Devices & services → Add integration → Israel Clinic Hours**.
3. Choose כללית, מכבי, לאומית, or מאוחדת. Enter a city in Hebrew (for example, `באר שבע`) to select a matching clinic, or paste a supported branch listing URL. For Clalit, the branch and pharmacy fields also accept numeric IDs and NearMe links. For Maccabi, paste a medical center, office or pharmacy detail link from its service guide. Use the optional pharmacy field for a separate pharmacy listing.
4. Repeat for additional branches. To remove a branch, delete its entry under **Devices & services**.

[Open the HACS repository dialog](https://my.home-assistant.io/redirect/hacs_repository/?owner=ohadbenita&repository=israel-clinic-hours&category=integration)

For manual installation, copy `custom_components/israel_clinic_hours` into your Home Assistant configuration's `custom_components` directory, then follow steps 2–4. Requires Home Assistant 2026.11 or newer.

**הגדרה בעברית** — בחרו קופה ויישוב. בכללית אפשר גם להזין קוד מרפאה או קישור מכללית קרוב אליי. בחירת **רופאים עצמאיים - להבים** (`94510`) מוסיפה גם את שעות בית המרקחת (`94511`). מרפאת שרונית היא סניף נפרד (`94780`). במכבי אפשר להדביק קישור למרכז רפואי, למשרד או לבית מרקחת ממדריך השירותים. [רשימת קודי כללית](data/clalit-ids.csv)

## Which hours will I see?

| Schedule on the listing | Home Assistant entities |
| --- | --- |
| General opening hours | Branch open, branch hours today, next opening or closing |
| Reception hours (שעות קבלה) | Reception open, reception hours today, next opening or closing |
| Office hours (שירותי משרד / מזכירות) | Separate office status, hours today and next change |
| Pharmacy timetable or dedicated pharmacy listing | Separate pharmacy status, hours today and next change |

The **hours today** sensor displays every shift, for example `07:30–12:30, 16:00–19:00`, or `closed`. Its `weekly_hours` attribute maps Sunday through Saturday to lists of time ranges. An empty list is a closed day. The `source_url` attribute opens the listing supplying that specific schedule.

The open sensor switches off at the beginning of a lunch break and on when the next shift starts. The timestamp sensor gives the next transition in either direction. An always-open or always-closed timetable has no next transition. All calculations use `Asia/Jerusalem` regardless of the Home Assistant time zone. Opening, closing and midnight updates run locally between daily refreshes. An optional service appears once its listing supplies a timetable.

## Data sources and reliability

Each entity’s `source_url` identifies its branch or service. “Open” follows the regular weekly timetable. Holidays, temporary closures and individual doctors’ appointment hours can differ.

| Source | What the integration reads | Coverage and reliability |
| --- | --- | --- |
| **Clalit NearMe** | One official JSON download supplies all branch IDs, cities, facility categories and weekly shifts. Every Clalit entry shares that download for 24 hours. | The copy obtained on **10 December 2026** contains **6,915 unique IDs**, including **980 pharmacy records**. **6,028** records have unambiguous, active weekly hours. The CSV includes all IDs. Setup offers the ones with usable hours. [Official feed][clalit-feed] · [Downloadable ID index](data/clalit-ids.csv) |
| **Maccabi service guide** | Maccabi embeds machine-readable schedules in its public detail pages at `__INITIAL_STATE__.info.infoResults.Schedules`. The integration reads the weekly in-person shifts for a medical center, office or pharmacy. | The Lehavim file supplied on 10 December 2026 contained distinct in-person and telephone schedules. When an office or pharmacy has a separate detail page, use that page for its timetable. City search checks the official sitemaps for facility names containing the city. A direct link also works for facilities named after a street or person. [Medical centers][maccabi-sitemap] · [Lehavim clinic][fund-maccabi] · [Office][maccabi-office] · [Pharmacy][maccabi-pharmacy] |
| **Baseek** (בייסיק) | Direct links with separate reception, office or pharmacy timetables when published. | A third-party directory. For Sharonit it links to Clalit and gives **16 October 2026** as its verification date. [Sharonit listing][baseek-clalit] |
| **OpeningHours.co.il** | Additional city searches and individual branch or pharmacy listings. | A third-party directory that accepts corrections. Evening hours can differ from the fund’s own timetable. [About OpeningHours][oh-about] · [How it sources information][oh-terms] |

**What we checked on 10 December 2026**

- Baseek’s weekly branch hours for **Maccabi Lehavim** matched Maccabi’s published timetable, including its split shifts. At **Leumit Maghar**, both Baseek’s reception timetable and its pharmacy timetable matched Leumit’s corresponding pages. These spot checks provide no accuracy rate for other branches. [Baseek Lehavim][baseek-maccabi] · [Maccabi][fund-maccabi] · [Baseek Maghar][baseek-leumit] · [Leumit reception][fund-leumit] · [Leumit pharmacy][fund-pharmacy]
- One OpeningHours listing for **Maccabi Beer Sheva Tet**, at 31 Beit El Street, showed no hours, while Maccabi’s own directory published a weekly schedule. A matching address alone is insufficient to create an hours sensor. [OpeningHours listing][oh-tet] · [Maccabi timetable][fund-tet]
- **Clalit independent doctors, Lehavim** (`94510`) has Sunday–Wednesday shifts of **07:00–12:00 and 16:00–19:00**, Thursday **07:00–12:00** and Friday **08:00–12:00**. Its pharmacy (`94511`) opens **08:00–12:00** on Sunday, Monday, Tuesday, Thursday and Friday, with a second shift **16:00–19:00 on Monday**. OpeningHours lists different evening hours. Existing entries using its verified Lehavim-center URL now read Clalit. Existing service-specific third-party entries keep the source selected during setup. [Official clinic][nearme-independent] · [Official pharmacy](https://nearme.clalit.co.il/nav/94511) · [OpeningHours comparison][oh-independent]

### What the health funds publish

Clalit packs its JSON as column names (`m`) and rows (`u`). Each `time` row starts with a weekday (Sunday = 0), followed by one or more opening/closing pairs in minutes after midnight. Pharmacy records have category `401`. The `services` field describes services available at the facility and supplies no service-specific timetable. A nonzero status, missing hours or an ambiguous interval prevents use of that record’s hours.

Maccabi’s service guide uses a distinct `ItemKeyIndex` for each listing. The component selects in-person schedules by label and validates their weekly frequency. Neither fund supplies a published compatibility guarantee for these formats. Leumit publishes linked branch and pharmacy HTML pages, which were used to check the third-party listings. [Maccabi office][maccabi-office] · [Meuhedet directory][meuhedet-directory] · [Leumit reception][fund-leumit] · [Leumit pharmacy][fund-pharmacy]

**Meuhedet.** A public client for the online portal retrieves the website’s search configuration from `/umbraco/api/configurationapi/Vars`, then queries its Algolia points-of-interest index with `POST /1/indexes/*/queries`. That client supports anonymous doctor and laboratory searches. The website code also references `IndexSearchApi/RecordIndexSearch` for individual providers. We have yet to verify a signed-out clinic or pharmacy response containing its weekly shifts. The integration therefore continues to use the selected third-party listing for Meuhedet. [Public directory client][meuhedet-search-client] · [Provider record reference][meuhedet-record] · [Official clinic and pharmacy search][meuhedet-directory]

To export the live Clalit codes as CSV, run `python3 tests/check_clalit_feed.py --ids`. To inspect a single record, run `python3 tests/check_clalit_feed.py 94510`. Both commands accept `--file c.json` for a local copy. [Lookup and export script](tests/check_clalit_feed.py)

[baseek-clalit]: https://baseek.me/service/clalit-marafat-sharonit-lehavim/
[oh-independent]: https://openinghours.co.il/כללית-להבים-מרכז
[easy-independent]: https://easy.co.il/page/26869634
[fund-sharonit]: https://www.clalit.co.il/he/sefersherut/pages/clinicdetails.aspx?ddeptcode=94780
[maccabi-sitemap]: https://serguide.maccabi4u.co.il/heb/sitemap/medicalcentressitemap/
[clalit-feed]: https://nearme.clalit.co.il/c.json
[nearme-independent]: https://nearme.clalit.co.il/רופאים-עצמאיים-להבים-94510
[clalit-reader]: https://github.com/avi12/clalit-smile-search-by-city/blob/66097ee4052c8bff71293b0bc8d2f58893e51516/scripts/fetch-clinic-coords.ts
[maccabi-office]: https://serguide.maccabi4u.co.il/heb/officeservices/officeservicessearchresults/officeservicesinfopage/?HideHeader=1&ItemKeyIndex=C0DB745479D319331452FA81A38DD871&RequestId=00000000-0004-0000-0000-000000002050&Source=undefinedResults&ismobileapplication=1&os=4
[maccabi-pharmacy]: https://serguide.maccabi4u.co.il/heb/pharmacy/pharmacysearchresults/pharmacyinfopage/?ItemKeyIndex=910301EA561695C9FC1DE319F46607F6&RequestId=00000000-0000-0000-0006-000000000176
[meuhedet-directory]: https://www.meuhedet.co.il/מידע-ללקוח/הסדרי-הבחירה-ושירותים-במאוחדת/
[meuhedet-search-client]: https://github.com/pavelaizen/meuhedet-health-public/blob/bf983230e62c9fbee3fc1e4cf7caf0af0c587c17/packages/core/src/directory.ts
[meuhedet-record]: https://github.com/orgoldfus/meuhedet-health/blob/6c23318fdd449c7b2fcc01c2006019823b41c587/docs/research/MEUHEDET_APPOINTMENTS.md
[meuhedet-robots]: https://www.meuhedet.co.il/robots.txt
[baseek-maccabi]: https://baseek.me/service/maccabi-merkaz-refui-lehavim/
[baseek-leumit]: https://baseek.me/service/leumit-snif-majar/
[fund-maccabi]: https://serguide.maccabi4u.co.il/heb/medicalcentres/medicalcentressearchresults/medicalcentresinfopage/?ItemKeyIndex=2430F701897056C9DD6AEE2E04F41276&RequestId=00000000-0000-0000-0005-000000000040
[fund-leumit]: https://www.leumit.co.il/medicalcenterssearch/medicalcenterssearchresults/medicalcenter/?branchNum=11&medicalCenterTypeId=1&subBranchNum=40
[fund-pharmacy]: https://www.leumit.co.il/medicalcenterssearch/medicalcenterssearchresults/medicalcenter/?branchNum=11&medicalCenterTypeId=2&serialNumber=000&serviceNameProviderBase64=3gXSBScA0AXoBSAA3AXQBdUF3gXZBeoF3gXSBScA0AXoBTAAMAAwADEA&serviceTypeCode=1&subBranchNum=40
[oh-about]: https://openinghours.co.il/page/about
[oh-terms]: https://openinghours.co.il/page/terms-of-service
[oh-tet]: https://openinghours.co.il/מכבי-באר-שבע-שכונה-ט-בית-אל-31
[fund-tet]: https://go.serguide.maccabi4u.co.il/heb/medicalcentres/medicalcentressearchresults/medicalcentresinfopage/?ItemKeyIndex=EBE2ECA96C278660BB804790144A91C8&RequestId=00000000-0000-0000-0005-000000000041

## Directory access limitations

Home Assistant makes anonymous GET requests. On 10 December 2026 the GitHub runner could not read the Clalit record, while a full JSON file and a Maccabi clinic page were available from a Mac in Israel. Access from any particular Home Assistant network needs a local check. When the live Clalit feed is unavailable, the integration can start from the bundled 10 December directory. A newer previously fetched official timetable takes precedence. The table below describes earlier tests of the two third-party directories. [Clalit runner check](https://github.com/ohadbenita/israel-clinic-hours/actions/runs/48639499995) Opening a listing in a browser can give a different result from an automated request on the same network.

| Test environment (10 December 2026) | Baseek · Clalit, Maccabi and Leumit branches | OpeningHours · Meuhedet branch and Clalit city search |
| --- | --- | --- |
| Mac · curl, integration user agent | HTTP 200 on all three requests | HTTP 200 on both requests |
| GitHub-hosted Linux runner | HTTP 403 on all three requests | HTTP 403 on both requests |
| Restricted development workspace · integration client | DNS lookup failed before an HTTP response | DNS lookup failed before an HTTP response |

The Mac probe discarded the response bodies, so this result confirms HTTP access only. The cause of the runner’s 403 responses is unconfirmed. To verify both access and parsing on your own connection, run the live checks from the host or container that runs Home Assistant. They verify that the branch pages contain readable schedules and that city search returns matches. They also check the official Maccabi timetable for Lehavim. [Live-check command](#development) · [GitHub-hosted test run](https://github.com/ohadbenita/israel-clinic-hours/actions/runs/48594175381)

<details>
<summary>Check the five HTTP responses on macOS or Linux</summary>

Run this in Terminal on the computer whose network you want to test. It requires Python 3 and curl. It sends GET requests using the integration’s user agent and 20-second timeout, with redirects disabled. It prints a status for each request and discards the response body. HTTP 200 confirms delivery of a page. Use the live checks above to verify the timetable inside it. A status of 000 means curl received no HTTP response. Its error message gives the transport failure.

```sh
python3 - <<'PY'
import subprocess
from urllib.parse import quote

agent = "IsraelClinicHours/2026.12.0 (+https://github.com/ohadbenita/israel-clinic-hours)"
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

**After setup**, a failed refresh leaves the last readable weekly timetable in use, including after a restart. Each entity shows the timetable’s origin (`source_status` of `live`, `cached`, `bundled` or `saved_page`) and when Home Assistant read it (`schedule_read_at`). Home Assistant retries daily. Reload the entry to retry immediately. **Reconfigure** lets you import a newer copy and keep your entity IDs.

## Development

Releases use calendar versions. The first release in December 2026 is `2026.12.0`, followed by `2026.12.1` for a subsequent release that month.

Use Python 3.14 and run:

```sh
python -m pip install -r requirements_test.txt
ruff check .
ruff format --check .
python -m pytest
```

GitHub Actions runs the same checks, HACS validation and Hassfest. To check representative external listings separately, run `python -m unittest discover -s tests -p live_directory.py -v` or use **Live directory checks** in Actions. The regular test suite uses local fixtures and Home Assistant's test harness.
