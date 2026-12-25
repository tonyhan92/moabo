# moabo.me source

Run `python3 _src/build.py` (Pillow is needed for share images), then commit everything. Do not edit the generated HTML.

To add a post, copy a file in `posts/`, name it `YYYY-MM-DD-slug.json`, and set the date to the day it goes live.

- `section`: `industry` or `market` (market posts get the "not advice" line)
- `rank`: optional; the highest rank on the newest day leads the home page
- `sources`: the original articles, as name and link. Read them in full and check key numbers against a second report.
- `ko` / `en`: `tag`, `title`, `dek`, `body` (a line starting with `## ` becomes a subheading), `view` (the engineer's take, never stated as reported fact)
- `updated`: optional date when a published post is corrected
- To replace a share image after changing a title, delete its file in `img/og/` and build again.

Add a contract to the order table in `orders.json` when its value is confirmed in a report or filing. `post` is the slug of our own post about it, or empty.
