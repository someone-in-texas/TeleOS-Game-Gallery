# Maintaining the TeleOS Game Gallery

The TeleOS development team currently lists its own work only. This checklist is for team members releasing new games, updating pins or correcting the catalog. For an independent project, [start your own shop](https://teleos.games/developers/shops/) or work with a curator who accepts outside listings.

Every official listing is free to install and use. No purchases, paid unlocks, mandatory donations, account checks, private invitations, external verification or age gates. Optional age guidance is informational.

## Maintainer checks

- [ ] Verify the public owner, numeric IDs, exact branch history, package root, stable ID and numeric version. Reject an unexpected rename, transfer, replacement or change of origin. Verify published tags for release-based packages.
- [ ] Review the actual software and access requests at the pin. Confirm it is free with no gates. Review media provenance and credits. Confirm the publisher permits listing and on-demand previews. Before including any files here, document explicit permission for the Gallery and its bundled preview in NOTICE.
- [ ] Inspect the manifest and tree. Reject external setup, unsafe paths, links, hidden dependencies and unsupported profiles. Use a disposable TeleOS library to check installation, launch, input, suspension, resuming and saves. Exercise advertised multiplayer or test the mapping with the supported device. Check offline claims and declared minimum versions.
- [ ] Check art, captions, logs, player limits and requirements at the reviewed revision. Give each distinct listing a label, a description, a cover and one to eight captioned screenshots. Include a genre for games. Set the paths once per source. Repeated shelves must agree.
- [ ] Update every occurrence of the pin together. Require a newer numeric package version and forward history for updates. Bump the Gallery version for changed listings, order, pins or theme. A cover-only refresh in the original repository usually needs no Gallery change.
- [ ] Run the checks below and review the diff. Check the exact pin again before publishing. Future upstream pushes never approve themselves.

## Curate a listing

The Featured collection in [TeleOS-Shop.xml](TeleOS-Shop.xml) shows both ways to supply images. Keep the package title, access, age guidance, system requirements and permissions with the original developer.

- Use `<cover src="assets/game.webp" mode="fallback"/>` to show a small shop image while waiting for the developer’s art or when no cover is available. Choose `mode="override"` for a permanent editorial cover in this Gallery. Home continues to use the installed game’s icon.
- Use `<screenshots source="repository">` to select and caption stills from the exact reviewed commit. Paths start at the repository root even for a game in a subdirectory. TeleOS loads them on demand.
- Use `<screenshots source="shop">` for approved files included here under `assets/`. These are available offline on the first visit. The default source is `shop`. Both forms take `<screenshot src="…" caption="…"/>` children in display order. Supply gameplay views when available.

## Validation

Run these from the checkout root with Python 3.10 or newer. The first two commands work offline. The third reads public metadata, the Git tree and the pinned manifests from GitHub. It never executes a listed game.

```sh
python3 -I -B tools/test_check.py
python3 -I -B tools/check.py
python3 -I -B tools/check.py --upstream
```

On a Mac, also run the [native validator](https://github.com/someone-in-texas/TeleOS-for-Mac/blob/main/SHOP-SPEC.md) from a build that supports Gallery fields.

```sh
"$HOME/Applications/TeleOS.app/Contents/MacOS/TeleOS" --validate-shop "$PWD"
```

GitHub Actions checks structure and theme on pushes and pull requests. A separate weekly or manual check verifies public sources. Exit 1 indicates invalid content. Exit 2 means the network, GitHub limits or an incomplete response prevented a decision. Retry an availability failure before considering removal. The native validator and manual review remain necessary even when both CI jobs pass.

## Reports, corrections and removal

[Report a broken listing](https://github.com/someone-in-texas/TeleOS-Game-Gallery/issues/new) with its title, version, TeleOS version and reproducible symptoms. Omit personal information. For a sensitive report use a private reporting channel offered by the relevant developer. Never post sensitive details publicly.

Keep the last good pin while checking a transient failure. For confirmed unsafe, inaccessible, paid or unauthorized content, remove all placements, remove any empty collections, bump the Gallery version and describe the change. Never substitute a fork or different owner to restore a listing. Removal leaves players’ copies and saves intact. Reintroduce a listing only after a fresh review.
