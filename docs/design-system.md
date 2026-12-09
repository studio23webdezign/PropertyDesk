# PropertyDesk design system

## Direction
A premium, calm, professional native Android research tool. Light theme only. Avoid listing-marketplace visual language, decorative gradients, oversized rounded cards and fake live-data indicators.

## Colour tokens

| Token | Hex | Use |
|---|---|---|
| Navy | `#17263A` | Primary actions, navigation, emphasis |
| Deep navy | `#101C2B` | Strong text accents |
| Gold | `#B88A45` | Restrained brand accent |
| Background | `#F5F6F8` | App canvas |
| Surface | `#FFFFFF` | Cards and sheets |
| Border | `#E3E7ED` | Dividers and outlines |
| Primary text | `#202B38` | Main content |
| Secondary text | `#687587` | Metadata and helper text |
| Success | `#24845B` | Verified/positive state when evidenced |
| Warning | `#B77A22` | Caution |
| Error | `#C64B4B` | Errors |
| Information | `#3975B8` | Informational state |

## Typography
Poppins is the intended bundled typeface. Use 700 for screen titles, 600 for section and card titles, 500 for labels/navigation and 400 for body. Sizes: 26sp screen title, 17sp section title, 14sp body/card title, 11–13sp metadata. The first app-shell build uses the Android sans fallback until the licensed font assets are added.

## Components
- Cards: 12dp radius, white surface, subtle border or no shadow.
- Inputs and buttons: 10–11dp radius.
- Spacing: 8dp compact, 16dp standard, 20dp screen gutters.
- Icons: consistent Lucide-style outline family, 20–24dp; no mixed icon families in production.
- Touch targets: at least 48dp.
- Bottom navigation: Home, Explore, Tools, Saved, More.

## Product states
Only show Live when a feature is implemented and tested. Preview, Coming soon and Unavailable must be explicit. Never invent resource counts, verification dates or live connection states.


## Resource document access model

Every catalogue entry can carry separate destinations:
- `directDocumentUrl`: a specific PDF, spreadsheet or other document, when an exact public URL is known.
- `downloadUrl`: a direct download destination, only when downloading and reuse are permitted by the source.
- `infoUrl`: the specific official information page or service portal.
- `sourceUrl`: the authority/source landing page retained for provenance and fallback.
- `documentFormat`: PDF, XLSX, CSV, WEB PORTAL, etc.
- `downloadPermitted`: defaults to false. Enable only after checking the source's terms and the document's reuse rights.

The resource detail view must show separate actions: Open document, Download document (only when permitted and a URL exists), and Open official information. If only an official portal is available, show that portal; do not label it as a direct document download. Never mirror or redistribute a public record just because it can be viewed online.

Existing Room v1 installs are migrated to v2 without deleting saved resource records. New link fields are nullable and download permission defaults to false.
