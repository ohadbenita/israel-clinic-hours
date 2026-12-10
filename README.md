# Israel Clinic Hours · שעות פעילות קופות החולים

See when your Israeli clinic opens, whether reception is taking patients, and when the pharmacy closes. Add each branch you use as a device in Home Assistant. No account or API key is needed.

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
- Hours refresh once per day. Local opening, closing and midnight updates run without another web request. The integration retains the last readable timetable across restarts. All entities report `source_status` as `live`, `cached` or `saved_page`, and `schedule_read_at` gives the time Home Assistant retrieved or imported it. This is a retrieval timestamp, not the date the fund verified the hours. Reload the branch entry to retry immediately. If an optional service has no published timetable it has no entities.

## If a directory refuses the request

The live checks on GitHub-hosted runners received HTTP 403 from both directories. Availability from your Home Assistant instance depends on whether its network can read the listing. In your browser, open the public **Baseek or OpeningHours branch listing**, copy its URL and save the page as HTML. In setup, select **Set up from saved HTML pages**, enter the URL and upload the matching page. You can include a second file for a separately listed pharmacy. Home Assistant stores only the parsed weekly hours and attempts a live refresh daily. Use **Reconfigure** on the entry to import a newer copy while keeping your entity IDs.

## Development

Use Python 3.14 and run:

```sh
python -m pip install -r requirements_test.txt
ruff check .
ruff format --check .
python -m pytest
```

GitHub Actions runs the same checks, HACS validation and Hassfest. To check representative external listings separately, run `python -m unittest discover -s tests -p live_directory.py -v` or use **Live directory checks** in Actions. The regular test suite uses local fixtures and Home Assistant's test harness.
