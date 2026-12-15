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
    meta = []
    if release:
        meta.append(f"Release {esc(release)}")
    if beta and beta != release:
        meta.append(f"Beta {esc(beta)}")
    if info["developer"]:
        meta.append(f"by {esc(info['developer'])}")
    meta_text = f'<span>{" &middot; ".join(meta)}</span>' if meta else ""
    buttons = []
    if release:
        buttons.append(f'<a class="button" href="{file}.flatpakref">Install</a>')
    if beta:
        buttons.append(f'<a class="button button-light" href="{file}-beta.flatpakref">Install beta</a>')
    commands = []
    if release:
        commands.append(command_block("Release", f"flatpak install --user {url}{file}.flatpakref"))
    if beta:
        commands.append(command_block("Beta", f"flatpak install --user {url}{file}-beta.flatpakref"))
    title = f'<a class="app-link" href="{esc(info["homepage"])}">{esc(info["name"])}</a>' if info["homepage"] else esc(info["name"])
    return f"""
      <article class="card app">
        <div class="app-text">
          <div class="meta"><span class="pill">Linux app</span>{meta_text}</div>
          <h3>{title}</h3>
          <p class="summary">{esc(info['summary'])}</p>
          <div class="buttons">{''.join(buttons)}</div>
          <details>
            <summary>Install from a terminal</summary>
            {''.join(commands)}
            <p class="note">Switch a copy between the release and the beta in the app's Settings, or by installing the other one. App ID <code>{esc(app_id)}</code></p>
          </details>
        </div>
        <img class="app-icon" src="icons/{esc(app_id)}.png" alt="" width="128" height="128">
      </article>"""


STYLE = """
:root {
  --text: #ffffff;
  --text-light: #e4e4f2;
  --theme: #4a11a7;
  --hover: #b400e0;
  --accent: #c9a6ff;
  --link-hover: #d9c2ff;
  --card: rgba(255, 255, 255, 0.05);
  --code: rgba(0, 0, 0, 0.35);
  --shadow: 0 10px 28px rgba(0, 0, 0, 0.35);
}
* { box-sizing: border-box; }
html { color-scheme: light; }
body {
  margin: 0;
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  color: var(--text);
  background: linear-gradient(135deg, rgb(24, 92, 170) 0%, rgb(74, 22, 140) 100%);
  background-attachment: fixed;
  font: 400 17px/1.7 "Inter", "Ubuntu", sans-serif;
}
h1, h2, h3 { font-family: "Ubuntu", sans-serif; color: var(--text); line-height: 1.2; }
a { color: var(--text); }
a:hover { color: var(--link-hover); }
code { font-family: SFMono-Regular, Menlo, Monaco, Consolas, "Liberation Mono", "Courier New", monospace; font-size: 87.5%; }
.container { width: 80vw; max-width: 900px; margin: 0 auto; }
main.container { padding-bottom: 3rem; }
.navbar { background: linear-gradient(135deg, rgb(20, 122, 205) 0%, rgb(98, 28, 190) 100%); box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3); position: sticky; top: 0; z-index: 10; }
.navbar .container { width: 80vw; max-width: 1600px; min-height: 64px; margin: 0 auto; padding: 0 15px; display: flex; align-items: center; flex-wrap: nowrap; }
.brand { display: flex; align-items: center; gap: 0.6rem; margin-right: 1rem; padding: 5px 0; font-family: "Ubuntu", sans-serif; font-size: 1.3rem; line-height: 1.7; font-weight: 700; letter-spacing: 0.02em; color: var(--text); text-decoration: none; white-space: nowrap; }
.brand img { display: block; width: 40px; height: 40px; }
.brand:hover { color: var(--text); }
.social { display: flex; align-items: center; gap: 7.75px; margin-right: 1rem; padding: 9.5px 0; }
.social a { display: inline-block; line-height: 0; color: var(--text); transition: transform 0.2s ease, opacity 0.2s ease; }
.social a:hover { transform: scale(1.1); opacity: 0.8; }
.social svg { height: 1.7rem; width: auto; fill: currentColor; }
.nav { display: flex; gap: 4px; flex-wrap: nowrap; align-items: center; margin-left: auto; }
.nav a { display: block; white-space: nowrap; color: var(--text); text-decoration: none; font-size: 16px; font-weight: 500; line-height: 1.7; padding: 0.5rem 0.85rem; border-radius: 8px; transition: background 0.2s ease; }
.nav a:hover, .nav a.active { color: var(--text); background: rgba(0, 0, 0, 0.2); }
.nav-icon { font-size: 1.1rem !important; line-height: 1.5 !important; }
.search-link svg, .nav-icon svg { width: 1rem; height: 1rem; vertical-align: -2px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.nav-toggle { display: none; margin-left: auto; width: 40px; height: 42px; background: transparent; border: 0; padding: 0; cursor: pointer; }
.nav-toggle span { display: block; width: 22px; height: 2px; margin: 5px 0; background: #fff; border-radius: 1px; }
.hero { display: flex; align-items: flex-start; gap: 16px; padding: 64px 0 0; }
.hero-text { flex: 1; }
.hero h1 { font-size: 2.5rem; font-weight: 500; line-height: 1.2; margin: 0 0 0.5rem; }
.hero h1 .name { color: var(--accent); }
.hero p { margin: 0 0 1rem; color: var(--text); }
.hero p .lead { font-size: 1.15rem; }
.hero code { background: var(--code); padding: 1px 7px; border-radius: 6px; }
.hero-logo { width: 270px; height: 270px; flex: none; margin-bottom: 16px; }
.hero-text { padding-bottom: 40px; }
.hero-text p:last-child { margin-bottom: 0; }
.hero + h2 { margin-top: 0; }
.apps + h2 { margin-top: 40px; }
h2 { font-weight: 300; font-size: 2rem; margin: 16px 0 16px; }
.card { background: var(--card); border-radius: 14px; padding: 24px 28px; }
.app { position: relative; display: flex; gap: 30px; align-items: center; margin-bottom: 20px; transition: transform 0.2s ease, box-shadow 0.2s ease, background 0.2s ease; }
.app:hover { transform: translateY(-3px); box-shadow: var(--shadow); }
.app-text { flex: none; width: calc(0.75 * (100% + 30px) - 30px); min-width: 0; }
.app-icon { width: calc(0.25 * (100% + 30px) - 30px); height: 128px; object-fit: contain; flex: none; filter: drop-shadow(0 6px 12px rgba(0, 0, 0, 0.25)); }
.meta { display: flex; align-items: center; flex-wrap: wrap; gap: 0.5rem 0.75rem; font-size: 14px; line-height: 1.7; margin-bottom: 12px; color: var(--text); }
.pill { display: inline-block; font-family: monospace; font-size: 0.8rem; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; line-height: 1; color: #fff; background: var(--theme); padding: 0.35rem 0.7rem; border-radius: 999px; white-space: nowrap; }
.app h3 { font-weight: 300; font-size: 1.75rem; margin: 0 0 8px; line-height: 1.2; }
.summary { margin: 0 0 16px; }
.buttons { display: flex; gap: 0.6rem; flex-wrap: wrap; margin-bottom: 12px; }
.button { display: inline-block; padding: 0.45rem 1.2rem; border-radius: 8px; background: var(--theme); color: #fff; text-decoration: none; font-weight: 600; transition: transform 0.2s ease, box-shadow 0.2s ease, background 0.2s ease; }
.button:hover { color: #fff; background: var(--hover); transform: translateY(-2px); box-shadow: var(--shadow); }
.button-light { background: rgba(255, 255, 255, 0.18); }
.button-light:hover { background: rgba(255, 255, 255, 0.28); }
.app-link { color: inherit; text-decoration: none; }
.app-link:hover { color: var(--link-hover); }
.app-link::after { content: ""; position: absolute; inset: 0; z-index: 1; border-radius: 14px; }
.app .buttons, .app details, .app .pill { position: relative; z-index: 2; }
details { margin-top: 0; }
summary { cursor: pointer; font-size: 0.9rem; color: var(--text-light); }
summary:hover { color: var(--text); }
.command { display: flex; flex-wrap: wrap; align-items: center; gap: 0.4rem 0.75rem; background: var(--code); border-radius: 8px; padding: 0.5rem 0.6rem 0.6rem 0.9rem; margin-top: 10px; }
.command-label { font-size: 0.8rem; color: var(--text-light); flex: 1; order: 1; }
.command code { flex-basis: 100%; order: 2; font-size: 0.82rem; line-height: 1.7; color: #fff; word-break: break-all; }
.copy { flex: none; order: 1; background: rgba(255, 255, 255, 0.15); color: #fff; border: 0; border-radius: 6px; padding: 0.2rem 0.75rem; font: inherit; font-size: 0.8rem; cursor: pointer; }
.copy:hover { background: var(--theme); }
.note { font-size: 0.85rem; color: var(--text-light); margin: 10px 0 0; }
.note code { font-size: 0.8rem; }
.steps { display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 20px; }
.steps h3 { margin: 0 0 0.4rem; font-size: 1.15rem; font-weight: 300; }
.steps p { margin: 0; font-size: 0.95rem; }
footer { margin-top: auto; border-top: 1px solid rgba(255, 255, 255, 0.1); background: rgba(0, 0, 0, 0.25); font-size: 0.8rem; text-align: center; padding: 1.25rem 16px; line-height: 1.7; }
footer a { color: #fff; }
.fingerprint { font-family: ui-monospace, "Ubuntu Mono", monospace; word-break: break-all; }
#colour-mode-toggle { background: transparent; border: 0; color: var(--text); padding: 0.5rem 0.85rem; border-radius: 8px; cursor: pointer; display: inline-flex; align-items: center; height: 42px; transition: background 0.2s ease; }
#colour-mode-toggle:hover { background: rgba(0, 0, 0, 0.2); }
#colour-mode-toggle svg { width: 1.1rem; height: 1.1rem; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
.mode-icon-dark { display: none; }
html.mode-dark .mode-icon-colour { display: none; }
html.mode-dark .mode-icon-dark { display: inline; }
html.mode-dark { color-scheme: dark; }
html.mode-dark body { background: #1c1c1d; }
html.mode-dark .card { background: #212529; border: 1px solid rgba(255, 255, 255, 0.05); }
@media (max-width: 575.98px) {
  .navbar .container { flex-wrap: wrap; width: auto; padding: 0 16px; }
  .social { display: none; }
  .nav-toggle { display: block; }
  .nav { display: none; width: 100%; flex-direction: column; align-items: flex-end; padding: 0 0 12px; }
  .navbar.open .nav { display: flex; }
}
@media (max-width: 575.98px) {
  .container { width: auto; margin: 0 15px; }
  .hero { flex-direction: column-reverse; align-items: center; gap: 0; }
  .hero-logo { width: 150px; height: 150px; }
  .app { flex-direction: column; align-items: stretch; gap: 0; }
  .app-text { width: 100%; }
  .app-icon { width: 100%; height: auto; max-height: 12rem; }
}
@media (prefers-reduced-motion: reduce) {
  .app, .button { transition: none; }
  .app:hover, .button:hover { transform: none; }
}
"""

MODE_SCRIPT = """
(function () {
  var root = document.documentElement;
  var key = 'colour-mode';
  function read() { try { return localStorage.getItem(key) === 'dark' ? 'dark' : 'colour'; } catch (e) { return 'colour'; } }
  function sync(mode) {
    var button = document.getElementById('colour-mode-toggle');
    if (!button) return;
    var label = mode === 'dark' ? 'Switch to colour mode' : 'Switch to dark mode';
    button.setAttribute('title', label);
    button.setAttribute('aria-label', label);
    button.setAttribute('aria-pressed', mode === 'dark');
  }
  function apply(mode) { root.classList.toggle('mode-dark', mode === 'dark'); sync(mode); }
  apply(read());
  document.addEventListener('DOMContentLoaded', function () {
    sync(read());
    var button = document.getElementById('colour-mode-toggle');
    if (!button) return;
    button.addEventListener('click', function () {
      var next = root.classList.contains('mode-dark') ? 'colour' : 'dark';
      try { localStorage.setItem(key, next); } catch (e) {}
      apply(next);
    });
  });
})();
"""

SEARCH_LINK = """<a class="search-link" href="https://professorshroom.com/" title="Search professorshroom.com">ctrl k <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M10 10m-7 0a7 7 0 1 0 14 0a7 7 0 1 0 -14 0"/><path d="M21 21l-6 -6"/></svg></a>"""

GALLERY_LINK = """<a class="nav-icon" href="https://professorshroom.com/gallery/" title="Gallery" aria-label="Gallery"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 8h.01"/><path d="M3 6a3 3 0 0 1 3 -3h12a3 3 0 0 1 3 3v12a3 3 0 0 1 -3 3h-12a3 3 0 0 1 -3 -3v-12"/><path d="M3 16l5 -5c.928 -.893 2.072 -.893 3 0l5 5"/><path d="M14 14l1 -1c.928 -.893 2.072 -.893 3 0l3 3"/></svg></a>"""

MODE_BUTTON = """<button id="colour-mode-toggle" type="button" title="Switch to dark mode" aria-label="Switch to dark mode" aria-pressed="false"><svg class="mode-icon-colour" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3c.132 0 .263 0 .393 0a7.5 7.5 0 0 0 7.92 12.446a9 9 0 1 1 -8.313 -12.454z"/></svg><svg class="mode-icon-dark" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21a9 9 0 0 1 0 -18c4.97 0 9 3.582 9 8c0 1.06 -.474 2.078 -1.318 2.828c-.844 .75 -1.989 1.172 -3.182 1.172h-2.5a2 2 0 0 0 -1 3.75a1.3 1.3 0 0 1 -1 2.25"/><circle cx="8.5" cy="10.5" r="1"/><circle cx="12.5" cy="7.5" r="1"/><circle cx="16.5" cy="10.5" r="1"/></svg></button>"""

SCRIPT = """
document.querySelectorAll('a[data-email]').forEach(function (link) {
  var address = link.dataset.email.split('').reverse().join('');
  link.href = 'mailto:' + address;
  link.title = address;
});
document.querySelectorAll('.copy').forEach(function (button) {
  button.addEventListener('click', function () {
    navigator.clipboard.writeText(button.dataset.copy).then(function () {
      button.textContent = 'Copied';
      setTimeout(function () { button.textContent = 'Copy'; }, 1500);
    });
  });
});
"""

SOCIALS = [
    ("envelope", "/", "email", "moc.moorhsrosseforp@ofni"),
    ("github", "https://github.com/professorshroom", "GitHub", ""),
    ("instagram", "https://instagram.com/professorshroombinders", "Instagram", ""),
    ("beer-mug-empty", "https://coff.ee/professorshroom", "Buy me a beer", ""),
    ("cubes", "https://makerworld.com/en/@ProfessorShroom", "Makerverse", ""),
]


def social_links():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(here, "assets", "social-icons.json"), encoding="utf-8") as file:
        icons = json.load(file)
    links = []
    for icon, href, title, email in SOCIALS:
        svg = f'<svg viewBox="0 0 {icons[icon]["width"]} 512" aria-hidden="true"><path d="{icons[icon]["path"]}"/></svg>'
        if email:
            links.append(f'<a href="{HOMEPAGE}" data-email="{esc(email)}" aria-label="{esc(title)}">{svg}</a>')
        else:
            links.append(f'<a href="{esc(href)}" title="{esc(title)}" rel="external nofollow noopener" target="_blank">{svg}</a>')
    return "".join(links)


NAV = [("Home", ""), ("Projects", "projects/"), ("Guides", "guides/"), ("Posts", "posts/"), ("Links", "links/")]


def index_page(url, cards, fingerprint):
    year = date.today().year
    years = "2026" if year == 2026 else f"2026-{year}"
    add = command_block("Add", f"flatpak remote-add --user --if-not-exists {REMOTE} {url}{REMOTE}.flatpakrepo")
    update = command_block("Update", "flatpak update")
    nav = "".join(f'<a href="{HOMEPAGE}{path}">{name}</a>' for name, path in NAV) + '<a class="active" href="./">Flatpak</a>' + SEARCH_LINK + GALLERY_LINK + MODE_BUTTON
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
  <link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Ubuntu:wght@300;400;500;700&display=swap">
  <style>{STYLE}</style>
  <script>{MODE_SCRIPT}</script>
</head>
<body>
  <header class="navbar">
    <div class="container">
      <a class="brand" href="{HOMEPAGE}"><img src="brand.png" alt="" width="40" height="40"><span>ProfessorShroom</span></a>
      <div class="social">{social_links()}</div>
      <button class="nav-toggle" type="button" aria-label="Toggle navigation" aria-expanded="false" onclick="var n=this.closest('.navbar');n.classList.toggle('open');this.setAttribute('aria-expanded',n.classList.contains('open'))"><span></span><span></span><span></span></button>
      <nav class="nav">{nav}</nav>
    </div>
  </header>

  <main class="container">
    <section class="hero">
      <div class="hero-text">
        <h1>Linux apps by <span class="name">ProfessorShroom</span></h1>
        <p><span class="lead">My Flatpak repository. Install an app from here and it stays up to date with the rest of your system, through GNOME Software, Discover or <code>flatpak update</code>.</span></p>
        <p><span class="lead">Everything is signed, so Flatpak checks each update came from me before installing it.</span></p>
      </div>
      <img class="hero-logo" src="logo.png" alt="">
    </section>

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
    &copy; Copyright {years} Charlie Howard. &middot; Signing key <span class="fingerprint">{esc(fingerprint)}</span> &middot; <a href="{REMOTE}.flatpakrepo">{REMOTE}.flatpakrepo</a>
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
    for name in ("logo.png", "brand.png", "favicon.png", "apple-touch-icon.png"):
        shutil.copy(os.path.join(here, "assets", name), os.path.join(site, name))
    os.makedirs(os.path.join(site, "icons"), exist_ok=True)

    write(os.path.join(site, f"{REMOTE}.flatpakrepo"), repo_file(url, key))
    cards = []
    listing = []
    for app_id in sorted(branches, key=lambda a: appstream.get(a, {}).get("name", a).lower()):
        info = dict(appstream.get(app_id, {"name": app_id, "summary": "", "developer": "", "homepage": ""}))
        entry = registry.get(app_id, {})
        file = entry.get("file", app_id.rsplit(".", 1)[-1])
        site_summary = entry.get("description") or info["summary"]
        site_page = entry.get("page") or info["homepage"]
        icon = ostree_cat(repo, f"appstream2/{ARCH}", f"/icons/128x128/{app_id}.png")
        if icon:
            with open(os.path.join(site, "icons", f"{app_id}.png"), "wb") as out:
                out.write(icon)
        versions = branches[app_id]
        for branch, suffix in (("master", ""), ("beta", "-beta")):
            if branch in versions:
                write(os.path.join(site, f"{file}{suffix}.flatpakref"), ref_file(url, key, app_id, branch, info))
        cards.append(app_card(url, app_id, file, dict(info, summary=site_summary, homepage=site_page), versions))
        listing.append({
            "id": app_id,
            "name": info["name"],
            "summary": site_summary,
            "developer": info["developer"],
            "homepage": site_page,
            "icon": f"{url}icons/{app_id}.png" if icon else "",
            "release": versions.get("master", ""),
            "beta": versions.get("beta", ""),
            "flatpakref": f"{url}{file}.flatpakref" if "master" in versions else "",
            "betaFlatpakref": f"{url}{file}-beta.flatpakref" if "beta" in versions else "",
        })

    if not cards:
        cards.append('\n      <article class="card app"><p class="summary">No apps have been published yet.</p></article>')
    write(os.path.join(site, "index.html"), index_page(url, cards, fingerprint))
    write(os.path.join(site, "index.json"), json.dumps({
        "url": url,
        "remote": REMOTE,
        "flatpakrepo": f"{url}{REMOTE}.flatpakrepo",
        "fingerprint": fingerprint,
        "apps": listing,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main()
