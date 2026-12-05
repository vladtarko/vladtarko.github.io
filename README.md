# Vlad Tarko - Academic Personal Website

A clean, modern, and responsive academic personal website built with pure HTML, CSS, and JavaScript. Designed for easy deployment to GitHub Pages.

## Features

- **Fully responsive** - looks great on desktop, tablet, and mobile
- **Single-page design** - smooth scrolling navigation
- **Publication filtering** - filter by type (books, articles, chapters, reports, book reviews, popular writing)
- **Publication links and abstracts** - journal/publisher, SSRN/free-copy, and Amazon links, with abstracts folded closed by default
- **CV-driven updates** - regenerate content from `CV.md` with one Python command
- **Editable About section** - paragraphs, headings, and pill-style bullets from `about.md`
- **Editable Collaborators section** - cards generated from `collab.md`
- **Separate book pages** - Markdown-driven detail pages with optional cover images
- **Fourteen switchable themes** - dark academic, classic editor palettes, technical, minimalist, cyberpunk, and newspaper styles
- **Remembered theme preference** - the selected theme is stored in `localStorage`
- **No build tools required** - pure static HTML/CSS/JS
- **GitHub Pages ready** - deploy in minutes

## Site Sections

The navigation order is:

1. **About** - generated from `about.md`
2. **Publications** - generated from `CV.md`, with links and abstracts from `publications.json` and `my-pubs.bib`
3. **Teaching** - generated from `CV.md`
4. **Selected Talks & Presentations** - generated from the `Talks, presentations, and workshops` section of `CV.md`
5. **Awards & Fellowships** - generated from `CV.md`
6. **Collaborators** - generated from `collab.md`
7. **Curriculum Vitae** - generated from `CV.md`
8. **Book pages** - separate pages generated from `books-md/*.md`

The hero/intro section remains manually curated in `index.html`.

## Deploy to GitHub Pages

### Option 1: Direct Upload (Easiest)

1. Create a new repository on GitHub (e.g., `vladtarko.github.io` for a user site, or any name for a project site)
2. Upload all files from this `website/` folder to the repository
3. Go to **Settings > Pages** in your repository
4. Select **Deploy from a branch**
5. Choose the `main` branch and `/ (root)` folder
6. Click **Save**
7. Your site will be live at `https://yourusername.github.io`

### Option 2: Using Git

```bash
# Clone your GitHub Pages repo
git clone https://github.com/username/username.github.io.git
cd username.github.io

# Copy website files
cp -r /path/to/website/* .

# Commit and push
git add .
git commit -m "Initial website commit"
git push origin main
```

### Option 3: Custom Domain

1. Add a `CNAME` file to the repository root containing your domain:
   ```
   www.example.com
   ```
2. Configure DNS with your domain registrar (CNAME record pointing to `username.github.io`)
3. Enable HTTPS in repository Settings > Pages

## File Structure

```
website/
├── index.html          # Main page; generated sections are marked in HTML comments
├── style.css           # Base layout and shared styling
├── themes.css          # Fourteen color/typography theme definitions
├── script.js           # Interactive features (themes, filters, scroll)
├── CV.md               # CV source used to regenerate website sections
├── about.md            # About section source (paragraphs, headings, pills)
├── collab.md           # Collaborators section source
├── books-md/           # Markdown sources for book detail pages
├── books/              # Generated book detail pages
├── my-pubs.bib         # BibTeX records for Vlad Tarko's publications
├── publications.json   # Curated links and newer/missing abstracts
├── update_website.py   # CV/About/collab-to-website update CLI
├── img/                # Site images and book covers (img/books/)
├── Tarko-CV.pdf        # Optional downloadable CV (add with --copy-pdf)
├── README.md           # This file
└── .nojekyll           # Disable Jekyll processing
```

## Quick Start / Updating the Website

Keep `CV.md`, `about.md`, `collab.md`, and `books-md/` as the sources of truth. From the folder containing `website/`, run:

```bash
python3 website/update_website.py
```

Or, from inside `website/`, run:

```bash
python3 update_website.py
```

Python 3.10 or newer is sufficient. The book-page renderer uses the `markdown` package:

```bash
python3 -m pip install markdown
```

The command regenerates these sections in `index.html`:

- Publications, including links and closed `<details>` abstract elements
- Teaching
- Talks, presentations, and workshops
- Awards and fellowships
- Collaborators from `collab.md`
- Separate book pages from `books-md/*.md`
- The CV summary (education, experience, affiliations, skills, and languages)

It does **not** modify `CV.md`, `about.md`, `collab.md`, `books-md/`, or `my-pubs.bib`. Working papers are excluded from the website but remain in the CV source and PDF build.

### Useful Options

```bash
# Report whether the generated HTML is out of date without changing files.
python3 website/update_website.py --check

# Also copy the existing Tarko-CV.pdf into the website for the download buttons.
python3 website/update_website.py --copy-pdf
```

To point the updater at different source files, use:

```bash
python3 website/update_website.py \
  --cv CV.md \
  --bib my-pubs.bib \
  --about about.md \
  --collab collab.md \
  --books-md books-md \
  --books-output books \
  --metadata publications.json \
  --output index.html
```

The updater prints publication/link/abstract counts and warns about journal articles without abstracts. `--check` compares `index.html` and all generated book pages, exiting with status 1 when an update is needed, so it can also be used in automation.

### Local Preview

From inside `website/`, run:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000>.

### Verify Everything Is Current

```bash
python3 website/update_website.py --check
node --check website/script.js
```

## Customization

### Update the About Section

Edit `about.md`; the updater rebuilds the entire About section from it. Use ordinary Markdown:

- Paragraphs become text blocks.
- `##` headings become subheadings.
- Bullet lists become rounded pills, like **Fields of Specialization**.
- Images use standard Markdown: `![alt text](img/books.png)`. They scale to the column width.
- `## Sidebar` starts the sidebar. Each `###` heading after it becomes an info card.

For example:

```markdown
## Fields of Specialization

- Institutional Economics
- Political Economy

## Sidebar

### Contact

Social Science Bldg.

<you@example.edu>
```

### Update the Collaborators Section

Edit `collab.md`. The updater treats:

- an image line like `![alt text](img/collab.jpg)` as the section image
- the first non-heading paragraph as the intro
- each following paragraph as a collaborator card, split at the first comma into name and affiliation

Example:

```markdown
![Collaborators](img/collab.jpg)

I have worked or am currently working on various papers and projects with the following:

Aylon Manor, University of Pittsburgh, Center for Governance and Markets

Paul Dragos Aligica, Mercatus Center
```

### Add a Book Page

1. Put the markdown source in `books-md/`, using the naming pattern `book - <Title>.md`.
2. Add frontmatter to the file:

   ```markdown
   ---
   title: "Book Title"
   slug: book-title
   cover: "img/books/book-title.png"  # optional
   description: "Short summary"
   ---

   Book content in Markdown.
   ```

3. Add `"book_page": "books/book-title.html"` to the matching entry in `publications.json` if you want the publication list to link to it.
4. Run the updater.

The cover image is optional. If `cover` is missing, the book page simply omits the image slot instead of showing a placeholder.


### Update Publication Links and Abstracts

`publications.json` contains curated metadata keyed by publication title:

- `official` and optional `official_label`: journal or publisher URL
- `ssrn`: SSRN abstract page
- `free` and optional `free_label`: another verified open copy when no SSRN record was found
- `amazon`: Amazon book page
- `book_page`: path to a generated book detail page, used when the publication list should link to a separate Markdown-driven page
- `abstract`: abstract text, used for newer papers and entries missing from the BibTeX library

The separate `popular_writings` array contains popular-audience articles with `title`, `outlet`, `date`, `year`, `url`, and an optional `subtitle`. These entries appear under **Writings for Popular Audiences** even when the corresponding CV subsection is empty. If you later add an entry with the same title to the CV, the updater enriches it with the curated link rather than duplicating it.

For new CV entries, the updater first looks for an exact normalized-title match in `my-pubs.bib` and reuses its DOI and abstract. Curated values in `publications.json` take precedence. Add a JSON entry for any new publication that needs a link or an abstract not present in the bibliography. Title matching ignores capitalization, punctuation, Markdown emphasis, and accents.

### Update Images

All site images live in `img/`. Book covers live in `img/books/`. To add or replace an image:

1. Put the new file in `website/img/`.
2. Reference it in `about.md`, `collab.md`, or `index.html` as `img/<filename>`.
3. Run the updater if the image is used in a generated section.

To change the profile photo, replace `img/vlad.jpg` with your own photo. Keep the filename or update the `src` in `index.html`.

### Update Styling

Edit `style.css` for layout, spacing, and shared component styling. The theme selector in the navigation bar switches between fourteen themes defined in `themes.css`:

- Midnight (`midnight`, default)
- Obsidian (`obsidian`)
- Dracula (`dracula`)
- Monokai (`monokai`)
- Nord (`nord`)
- Gruvbox (`gruvbox`)
- Catppuccin (`catppuccin`)
- Terminal (`terminal`)
- Blueprint (`blueprint`)
- Paper (`paper`)
- Swiss (`swiss`)
- Cyberpunk (`cyberpunk`)
- Clippings (`clippings`)
- Bordeaux (`bordeaux`)

Theme colors are CSS custom properties on each `html[data-theme="..."]` block, with additional theme-specific rules for typography, borders, backgrounds, and photo treatments. The selected theme is saved under the `tarko-theme` key in `localStorage`. To add a theme, add an `<option>` in `index.html`, add its name to the theme lists in `index.html` and `script.js`, and add a matching block in `themes.css`.

### Editing Generated Content

Only edit content between `BEGIN GENERATED` and `END GENERATED` comments through the updater; manual changes there will be replaced. Other parts of `index.html` can be edited normally.

## Browser Support

- Chrome/Edge (latest)
- Firefox (latest)
- Safari (latest)
- Mobile browsers (iOS Safari, Chrome Mobile)

## Credits

Built from the CV content in `CV.md`, the About content in `about.md`, and the Collaborators content in `collab.md`.
