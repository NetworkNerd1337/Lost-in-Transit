# Maintaining This Wiki

How this wiki is published, and how to change it.

## The rule

The wiki is a mirror. The source of truth is `docs/wiki/` in
the repository. Never edit pages in the wiki editor on GitHub
the next push overwrites them. To change a page, edit the
file in `docs/wiki/` and open a pull request.

## How publishing works

`.github/workflows/wiki.yml` runs on every push to `main`
that touches `docs/wiki/`, and on manual dispatch. It clones
the wiki repository, copies `docs/wiki/*.md` into it
(deleting pages that no longer exist in the repo), commits,
and pushes. It needs the `permissions: contents: write`
grant at the top of the workflow. The repo's default
workflow permissions are read-only, and without the grant
the push is denied with a 403.

The wiki's git repository does not exist until the first page
is created in the Wiki tab on GitHub. If the workflow fails
because the wiki repository is missing, create any first page
in the Wiki tab and re-run the workflow.

## Adding a page

1. Create the file in `docs/wiki/`, named like the page title
   with hyphens: `My-New-Page.md`.
2. End the page with a Next link to the page that follows it
   in the reading order.
3. Update the previous page's Next link to point at the new
   page.
4. Add the page to [Contents](Contents) and, if it is a lab,
   to the lab table on [Home](Home).
5. Run the tests: `tests/test_docs.py` checks that the Next
   chain is closed (every page reachable from Home, every
   Next target exists) and that every link resolves.

## The sidebar and footer

`_Sidebar.md` is the navigation shown on every page, and
`_Footer.md` is the line at the bottom of every page. Neither one
has a Next link, and neither is part of the Next chain. When you
add a page, add it to the sidebar too.

## The Next chain

Every page ends with a `Next:` link, and the chain is closed:
the last page, this one, links back to [Home](Home). The
order is:

Home → Lab 00 → Lab 01 → Lab 02 → Lab 03 → Lab 04 → Lab 05 →
Lab 06 → Capstone → The Pipeline → The Topology →
Troubleshooting → FAQ → Glossary → Contributing → Roadmap →
Reading Order → Contents → Maintaining This Wiki → Home.

Next: [Home](Home)
