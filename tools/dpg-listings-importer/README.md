# DPG Listings Importer

A small Next.js utility for collecting public DPG agent property listings, reviewing extracted data, generating WordPress WXR/MyHome XML items, and committing the updated XML to GitHub.

## Run locally

```bash
cd tools/dpg-listings-importer
npm install
npm run dev
```

Open http://localhost:3000.

## Deploy on Vercel

Import the `studio23webdezign/PropertyDesk` repository and set the project Root Directory to `tools/dpg-listings-importer`. Framework preset: Next.js. No environment variables are required.

## GitHub token

Create a fine-grained personal access token restricted to this repository with **Contents: Read and write**. The app keeps the token in React state in the active browser tab and sends it only with the archive request to the server route, which commits the HTML files using the GitHub Git Data API. The token is not written to disk or stored by the app.

## Current extraction strategy

The server route requests paginated agent pages, discovers individual property URLs, and extracts each detail page using layered sources: Schema.org JSON-LD, DPG embedded `listing_event` / `request` objects, page metadata, visible content, and the image gallery. The structured extractor captures asking price and currency, location, coordinates, agent details, listing and branch IDs, land/building measurements, amenities, publication dates, and all detected gallery images. Existing narrative extraction remains in place for the full property description and room counts. DPG may block server-side requests or render content in a way that requires a browser; the importer reports that limitation rather than bypassing access controls.

## XML behavior

- Preserves all existing WXR channel content and listing items.
- Skips listing URLs already present in the XML.
- Creates `myhome_listing` entries and embeds every detected property photo in a responsive HTML gallery appended to the listing description; it does not create separate WXR image attachments.
- Maps bedrooms, bathrooms, floor/erf size, price, listing status, property type, address, and source URL where detected.\n- Stores additional DPG provenance and structured fields as `dpg_*` post metadata, including coordinates, agent contact details, amenities, source dates, currency, listing ID, and branch ID.
- Validates the generated XML before downloading it.
- Uses the existing MyHome meta keys found in the current export. Verify importer behavior and taxonomy slugs on a staging WordPress site before production import.


## Save individual property pages

The workspace includes an HTML archive action. With a repository-scoped GitHub token, it commits each fetched detail page to `dpg-archive/agent-18431/pages/<listing-id>.html` and writes `dpg-archive/agent-18431/manifest.json`. Image URLs remain in the original HTML; image binaries are not copied into the repository. Without a token, it downloads a ZIP containing the HTML pages, images, and manifest.

This is a server-side fetch workflow, not a full interactive Chromium session. If DPG requires JavaScript execution, bot checks, or a logged-in browser session, the app reports that it could not discover pages rather than claiming a successful archive. The endpoint limits each request to 13 results pages and up to 80 discovered property pages to stay within serverless execution limits. The HTML archive and XML generation are separate steps; the current XML builder still extracts live pages rather than reparsing committed archive files.
