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

Create a fine-grained personal access token restricted to this repository with **Contents: Read and write**. The app keeps the token in React state in the active browser tab and sends GitHub API requests directly from the browser; it does not store the token on a server.

## Current extraction strategy

The server route requests the paginated agent pages, discovers property detail URLs, then extracts common metadata, text labels, and image URLs. DPG may block server-side requests or render content in a way that requires a browser. When no listings are returned, DPG may be blocking server requests or requiring a full browser session. The current build reports that limitation rather than bypassing access controls.

## XML behavior

- Preserves all existing WXR channel content and listing items.
- Skips listing URLs already present in the XML.
- Creates `myhome_listing` entries and WXR attachment entries for extracted image URLs.
- Maps bedrooms, bathrooms, floor/erf size, price, listing status, property type, address, and source URL where detected.
- Validates the generated XML before sending a GitHub commit.
- Uses the existing MyHome meta keys found in the current export. Verify importer behavior and taxonomy slugs on a staging WordPress site before production import.
