# Help with the documentation

Thank you. A page that misled you is a bug, and we want to know.

## Found a mistake?

1. Open the page on [sanctum.run](https://sanctum.run), and click **Edit page** at the end.
2. Correct the text. GitHub makes your own copy for you.
3. Send the pull request, and say what was wrong.

No time to write? [Open an issue](https://github.com/sanctum-haus/sanctum-docs/issues/new/choose) with the address of the page.

## See your change before you send it

You need [Node](https://nodejs.org) 24 and [pnpm](https://pnpm.io) 10.

```sh
pnpm install
pnpm dev      # http://localhost:4321
```

## The checks

GitHub runs them for each pull request. You can run them first:

```sh
python3 scripts/contrib-check.py PAGE.mdx   # correct, and nothing private?
python3 scripts/story-check.py PAGE.mdx     # good to read?
pnpm build                                  # does the whole site build?
```

## 3 rules for each page

- **Nothing private.** No real address, name, phone number or key. The [editorial standard](EDITORIAL.md#the-no-leak-rule) has a list of stand-ins.
- **Only what is true.** Try the command before you write it down.
- **Plain words.** Short sentences, and a joke where it fits.

## A new page

Write an issue first, so that nobody works for nothing. A new page follows the complete [editorial standard](EDITORIAL.md). You do not have to make the picture. We do that.

## Something private on a page?

That is a security problem. Do not open an issue. [SECURITY.md](SECURITY.md) says how to tell us.

## License of your change

Your words and pictures are published under [CC BY 4.0](LICENSE), your code under the [MIT License](LICENSE-CODE). You keep your copyright.
