# Open Disruption Scripts Documentation

This directory contains automation scripts for creating and managing weekly AI news link collections for Open Disruption, including **Google Analytics tracking**, **HTML generation**, and **smart metadata extraction**.

## 🚀 Quick Start

### One weekly command (recommended)

Copy your Google Keep note (section tags + URLs only — **do not** put `<<ALSO>>` in Keep),
then from the repo root:

```bash
python scripts/week.py
```

That one command:

1. Writes `RAW_LINKS/YYYY-MM-DD` from the clipboard
2. Drafts the news-hour rundown (`brief_week.py --verbose`, so fetch/brief progress prints)
3. Picks 70–90 live SHOW links when the pile is larger, keeps smaller piles all SHOW, sorts within each section, backups `.full` / `.show` (`order_week.py`)
4. Builds `weekly-links/YYYY-MM-DD-presenter.json` for Presenter View (`build_presenter.py`)
5. Builds the weekly page and HTML (`raw_links_to_weekly` + hybrid `--smart-only`)
6. Opens Chrome for SHOW links only (`--until-also --delay 3 8`)

`<<ALSO>>` is written into RAW_LINKS by the order step. Keep stays the full unsorted pile.

```bash
python scripts/week.py --date 2026-11-05   # override date
python scripts/week.py --no-chrome        # site files only
python scripts/week.py --dry-run          # preview counts, paths, and steps
python scripts/week.py --force            # overwrite existing RAW_LINKS file
python scripts/week.py --input RAW_LINKS/2026-11-05   # skip clipboard; rerun pipeline
python scripts/week.py --review           # pause after sort to skim order.md
python scripts/week.py --refresh-order    # re-triage even if <<ALSO>> already exists
python scripts/week.py --heuristic        # offline brief + order (no LLM)
python scripts/week.py --presenter        # also open Presenter View after the pipeline
```

Add the YouTube URL in the generated `weekly-links/YYYY-MM-DD-links.md` when you have it
(`week.py` reminds you if the placeholder is still there). Then review and commit.

> **📹 Reminder**: Upload your video to YouTube when you can and put the URL in the weekly file.
> The pipeline still runs with the placeholder; existing weekly files keep a real YouTube link
> when you re-run convert.

The older multi-step recipes (copy into a RAW_LINKS file by hand, then run each script)
are preserved in [`ARCHIVE.md`](ARCHIVE.md). The individual scripts below still work for
one-off steps.

### ⚡ Fast One-Command Solutions (formatting only)

```bash
# Smart processing for most recent file
python scripts/hybrid_workflow.py --latest

# Process all files with smart extraction
python scripts/hybrid_workflow.py --all

# Easy wrapper (same as above)
python scripts/smart_workflow.py --latest
```



### 🔧 Advanced Options

```bash
# Smart extraction for ALL URLs (slower but most informative)
python scripts/hybrid_workflow.py --input weekly-links/2025-01-29-links.md --smart-only

# Fast formatting only (no metadata extraction)
python scripts/hybrid_workflow.py --input weekly-links/2025-01-29-links.md --fast-only

# Original workflow (backward compatible)
python scripts/workflow.py --input weekly-links/2025-01-29-links.md
```



## Available Scripts



### 🧠 Smart Processing (New!)


| Script                      | Purpose                                                             | When to Use                        |
| --------------------------- | ------------------------------------------------------------------- | ---------------------------------- |
| `hybrid_workflow.py`        | **Smart hybrid processing** - metadata extraction + fast formatting | **Recommended for best results**   |
| `smart_workflow.py`         | Easy wrapper for hybrid workflow                                    | Quick access to smart processing   |
| `smart_url_formatter.py`    | Smart metadata extraction for individual URLs                       | Testing or specific URL processing |
| `enhanced_url_formatter.py` | Full metadata extraction (slower but comprehensive)                 | When you need maximum information  |




### 📋 RAW_LINKS Workflow (Office Hours)


| Script                    | Purpose                                                                                          | When to Use                                        |
| ------------------------- | ------------------------------------------------------------------------------------------------ | -------------------------------------------------- |
| `week.py`                 | **One weekly command** — clipboard → brief → SHOW/ALSO sort → presenter.json → weekly page → Chrome | **Recommended weekly ritual**                   |
| `brief_week.py`           | Fetch links and draft rundown / headlines                                                        | Called by `week.py`; use alone to refresh scripts  |
| `order_week.py`           | Backup `.full`, 70–90 SHOW cut for large piles, within-section sort, rewrite RAW_LINKS + rundown, write `order.md` | Called by `week.py` after the rundown exists       |
| `build_presenter.py`      | Build `weekly-links/YYYY-MM-DD-presenter.json` for the Presenter extension                       | Called by `week.py`; re-run after rundown edits    |
| `open_links_in_chrome.py` | Open RAW_LINKS URLs in Chrome; `--until-also` opens SHOW only                                    | Before office hours — open links for presentation  |
| `raw_links_to_weekly.py`  | Convert RAW_LINKS to weekly-links markdown format                                                | After compiling links — feed into website pipeline |


### Office Hours Presenter View

Teleprompter companion for the SHOW Chrome window. Speaking copy comes from the rundown
(including templated section + Thank You intros). The Chrome extension itself is **private**
and lives in a separate repo: [untwist/office-hours-presenter](https://github.com/untwist/office-hours-presenter)
(not shipped in this public site repo).

**One-time install**

1. Clone the private extension repo somewhere outside this project, e.g.:

```bash
cd ~/Documents/AI\ DEVELOPMENT
git clone git@github.com:untwist/office-hours-presenter.git
```

2. Chrome → `chrome://extensions` → enable **Developer mode**
3. **Load unpacked** → select the cloned `office-hours-presenter/` folder
4. Copy the extension **ID** into a gitignored file at this repo root:

```bash
echo 'YOUR_EXTENSION_ID' > .presenter-extension-id
```

**Show day**

1. Run `python scripts/week.py` (writes `*-presenter.json` and opens SHOW tabs)
2. Click the extension icon (or `week.py --presenter`) to open **Presenter**
3. **Load file…** → `weekly-links/YYYY-MM-DD-presenter.json` (grant write access so Save works)
4. **Capture Show** — binds the deck to tab IDs in the audience Chrome window
5. Share only the Show window in Zoom; keep Presenter on a side display
6. Drive with Previous / Next / jump dropdown, or Cmd+Option+arrows in Chrome (Presenter follows)
7. Edit speaking copy or drag-reorder the deck → **Save** writes back to `presenter.json`

Rabbit-hole tabs opened mid-show are ignored by Prev/Next. Missing deck tabs reopen their URL as a failsafe.




### ⚡ Original Scripts


| Script                     | Purpose                                                 | When to Use             |
| -------------------------- | ------------------------------------------------------- | ----------------------- |
| `weekly_links.py`          | Creates template structure                              | Starting a new week     |
| `format_urls.py`           | Formats raw URLs into professional links                | After pasting URLs      |
| `markdown_to_html.py`      | Converts markdown to HTML with Google Analytics         | Generate HTML versions  |
| `format_urls_with_html.py` | Formats URLs AND generates HTML with GA                 | One-step solution       |
| `workflow.py`              | **Complete automation** - formats URLs + generates HTML | **Backward compatible** |




## 🧠 Smart Metadata Extraction

The new hybrid workflow includes intelligent metadata extraction that dramatically improves link titles:

### ✨ What It Does

- **Extracts real page titles** from research papers, news articles, and AI company blogs
- **Uses smart categorization** to determine which URLs benefit from metadata extraction
- **Respects rate limits** and terms of service
- **Falls back gracefully** to original formatting when extraction fails



### 🎯 Smart vs Fast Processing


| URL Type                                         | Processing Method | Example Result                                                                     |
| ------------------------------------------------ | ----------------- | ---------------------------------------------------------------------------------- |
| **Research Papers** (arXiv, academic sites)      | Smart extraction  | `"[2509.25140] ReasoningBank: Scaling Agent Self-Evolving with Reasoning Memory"`  |
| **AI Company Blogs** (OpenAI, Anthropic, Google) | Smart extraction  | `"Netflix goes 'all in' on generative AI as entertainment industry remains divided |
| **News Articles** (TechCrunch, Wired, etc.)      | Smart extraction  | `"State of Generative Media Survey Report 2025                                     |
| **Social Media** (Twitter/X, YouTube)            | Fast formatting   | `"karpathy — AI Industry Insight"`                                                 |
| **Video Platforms**                              | Fast formatting   | `"YouTube: AI Video Content"`                                                      |




### 🔧 Processing Modes

```bash
# Hybrid approach (recommended) - smart for beneficial URLs, fast for others
python scripts/hybrid_workflow.py --input weekly-links/2025-01-29-links.md

# Smart-only mode - metadata extraction for ALL URLs (slower)
python scripts/hybrid_workflow.py --input weekly-links/2025-01-29-links.md --smart-only

# Fast-only mode - original formatting only (fastest)
python scripts/hybrid_workflow.py --input weekly-links/2025-01-29-links.md --fast-only
```



### 🛡️ Safe Domains (80+ domains)

The system intelligently extracts metadata from safe, beneficial domains:

- **Academic**: arXiv, NeurIPS, ICML, universities, research institutions
- **AI Companies**: OpenAI, Anthropic, Google DeepMind, Hugging Face, Stability AI
- **Tech Platforms**: GitHub, GitLab, Stack Overflow, Medium, Substack
- **News & Media**: TechCrunch, The Verge, Wired, Reuters, Bloomberg



### ⚠️ Avoided Domains

- **Social Media**: Twitter/X, YouTube, LinkedIn, Facebook, Instagram
- **Video Platforms**: YouTube, TikTok, Vimeo
- **Other**: Reddit, Discord, Slack



## 📋 RAW_LINKS Workflow (Office Hours)

If you compile links in `RAW_LINKS/YYYY-MM-DD` during the week, use these scripts to open them in Chrome for your office hours and feed them into the website pipeline.

### RAW_LINKS Format

- **Category tags** (preferred): `<HEADLINES>`, `<GRAPHICS>`, `<PROMPT SHARE>`, `<LLMs>`, `<AGENTS>`, `<CODING>`, `<OTHER>`, `<LABOR>` (closing tags like `</HEADLINES>` optional but supported)
- **Category headers** (legacy): `HEADLINES:`, `GRAPHICS:`, `LLMs:`, `AGENTS:`, `CODING:`, `OTHER:`, `LABOR:`
- **Direct URLs**: `https://x.com/...`, `https://arxiv.org/...`, etc.
- **Search topics** (in double quotes): `"Qwen3 max thinking"` — opens as Google search
- **`<<ALSO>>`**: do **not** type this in Google Keep. `order_week.py` (via `week.py`) inserts it after triage so SHOW links sit above the marker and ALSO links below. A large pile keeps 70–90 live SHOW links; a pile of 90 or fewer stays all SHOW. Chrome with `--until-also` opens only SHOW.

### Section slides (`SLIDES/`)

Before each non-empty section, `open_links_in_chrome.py` opens a matching PNG from local `SLIDES/` as a Chrome tab (`file://`). Matching is case-insensitive: the filename (without `.png`) must start with the tag name, ignoring spaces and punctuation — e.g. `<LLMs>` → `LLMs and Models.png`, `<OTHER>` → `Other Stuff.png`. Drop a new PNG named after a tag (e.g. `Claw.png` for `<CLAW>`) to cover that section. A full open (no `--category`) finishes with `Thank You.png` as the last tab. `--no-slides` and a category filter skip that closer. `SLIDES/` is gitignored and stays on this machine only.



### Open All Links in Chrome

```bash
# Open all URLs and search terms in separate Chrome tabs (with section slides)
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29

# Open only HEADLINES category (slide + that section's links)
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --category HEADLINES

# Preview without opening
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --dry-run

# Open links only (skip section title slides)
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --no-slides

# Also save HTML launcher (fallback if popup blockers block script)
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --output-html

# Random delay 3-8 sec (reduces X blocking risk; default is fixed 5 sec)
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --delay 3 8
```



### Feed RAW_LINKS into Website Pipeline

**Recommended:** copy the Keep note (sections + URLs; no `<<ALSO>>`), then run one command:

```bash
python scripts/week.py --date 2026-01-29
```

That briefs, triages SHOW/ALSO, sorts, builds the page, and opens Chrome. Prefer
`python scripts/week.py --input RAW_LINKS/2026-01-29` when RAW_LINKS is already saved
so the clipboard cannot overwrite a sorted file.

**Manual steps** (still valid; see also [`ARCHIVE.md`](ARCHIVE.md)):

```bash
# 1. Brief + order (or let week.py do both)
python scripts/brief_week.py --input RAW_LINKS/2026-01-29
python scripts/order_week.py --input RAW_LINKS/2026-01-29

# 2. Convert RAW_LINKS to weekly-links markdown (URLs only; search terms excluded)
python scripts/raw_links_to_weekly.py --input RAW_LINKS/2026-01-29

# 3. Add YouTube URL to the generated file (edit weekly-links/2026-01-29-links.md)

# 4. Run hybrid workflow to format URLs and generate HTML
python scripts/hybrid_workflow.py --input weekly-links/2026-01-29-links.md --smart-only

# 5. Review and commit
git add . && git commit -m "Add weekly links for January 29" && git push
```



### Notes

- **Search terms** (in double quotes) are opened as Google searches in Chrome but excluded from the website output. Topics to research are printed when running `raw_links_to_weekly.py`.
- **Section slides** are Chrome-only presentation tabs from local `SLIDES/`; they are never written into weekly-links.
- **Date inference**: If `--date` is omitted, the date is inferred from the filename (e.g. `RAW_LINKS/2026-01-29` → `2026-01-29`).
- **Link order**: After `order_week.py`, RAW_LINKS is the source of truth (SHOW above `<<ALSO>>`, ALSO below, story order within each section). The hybrid workflow preserves that URL order. Re-run with `week.py --input … --refresh-order` to reshuffle; without `--refresh-order`, an existing triage is left alone.



## 🎯 Google Analytics Integration

All HTML files automatically include Google Analytics tracking (ID: `G-W5RHK6N572`):

- **Page views** on individual weekly link pages
- **User behavior** and engagement metrics
- **Traffic sources** to your content
- **Real-time visitor data**



### HTML Generation Options

**Option 1: Complete Workflow (Recommended)**

```bash
python scripts/workflow.py --latest  # Process most recent file
python scripts/workflow.py --all      # Process all files
```

**Option 2: Step by Step**

```bash
# 1. Format URLs in markdown
python format_urls.py --input-file weekly-links/2025-01-29-links.md

# 2. Generate HTML with Google Analytics
python scripts/markdown_to_html.py --input weekly-links/2025-01-29-links.md
```

**Option 3: Combined Script**

```bash
# Format URLs AND generate HTML in one command
python scripts/format_urls_with_html.py --input-file weekly-links/2025-01-29-links.md --generate-html
```



## 📁 Files Created

When you run the conversion, you'll get:

1. **Original markdown file** (unchanged)
2. **HTML file** with the same name but `.html` extension
3. **Google Analytics tracking** automatically included

Example:

- `weekly-links/2025-10-16-links.md` → `weekly-links/2025-10-16-links.html`



## 🎨 HTML Features

The HTML files include:

- **Google Analytics tracking** automatically included
- **Responsive design** that matches your main site
- **Navigation** back to main site
- **Mobile-friendly** styling
- **Professional typography** and layout
- **Clean, readable typography**
- **Archive navigation**



## 📚 Usage Examples



### 🧠 Smart Hybrid Workflow Examples

```bash
# Process most recent file with smart extraction
python scripts/hybrid_workflow.py --latest

# Process specific file with hybrid approach
python scripts/hybrid_workflow.py --input weekly-links/2025-10-23-links.md

# Process all files with smart extraction
python scripts/hybrid_workflow.py --all

# Smart extraction for ALL URLs (slower but most informative)
python scripts/hybrid_workflow.py --input weekly-links/2025-10-23-links.md --smart-only

# Fast formatting only (no metadata extraction)
python scripts/hybrid_workflow.py --input weekly-links/2025-10-23-links.md --fast-only

# Dry run to see what would be processed
python scripts/hybrid_workflow.py --input weekly-links/2025-10-23-links.md --dry-run
```



### 🔧 Individual Tool Examples

```bash
# Test smart formatter on specific URLs
python scripts/smart_url_formatter.py --urls "https://arxiv.org/abs/2509.25140 https://openai.com/index/introducing-chatgpt-atlas/"

# Test enhanced formatter (full metadata extraction)
python scripts/enhanced_url_formatter.py --urls "https://techcrunch.com/2025/10/21/netflix-goes-all-in-on-generative-ai/"

# Easy wrapper for hybrid workflow
python scripts/smart_workflow.py --latest
python scripts/smart_workflow.py --all
```



### ⚡ Original Workflow Examples

```bash
# Original workflow (backward compatible)
python scripts/workflow.py --input weekly-links/2025-10-23-links.md
python scripts/workflow.py --latest
python scripts/workflow.py --all

# Individual components
python scripts/format_urls.py --input-file weekly-links/2025-10-23-links.md
python scripts/markdown_to_html.py --input weekly-links/2025-10-23-links.md
```



## Script Details



### open_links_in_chrome.py

Opens RAW_LINKS URLs in Google Chrome. Search terms (in double quotes) open as Google searches. Before each non-empty section, opens a matching local PNG from `SLIDES/` as a title-card tab. A full open ends with `SLIDES/Thank You.png`.

**Basic Usage:**

```bash
# Open all links in Chrome (with section slides)
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29

# Open only HEADLINES category
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --category HEADLINES

# Preview without opening
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --dry-run

# Skip section title slides
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --no-slides

# Save HTML launcher
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --output-html

# Random delay 3-8 sec between tabs (reduces blocking risk on X)
python scripts/open_links_in_chrome.py RAW_LINKS/2026-01-29 --delay 3 8
```

**All Options:**


| Option          | Description                                                                                                       | Example                    |
| --------------- | ----------------------------------------------------------------------------------------------------------------- | -------------------------- |
| `input`         | Path to RAW_LINKS file                                                                                            | `RAW_LINKS/2026-01-29`     |
| `--category`    | Only open links from this category                                                                                | `--category HEADLINES`     |
| `--dry-run`     | Preview without opening                                                                                           | `--dry-run`                |
| `--no-slides`   | Skip section title slides from `SLIDES/`                                                                          | `--no-slides`              |
| `--output-html` | Save HTML launcher with Open All button                                                                           | `--output-html`            |
| `--delay`       | Seconds between tabs: one value (fixed) or two values MIN MAX (random range; reduces X blocking risk). Default: 5 | `--delay 5`, `--delay 3 8` |




### raw_links_to_weekly.py

Converts RAW_LINKS format to weekly-links markdown. URLs only (search terms excluded). Run `hybrid_workflow.py` afterward.

**Basic Usage:**

```bash
# Convert RAW_LINKS to weekly-links (date inferred from filename)
python scripts/raw_links_to_weekly.py --input RAW_LINKS/2026-01-29

# Specify date explicitly
python scripts/raw_links_to_weekly.py --input RAW_LINKS/2026-01-29 --date 2026-01-29

# Preview without writing
python scripts/raw_links_to_weekly.py --input RAW_LINKS/2026-01-29 --dry-run
```

**All Options:**


| Option      | Description                                          | Example                        |
| ----------- | ---------------------------------------------------- | ------------------------------ |
| `--input`   | Path to RAW_LINKS file                               | `--input RAW_LINKS/2026-01-29` |
| `--date`    | Date in YYYY-MM-DD (default: inferred from filename) | `--date 2026-01-29`            |
| `--dry-run` | Preview output without writing                       | `--dry-run`                    |




### weekly_links.py

Creates weekly AI news link collections and updates the archive index.

**Basic Usage:**

```bash
# Create for today
python weekly_links.py

# Create for specific date
python weekly_links.py --date 2025-01-29

# Add YouTube video
python weekly_links.py --date 2025-01-29 --video-url "https://youtube.com/watch?v=abc123" --youtube-text "This Week's Office Hours"
```

**All Options:**


| Option           | Description                            | Default             | Example                                           |
| ---------------- | -------------------------------------- | ------------------- | ------------------------------------------------- |
| `--date`         | Date in YYYY-MM-DD format              | Today's date        | `--date 2025-01-29`                               |
| `--youtube-text` | Link text for YouTube video            | `YouTube Link Here` | `--youtube-text "Watch This Week's Office Hours"` |
| `--force`        | Overwrite existing file                | False               | `--force`                                         |
| `--dry-run`      | Preview changes without creating files | False               | `--dry-run`                                       |




### format_urls.py

Automatically formats raw URLs into organized, professional markdown links with descriptive titles using curated patterns. **No web scraping** - fast and reliable.

**Basic Usage:**

```bash
# Format URLs in a file
python format_urls.py --input-file weekly-links/2025-01-29-links.md

# Format URLs from command line
python format_urls.py --urls "https://www.stateof.ai/ https://x.com/openai/status/123"

# Preview before formatting
python format_urls.py --input-file weekly-links/2025-01-29-links.md --dry-run
```

**All Options:**


| Option          | Description                                  | Example                                                            |
| --------------- | -------------------------------------------- | ------------------------------------------------------------------ |
| `--input-file`  | File containing raw URLs to format           | `--input-file weekly-links/2025-01-29-links.md`                    |
| `--urls`        | Raw URLs as space-separated string           | `--urls "https://example.com https://twitter.com/user/status/123"` |
| `--output-file` | Output file path (default: overwrites input) | `--output-file formatted-links.md`                                 |
| `--dry-run`     | Preview without writing files                | `--dry-run`                                                        |




### markdown_to_html.py

Converts markdown files to HTML with Google Analytics tracking and responsive styling.

**Basic Usage:**

```bash
# Convert single file
python scripts/markdown_to_html.py --input weekly-links/2025-01-29-links.md

# Convert all markdown files
python scripts/markdown_to_html.py --all

# Custom Google Analytics ID
python scripts/markdown_to_html.py --input weekly-links/2025-01-29-links.md --ga-id G-XXXXXXXXXX
```



### format_urls_with_html.py

Enhanced version of `format_urls.py` that also generates HTML with Google Analytics.

**Basic Usage:**

```bash
# Format URLs AND generate HTML with Google Analytics
python scripts/format_urls_with_html.py --input-file weekly-links/2025-01-29-links.md --generate-html

# Preview before making changes
python scripts/format_urls_with_html.py --input-file weekly-links/2025-01-29-links.md --generate-html --dry-run
```



### [workflow.py](http://workflow.py)

**Complete automation script** - the recommended way to process your weekly links.

**Basic Usage:**

```bash
# Process most recent file (recommended)
python scripts/workflow.py --latest

# Process all files at once
python scripts/workflow.py --all

# Process specific file
python scripts/workflow.py --input weekly-links/2025-01-29-links.md

# Preview without making changes
python scripts/workflow.py --latest --dry-run
```



## Smart URL Formatting

The `format_urls.py` script automatically recognizes and formats:

- **Twitter/X threads** → "Username — AI Discussion"
- **arXiv papers** → "arXiv: Research Paper 2510.04871"
- **GitHub repos** → "GitHub: username/repo"
- **YouTube videos** → "YouTube Video"
- **AI tools** → "ToolName: Description"
- **Research papers** → "Institution: Paper Title"
- **News articles** → "Source: Article Title"



### Curated Patterns

The script uses carefully curated patterns for consistent, high-quality titles:

- **State of AI** → "State of AI 2025 Report"
- **Anthropic** → "Anthropic: Equipping Agents for the Real World with Agent Skills"
- **Google/DeepMind** → "Google DeepMind: CodeMender AI Agent for Code Security"
- **Brookings** → "Brookings: New Data Show No AI Jobs Apocalypse (For Now)"
- **And many more...**



## Generated Files



### Weekly Files

- **Markdown**: `weekly-links/YYYY-MM-DD-links.md`
- **HTML**: `weekly-links/YYYY-MM-DD-links.html` (with Google Analytics)
- **Example**: `weekly-links/2025-01-29-links.md` + `weekly-links/2025-01-29-links.html`
- **Content**: Curated AI news, research papers, tools, and threads



### Archive Index

- **Location**: `weekly-links/index.md` and `weekly-links/index.html` (both auto-generated)
- **Content**: Automatically updated list of all weekly collections
- **Features**: Sorted by date (newest first)



## 🔧 Your New Workflow



### Option 1: Simple (Recommended)

1. Paste your URLs into a markdown file
2. Run: `python scripts/workflow.py --latest`
3. Both markdown and HTML versions are ready!



### Option 2: Step by Step

1. Format URLs: `python scripts/format_urls.py --input-file weekly-links/2025-10-16-links.md`
2. Generate HTML: `python scripts/markdown_to_html.py --input weekly-links/2025-10-16-links.md`



### Option 3: Combined Script

1. Format URLs AND generate HTML: `python scripts/format_urls_with_html.py --input-file weekly-links/2025-10-16-links.md --generate-html`



## Complete Workflow Examples



### Scenario 1: Starting Fresh (New Week) - With Google Analytics

```bash
# 1. Generate template
python weekly_links.py --date 2025-01-29 --video-url "https://youtube.com/watch?v=abc123" --youtube-text "January 29 Office Hours"

# 2. Edit the file and paste your raw URLs in the "Links from Office Hours" section
# (Open weekly-links/2025-01-29-links.md and paste URLs)

# 3. Format URLs AND generate HTML with Google Analytics (one command!)
python scripts/workflow.py --input weekly-links/2025-01-29-links.md

# 4. Review and commit (both .md and .html files)
git add . && git commit -m "Add weekly links with GA tracking for January 29" && git push
```



### Scenario 2: You Already Have Raw URLs - With Google Analytics

```bash
# Format URLs AND generate HTML with Google Analytics
python scripts/workflow.py --input weekly-links/2025-01-29-links.md

# Or use the combined script
python scripts/format_urls_with_html.py --input-file weekly-links/2025-01-29-links.md --generate-html
```



### Scenario 3: Process All Files at Once

```bash
# Generate HTML with Google Analytics for all weekly files
python scripts/workflow.py --all
```



### Scenario 4: Preview Before Making Changes

```bash
# Preview template generation
python weekly_links.py --date 2025-01-29 --dry-run

# Preview URL formatting
python format_urls.py --input-file weekly-links/2025-01-29-links.md --dry-run

# Preview complete workflow (formats URLs + generates HTML)
python scripts/workflow.py --input weekly-links/2025-01-29-links.md --dry-run
```



## Output Format

The scripts create professionally formatted content like this:

```markdown
## Links from Office Hours
*Presented in the order they were discussed during the episode*

- <a href="https://www.stateof.ai/" target="_blank" rel="noopener noreferrer">State of AI 2025 Report</a>
- <a href="https://x.com/openai/status/1978655285406302398" target="_blank" rel="noopener noreferrer">OpenAI — Latest Updates</a>
- <a href="https://arxiv.org/abs/2510.04871v1" target="_blank" rel="noopener noreferrer">arXiv: TinyRecursiveModels Paper</a>
```



## Advanced Features



### Section-Aware Processing

The `format_urls.py` script only processes URLs from the "Links from Office Hours" section, ignoring:

- Footer links
- Archive links
- Other markdown links in the file



### External Link Handling

Both scripts automatically convert external links to HTML with `target="_blank"` for better user experience:

- External links: `<a href="url" target="_blank" rel="noopener noreferrer">text</a>`
- Internal links: `<a href="url">text</a>`



### Template System

- **Primary**: Uses `weekly-links/template.md` if it exists
- **Fallback**: Uses built-in template if no custom template found
- **Customization**: Edit `template.md` to change the format



### Archive Management

- Automatically sorts weekly files by date (newest first)
- Updates archive index with all available weeks
- Maintains consistent formatting across all entries



## Troubleshooting



### Common Issues

**File already exists error:**

```bash
# Use --force to overwrite
python weekly_links.py --date 2025-01-29 --force
```

**Invalid date format:**

```bash
# Use YYYY-MM-DD format
python weekly_links.py --date 2025-01-29  # Correct
python weekly_links.py --date 01/29/2025  # Wrong format
```

**No URLs found:**

```bash
# Make sure your file contains URLs in the "Links from Office Hours" section
python format_urls.py --input-file weekly-links/2025-01-29-links.md --dry-run
```

**Footer URLs being processed:**

```bash
# The script only processes URLs from the "Links from Office Hours" section
# Footer links are automatically ignored
```



### Debug Mode

Use `--dry-run` to preview changes without creating files:

```bash
python weekly_links.py --date 2025-01-29 --dry-run
python format_urls.py --input-file weekly-links/2025-01-29-links.md --dry-run
```



## File Structure

```
scripts/
├── open_links_in_chrome.py      # Open RAW_LINKS in Chrome
├── raw_links_to_weekly.py       # Convert RAW_LINKS to weekly-links
├── weekly_links.py              # Template generator
├── format_urls.py               # URL formatter (original)
├── markdown_to_html.py          # Markdown to HTML converter with GA
├── format_urls_with_html.py     # Enhanced formatter with HTML generation
├── workflow.py                  # Complete automation workflow
├── requirements.txt             # Python dependencies
└── README.md                    # Complete documentation

weekly-links/
├── template.md                  # Custom template (optional)
├── template_with_ga.html       # HTML template with Google Analytics
├── index.md                     # Archive index (auto-generated)
├── index.html                   # Archive index for GitHub Pages (auto-generated)
├── 2025-01-15-links.md          # Individual weekly files (markdown)
├── 2025-01-15-links.html        # Individual weekly files (HTML with GA)
├── 2025-01-22-links.md
├── 2025-01-22-links.html
└── ...
```



## Integration with GitHub Pages

The site publishes as **static HTML** (see `.nojekyll` at the repo root). GitHub Pages does **not** run Jekyll, which avoids build failures when GitHub’s metadata API is down.

Always commit both formats for each week, and keep the HTML archive index in sync:

1. **Markdown + HTML week files**: `YYYY-MM-DD-links.md` and `YYYY-MM-DD-links.html`
2. **Archive indexes**: `weekly-links/index.md` **and** `weekly-links/index.html` (both updated by `weekly_links.py --update-index` / `hybrid_workflow.py`)
3. **Browse Archive** on the homepage links to `/weekly-links/`, which serves `index.html`



### Live URLs

- **Archive**: `https://opendisruption.com/weekly-links/`
- **Individual weeks**: `https://opendisruption.com/weekly-links/YYYY-MM-DD-links.html`

If the archive page looks stale after a push but the week’s `.html` URL works, regenerate indexes:

```bash
uv run python scripts/weekly_links.py --update-index
```

Then commit `weekly-links/index.md` and `weekly-links/index.html`.

### Recommended Setup

1. **Keep both formats**: Commit both `.md` and `.html` files for each week
2. **Commit both indexes**: `index.md` and `index.html` must both include the new week
3. **Link to HTML**: Site navigation should use `.html` paths for analytics
4. **Analytics data**: All HTML pages will send data to Google Analytics



## 🚨 Troubleshooting



### Common Issues

```bash
# If you get "ModuleNotFoundError: No module named 'markdown'"
uv add markdown

# If you get "ModuleNotFoundError: No module named 'requests'"
uv add requests beautifulsoup4

# If HTML generation fails
python scripts/markdown_to_html.py --input weekly-links/2025-10-23-links.md

# If smart extraction is too slow
python scripts/hybrid_workflow.py --input weekly-links/2025-10-23-links.md --fast-only

# If you want to test without making changes
python scripts/hybrid_workflow.py --input weekly-links/2025-10-23-links.md --dry-run
```



### Performance Tips

- **Hybrid approach** (default) balances speed and quality
- **Smart-only mode** is slower but gives best titles
- **Fast-only mode** is fastest but uses generic labels
- **Dry run** shows what would be processed without making changes



### 🧠 Smart Processing Benefits

- **Dramatically improved titles** for research papers and news articles
- **Intelligent categorization** of URLs for optimal processing
- **Respectful rate limiting** to avoid overwhelming servers
- **Graceful fallbacks** when metadata extraction fails



## Support

For issues or questions:

1. Check this documentation first
2. Use `--dry-run` to preview changes
3. Verify date format is YYYY-MM-DD
4. Ensure you have write permissions in the `weekly-links/` directory

---

*This script is part of the Open Disruption project. For more information, visit [opendisruption.com](https://opendisruption.com/).*