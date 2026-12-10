# Israel Clinic Hours · שעות פעילות קופות החולים

See when your Israeli clinic opens, whether reception is taking patients, and when the pharmacy closes. Add each branch you use as a device in Home Assistant. No account or API key is needed.

Hours come from Baseek and OpeningHours.co.il. You can also import a saved listing if your Home Assistant host cannot reach a directory. [Data sources and reliability](#data-sources-and-reliability) · [Directory access test results](#directory-access-limitations)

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

בבחירת **כללית ← להבים** מופיעות **כללית - רופאים עצמאיים להבים** (מרכז להבים, 08-668-1222) ו**כללית - מרפאת שרונית להבים** (שדרות רימון 35). במדריך OpeningHours המרפאה העצמאית מופיעה בשם הכללי ״כללית להבים, מרכז להבים״. [מרפאת הרופאים העצמאיים][oh-independent] · [מרפאת שרונית][baseek-clalit]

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

The integration reads public HTML from two independent directories. Choosing a health fund filters the listings. The integration has no direct API connection to Clalit, Maccabi, Leumit or Meuhedet. Each entity’s `source_url` identifies the particular page behind its hours.

| Source | What the integration uses | How much confidence to place in it |
| --- | --- | --- |
| **Baseek** (בייסיק) | Direct branch links with separately labelled timetables for reception, office or pharmacy, when published. | Prefer it for service-specific hours. On its Clalit Sharonit listing, Baseek links to Clalit and says it checked the information on **16 October 2026**. That date is a useful freshness signal for that listing. [Clalit Sharonit listing][baseek-clalit] |
| **OpeningHours.co.il** | City search and direct links to a branch’s weekly hours. A dedicated pharmacy listing can supply a separate timetable. | Useful for finding a branch. The directory aggregates several sources, accepts suggested corrections and acknowledges that details may be incomplete or outdated. Check the address and the specific service before relying on its hours. [About OpeningHours][oh-about] · [How it sources information][oh-terms] |

**What we checked on 10 December 2026**

- Baseek’s weekly branch hours for **Maccabi Lehavim** matched Maccabi’s published timetable, including its split shifts. At **Leumit Maghar**, both Baseek’s reception timetable and its pharmacy timetable matched Leumit’s corresponding pages. These spot checks provide no accuracy rate for other branches. [Baseek Lehavim][baseek-maccabi] · [Maccabi][fund-maccabi] · [Baseek Maghar][baseek-leumit] · [Leumit reception][fund-leumit] · [Leumit pharmacy][fund-pharmacy]
- One OpeningHours listing for **Maccabi Beer Sheva Tet**, at 31 Beit El Street, showed no hours, while Maccabi’s own directory published a weekly schedule. A matching address alone is insufficient to create an hours sensor. [OpeningHours listing][oh-tet] · [Maccabi timetable][fund-tet]
- For **Clalit Lehavim independent doctors**, the OpeningHours listing and the named clinic listing share the phone number **08-668-1222**. Their evening hours disagree. OpeningHours lists **17:00–20:00** Sunday through Thursday. Easy lists **16:00–19:00** and flags its record as old. The integration displays the OpeningHours branch timetable. Call the clinic to confirm an evening visit. This listing supplies only general branch hours. [OpeningHours timetable][oh-independent] · [Easy clinic listing][easy-independent]

**What “open” means.** The sensor follows the published **regular weekly schedule** in Israel time. Holidays, emergency changes and one-off closures can override it. For a visit on an exceptional date, confirm the specific service with the health fund or branch. The daily refresh checks the directory page. A recent `schedule_read_at` can therefore belong to an old timetable. If the directory becomes unreachable, `source_status` identifies hours retained from a previous fetch or a saved page.

### What the health funds publish

We checked the funds’ public directories on 10 December 2026. We could verify the following first-party sources. A documented, anonymous API for weekly branch and service hours is still unconfirmed for all four funds.

| Fund | What we could verify |
| --- | --- |
| כללית · Clalit | Clalit NearMe publishes a bulk JSON directory at `/c.json`. An independent reader pairs the column names in `m` with each row in `u` and reads `code`, `title`, `address` and `time`. The `time` entries are weekday (Sunday = 0), opening minute and closing minute after midnight. The independent doctors’ clinic in Lehavim has code `94510`. The older Sharonit directory link uses `ddeptcode=94780` and returned an access challenge from our hosted check. [Official JSON feed][clalit-feed] · [Independent doctors in NearMe][nearme-independent] · [Reader implementation][clalit-reader] · [Clalit Sharonit][fund-sharonit] |
| מכבי · Maccabi | The public service guide exposes separate HTML timetables for the Lehavim medical center, its reception desk (שירותי משרד), and the Beer Sheva railway station pharmacy. These pages are candidates for a first-party integration. [Clinic][fund-maccabi] · [Reception][maccabi-office] · [Pharmacy][maccabi-pharmacy] |
| מאוחדת · Meuhedet | The fund links to separate clinic and pharmacy searches. The pharmacy search needs JavaScript, and the site asks crawlers to skip its search URLs. We could not verify a public timetable response. [Service directory][meuhedet-directory] · [Crawler instructions][meuhedet-robots] |
| לאומית · Leumit | The public Maghar branch page lists reception shifts and links directly to a separate pharmacy timetable. Both are readable HTML. [Reception][fund-leumit] · [Pharmacy][fund-pharmacy] |

To inspect a NearMe listing from the same network as Home Assistant, run `python3 tests/check_clalit_feed.py 94510` from this repository. Replace `94510` with the clinic code from another NearMe link. The script makes one public GET and prints the matching record. [Standalone lookup](tests/check_clalit_feed.py)

On 10 December 2026, the GitHub-hosted lookup could not read a record for clinic `94510`. The macOS HTTP checks below cover Baseek and OpeningHours only. The component currently uses the OpeningHours timetable for this clinic. [NearMe check on GitHub Actions](https://github.com/ohadbenita/israel-clinic-hours/actions/runs/48639499995)

[baseek-clalit]: https://baseek.me/service/clalit-marafat-sharonit-lehavim/
[oh-independent]: https://openinghours.co.il/כללית-להבים-מרכז
[easy-independent]: https://easy.co.il/page/26869634
[fund-sharonit]: https://www.clalit.co.il/he/sefersherut/pages/clinicdetails.aspx?ddeptcode=94780
[clalit-feed]: https://nearme.clalit.co.il/c.json
[nearme-independent]: https://nearme.clalit.co.il/רופאים-עצמאיים-להבים-94510
[clalit-reader]: https://github.com/avi12/clalit-smile-search-by-city/blob/66097ee4052c8bff71293b0bc8d2f58893e51516/scripts/fetch-clinic-coords.ts
[maccabi-office]: https://serguide.maccabi4u.co.il/heb/officeservices/officeservicessearchresults/officeservicesinfopage/?HideHeader=1&ItemKeyIndex=C0DB745479D319331452FA81A38DD871&RequestId=00000000-0004-0000-0000-000000002050&Source=undefinedResults&ismobileapplication=1&os=4
[maccabi-pharmacy]: https://serguide.maccabi4u.co.il/heb/pharmacy/pharmacysearchresults/pharmacyinfopage/?ItemKeyIndex=910301EA561695C9FC1DE319F46607F6&RequestId=00000000-0000-0000-0006-000000000176
[meuhedet-directory]: https://www.meuhedet.co.il/מידע-ללקוח/הסדרי-הבחירה-ושירותים-במאוחדת/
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
