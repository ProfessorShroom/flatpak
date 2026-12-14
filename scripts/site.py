# Copyright © Charlie Howard 2026 All rights reserved

import base64
import html
import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import date

ARCH = "x86_64"
REMOTE = "professorshroom"
FLATHUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"
HOMEPAGE = "https://professorshroom.com/"


def ostree_cat(repo, ref, path):
    result = subprocess.run(["ostree", "cat", f"--repo={repo}", ref, path], capture_output=True)
    return result.stdout if result.returncode == 0 else None


def read_branches(site):
    apps = {}
    with open(os.path.join(site, "branches.txt"), encoding="utf-8") as file:
        for line in file:
            parts = line.split()
            if len(parts) == 4:
                app, branch, version, _ = parts
                apps.setdefault(app, {})[branch] = version
    return apps


def read_appstream(repo):
    data = ostree_cat(repo, f"appstream2/{ARCH}", "/appstream.xml")
    components = {}
    if not data:
        return components
    for component in ET.fromstring(data).iter("component"):
        app_id = component.findtext("id", "").strip()
        homepage = next((u.text for u in component.findall("url") if u.get("type") == "homepage"), None)
        developer = component.findtext("developer/name") or component.findtext("developer_name") or ""
        components[app_id] = {
            "name": component.findtext("name", app_id).strip(),
            "summary": component.findtext("summary", "").strip(),
            "developer": developer.strip(),
            "homepage": (homepage or "").strip(),
        }
    return components


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as file:
        file.write(text)


def repo_file(url, key):
    return f"""[Flatpak Repo]
Title=ProfessorShroom
Url={url}repo/
Homepage={HOMEPAGE}
Comment=Apps by ProfessorShroom
Description=Linux apps by ProfessorShroom, signed and kept up to date.
Icon={url}logo.png
GPGKey={key}
"""


def ref_file(url, key, app_id, branch, info):
    return f"""[Flatpak Ref]
Title={info['name']}
Name={app_id}
Branch={branch}
Url={url}repo/
SuggestRemoteName={REMOTE}
Homepage={info['homepage'] or HOMEPAGE}
Comment={info['summary']}
Icon={url}icons/{app_id}.png
RuntimeRepo={FLATHUB}
IsRuntime=false
GPGKey={key}
"""


def esc(text):
    return html.escape(text, quote=True)


def command_block(label, command):
    return f"""<div class="command"><span class="command-label">{esc(label)}</span><code>{esc(command)}</code><button class="copy" type="button" data-copy="{esc(command)}" aria-label="Copy command">Copy</button></div>"""


def app_card(url, app_id, file, info, versions):
    release = versions.get("master")
    beta = versions.get("beta")
    beta_differs = beta and beta != release
    chips = []
    if release:
        chips.append(f'<span class="chip">Release {esc(release)}</span>')
    if beta_differs:
        chips.append(f'<span class="chip chip-beta">Beta {esc(beta)}</span>')
    buttons = []
    if release:
        buttons.append(f'<a class="button" href="{file}.flatpakref">Install</a>')
    if beta:
        buttons.append(f'<a class="button button-outline" href="{file}-beta.flatpakref">Install beta</a>')
    commands = []
    if release:
        commands.append(command_block("Release", f"flatpak install --user {url}{file}.flatpakref"))
    if beta:
        commands.append(command_block("Beta", f"flatpak install --user {url}{file}-beta.flatpakref"))
    links = []
    if info["homepage"]:
        links.append(f'<a href="{esc(info["homepage"])}">About {esc(info["name"])}</a>')
    developer = f'<p class="developer">by {esc(info["developer"])}</p>' if info["developer"] else ""
    return f"""
      <article class="card app">
        <div class="app-head">
          <img class="app-icon" src="icons/{esc(app_id)}.png" alt="" width="72" height="72">
          <div>
            <h3>{esc(info['name'])}</h3>
            {developer}
            <div class="chips">{''.join(chips)}</div>
          </div>
        </div>
        <p class="summary">{esc(info['summary'])}</p>
        <div class="buttons">{''.join(buttons)}</div>
        <details>
          <summary>Install from a terminal</summary>
          {''.join(commands)}
          <p class="note">Switch a copy between the release and the beta in the app's Settings, or by installing the other one.</p>
        </details>
        <p class="links">{''.join(links)} <span class="app-id">{esc(app_id)}</span></p>
      </article>"""


STYLE = """
:root {
  --bg: #1c1c1d;
  --card: #212121;
  --card-raised: #2a2a2d;
  --divider: #424246;
  --text: #ffffff;
  --text-light: #e4e4f2;
  --muted: #a9a9b8;
  --theme: #4a11a7;
  --accent: #b400e0;
}
* { box-sizing: border-box; }
html { color-scheme: dark; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text-light);
  font: 400 16px/1.6 Roboto, system-ui, sans-serif;
}
a { color: var(--text); text-decoration-color: var(--accent); text-underline-offset: 3px; }
a:hover { color: var(--accent); }
.wrap { max-width: 960px; margin: 0 auto; padding: 0 24px; }
header.top { border-bottom: 1px solid var(--divider); }
header.top .wrap { display: flex; align-items: center; justify-content: space-between; height: 64px; }
.brand { display: flex; align-items: center; gap: 12px; color: var(--text); text-decoration: none; font-weight: 500; }
.brand img { width: 36px; height: 36px; border-radius: 50%; }
.brand:hover { color: var(--text); }
nav a { color: var(--text-light); text-decoration: none; margin-left: 20px; }
nav a:hover { color: var(--accent); }
.hero { padding: 64px 0 40px; background: radial-gradient(1200px 400px at 50% -120px, rgba(74, 17, 167, 0.55), transparent 70%); }
.hero h1 { font-family: "Roboto Slab", Roboto, serif; font-weight: 300; font-size: 44px; line-height: 1.15; color: var(--text); margin: 0 0 12px; }
.hero h1 b { font-weight: 500; color: var(--text); }
.hero p { max-width: 640px; margin: 0; color: var(--text-light); font-size: 18px; }
h2 { font-family: "Roboto Slab", Roboto, serif; font-weight: 400; color: var(--text); font-size: 24px; margin: 48px 0 16px; padding-left: 14px; border-left: 5px solid var(--theme); }
.card { background: var(--card); border: 1px solid var(--divider); border-radius: 10px; padding: 24px; }
.apps { display: grid; grid-template-columns: repeat(auto-fill, minmax(380px, 1fr)); gap: 20px; }
.app-head { display: flex; gap: 16px; align-items: center; }
.app-icon { width: 72px; height: 72px; border-radius: 16px; background: var(--card-raised); flex: none; }
.app h3 { margin: 0; color: var(--text); font-size: 20px; font-weight: 500; }
.developer { margin: 0; color: var(--muted); font-size: 14px; }
.chips { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 6px; }
.chip { font-size: 12px; font-weight: 500; padding: 2px 10px; border-radius: 999px; background: rgba(74, 17, 167, 0.35); border: 1px solid var(--theme); color: var(--text); }
.chip-beta { background: rgba(180, 0, 224, 0.18); border-color: var(--accent); }
.summary { margin: 16px 0; }
.buttons { display: flex; gap: 12px; flex-wrap: wrap; }
.button { display: inline-block; padding: 9px 20px; border-radius: 8px; background: var(--theme); color: var(--text); text-decoration: none; font-weight: 500; border: 1px solid var(--theme); transition: background 0.15s, border-color 0.15s; }
.button:hover { background: var(--accent); border-color: var(--accent); color: var(--text); }
.button-outline { background: transparent; border-color: var(--divider); }
.button-outline:hover { background: transparent; border-color: var(--accent); color: var(--accent); }
details { margin-top: 16px; border-top: 1px solid var(--divider); padding-top: 12px; }
summary { cursor: pointer; color: var(--muted); font-size: 14px; }
summary:hover { color: var(--text); }
.command { display: flex; align-items: center; gap: 10px; background: #2c3237; border-radius: 8px; padding: 8px 8px 8px 12px; margin-top: 10px; }
.command-label { font-size: 12px; color: var(--muted); flex: none; width: 52px; }
.command code { flex: 1; font: 13px/1.4 ui-monospace, "Roboto Mono", monospace; color: var(--text); overflow-x: auto; white-space: nowrap; }
.copy { flex: none; background: transparent; color: var(--text-light); border: 1px solid var(--divider); border-radius: 6px; padding: 3px 10px; font: inherit; font-size: 12px; cursor: pointer; }
.copy:hover { border-color: var(--accent); color: var(--accent); }
.note { font-size: 13px; color: var(--muted); margin: 10px 0 0; }
.links { margin: 16px 0 0; font-size: 14px; display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.app-id { color: var(--muted); font-family: ui-monospace, "Roboto Mono", monospace; font-size: 12px; }
.steps { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 20px; }
.steps h3 { margin: 0 0 6px; color: var(--text); font-size: 17px; font-weight: 500; }
.steps p { margin: 0; font-size: 15px; }
.steps .command { margin-top: 14px; flex-wrap: wrap; }
.steps .command code { white-space: normal; word-break: break-all; flex-basis: 100%; order: 2; }
.steps .command .command-label { order: 1; flex: 1; width: auto; }
.steps .command .copy { order: 1; }
.hero code { font: 15px ui-monospace, "Roboto Mono", monospace; background: #2c3237; padding: 2px 6px; border-radius: 4px; color: var(--text); }
footer { border-top: 1px solid var(--divider); margin-top: 64px; padding: 24px 0 40px; color: var(--muted); font-size: 14px; }
footer .wrap { display: flex; justify-content: space-between; gap: 16px; flex-wrap: wrap; }
footer a { color: var(--text-light); }
.fingerprint { font-family: ui-monospace, "Roboto Mono", monospace; font-size: 12px; word-break: break-all; }
@media (max-width: 520px) {
  .hero h1 { font-size: 34px; }
  .apps { grid-template-columns: 1fr; }
  .command { flex-wrap: wrap; }
  .command-label { width: auto; }
}
"""

SCRIPT = """
document.querySelectorAll('.copy').forEach(function (button) {
  button.addEventListener('click', function () {
    navigator.clipboard.writeText(button.dataset.copy).then(function () {
      button.textContent = 'Copied';
      setTimeout(function () { button.textContent = 'Copy'; }, 1500);
    });
  });
});
"""


def index_page(url, cards, fingerprint):
    year = date.today().year
    years = "2026" if year == 2026 else f"2026-{year}"
    add = command_block("Add", f"flatpak remote-add --user --if-not-exists {REMOTE} {url}{REMOTE}.flatpakrepo")
    update = command_block("Update", "flatpak update")
    return f"""<!DOCTYPE html>
<html lang="en-GB">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Flatpak repository | ProfessorShroom</title>
  <meta name="description" content="Signed Flatpak repository for Linux apps by ProfessorShroom.">
  <link rel="icon" type="image/png" sizes="32x32" href="favicon.png">
  <link rel="apple-touch-icon" href="apple-touch-icon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Roboto:wght@300;400;500;700&family=Roboto+Slab:wght@300;400;500&display=swap" rel="stylesheet">
  <style>{STYLE}</style>
</head>
<body>
  <header class="top">
    <div class="wrap">
      <a class="brand" href="{HOMEPAGE}"><img src="logo.png" alt="">ProfessorShroom</a>
      <nav><a href="{HOMEPAGE}">Website</a><a href="https://github.com/ProfessorShroom">GitHub</a></nav>
    </div>
  </header>

  <section class="hero">
    <div class="wrap">
      <h1>Flatpak <b>repository</b></h1>
      <p>Linux apps by ProfessorShroom, signed and kept up to date. Install one and it updates with the rest of your system, through GNOME Software, Discover or <code>flatpak update</code>.</p>
    </div>
  </section>

  <main class="wrap">
    <h2>Apps</h2>
    <div class="apps">{''.join(cards)}
    </div>

    <h2>Getting started</h2>
    <div class="steps">
      <div class="card">
        <h3>Install an app</h3>
        <p>Click <b>Install</b> on an app above. GNOME Software or Discover opens and adds this repository for you. You'll need Flatpak and the Flathub repository, which most Linux systems already have.</p>
      </div>
      <div class="card">
        <h3>Add the repository</h3>
        <p>Or add it once from a terminal, then install apps by name.</p>
        {add}
      </div>
      <div class="card">
        <h3>Updates</h3>
        <p>Updates arrive like any other app's. Apps with an update button use the same repository.</p>
        {update}
      </div>
    </div>
  </main>

  <footer>
    <div class="wrap">
      <span>Copyright &copy; Charlie Howard {years} All rights reserved &middot; <a href="{HOMEPAGE}">professorshroom.com</a></span>
      <span>Signing key <span class="fingerprint">{esc(fingerprint)}</span> &middot; <a href="{REMOTE}.flatpakrepo">{REMOTE}.flatpakrepo</a></span>
    </div>
  </footer>
  <script>{SCRIPT}</script>
</body>
</html>
"""


def main():
    if len(sys.argv) != 4:
        sys.exit("Usage: site.py <site-dir> <site-url> <public-key.gpg>")
    site, url, pubkey = sys.argv[1], sys.argv[2].rstrip("/") + "/", sys.argv[3]
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    repo = os.path.join(site, "repo")
    with open(pubkey, "rb") as file:
        key = base64.b64encode(file.read()).decode()
    with open(os.path.join(here, "apps.json"), encoding="utf-8") as file:
        registry = json.load(file)
    fingerprint = os.environ.get("GPG_KEY", "")

    branches = read_branches(site)
    appstream = read_appstream(repo)
    for name in ("logo.png", "favicon.png", "apple-touch-icon.png"):
        shutil.copy(os.path.join(here, "assets", name), os.path.join(site, name))
    os.makedirs(os.path.join(site, "icons"), exist_ok=True)

    write(os.path.join(site, f"{REMOTE}.flatpakrepo"), repo_file(url, key))
    cards = []
    for app_id in sorted(branches, key=lambda a: appstream.get(a, {}).get("name", a).lower()):
        info = appstream.get(app_id, {"name": app_id, "summary": "", "developer": "", "homepage": ""})
        file = registry.get(app_id, {}).get("file", app_id.rsplit(".", 1)[-1])
        icon = ostree_cat(repo, f"appstream2/{ARCH}", f"/icons/128x128/{app_id}.png")
        if icon:
            with open(os.path.join(site, "icons", f"{app_id}.png"), "wb") as out:
                out.write(icon)
        versions = branches[app_id]
        for branch, suffix in (("master", ""), ("beta", "-beta")):
            if branch in versions:
                write(os.path.join(site, f"{file}{suffix}.flatpakref"), ref_file(url, key, app_id, branch, info))
        write(os.path.join(site, f"{file}.flatpakrepo"), repo_file(url, key))
        cards.append(app_card(url, app_id, file, info, versions))

    if not cards:
        cards.append('\n      <article class="card app"><p class="summary">No apps have been published yet.</p></article>')
    write(os.path.join(site, "index.html"), index_page(url, cards, fingerprint))


if __name__ == "__main__":
    main()
