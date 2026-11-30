# Maintain the docs site

Edit the Markdown in this checkout. The site home is `index.md`. Use [Learn](learn.md) for concepts, Guides for tasks, and Reference for public contracts. Put each fact in one home and link to it from the other pages. `zensical.toml` defines the navigation.

Edit the bundled [Studio skill](../skills/3d-agent-studio/SKILL.md), [operations reference](../skills/3d-agent-studio/references/operations.md), and [scene kit reference](../skills/3d-agent-studio/references/kit.md) at their original paths. The build divides those Markdown sources into shorter Pages sections and routes entry links to their rendered pages.

## Update the example library

The [example library](example-library.md) comes from the shipped example index. After changing a scene's metadata, run the index builder and include its poster, clip, script, metadata, and review record.

```sh
uv run --locked python tools/build_example_index.py
```

For the [acceptance case studies](examples.md), use the briefs, boards, and clips packaged by the [acceptance runner](../acceptance/README.md#reproduce-a-scenario).

## Preview a change

From the repository root, run the documentation build.

```sh
uv run --python 3.12 tools/docs_site.py build
```

The build checks Python snippets and calls against the current scene kit, parses shell and configuration examples, verifies public reference coverage and signatures, and checks links in both Markdown and the built HTML. Reference entries link back to Learn. For a new example, use a language tag on the fenced block. Use `output` or `pseudocode` to mark illustrative text instead of runnable code.

For a live preview, start the site and open the [local project URL](http://127.0.0.1:8000/3d-agent-studio/).

```sh
uv run --python 3.12 tools/docs_site.py serve
```

Restart the preview after editing source files to restage them. On desktop and mobile, check the changed pages, including code blocks, board captions, and clip links.

## Preserve published links

The build checks every rendered page and article anchor against `docs/site-urls.txt`. Keep the previous URL working when moving a page. Retain an anchor with an explicit HTML alias on a renamed heading, or use a jump link from the old page when splitting a reference. CI also checks the inventory from the previous revision.

After adding pages or anchors, update the inventory and include it with the docs change.

```sh
uv run --python 3.12 tools/docs_site.py build --update-urls
```

## Publish to GitHub Pages

The documentation workflow publishes the [Studio site](https://nicolas-found42.github.io/3d-agent-studio/) from `main`. To set up Pages for a fork, update `site_url`, `repo_url`, and `repo_name` in `zensical.toml`. In **Settings → Pages** choose **GitHub Actions**. Run the **Documentation** workflow from `main`. After it succeeds, open the Pages URL and check the home page, a deep link, and a gallery clip. [GitHub Pages publishing](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages)
