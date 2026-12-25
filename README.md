<p align="center">
  <a href="https://sanctum.run">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/sanctum-haus/.github/main/assets/le-sanctum-banner-dark.png">
      <img alt="Sanctum. A private AI council on a Mac that you own. Built in Québec." src="https://raw.githubusercontent.com/sanctum-haus/.github/main/assets/le-sanctum-banner-light.png" width="100%">
    </picture>
  </a>
</p>

<h1 align="center">sanctum-docs</h1>

<p align="center">
  <strong>The pages of <a href="https://sanctum.run">sanctum.run</a>: how to install Sanctum, how it works, and what broke on the way.</strong>
</p>

<p align="center">
  <a href="https://github.com/sanctum-haus/sanctum-docs/actions/workflows/deploy.yml"><img alt="The state of the last publication" src="https://github.com/sanctum-haus/sanctum-docs/actions/workflows/deploy.yml/badge.svg?branch=main"></a>
  <a href="LICENSE"><img alt="Words and pictures: CC BY 4.0" src="https://img.shields.io/badge/words_and_pictures-CC_BY_4.0-blue"></a>
  <a href="LICENSE-CODE"><img alt="Code: MIT" src="https://img.shields.io/badge/code-MIT-blue"></a>
</p>

<p align="center">
  <a href="https://sanctum.run/getting-started/quick-start/">Quick start</a> ·
  <a href="https://sanctum.run/getting-started/troubleshooting/">Troubleshooting</a> ·
  <a href="https://github.com/sanctum-haus/sanctum-docs/issues/new/choose">Report a mistake</a>
</p>

[Sanctum](https://sanctum.haus) is a private AI council on a Mac that you own. This repository holds its documentation. The program is in [sanctum-cli](https://github.com/sanctum-haus/sanctum-cli).

## Found a mistake?

Each page on [sanctum.run](https://sanctum.run) ends with a link: **Edit page**. Click it, correct the text, and send the change. A page that misled you is a bug, and we want to know.

## What is here

| Folder | What it holds |
|---|---|
| `src/content/docs/getting-started/` | Install, first steps, troubleshooting |
| `src/content/docs/guides/` | How to do 1 thing |
| `src/content/docs/reference/` | Commands, settings, ports |
| `src/content/docs/architecture/` | How Sanctum works inside |
| `src/content/docs/agents/` | Who sits on the council |
| `src/content/docs/operations/` | Field notes: what broke in a real house, and the repair |
| `workers/hive-pulse/` | The small server that knows the newest version |

Many pages describe the house where Sanctum was born. It has more machines and more parts than the public download. The faults and the repairs are real. The names of people, the hours and many numbers are invented. [What is in Sanctum today](https://sanctum.haus/family-pass/) lists what you get.

## Run it on your computer

You need [Node](https://nodejs.org) 24 and [pnpm](https://pnpm.io) 10.

```sh
pnpm install
pnpm dev      # http://localhost:4321
pnpm build    # the finished site, in dist/
```

## Send a change

[CONTRIBUTING.md](CONTRIBUTING.md) is 1 page. A pull request builds the whole site and runs the checks. A merge to `main` publishes it.

A page that shows something private is a security problem: [tell us in private](SECURITY.md).

## License

The words and pictures are under [CC BY 4.0](LICENSE): use them, and name Sanctum. The code is under the [MIT License](LICENSE-CODE).

Copyright 2026 Bertrand Nepveu.
