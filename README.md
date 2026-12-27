<p align="center"><img src="assets/teleos.png" width="88" alt="TeleOS"></p>

# TeleOS Game Gallery

Free games made by the TeleOS development team for [TeleOS for Mac](https://github.com/someone-in-texas/TeleOS-for-Mac) and the [TeleOS Universal development preview](https://github.com/someone-in-texas/TeleOS-Universal). Kick off a game of Fuseball, light a lantern, start a four-player race, explore a mountain with friends or sit down at a station piano.

![A ringed planet above a turquoise horizon](assets/rings.webp)

## Pick a game

| Game | Local players | Reviewed version |
| --- | --- | --- |
| [Soccer Breaker: Rebound](https://github.com/someone-in-texas/Soccer-Breaker-for-TeleOS) · Bounce through 100 rooms, chase gold on 96 Arcade cards or take the court with friends. | 1–4 | [1.1.0](https://github.com/someone-in-texas/Soccer-Breaker-for-TeleOS/tree/a452280381d06c966d22cab56289119d7749ce2e) |
| [Lantern Isles](https://github.com/someone-in-texas/Lantern-Isles-For-TeleOS) · Visit six shores and solve 113 puzzles at your own pace. | 1 | [1.4.0](https://github.com/someone-in-texas/Lantern-Isles-For-TeleOS/tree/d4ac3f723242cdecbdf9a82c9199d0fcd1f2afa0) |
| [Comet Run](https://github.com/someone-in-texas/TeleOS-for-Mac/tree/c812098de2dd514f787e40d3b1f918a772725e88/Cartridges/CometRun) · Bank through gold rings over seven worlds. | 1–4 | [4.1.0](https://github.com/someone-in-texas/TeleOS-for-Mac/commit/c812098de2dd514f787e40d3b1f918a772725e88) |
| [Splitstone](https://github.com/someone-in-texas/Splitstone-for-TeleOS) · Switch between four little rocks to bring a friend home. | 1–4 | [1.3.0](https://github.com/someone-in-texas/Splitstone-for-TeleOS/tree/10acb3381a3f67473cc10a5c651765eace8773bf) |
| [Sustain](https://github.com/someone-in-texas/Sustain) · Make a tape while you wait for the train in Bellweather, Colorado. | 1 | [1.3.0](https://github.com/someone-in-texas/Sustain/tree/6b060f2011ce1a103cc8675ef20f6493ad11b067) |

All five games run offline after installation. On TeleOS 3, open **Settings → Save Data** to review or back up Universal Saves before switching computers. No purchase, account, age check or verification step is required by the Gallery. Review the source and access requested by a game before you install it.

## Open the Gallery

Visit the [official TeleOS site](https://teleos.games/) for setup and controller guides.

Use TeleOS for Mac 2.0 or later, or TeleOS Universal. Choose **Discover** on Home. Look for the compass. Pressing **A** on **Add Game** with a controller also opens Discover. With a keyboard or mouse, choose **Add Game → Discover**. If you removed it, use **Manage Shops → Add Shop** in a normal window and enter this repository address.

```text
https://github.com/someone-in-texas/TeleOS-Game-Gallery
```

Choose **Featured**, **Couch multiplayer** or **Unwind**. Select a cover for the description, controls and previews. Already installed games stay on the shelf. Comet Run is the same cartridge that ships with TeleOS. You can play an existing copy or install the game folder separately if your build omits it.

The [catalog](TeleOS-Shop.xml) points to reviewed revisions in each developer’s repository. A new commit alone never replaces a playable build. The Gallery supplies descriptions, genres, screenshot order and captions. All five small covers work offline from the first visit. Each uses `mode="fallback"` so a cover from the developer’s default branch takes priority when available. An update to that cover needs no Gallery release.

Soccer Breaker, Lantern Isles, Comet Run and Splitstone load screenshots from the reviewed game revisions on demand. Sustain includes four gameplay captures in the Gallery itself. TeleOS keeps previously viewed images available offline in its local cache. Installation needs a connection to verify the source.

## Share your own games

The official Gallery currently features the TeleOS development team’s own games only. We aren’t accepting outside listings.

You can start an independent shop with a single `TeleOS-Shop.xml` file. Point it at your game, publish it in a GitHub repository and share the repository address. Players add it in **Discover → Manage Shops → Add Shop**. You can also contact another shop that welcomes submissions.

See [Create a shop](https://teleos.games/developers/shops/) for a walkthrough and the [shop specification](https://github.com/someone-in-texas/TeleOS-for-Mac/blob/main/SHOP-SPEC.md) for the format.

To report a broken listing, [open an issue](https://github.com/someone-in-texas/TeleOS-Game-Gallery/issues/new) with the game, TeleOS version and steps to reproduce the problem. Leave out personal data. The TeleOS team uses these [maintenance checks](MAINTAINERS.md).

## About the theme

The Gallery uses the TeleOS mark, a ringed planet and aurora and **Starlane**, an original 96-second instrumental loop. The [score](tools/score.py) synthesizes its electric piano, chimes, bass, brushes, soft wood taps and shaker. See [media credits and rights](NOTICE).

The original projects retain their rights in game code and media. The included covers and Sustain captures appear with the developer’s permission. This catalog does not grant a general license to redistribute those works.
