# Last Watched
A Jellyfin utility for viewing users' watch history from the browser. Simply drop the static HTML file into the jellyfin web service folder on your server. Utility becomes available at `http://<local jellyfin>:8096/web/lastwatched.html`

Updates to `jellyfin-web` will remove this file. You will need to reinstall after updates, or see the apt hook below for automatic reinstallation.

## Usage
Sign in to the Jellyfin web client first; the page reuses that session. Admins can pick any user from the dropdown. Everyone else sees only their own history.

- **Movies / Shows**: Shows are grouped by series and list the most recently watched episode.
- **Year**: The list shows one year at a time, starting with the current year. Pick another year, or *All years*, from the dropdown. Years follow your local time zone.
- **Numbering**: Each item is numbered in the order it was watched, so #37 is the 37th movie or show that year (or overall, with *All years*). Numbers stay the same however you sort. The total appears in the top-right corner.
- **List / CSV**: *List* is the poster view. *CSV* is a plain table (`#` | `Title (Year)` | `Date Completed`) that copies cleanly into a spreadsheet.
- **Dates** show as `Dec 5, 2026` in your local time zone, in both views.
- **Sorting**: Sort by *Date watched* or *Name*. The button next to it reverses the order (Newest/Oldest first, A → Z/Z → A). In the CSV view you can also click a column header to sort by it, and click it again to reverse.

Your view and sort choices are saved in the browser and restored on your next visit. The year always starts at the current year. The installed version is shown at the bottom of the page.

### How years and history work
- **Movies** always load the user's full watch history.
- **Shows** are built from individual episodes, which can add up to thousands for heavy TV watchers. The page first loads the 200 most recently watched episodes. If those don't reach back to the start of the selected year, or you pick *All years*, it loads the full episode history automatically. The full history is kept until you reload the page.
- When the 200 most recent episodes cover the selected year, a **Load all years** button appears. Older years only show up in the dropdown after you click it.
- A show appears in every year you watched any of its episodes, with the last episode you watched that year.

> [!NOTE]
> Jellyfin only records the *last* time something was played. A movie watched in 2025 and rewatched in 2026 counts only in 2026, and the same goes for episodes.

## Updating
Re-run the same `curl` command you used to install (see below). It always downloads the [latest release](https://github.com/fuzzylimes/lastwatched-jf/releases/latest), overwrites the existing file in place, and needs no restart. Then hard-refresh the page in your browser (Ctrl+Shift+R / Cmd+Shift+R) so you don't get a cached copy. The version at the bottom of the page shows what you're running.

The apt hook below does **not** update an existing install. It only puts the file back after a `jellyfin-web` upgrade removes it.

> [!IMPORTANT]
> Earlier versions of these instructions downloaded from the `main` branch. If you set up the apt hook before releases existed, re-run the hook command below so it downloads releases too.

## Quick Setup
Folder location can differ based on installation method. You can run `dirname "$(dpkg -L jellyfin-web | grep -m1 '/index\.html$')"` to help narrow things down.

Use this `web` folder path in the commands below.

### Manual
Download `lastwatched.html` from the [latest release](https://github.com/fuzzylimes/lastwatched-jf/releases/latest) and place it in `/usr/share/jellyfin/web` (or wherever your web folder lives). No restart required.

### From Personal Computer
One liner to ssh into the Jellyfin server and download the HTML page:

```sh
ssh <local jellyfin> 'sudo curl -fsSL -o /usr/share/jellyfin/web/lastwatched.html https://github.com/fuzzylimes/lastwatched-jf/releases/latest/download/lastwatched.html'
```

### From Jellyfin Server
One liner from inside the Jellyfin server to grab the HTML page:

```sh
sudo curl -fsSL -o /usr/share/jellyfin/web/lastwatched.html https://github.com/fuzzylimes/lastwatched-jf/releases/latest/download/lastwatched.html
```

### Automatic Reinstall (apt-based installs only)
> [!NOTE]
> This only works for apt-based installation methods. It will not work for Docker/snap installations.

Run the following command to setup the Jellyfin server to automatically reinstall the HTML page after the `jellyfin-web` package has been updated:

```sh
sudo tee /etc/apt/apt.conf.d/99-lastwatched-jf >/dev/null <<'EOF'
DPkg::Post-Invoke-Success {"[ -f /usr/share/jellyfin/web/lastwatched.html ] || curl -fsSL --retry 2 -o /usr/share/jellyfin/web/lastwatched.html https://github.com/fuzzylimes/lastwatched-jf/releases/latest/download/lastwatched.html || true";};
EOF
```

> [!NOTE]
> This will not automatically install the script. Either do an update, or manually run the curl command to initialize the HTML file.

## Development
The page is a single self-contained file, `lastwatched.html`. There is no build step. Edit it directly.

### Tests
Browser tests live in `tests/`. They load the page in headless Chromium against a fake Jellyfin API, so no server is needed. They need [uv](https://docs.astral.sh/uv/):

```sh
uv sync
uv run playwright install chromium   # first time only; on Linux add --with-deps
uv run pytest
```

The tests also run on GitHub on every push and pull request.

### Releasing
Installs download the latest GitHub Release, not `main`, so changes reach users only when you publish one. To publish, tag a commit on `main` and push the tag:

```sh
git tag v1.2.0
git push origin v1.2.0
```

The release workflow runs the tests. If they pass, it publishes a release with `lastwatched.html` attached, and with the version at the bottom of the page set to the tag. The file in the repository always says `dev`. Tags with a suffix, such as `v1.2.0-beta.1`, are published as pre-releases, which installs skip.
