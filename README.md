# ProfessorShroom Flatpak repository

The signed Flatpak repository for Linux apps by ProfessorShroom, served at **https://flatpak.professorshroom.com/**.

## Install an app

Open the site and click **Install** on an app. GNOME Software or Discover opens and adds the repository. Or add the repository once from a terminal:

```bash
flatpak remote-add --user --if-not-exists professorshroom https://flatpak.professorshroom.com/professorshroom.flatpakrepo
```

Apps update like any other Flatpak: `flatpak update`, GNOME Software or Discover.

## How publishing works

Apps aren't built here. Each app's own release workflow builds its `.flatpak`, attaches it to its GitHub release, then sends this repository a `repository_dispatch` of type `publish` with the app ID and tag. The **Publish** workflow then:

1. Copies the live repository with `ostree pull --mirror`, checking it against `branches.txt` so it never deploys a repository that has lost an app or branch.
2. Downloads the release's `.flatpak` and imports it with `flatpak build-import-bundle` into the `beta` branch (tags ending in `b<n>`) or `master` (full releases). A full release is also copied onto `beta` when it's newer than the beta there. An older version than the one already published is refused.
3. Signs everything with the repository key, prunes old commits and regenerates the site from the apps' own AppStream data (name, summary, icon, developer).
4. Deploys to GitHub Pages.

All publishes share one concurrency group, so two apps releasing at once can't overwrite each other. Pushing changes to `scripts/`, `assets/`, `apps.json` or `keys/` rebuilds the site without publishing anything. To retry or publish by hand: Actions → Publish → Run workflow, with the app ID and tag.

## Adding an app

1. Add it to `apps.json`: its app ID, the GitHub repository that releases it, the name of the `.flatpak` asset on its releases, and the file name to use for its `.flatpakref`. Optionally add a `description`, a longer text for the website's app card, and a `page`, the app's page on professorshroom.com that the card links to (otherwise it links to the AppStream homepage). Without one, the card uses the app's AppStream summary, which software centres also show and which should stay short.
2. In the app's release workflow, build the bundle with `--repo-url=https://flatpak.professorshroom.com/repo/` and `--gpg-keys` pointing at a copy of `keys/professorshroom-flatpak.gpg`, attach it to the release, then dispatch `publish` here with a ProfessorShroom app token scoped to this repository.
3. Give the app a 128×128 icon and AppStream metadata, so it shows properly on the site and in software centres.

## Files

- `apps.json`: the apps allowed to publish here.
- `keys/professorshroom-flatpak.gpg`: the public signing key.
- `scripts/publish.sh`: builds the repository (needs `GPG_KEY` and `GNUPGHOME`).
- `scripts/site.py`: writes the `.flatpakrepo`, the `.flatpakref` files and the page.
- `scripts/version.py`: version ordering, where 1.0.0.0b1 < 1.0.0.0b2 < 1.0.0.0.
- `assets/`: logo and icons for the page.

Copyright © Charlie Howard 2026 All rights reserved
