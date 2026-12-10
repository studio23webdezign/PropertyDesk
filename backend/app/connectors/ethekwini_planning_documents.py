"""Official eThekwini planning and municipal document catalogue.

This connector registers official source links and metadata only. It never
fetches or stores document bodies.
"""
from collections.abc import Sequence

from app.connectors.models import ConnectorResource
from app.schemas import SourceSummary

ETHEKWINI_PLANNING_HOSTS = {
    "www.durban.gov.za",
    "durban.gov.za",
    "ethekuat.durban.gov.za",
    "economic.durban.gov.za",
    "architecture.durban.gov.za",
    "minutes.durban.gov.za",
}

DOCUMENTS = [
    {
        "id": "idp-2026-2027",
        "title": "eThekwini Integrated Development Plan 2026/2027",
        "category": "municipal_planning",
        "url": "https://www.durban.gov.za/page/ethekwini-integrated-development-plan",
        "description": "Official municipal IDP page. Council adopted the final 2026/2027 IDP on 29 May 2026; use the page to access the current plan and appendices.",
        "format": "WEB",
        "status": "adopted",
        "date": "2026-05-29",
        "host": "www.durban.gov.za",
    },
    {
        "id": "sdf-2026-2027-final",
        "title": "eThekwini Municipal Spatial Development Framework 2026/2027",
        "category": "spatial_planning",
        "url": "https://economic.durban.gov.za/uploads/0000/14/2026/06/18/final-sdf-2026-2027.pdf",
        "description": "Final 2026/2027 Municipal Spatial Development Framework. Spatial policy and development direction for the municipal area.",
        "format": "PDF",
        "status": "final",
        "date": "2026-06-18",
        "host": "economic.durban.gov.za",
    },
    {
        "id": "land-use-scheme-central",
        "title": "eThekwini Land Use Scheme — Central Sub-Scheme",
        "category": "land_use_zoning",
        "url": "https://minutes.durban.gov.za/uploads/0000/14/2026/10/09/central-sub-scheme-v1-8-rev-2026-07-07.pdf",
        "description": "Official Central Sub-Scheme, version 1.8, reviewed 7 July 2026. Check the associated scheme maps and municipal decisions for amendments.",
        "format": "PDF",
        "status": "reviewed",
        "date": "2026-07-07",
        "host": "minutes.durban.gov.za",
    },
    {
        "id": "land-use-scheme-inner-west",
        "title": "eThekwini Land Use Scheme — Inner West Sub-Scheme",
        "category": "land_use_zoning",
        "url": "https://economic.durban.gov.za/storage/Documents/DPEM/Regulations%20%20Legislations/Land%20Use%20Management/Sub-Schemes/Inner%20West%20Sub-Scheme%20Version%201.9%20%28Reviewed%2026%20June%202025%29.pdf",
        "description": "Official Inner West Sub-Scheme, version 1.9, reviewed 26 June 2025.",
        "format": "PDF",
        "status": "reviewed",
        "date": "2025-06-26",
        "host": "economic.durban.gov.za",
    },
    {
        "id": "land-use-scheme-north",
        "title": "eThekwini Land Use Scheme — North Sub-Scheme",
        "category": "land_use_zoning",
        "url": "https://durban.gov.za/storage/Documents/DPEM/Regulations%20%20Legislations/Land%20Use%20Management/Sub-Schemes/North%20Sub-Scheme%20version%201.9%20%28Reviewed%2026%20June%202025%29.pdf",
        "description": "Official North Sub-Scheme, version 1.9, reviewed 26 June 2025.",
        "format": "PDF",
        "status": "reviewed",
        "date": "2025-06-26",
        "host": "www.durban.gov.za",
    },
    {
        "id": "land-use-scheme-outer-west",
        "title": "eThekwini Land Use Scheme — Outer West Sub-Scheme",
        "category": "land_use_zoning",
        "url": "https://economic.durban.gov.za/storage/Documents/DPEM/Regulations%20%20Legislations/Land%20Use%20Management/Sub-Schemes/OuterWest.Sub-Scheme.ver1.9%20%28Reviewed%2026%20June%202025%29.pdf",
        "description": "Official Outer West Sub-Scheme, version 1.9, reviewed 26 June 2025.",
        "format": "PDF",
        "status": "reviewed",
        "date": "2025-06-26",
        "host": "economic.durban.gov.za",
    },
    {
        "id": "land-use-scheme-south",
        "title": "eThekwini Land Use Scheme — South Sub-Scheme",
        "category": "land_use_zoning",
        "url": "https://durban.gov.za/storage/Documents/DPEM/Regulations%20%20Legislations/Land%20Use%20Management/Sub-Schemes/South.Sub-Scheme.version1.9%20%28Reviewed%2026%20June%202025%29.pdf",
        "description": "Official South Sub-Scheme, version 1.9, reviewed 26 June 2025.",
        "format": "PDF",
        "status": "reviewed",
        "date": "2025-06-26",
        "host": "www.durban.gov.za",
    },
    {
        "id": "planning-land-use-management-bylaw-2016",
        "title": "eThekwini Planning and Land Use Management By-law, 2016",
        "category": "municipal_legislation",
        "url": "https://architecture.durban.gov.za/uploads/0000/6/2025/08/10/planning-and-land-use-management-by-law-2016.pdf",
        "description": "Official municipal planning and land use management by-law, including later amendments noted in the published text.",
        "format": "PDF",
        "status": "published",
        "date": "2017-08-31",
        "host": "architecture.durban.gov.za",
    },
    {
        "id": "sdbip-2026-2027-final",
        "title": "eThekwini Service Delivery and Budget Implementation Plan 2026/2027",
        "category": "municipal_planning",
        "url": "https://ethekuat.durban.gov.za/uploads/0000/13/2026/08/21/service-delivery-budget-implementation-plan-2026-27-final.pdf",
        "description": "Final 2026/2027 SDBIP with municipal performance indicators, annual targets, quarterly targets and planned budgets.",
        "format": "PDF",
        "status": "final",
        "date": "2026-06-24",
        "host": "ethekuat.durban.gov.za",
    },
    {
        "id": "mtref-budget-2026-2027",
        "title": "eThekwini Medium Term Revenue and Expenditure Framework 2026/2027–2028/2029",
        "category": "municipal_finance",
        "url": "https://www.durban.gov.za/uploads/0000/11/2026/06/05/ethekwini-municipality-20262027-mtref.pdf",
        "description": "Official adopted municipal MTREF and budget-related plans and policies for 2026/2027–2028/2029.",
        "format": "PDF",
        "status": "adopted",
        "date": "2026-05-29",
        "host": "www.durban.gov.za",
    },
    {
        "id": "land-use-advertisements",
        "title": "eThekwini Land Use Scheme Advertisements and Notices",
        "category": "land_use_zoning",
        "url": "https://www.durban.gov.za/pages/residents/lums-adverts",
        "description": "Official municipal index for land use scheme amendments, applications and public notices. Use the notice and date shown for each case.",
        "format": "WEB",
        "status": "current_index",
        "date": None,
        "host": "www.durban.gov.za",
    },
]


class EThekwiniPlanningDocumentsConnector:
    source_id = "ethekwini-planning-documents"
    allowed_hosts = ETHEKWINI_PLANNING_HOSTS

    def describe(self) -> SourceSummary:
        return SourceSummary(
            source_id=self.source_id,
            name="eThekwini Municipality — Planning and Official Documents",
            category="municipal_planning",
            access_mode="public_web",
            status="preview",
        )

    def discover(self, client) -> Sequence[ConnectorResource]:
        # Deliberately metadata-only: all links are official municipal URLs
        # curated from the municipal document centre and published documents.
        return [
            ConnectorResource(
                external_id=document["id"],
                title=document["title"],
                category=document["category"],
                resource_type="document" if document["format"] == "PDF" else "information",
                source_url=document["url"],
                access_classification="free_download" if document["format"] == "PDF" else "free_online_access",
                reuse_permission="unknown",
                download_permitted=False,
                description=document["description"],
                access_notes="Original municipal source link. PropertyDesk stores catalogue metadata only; verify the current revision and source terms before reuse.",
                metadata={
                    "provider": "eThekwini Municipality",
                    "format": document["format"],
                    "publication_status": document["status"],
                    "published_or_reviewed_date": document["date"],
                    "official_source_host": document["host"],
                    "download_url": document["url"] if document["format"] == "PDF" else None,
                    "file_downloaded": False,
                    "geographic_coverage": "eThekwini Metropolitan Municipality",
                },
            )
            for document in DOCUMENTS
        ]
