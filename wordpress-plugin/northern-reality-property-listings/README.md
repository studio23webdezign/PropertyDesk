# Northern Reality Property Listings

Standalone WordPress plugin for the Northern Reality Estate website. It does not require MyHome's property post type or metadata.

## Current version

0.1.0 — initial importer and property catalogue.

## Install

1. Upload the plugin folder as a ZIP through **WordPress → Plugins → Add New → Upload Plugin**, or copy this folder to `wp-content/plugins/northern-reality-property-listings/`.
2. Activate **Northern Reality Property Listings**.
3. Open **Properties → DPG Import**.
4. Confirm the source URL is `https://www.dpgprop.co.za/results/agent/18431/`.
5. Start with 1–2 pages for the first test. Keep “Publish imported listings immediately” enabled if you want new listings live.
6. The plugin automatically creates the **/properties/** archive page. Add that URL to the site's navigation. If you want the search interface embedded on another page, create a separate page (for example **/property-search/**) and insert `[nr_property_search]`.

## Included

- Independent `nr_property` custom post type.
- Property type, location and sale/rental taxonomies.
- Direct DPG agent-page pagination and listing-page retrieval.
- Duplicate matching using DPG Web Ref, with source URL fallback.
- Existing listings updated in place; new listings published by default.
- Property title, original HTML listing content, price, bedrooms, bathrooms, parking, land size, floor size and area.
- Image download to the WordPress Media Library, featured image and full downloaded gallery.
- Price, location, property type, listing status, keyword and bedroom search filters.
- Dedicated single-property content layout with image gallery and an area map.
- Original DPG listing link retained on every property.

## Important test notes

This is the first working build, not a verified production import. DPG may change its HTML or restrict requests from the web host. The first sync should be limited to a small number of pages and checked against the DPG source before importing the full 189-listing catalogue.

The first build uses an area-level Google Maps search embed based on the suburb/town extracted from the listing. It does not claim to know a property's exact street address or coordinates unless DPG exposes them.

The plugin deliberately does not delete properties when they disappear from DPG. Listings should be reviewed and marked sold/unavailable through WordPress rather than silently removed.

## Shortcodes

- `[nr_property_search]` — full search and property results.
- `[nr_featured_properties count="6"]` — latest six imported properties.

## Known next development tasks

- Validate all DPG listing-card and gallery selectors against live page HTML from the actual WordPress host.
- Add a paged/background sync so large imports do not exceed shared-host PHP execution limits.
- Improve parsing of property features, status, coordinates and agent information.
- Add a gallery manager and sold/withdrawn review workflow.
- Add automated tests for DPG HTML fixtures and WordPress metadata.
