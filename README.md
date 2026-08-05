# Last Watched
A Jellyfin utility for viewing users' watch history from the browser. Simply drop the static HTML file into the jellyfin web service folder on your server. Utility becomes available at `http://<local jellyfin>:8096/web/lastwatched.html`

Updates to `jellyfin-web` will remove this file. You will need to reinstall after updates, or see the apt hook below for automatic reinstallation.

## Quick Setup
Folder location can differ based on installation method. You can run `dirname "$(dpkg -L jellyfin-web | grep -m1 '/index\.html$')"` to help narrow things down.

Use this `web` folder path in the commands below.

### Manual
Download the html file and place it in `/usr/share/jellyfin/web` (or wherever your web folder lives). No restart required.

### From Personal Computer
One liner to ssh into the Jellyfin server and download the HTML page:

```sh
ssh <local jellyfin> 'sudo curl -fsSL -o /usr/share/jellyfin/web/lastwatched.html https://raw.githubusercontent.com/fuzzylimes/lastwatched-jf/main/lastwatched.html'
```

### From Jellyfin Server
One liner from inside the Jellyfin server to grab the HTML page:

```sh
sudo curl -fsSL -o /usr/share/jellyfin/web/lastwatched.html https://raw.githubusercontent.com/fuzzylimes/lastwatched-jf/main/lastwatched.html
```

### Automatic Reinstall (apt-based installs only)
> [!NOTE]
> This only works for apt-based installation methods. It will not work for Docker/snap installations.

Run the following command to setup the Jellyfin server to automatically reinstall the HTML page after the `jellyfin-web` package has been updated:

```sh
sudo tee /etc/apt/apt.conf.d/99-lastwatched-jf >/dev/null <<'EOF'
DPkg::Post-Invoke-Success {"[ -f /usr/share/jellyfin/web/lastwatched.html ] || curl -fsSL --retry 2 -o /usr/share/jellyfin/web/lastwatched.html https://raw.githubusercontent.com/fuzzylimes/lastwatched-jf/main/lastwatched.html || true";};
EOF
```

> [!NOTE]
> This will not automatically install the script. Either do an update, or manually run the curl command to initialize the HTML file.
