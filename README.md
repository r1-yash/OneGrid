# OneGrid

One heatmap for GitHub contributions and LeetCode submissions, made for a GitHub profile README. GitHub days are green, LeetCode days are orange, and days with both are split between the two. It updates daily with GitHub Actions and needs no server or personal token.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/r1-yash/OneGrid/output/combined-dark.svg">
  <img alt="Heatmap of days active on GitHub or LeetCode over the last 53 weeks" src="https://raw.githubusercontent.com/r1-yash/OneGrid/output/combined-light.svg">
</picture>

## Set it up for yourself

1. Fork this repo, keeping it public so the images load for visitors.
2. In `config.toml`, change both usernames. You can also change colours, thresholds and sources there.
3. In the Actions tab, enable workflows, open **Update heatmap**, enable it if asked, and choose **Run workflow**. This creates the `output` branch.
4. Add this to your profile README, replacing `YOUR_USERNAME`:

```html
<!-- onegrid:start -->
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/YOUR_USERNAME/OneGrid/output/combined-dark.svg">
  <img alt="Heatmap of days active on GitHub or LeetCode over the last 53 weeks" src="https://raw.githubusercontent.com/YOUR_USERNAME/OneGrid/output/combined-light.svg">
</picture>
<!-- onegrid:end -->
```

To run it locally you need Python 3.12 or later and nothing else:

```sh
GITHUB_TOKEN=$(gh auth token) python3 -m onegrid
```

The files are written to `output/`. For the tests, run `pip install -r requirements-dev.txt` and then `pytest`.

## How it works

| File | Job |
|---|---|
| `onegrid/sources/` | One file per source, each returning `{date: count}` |
| `onegrid/activity.py` | Levels, merging and streaks |
| `onegrid/render.py` | SVG drawing |
| `onegrid/store.py` | Last good data, saved as JSON |

- **Levels, not sums.** One submission and one contribution are not the same amount of work. Each source's count becomes a level from 0 to 4, and both levels are shown in the day's cell. Raw counts are never added together.
- **Fixed thresholds.** By default, 1, 2, 4 and 7 a day reach levels 1 to 4. Past days never change colour because of newer activity, but shades can differ from GitHub's own graph.
- **Failures are never drawn as zero.** If a source fails, its last good data is used and the days since then are dashed and marked "No data yet". They don't extend or break a streak. The workflow run shows a warning, and fails once a source is 3 days out of date.
- **An empty today doesn't break the current streak.** An empty yesterday does.
- **Generated files stay off `main`.** `github-actions[bot]` commits them to the `output` branch, so they never count as your contributions.

### Add a source

1. Create `onegrid/sources/NAME.py` with `fetch(username, start, end)`. Return `{date: count}` and raise an exception on any failure.
2. Add a `[sources.NAME]` block to `config.toml`.

## Dates and timezones

Each source keeps its own calendar dates:

- **LeetCode** days are UTC days.
- **GitHub** places a commit on the date in that commit's own timezone.

So activity from the same evening or early morning can land on different dates. In India (UTC+5:30), a LeetCode submission before 5:30 am counts towards the previous day, while a commit made at the same moment counts towards the new one. OneGrid doesn't correct this, because LeetCode only provides daily totals, not the time of each submission.

"Today" is the current UTC date, and can be changed in `config.toml`.

## Known limits

- The update is scheduled for 00:17 UTC, so activity normally appears after the UTC day ends. GitHub may start scheduled runs late.
- LeetCode has no official API. OneGrid uses the endpoint behind its website, which could change or be blocked.
- LeetCode counts are submissions, including failed and repeated ones, not problems solved.
- Private GitHub contributions only appear if you show them on your profile.
- Streaks only look at the 53 weeks shown.
- GitHub turns off scheduled workflows in public repos after 60 days without repository activity. If the heatmap stops updating, re-enable the workflow in the Actions tab.
- With three or more sources, a day shows its two highest levels.
- Green and orange can be hard to tell apart with red-green colour blindness. The colours can be changed in `config.toml`.
- README images can't have tooltips, so exact daily counts aren't shown.
