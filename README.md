# The Vending Business website (local, not published)

This folder is the full site for thevendingbusiness.com, ready to move into Ryan's GitHub repo. Nothing has been published or deployed. Don't connect a domain or go live until Ryan says so.

## What's in here

- `content/articles/`: one Markdown file per video. These are the "From the route" articles, written from the episode scripts.
- `content/guides/`: researched guides (`.yaml`) and operator questions (`.md`), written by the guide workers. Every `content/guides/_index*.yaml` is read and merged.
- `content/pages/`: Start Here (`start-here.md`), About, Affiliate disclosure.
- `content/site.yaml`: nav, sections, tools, homepage "latest" list, and the `prelaunch` switch.
- `content/tools/`: tool page copy. Downloadable workbooks and checklists live in `assets/downloads/`. Files in `content/tools/_proposed/` are drafts for the integrator and are not turned into pages. `ready: false` in `site.yaml` until Ryan approves a tool; the local build still renders the real content and downloads.
- `templates/` and `partials/`: the HTML layout. Header, footer and workbook form are shared.
- `assets/`: CSS, fonts, logos, icons, images, `downloads/`.
- `build.py`: turns all of the above into the finished site in `public/`.
- `checks/`: `check_links.py` (broken internal links) and `check_privacy.py` (do-not-publish terms).

## Preview on your computer

    pip install -r requirements.txt     # once
    python3 build.py
    python3 -m http.server --directory public 8000

Open http://127.0.0.1:8000. Press Ctrl+C to stop.

To see drafts too, run `python3 build.py --drafts`, then preview the `preview-drafts` folder instead of `public`. Drafts get a big "Draft. Not published." note. Never upload `preview-drafts/`.

## Add a video article

1. Copy any file in `content/articles/` and rename it, for example `25-my-new-video.md`.
2. Edit the front matter at the top (between the `---` lines):
   - `title`, `slug` (the web address, lowercase-with-hyphens), `section` (`starting`, `operating`, `managing`, `equipment`, `atms` or `buying-a-route`), `module` (the Videos page group: `A`, `B`, `C`, `D` or `Later`), `episode`, `order` (its position in lists), `tag`.
   - `youtube_id`: leave it `""` until the video is live, then paste just the ID (the part after `v=`). The "Video coming soon" box turns into the player.
   - `thumb`: an image in `assets/img/`, or leave it out and the site draws a placeholder from `thumb_text` (two short lines).
   - `summary`, `takeaway`, `different` (the "What's different today" points), `checklist` ("What you can do right now"), `related_tools`, and optionally `faq` (`q:`/`a:` pairs, which also add FAQ search data).
   - `draft: true` keeps it off the real site. Add a `draft_reason`.
3. Write the article under the front matter. `## Heading` makes a numbered section. Put `[[takeaway]]`, `[[faq]]`, `[[different]]` and `[[checklist]]` on their own lines where those boxes should go.
4. Links: `[text](article:slug)`, `[text](guide:slug)`, `[text](tool:slug)`, `[text](section:managing)`, `[text](page:start-here)`. A link to a draft shows as plain text until the draft is published. Store names that may become affiliate links later: `[Costco](affiliate:costco)`. These stay placeholders (`data-affiliate="TODO"`) and add a disclosure line.
5. Run `python3 build.py`, then `python3 checks/check_links.py` and `python3 checks/check_privacy.py`.

## Guides

The build picks up every guide file in `content/guides/` (folders or files starting with `_` are skipped). Two formats are supported:

- `.yaml` with `intro` and `blocks` (`section`, `table`, `takeaway`, `checklist`, `list`, `callout`), plus `sources` (numbered `[1]` citations link to them), `safety_note`, `disclaimer`, `affiliate_links`, `related_guides` and `related_tools`.
- `.md` with front matter. A `## Sources` heading in the body becomes the Sources section. A `faq:` list in the front matter is rendered as the FAQ (and replaces any `## FAQ` written in the body).

Every guide is at `/guides/<slug>/`. The `category` field decides where it's listed: `Operator questions` goes to the **Common questions** page (`/common-questions/`, linked from the footer, the topic chips and the Guides page). Other categories are grouped in the guide library on `/guides/`. The `section` field (or a category matching a section, or `guide_category_sections` in `site.yaml`) also lists a guide on that section's page.

## Is `public/` committed?

No. `public/` is in `.gitignore`. Netlify runs `python3 build.py` on every deploy (see `netlify.toml`), so the built site can never go stale. If you ever host somewhere that can't run Python, delete the `public/` line from `.gitignore`, build, and commit it.

## Launch checklist

1. In `content/site.yaml`, set `prelaunch: false`. That removes the banner and the `noindex` tag, and makes `robots.txt` allow crawlers and point at `sitemap.xml`. While it's `true`, search engines are told to stay out.
2. Replace or remove the placeholder tool pages and About copy (marked *).
3. Choose an email provider and wire up the workbook form (it collects nothing today).
4. Add YouTube IDs as videos go live.
5. Affiliate links: swap the `data-affiliate="TODO"` placeholders once accounts exist.

## Rules this site follows

- Homepage proof is "17 years" only. Never machine or ATM counts.
- Never name a local business, location or customer, or anything that shows where Ryan operates. Multi-state chains (Costco, Sam's Club, BJ's) and manufacturers are fine. Full list: `upcoming-video-content/README.md`. Run `checks/check_privacy.py`.
- No route listings and no "buy" or "route" branding. "Buying a route" is guidance only.
- Never promise there will be no sponsors or products. The promise is only: no course, the lessons are free.
- The AI section is parked.
