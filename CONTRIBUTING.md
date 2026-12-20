# Submitting to the Game Gallery

## Eligibility

Every listing must be free to install and use. No purchases, paid unlocks, donations required to play, age or account checks, private invitations or external verification. A recommended age is welcome. It is informational. Independent shops can choose other policies.

Send only software you can publish. Use a public GitHub repository, a stable package ID and a ready-to-play revision. Keep artwork and previews in your repository. Include the rights and attribution information needed to review the game, its media and any third-party material. Public visibility alone does not establish permission.

## What to submit

Open a [Gallery issue](https://github.com/someone-in-texas/TeleOS-Game-Gallery/issues/new) or a pull request with these details.

1. Give the canonical GitHub address, exact 40-character commit on the default branch, numeric owner and repository IDs, package ID, version and any package subdirectory. A folder must contain the entire installable package.
2. Supply a [cartridge.xml](https://github.com/someone-in-texas/TeleOS-for-Mac/blob/main/CARTRIDGE-SPEC.md) or a [Controller.xml](https://github.com/someone-in-texas/TeleOS-for-Mac/blob/main/CONTROLLER-SPEC.md) for a personal mapping. Include a numeric package version and a working entry point or mapping. No build or setup script should be needed.
3. Include a short description, player range if applicable, controls, tested TeleOS version, network or device needs and suggested collection. Declare an optional `<minimumTeleOSVersion>2.0.0</minimumTeleOSVersion>` inside the package root if required. A newer minimum keeps the listing visible to players on older supported consoles.
4. Choose an icon and provide captioned stills in the package’s [shopListing](https://github.com/someone-in-texas/TeleOS-for-Mac/blob/main/SHOP-SPEC.md#describe-an-item-in-its-package). Tell us which illustrations are promotional rather than gameplay. You can add age guidance and requirements there too. Supply paths for existing screenshots if the package predates listings.
5. Confirm the package is free, describe permissions, include links to credits and explain how to reproduce a short play or controller test. Never include credentials, local paths, personal saves or private repository references.

A suggestion starts a review. Please leave the final catalog edit to a maintainer if you are unsure about IDs or ordering.

## Maintainer checks

- [ ] Verify the public owner, numeric IDs, exact branch history, package root, stable ID and numeric version. Reject an unexpected rename, transfer, replacement or change of origin. Verify published tags for release-based packages.
- [ ] Review the actual software and access requests at the pin. Confirm it is free with no gates. Review media provenance and credits. Confirm the publisher permits listing and on-demand previews. Keep game media upstream.
- [ ] Inspect the manifest and tree. Reject external setup, unsafe paths, links, hidden dependencies and unsupported profiles. Use a disposable TeleOS library to check installation, launch, input, suspension, resuming and saves. Exercise advertised multiplayer or test the mapping with the supported device. Check offline claims and declared minimum versions.
- [ ] Check art, captions, logs, player limits and requirements at the reviewed revision. Keep the shop order intentional. For a nested package, fallback preview paths are relative to the repository root. Each repeated placement must agree with the first.
- [ ] Update every occurrence of the pin together. Require a newer numeric package version and forward history for updates. Bump the Gallery version for changed listings, order, pins or theme. A cover-only refresh in the original repository usually needs no Gallery change.
- [ ] Run the checks below and review the diff. Check the exact pin again before merging. Future upstream pushes never approve themselves.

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
