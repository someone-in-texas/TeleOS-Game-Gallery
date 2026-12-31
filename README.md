<p align="center"><img src="assets/teleos.png" width="88" alt="TeleOS"></p>

# TeleOS Game Gallery

Free games made by the TeleOS development team for [TeleOS for Mac](https://github.com/someone-in-texas/TeleOS-for-Mac) and the [TeleOS Universal development preview](https://github.com/someone-in-texas/TeleOS-Universal). Kick off a game of Fuseball, light a lantern, start a four-player race, explore a mountain with friends or sit down at a station piano.

![A ringed planet above a turquoise horizon](assets/rings.webp)

## Pick a game

| Game | Local players | Reviewed version |
| --- | --- | --- |
| [Soccer Breaker: Rebound](https://github.com/someone-in-texas/Soccer-Breaker-for-TeleOS) · Bounce through 100 rooms, chase gold on 96 Arcade cards or take the court with friends. | 1–4 | [1.2.1](https://github.com/someone-in-texas/Soccer-Breaker-for-TeleOS/tree/b32711a0c79e2f8ba0da9f530fece4af864b62ee) |
| [Lantern Isles](https://github.com/someone-in-texas/Lantern-Isles-For-TeleOS) · Visit six shores and solve 113 puzzles at your own pace. | 1 | [1.6.0](https://github.com/someone-in-texas/Lantern-Isles-For-TeleOS/tree/68fa813a1a5eae2ac7b287a1aaa670515972736a) |
| [Comet Run](https://github.com/someone-in-texas/Comet-Run-for-TeleOS/tree/91a4250f5a5adeff37ee7ddf550b48f5dfb5940d) · Bank through gold rings over seven worlds. | 1–4 | [5.0.0](https://github.com/someone-in-texas/Comet-Run-for-TeleOS/commit/91a4250f5a5adeff37ee7ddf550b48f5dfb5940d) |
| [Splitstone](https://github.com/someone-in-texas/Splitstone-for-TeleOS) · Switch between four little rocks to bring a friend home. | 1–4 | [1.3.2](https://github.com/someone-in-texas/Splitstone-for-TeleOS/tree/6dc1df74cd1961cbdb68a3301aa8f494bbec4e7c) |
| [Sustain](https://github.com/someone-in-texas/Sustain) · Make a tape while you wait for the train in Bellweather, Colorado. | 1 | [1.3.1](https://github.com/someone-in-texas/Sustain/tree/21419a238a4b88831342f596cedee27f9b76cce3) |

All five games run offline after installation. On TeleOS 3, open **Settings → Save Data** to review or back up Universal Saves before switching computers. No purchase, account, age check or verification step is required by the Gallery. Review the source and access requested by a game before you install it.

## Open the Gallery

Visit the [official TeleOS site](https://teleos.games/) for setup and controller guides.

Use TeleOS for Mac 2.1 or later, or TeleOS Universal. Choose **Discover** on Home. Look for the compass. Pressing **A** on **Add Game** with a controller also opens Discover. With a keyboard or mouse, choose **Add Game → Discover**. If you removed it, use **Manage Shops → Add Shop** in a normal window and enter this repository address.

```text
https://github.com/someone-in-texas/TeleOS-Game-Gallery
```

Choose **Featured**, **Couch multiplayer** or **Unwind**. Select a cover for the description, controls and previews. Already installed games stay on the shelf. TeleOS installs Comet Run in MyCartridges. You can play your existing copy, check for a game update or reinstall it here after removal.

The [catalog](TeleOS-Shop.xml) points to reviewed revisions in each developer’s repository. A new commit alone never replaces a playable build. The Gallery supplies descriptions, genres, screenshot order and captions. All five small covers work offline from the first visit. Each uses `mode="fallback"` so a cover from the developer’s default branch takes priority when available. An update to that cover needs no Gallery release.

Soccer Breaker, Lantern Isles, Comet Run and Splitstone load screenshots from the reviewed game revisions on demand. Sustain includes four gameplay captures in the Gallery itself. TeleOS keeps previously viewed images available offline in its local cache. Installation needs a connection to verify the source.

## Share your own games

The official Gallery currently features the TeleOS development team’s own games only. We aren’t accepting outside listings.

You can start an independent shop with a single `TeleOS-Shop.xml` file. Point it at your game, publish it in a GitHub repository and share the repository address. Players add it in **Discover → Manage Shops → Add Shop**. You can also contact another shop that welcomes submissions.

See [Create a shop](https://teleos.games/developers/shops/) for a walkthrough and the [shop specification](https://github.com/someone-in-texas/TeleOS-for-Mac/blob/main/SHOP-SPEC.md) for the format.

To report a broken listing, [open an issue](https://github.com/someone-in-texas/TeleOS-Game-Gallery/issues/new) with the game, TeleOS version and steps to reproduce the problem. Leave out personal data. The TeleOS team uses these [maintenance checks](MAINTAINERS.md).

## If a game changes repositories

Open Discover, refresh the Gallery and choose **Review New Source** on the affected game in a console that supports source moves. Gallery 1.2.8 adds a declaration for an earlier move. Comet Run moved from a folder in TeleOS for Mac to its own repository. Check both sources before accepting. You can leave the decision for later and keep playing your installed game. Changing the update source for an installed copy requires another review.

Gallery 1.2.7 and 1.2.8 have the same catalog requirements. An older console can still report a verification error if your subscription remembers Comet Run’s original location from before Gallery 1.2.2. Keep your subscription, library and saves. When a console update with source review is available, install it and refresh the Gallery again. See [declaring a move](MAINTAINERS.md#declare-a-source-move).

## About the theme

The Gallery uses the TeleOS mark, a ringed planet and aurora and **Starlane**, an original 96-second instrumental loop. The [score](tools/score.py) synthesizes its electric piano, chimes, bass, brushes, soft wood taps and shaker. See [media credits and rights](NOTICE).

The original projects retain their rights in game code and media. The included covers and Sustain captures appear with the developer’s permission. This catalog does not grant a general license to redistribute those works.
