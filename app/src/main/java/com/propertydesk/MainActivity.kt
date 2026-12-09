package com.propertydesk

import android.os.Bundle
import android.content.Context
import android.app.DownloadManager
import android.net.Uri
import android.os.Environment
import android.widget.Toast
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.propertydesk.data.PropertyDeskDatabaseProvider
import com.propertydesk.data.ResourceEntity

private val Navy = Color(0xFF17263A)
private val DeepNavy = Color(0xFF101C2B)
private val Gold = Color(0xFFB88A45)
private val AppBg = Color(0xFFF5F6F8)
private val Border = Color(0xFFE3E7ED)
private val MainText = Color(0xFF202B38)
private val Muted = Color(0xFF687587)
private val Green = Color(0xFF24845B)

private val Context.propertyDeskStore by preferencesDataStore(name = "propertydesk_settings")
private val SavedResourcesKey = stringSetPreferencesKey("saved_resources")
private val CatalogueSeedVersionKey = intPreferencesKey("catalogue_seed_version")
private const val CATALOGUE_SEED_VERSION = 4

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent { PropertyDeskApp() }
    }
}

private enum class Destination(val label: String, val icon: ImageVector) {
    Home("Home", Icons.Outlined.Home),
    Explore("Explore", Icons.Outlined.Explore),
    Tools("Tools", Icons.Outlined.Calculate),
    Saved("Saved", Icons.Outlined.BookmarkBorder),
    More("More", Icons.Outlined.Menu)
}

@Composable
private fun PropertyDeskApp() {
    var selected by remember { mutableStateOf(Destination.Home) }
    var search by remember { mutableStateOf("") }
    var moreSection by remember { mutableStateOf("Overview") }
    val context = LocalContext.current
    val database = remember { PropertyDeskDatabaseProvider.get(context) }
    LaunchedEffect(database) {
        val storedSeedVersion = context.propertyDeskStore.data.first()[CatalogueSeedVersionKey] ?: 0
        if (storedSeedVersion < CATALOGUE_SEED_VERSION) {
            database.resourceDao().upsertAll(resources.map { resource ->
                ResourceEntity(
                    id = resource.title.lowercase().replace(" ", "-"),
                    title = resource.title,
                    organisation = resource.organisation,
                    category = resource.category,
                    description = resource.description,
                    sourceUrl = resource.sourceUrl,
                    directDocumentUrl = resource.directDocumentUrl,
                    downloadUrl = resource.downloadUrl,
                    infoUrl = resource.infoUrl,
                    documentFormat = resource.documentFormat,
                    downloadPermitted = resource.downloadPermitted,
                    accessType = resource.accessType,
                    coverage = resource.coverage,
                    verificationStatus = resource.verificationStatus,
                    lastVerifiedAt = resource.lastVerifiedAt,
                    caveat = resource.caveat
                )
            })
            context.propertyDeskStore.edit { preferences ->
                preferences[CatalogueSeedVersionKey] = CATALOGUE_SEED_VERSION
            }
        }
    }
    val catalogue by database.resourceDao().observeAll().collectAsState(initial = emptyList())
    val searchResultsEntities by database.resourceDao().search(search).collectAsState(initial = emptyList())
    val searchResults = remember(searchResultsEntities) { searchResultsEntities.map { it.toResource() } }
    val directoryResources = remember(catalogue) {
        if (catalogue.isEmpty()) resources else catalogue.map { entry ->
            Resource(entry.title, entry.organisation, entry.category, entry.description, entry.sourceUrl, entry.accessType, entry.coverage, entry.verificationStatus, entry.lastVerifiedAt, entry.caveat, entry.directDocumentUrl, entry.downloadUrl, entry.infoUrl, entry.documentFormat, entry.downloadPermitted)
        }
    }
    val scope = rememberCoroutineScope()
    val saved by context.propertyDeskStore.data
        .map { preferences -> preferences[SavedResourcesKey] ?: emptySet() }
        .collectAsState(initial = emptySet())
    val updateSaved: (Set<String>) -> Unit = { updated ->
        scope.launch { context.propertyDeskStore.edit { preferences -> preferences[SavedResourcesKey] = updated } }
    }
    MaterialTheme(
        colorScheme = lightColorScheme(
            primary = Navy, onPrimary = Color.White, secondary = Gold,
            background = AppBg, surface = Color.White, onSurface = MainText
        )
    ) {
        Scaffold(
            containerColor = AppBg,
            bottomBar = {
                NavigationBar(containerColor = Color.White, tonalElevation = 0.dp) {
                    Destination.entries.forEach { destination ->
                        NavigationBarItem(
                            selected = selected == destination,
                            onClick = { selected = destination },
                            icon = { Icon(destination.icon, contentDescription = destination.label) },
                            label = { Text(destination.label, fontSize = 11.sp, fontWeight = if (selected == destination) FontWeight.SemiBold else FontWeight.Normal) },
                            colors = NavigationBarItemDefaults.colors(
                                selectedIconColor = Navy, selectedTextColor = Navy,
                                indicatorColor = Color(0xFFF0F2F5), unselectedIconColor = Muted,
                                unselectedTextColor = Muted
                            )
                        )
                    }
                }
            }
        ) { padding ->
            Column(Modifier.fillMaxSize().padding(padding)) {
                when (selected) {
                    Destination.Home -> HomeScreen(search, { search = it; if (it.isNotBlank()) selected = Destination.Explore }, saved, updateSaved, directoryResources, { selected = Destination.Tools }, { selected = Destination.Explore })
                    Destination.Explore -> ExploreScreen(search, { search = it }, saved, updateSaved, directoryResources, searchResults)
                    Destination.Tools -> ToolsScreen()
                    Destination.Saved -> SavedScreen(saved, updateSaved, directoryResources)
                    Destination.More -> when (moreSection) {
                        "Document Centre" -> ResourceLibraryScreen(
                            title = "Document Centre",
                            supporting = "Official documents and reference material",
                            resources = directoryResources.filter { !it.directDocumentUrl.isNullOrBlank() },
                            saved = saved,
                            onSaved = updateSaved,
                            onBack = { moreSection = "Overview" }
                        )
                        "Legislation & compliance" -> ResourceLibraryScreen(
                            title = "Legislation",
                            supporting = "South African property-related Acts and regulations",
                            resources = directoryResources.filter { it.category == "Legislation & compliance" },
                            saved = saved,
                            onSaved = updateSaved,
                            onBack = { moreSection = "Overview" },
                            showCategoryFilters = false
                        )
                        else -> MoreScreen(onOpen = { moreSection = it })
                    }
                }
            }
        }
    }
}

@Composable
private fun Header(subtitle: String? = null) {
    Row(
        Modifier.fillMaxWidth().background(Color.White).padding(horizontal = 20.dp, vertical = 16.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Box(Modifier.size(38.dp).background(Navy, RoundedCornerShape(11.dp)), contentAlignment = Alignment.Center) {
            Text("P", color = Gold, fontSize = 23.sp, fontWeight = FontWeight.Bold)
        }
        Spacer(Modifier.width(11.dp))
        Column(Modifier.weight(1f)) {
            Text("PropertyDesk", color = Navy, fontSize = 18.sp, fontWeight = FontWeight.Bold)
            if (subtitle != null) Text(subtitle, color = Muted, fontSize = 11.sp)
        }
        Icon(Icons.Outlined.WifiOff, contentDescription = "Offline-first", tint = Muted, modifier = Modifier.size(19.dp))
    }
}

@Composable
private fun ScreenTitle(title: String, supporting: String? = null) {
    Column(Modifier.padding(start = 20.dp, end = 20.dp, top = 22.dp, bottom = 14.dp)) {
        Text(title, color = MainText, fontSize = 26.sp, fontWeight = FontWeight.Bold)
        if (supporting != null) {
            Spacer(Modifier.height(4.dp))
            Text(supporting, color = Muted, fontSize = 13.sp)
        }
    }
}

@Composable
private fun SearchField(value: String, onValueChange: (String) -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 20.dp).background(Color.White, RoundedCornerShape(11.dp))
            .padding(horizontal = 14.dp, vertical = 15.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Icon(Icons.Outlined.Search, null, tint = Muted, modifier = Modifier.size(20.dp))
        Spacer(Modifier.width(10.dp))
        BasicTextField(
            value = value, onValueChange = onValueChange, singleLine = true,
            modifier = Modifier.weight(1f),
            textStyle = androidx.compose.ui.text.TextStyle(color = MainText, fontSize = 14.sp),
            decorationBox = { inner ->
                if (value.isEmpty()) Text("Search property resources...", color = Muted, fontSize = 14.sp)
                inner()
            }
        )
        if (value.isNotEmpty()) {
            Icon(Icons.Outlined.Close, "Clear search", tint = Muted,
                modifier = Modifier.clickable { onValueChange("") }.size(18.dp))
        }
    }
}

@Composable
private fun SectionHeading(title: String, action: String? = null, onAction: (() -> Unit)? = null) {
    Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 14.dp), verticalAlignment = Alignment.CenterVertically) {
        Text(title, modifier = Modifier.weight(1f), color = MainText, fontSize = 17.sp, fontWeight = FontWeight.SemiBold)
        if (action != null) Text(action, color = Gold, fontSize = 12.sp, fontWeight = FontWeight.SemiBold,
            modifier = Modifier.clickable { onAction?.invoke() })
    }
}

private data class Resource(
    val title: String,
    val organisation: String,
    val category: String,
    val description: String,
    val sourceUrl: String? = null,
    val accessType: String = "PUBLIC",
    val coverage: String = "SOUTH_AFRICA",
    val verificationStatus: String = "PREVIEW",
    val lastVerifiedAt: String? = null,
    val caveat: String? = null,
    val directDocumentUrl: String? = null,
    val downloadUrl: String? = null,
    val infoUrl: String? = null,
    val documentFormat: String? = null,
    val downloadPermitted: Boolean = false
)

private fun ResourceEntity.toResource() = Resource(
    title = title,
    organisation = organisation,
    category = category,
    description = description,
    sourceUrl = sourceUrl,
    accessType = accessType,
    coverage = coverage,
    verificationStatus = verificationStatus,
    lastVerifiedAt = lastVerifiedAt,
    caveat = caveat,
    directDocumentUrl = directDocumentUrl,
    downloadUrl = downloadUrl,
    infoUrl = infoUrl,
    documentFormat = documentFormat,
    downloadPermitted = downloadPermitted
)

private fun enqueueDocumentDownload(context: Context, resource: Resource) {
    val downloadUrl = resource.downloadUrl ?: return
    val uri = Uri.parse(downloadUrl)
    val safeName = (uri.lastPathSegment ?: resource.title)
        .replace(Regex("[^A-Za-z0-9._-]"), "_")
        .ifBlank { "propertydesk-document" }
    val request = DownloadManager.Request(uri)
        .setTitle(resource.title)
        .setDescription("PropertyDesk document download")
        .setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
        .setAllowedOverMetered(true)
        .setAllowedOverRoaming(false)
        .setDestinationInExternalFilesDir(context, Environment.DIRECTORY_DOWNLOADS, safeName)
    val manager = context.getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager
    manager.enqueue(request)
    Toast.makeText(context, "Download started. Check PropertyDesk downloads.", Toast.LENGTH_LONG).show()
}

private val resources = listOf(
    Resource(
        "Deeds Registry information",
        "Department of Land Reform and Rural Development",
        "National records",
        "Official guidance on requesting registered property information and copies of deeds.",
        "https://www.gov.za/services/services-residents/place-live/get-deeds-registry-information",
        "PUBLIC REGISTER; OFFICIAL SEARCH/COPY FEES MAY APPLY",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "PropertyDesk does not sell or provide owner searches. The Deeds Office charges prescribed fees for official searches and copies. Use this link to understand the official process."
    ),
    Resource(
        "Chief Surveyor-General portal",
        "Department of Land Reform and Rural Development",
        "Cadastral & survey",
        "Official portal for cadastral parcel information, survey diagrams and spatial cadastral data.",
        "https://csg.dlrrd.gov.za/",
        "PUBLIC VIEWER; SOME DATA ORDERS MAY COST",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "Use the public viewer for available information. Certain data extracts, copies or assistance may carry fees. Confirm authoritative boundaries with a professional land surveyor."
    ),
    Resource(
        "Municipal valuation rolls",
        "Office of the Valuer-General and municipalities",
        "Municipal information",
        "Find published municipal valuation rolls and supplementary valuation information.",
        "https://ovg.org.za/municipal-valuation-rolls/",
        "PUBLIC MUNICIPAL PUBLICATIONS",
        "PARTICIPATING MUNICIPALITIES",
        "PREVIEW",
        null,
        "Rolls are published and maintained by individual municipalities. Coverage, file formats and update dates differ; confirm the current roll with the municipality."
    ),
    Resource(
        "Municipal Money",
        "National Treasury",
        "Municipal & area research",
        "Free public information about municipal budgets, spending, revenue and financial performance. Useful for researching the municipal context of an area.",
        "https://municipalmoney.gov.za/",
        "FREE PUBLIC DATA; COMMERCIAL REUSE SUBJECT TO TERMS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "This is municipal finance information, not a property valuation, deeds search or guarantee of municipal service quality. Attribute the source and do not imply National Treasury endorses PropertyDesk."
    ),
    Resource(
        "Open Gazettes South Africa",
        "Open Data Durban",
        "Legislation & public notices",
        "Search and browse a freely available collection of national and provincial Government Gazettes for public notices and regulatory research.",
        "https://odza.opendata.durban/opendataza/home",
        "FREE PUBLIC ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "Use the original Government Gazette as the authoritative record. Check publication date and amendments before relying on a notice."
    ),
    Resource(
        "eThekwini General Valuation Roll 2026",
        "eThekwini Municipality",
        "Municipal information",
        "Official municipal entry point for the General Valuation Roll 2026, supplementary rolls and objection guidance.",
        "https://dag.durban.gov.za/page/valuation-roll",
        "FREE PUBLIC INSPECTION; PORTAL TERMS APPLY",
        "ETHEKWINI MUNICIPALITY",
        "PREVIEW",
        null,
        "The municipality links to its dedicated 2026 valuation portal. The roll is for public inspection; check the portal's terms before copying or reusing records.",
        null,
        null,
        "https://valuation2026.durban.gov.za/",
        "WEB PORTAL",
        false
    ),
    Resource(
        "KwaDukuza GV2026 portal and user guide",
        "KwaDukuza Local Municipality",
        "Municipal information",
        "Official public valuation portal for the General Valuation Roll 2026, with a public PDF user guide explaining how to search and view valuation information.",
        "https://publicportal.evaluations.co.za/KDMeServices/",
        "ONLINE VIEWING; REGISTRATION FOR OBJECTIONS; REUSE RESTRICTED",
        "KWADUKUZA MUNICIPALITY",
        "PREVIEW",
        null,
        "The portal says property searches can be made without registering, but registration is required to lodge an objection. Its terms prohibit copying, redistribution or commercial reuse without council consent. PropertyDesk links out and does not reproduce the roll.",
        "https://publicportal.evaluations.co.za/KDMeServices/Help/Public/UserManualPublic.pdf",
        null,
        "https://publicportal.evaluations.co.za/KDMeServices/",
        "PDF USER GUIDE + WEB PORTAL",
        false
    ),
    Resource(
        "Umlalazi Municipal Valuation Rolls",
        "Umlalazi Local Municipality",
        "Municipal information",
        "Official municipal document library listing the certified General Valuation Roll 2025–2030 and supplementary valuation PDFs. Open the municipal page to view or download the current files.",
        "https://www.umlalazi.gov.za/valuation-roll/",
        "PUBLIC MUNICIPAL PDF DOCUMENTS",
        "UMLALAZI MUNICIPALITY, KWAZULU-NATAL",
        "PREVIEW",
        null,
        "The municipality lists several dated PDFs. Check the title and publication date before using a roll; the page is the official document index rather than a stable direct PDF URL.",
        null,
        null,
        "https://www.umlalazi.gov.za/valuation-roll/",
        "PDF DOCUMENT LIBRARY",
        false
    ),
    Resource(
        "eThekwini Corporate GIS Map Viewer",
        "eThekwini Municipality",
        "Cadastral & survey",
        "Municipal GIS entry point for property and spatial information. Use the viewer to inspect available municipal map layers; verify critical information with the responsible municipal department.",
        "https://gis.durban.gov.za/cmv-cgis/viewer/?config=cgisPublicViewer",
        "PUBLIC VIEWER; DATA USE AND ACCURACY LIMITATIONS APPLY",
        "ETHEKWINI MUNICIPALITY, KWAZULU-NATAL",
        "PREVIEW",
        null,
        "GIS layers are for information and research. They are not a substitute for a registered survey, approved zoning certificate or certified municipal record.",
        null,
        null,
        "https://gis.durban.gov.za/gis_Website/internetsite/",
        "WEB GIS VIEWER",
        false
    ),
    Resource(
        "Ekurhuleni Geographic Information System",
        "City of Ekurhuleni",
        "Cadastral & survey",
        "Official GIS portal with property layers including stands, addresses, townships, farms, zoning, wards and spatial development framework layers.",
        "https://gis.ekurhuleni.gov.za/",
        "PUBLIC MAP VIEWER; DATA RIGHTS RESERVED",
        "EKURHULENI METROPOLITAN MUNICIPALITY, GAUTENG",
        "PREVIEW",
        null,
        "The municipality states that the data is informational and accuracy is not guaranteed. Use the municipal department for certified information and data requests.",
        null,
        null,
        "https://gis.ekurhuleni.gov.za/",
        "WEB GIS VIEWER",
        false
    ),
    Resource(
        "Johannesburg Online Maps – Property Theme",
        "City of Johannesburg",
        "Cadastral & survey",
        "Official property map theme for townships, stands, farm portions, sectional schemes, street addresses, wards and municipal property information, with report generation.",
        "https://eservices.joburg.org.za/sites/cgismaps/Pages/Property-Theme.aspx",
        "PUBLIC ONLINE MAP; CERTIFIED INFORMATION MAY REQUIRE CITY SERVICES",
        "CITY OF JOHANNESBURG, GAUTENG",
        "PREVIEW",
        null,
        "The City describes its GIS/LIS property information as updated daily. Map information is not a substitute for a certified zoning certificate, title search or survey diagram.",
        null,
        null,
        "https://eservices.joburg.org.za/sites/cgismaps/Pages/Property-Theme.aspx",
        "WEB GIS VIEWER",
        false
    ),
    Resource(
        "George Municipal GIS and Mapping Portal",
        "George Municipality",
        "Cadastral & survey",
        "Public GIS viewer with registered and surveyed properties, integrated zoning, urban edge, property valuation, elevation contours, cadastre search and publicly available spatial downloads.",
        "https://gis.george.gov.za/portal/home/",
        "FREE PUBLIC VIEWER; DOWNLOADS SUBJECT TO DATA TERMS",
        "GEORGE MUNICIPALITY, WESTERN CAPE",
        "PREVIEW",
        null,
        "The municipality says the public viewer is freely available and some public data can be downloaded. Check the licence, metadata, scale and accuracy for each dataset before reuse.",
        null,
        null,
        "https://gis.george.gov.za/portal/home/",
        "WEB GIS VIEWER",
        false
    ),
    Resource(
        "eThekwini Development Planning and Environment Portal",
        "eThekwini Municipality",
        "Zoning & town planning",
        "Official municipal self-service portal for Development Planning and Environment applications, including Land Use Management submissions and address-based property lookup.",
        "https://eservices.durban.gov.za/DPEM/",
        "ONLINE SERVICE; SIGN-IN OR APPLICATION REQUIREMENTS MAY APPLY",
        "ETHEKWINI MUNICIPALITY, KWAZULU-NATAL",
        "PREVIEW",
        null,
        "This is an application and service portal, not a public zoning certificate or guarantee that every planning record is downloadable. Follow the municipality's application process for official decisions.",
        null,
        null,
        "https://eservices.durban.gov.za/DPEM/",
        "WEB SERVICE PORTAL",
        false
    ),
    Resource(
        "National Strategic Hub – Municipal Plans and Profiles",
        "Department of Cooperative Governance and Traditional Affairs",
        "Municipal & area research",
        "National municipal planning and data platform covering district and metropolitan municipalities, with diagnostic profiles, thematic dashboards and digital planning tools for IDPs, One Plans and Spatial Development Frameworks.",
        "https://nationalstrathub.cogta.gov.za/",
        "PUBLIC PLATFORM; SOME PLANNING TOOLS REQUIRE MUNICIPAL USER ACCESS",
        "SOUTH AFRICA – 44 DISTRICTS AND 8 METROS",
        "PREVIEW",
        null,
        "Some tools are intended for municipal users and require login. The platform is a planning and municipal-data resource, not a substitute for adopted statutory plans or official zoning confirmation.",
        null,
        null,
        "https://nationalstrathub.cogta.gov.za/",
        "WEB PLATFORM",
        false
    ),
    Resource(
        "City of Cape Town General Valuation Roll 2025",
        "City of Cape Town",
        "Municipal information",
        "Official City valuation information page linking to the GV2025 property search, rates estimate, revaluation register, supplementary valuation process and objection guidance.",
        "https://www.capetown.gov.za/work-and-business/commercial-properties/property-valuations/current-and-upcoming-valuations/",
        "FREE PUBLIC ONLINE ACCESS; MUNICIPAL SERVICE TERMS APPLY",
        "CITY OF CAPE TOWN, WESTERN CAPE",
        "PREVIEW",
        null,
        "The City states that GV2025 valuations apply to rates from 1 July 2026 and the general objection period closed on 30 April 2026. The live page also explains the supplementary valuation process. Use the City's portal for current records; this is not a deeds search or certified valuation certificate.",
        null,
        null,
        "https://www.capetown.gov.za/work-and-business/commercial-properties/property-valuations/current-and-upcoming-valuations/",
        "WEB PORTAL",
        false
    ),
    Resource(
        "Steve Tshwete Property Valuation Search and Roll Library",
        "Steve Tshwete Local Municipality",
        "Municipal information",
        "Official municipal property valuation search covering its 2024–2029 General Valuation Roll, with searches by ERF, SG number, street, area, category or value and links to official area PDFs and 2025/2026 supplementary roll documents.",
        "https://stlm.gov.za/valuations/",
        "FREE PUBLIC ONLINE ACCESS; MUNICIPAL TERMS APPLY",
        "STEVE TSHWETE LOCAL MUNICIPALITY, MPUMALANGA",
        "PREVIEW",
        null,
        "The municipal page may expose property-level valuation-roll information. PropertyDesk only links to the official municipal service and does not copy or republish its records. Confirm current status and use official objection procedures where applicable.",
        null,
        null,
        "https://stlm.gov.za/valuations/",
        "WEB SEARCH + PDF LIBRARY",
        false
    ),
    Resource(
        "Electronic Deeds Registration System (eDRS)",
        "Department of Land Reform and Rural Development",
        "National records",
        "Government e-services portal for electronic deeds registration information and services.",
        "https://eservices.gov.za/edrs",
        "LIMITED PUBLIC ACCESS; AVAILABILITY TO CONFIRM",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "Public access and service scope may be limited or subject to change. Check the official portal; this is not a promise of free access to registered deeds data."
    ),
    Resource(
        "Deeds Registries Act 47 of 1937",
        "South African Government",
        "Legislation & compliance",
        "Officially published principal Act governing deeds registries and registration of deeds. The linked PDF is the original published Act, not a consolidated current text.",
        "https://www.gov.za/documents/deeds-registries-act-26-may-1937-0000",
        "FREE ONLINE ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "This is the original 1937 Act. Amendments include Deeds Registries Amendment Act 20 of 2024, with selected provisions commencing on 1 September 2025, and later regulations/fee notices. Check all amendments and current regulations before use.",
        "https://www.gov.za/sites/default/files/gcis_document/201505/act47of1937.pdf",
        null,
        "https://www.gov.za/documents/deeds-registries-act-26-may-1937-0000",
        "PDF",
        false
    ),
    Resource(
        "Sectional Titles Act 95 of 1986",
        "South African Government",
        "Legislation & compliance",
        "Principal Act for sectional title ownership, sections, common property, transfers and real rights. Official government PDF.",
        "https://www.gov.za/documents/sectional-titles-act-17-sep-1986-0000",
        "FREE ONLINE ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "The linked PDF is the principal Act and is not a consolidated current text. The government page lists amendments, including the Sectional Titles Amendment Act 13 of 2022. Check subsequent amendments and regulations.",
        "https://www.gov.za/sites/default/files/gcis_document/201503/act-95-1986.pdf",
        null,
        "https://www.gov.za/documents/sectional-titles-act-17-sep-1986-0000",
        "PDF",
        false
    ),
    Resource(
        "Sectional Titles Schemes Management Act 8 of 2011",
        "South African Government",
        "Legislation & compliance",
        "Principal Act covering bodies corporate, management of sectional title schemes and scheme rules.",
        "https://www.gov.za/documents/sectional-titles-schemes-management-act",
        "FREE ONLINE ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "The linked PDF is the original published Act. Check current amendments, regulations and prescribed management/conduct rules before relying on it.",
        "https://www.gov.za/sites/default/files/gcis_document/201409/a82011.pdf",
        null,
        "https://www.gov.za/documents/sectional-titles-schemes-management-act",
        "PDF",
        false
    ),
    Resource(
        "Spatial Planning and Land Use Management Act 16 of 2013",
        "South African Government",
        "Legislation & compliance",
        "National framework for spatial planning and land-use management, including municipal planning and land-use schemes.",
        "https://www.gov.za/documents/spatial-planning-and-land-use-management-act",
        "FREE ONLINE ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "The government page identifies the Municipal Fiscal Powers and Functions Amendment Act 4 of 2024 as an amendment. The linked PDF is the principal Act; check current amendments, provincial legislation and municipal schemes.",
        "https://www.gov.za/sites/default/files/gcis_document/201409/367305-8act16of20.pdf",
        null,
        "https://www.gov.za/documents/spatial-planning-and-land-use-management-act",
        "PDF",
        false
    ),
    Resource(
        "National Building Regulations and Building Standards Act 103 of 1977",
        "South African Government",
        "Legislation & compliance",
        "Principal Act concerning building standards and uniformity in building law within local authority areas.",
        "https://www.gov.za/documents/national-building-regulations-and-building-standards-act-16-apr-2015-1302",
        "FREE ONLINE ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "The linked PDF is the principal Act, not a consolidated current text. Building regulations and amendments are separate instruments; confirm the applicable national and municipal requirements.",
        "https://www.gov.za/sites/default/files/gcis_document/201504/act-103-1977.pdf",
        null,
        "https://www.gov.za/documents/national-building-regulations-and-building-standards-act-16-apr-2015-1302",
        "PDF",
        false
    ),
    Resource(
        "Local Government: Municipal Systems Act 32 of 2000",
        "South African Government",
        "Legislation & compliance",
        "Municipal governance framework relevant to municipal planning processes, public participation, service delivery and municipal administration.",
        "https://www.gov.za/documents/local-government-municipal-systems-act",
        "FREE ONLINE ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "The linked PDF is the principal Act. The government page lists later amendments, including the Municipal Systems Amendment Act 3 of 2022. Check all amendments and regulations.",
        "https://www.gov.za/sites/default/files/gcis_document/201409/a32-000.pdf",
        null,
        "https://www.gov.za/documents/local-government-municipal-systems-act",
        "PDF",
        false
    ),
    Resource(
        "Rental Housing Act 50 of 1999",
        "South African Government",
        "Legislation & compliance",
        "National framework for rental housing, landlord and tenant relationships and Rental Housing Tribunals.",
        "https://www.gov.za/ts/documents/rental-housing-act",
        "FREE ONLINE ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "The linked PDF is the principal Act. The government page lists the Rental Housing Amendment Acts 35 of 2014 and 43 of 2007. Check current amendments and provincial tribunal processes.",
        "https://www.gov.za/sites/default/files/gcis_document/201409/a50-99.pdf",
        null,
        "https://www.gov.za/ts/documents/rental-housing-act",
        "PDF",
        false
    ),
    Resource(
        "Property Practitioners Act 22 of 2019",
        "South African Government",
        "Legislation & compliance",
        "Act establishing the regulatory framework for property practitioners, consumer protection, compliance and the Property Practitioners Regulatory Authority.",
        "https://www.gov.za/documents/acts/property-practitioners-act-22-2019-english-tshivenda-03-oct-2019",
        "FREE ONLINE ACCESS",
        "SOUTH AFRICA",
        "PREVIEW",
        null,
        "This is the published Act. Read it together with applicable regulations, later amendments, PPRA notices and directives. This entry is a document reference, not legal advice.",
        "https://www.gov.za/sites/default/files/gcis_document/201910/42746gon1295.pdf",
        null,
        "https://www.gov.za/documents/acts/property-practitioners-act-22-2019-english-tshivenda-03-oct-2019",
        "PDF",
        false
    )
)

@Composable
private fun ResourceCard(resource: Resource, isSaved: Boolean, onSave: () -> Unit) {
    var showDetails by remember(resource.title) { mutableStateOf(false) }
    val uriHandler = LocalUriHandler.current
    val context = LocalContext.current
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 5.dp)
            .background(Color.White, RoundedCornerShape(12.dp)).clickable { showDetails = true }.padding(15.dp),
        verticalAlignment = Alignment.CenterVertically
    ) {
        Box(Modifier.size(42.dp).background(Color(0xFFF1F3F6), RoundedCornerShape(10.dp)), contentAlignment = Alignment.Center) {
            Icon(Icons.Outlined.Article, null, tint = Navy)
        }
        Spacer(Modifier.width(12.dp))
        Column(Modifier.weight(1f)) {
            Text(resource.title, color = MainText, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
            Spacer(Modifier.height(3.dp))
            Text(resource.organisation, color = Muted, fontSize = 11.sp, maxLines = 2)
            Spacer(Modifier.height(5.dp))
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(resource.category.uppercase(), color = Gold, fontSize = 9.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.5.sp)
                Spacer(Modifier.width(7.dp))
                Text("PREVIEW", color = Muted, fontSize = 8.sp, fontWeight = FontWeight.Bold)
            }
        }
        IconButton(onClick = onSave) {
            Icon(if (isSaved) Icons.Outlined.Bookmark else Icons.Outlined.BookmarkBorder,
                contentDescription = if (isSaved) "Remove bookmark" else "Save resource",
                tint = if (isSaved) Gold else Muted)
        }
    }
    if (showDetails) {
        AlertDialog(
            onDismissRequest = { showDetails = false },
            title = { Text(resource.title, color = Navy, fontWeight = FontWeight.Bold) },
            text = {
                Column {
                    Text(resource.organisation, color = Muted, fontSize = 12.sp)
                    Spacer(Modifier.height(10.dp))
                    Text(resource.description, color = MainText, fontSize = 13.sp)
                    Spacer(Modifier.height(12.dp))
                    Text(resource.verificationStatus.replace("_", " "), color = if (resource.verificationStatus == "LIVE") Green else Gold, fontSize = 10.sp, fontWeight = FontWeight.Bold)
                    Spacer(Modifier.height(10.dp))
                    Text("RESOURCE DETAILS", color = Navy, fontSize = 11.sp, fontWeight = FontWeight.Bold)
                    Spacer(Modifier.height(6.dp))
                    MetadataRow("Access", resource.accessType.replace("_", " "))
                    MetadataRow("Coverage", resource.coverage.replace("_", " "))
                    MetadataRow("Last verified", resource.lastVerifiedAt ?: "Not yet verified")
                    MetadataRow("Official source", resource.sourceUrl ?: "Not supplied")
                    MetadataRow("Document format", resource.documentFormat ?: "Not specified")
                    MetadataRow("Download permitted", if (resource.downloadPermitted && !resource.downloadUrl.isNullOrBlank()) "Yes" else "No / not confirmed")
                    if (!resource.caveat.isNullOrBlank()) {
                        Spacer(Modifier.height(10.dp))
                        Text("IMPORTANT NOTE", color = Navy, fontSize = 10.sp, fontWeight = FontWeight.Bold)
                        Spacer(Modifier.height(3.dp))
                        Text(resource.caveat, color = Muted, fontSize = 11.sp)
                    }
                }
            },
            confirmButton = {
                Column(horizontalAlignment = Alignment.End) {
                    if (!resource.directDocumentUrl.isNullOrBlank()) {
                        TextButton(onClick = { uriHandler.openUri(resource.directDocumentUrl) }) { Text("Open document") }
                    }
                    if (resource.downloadPermitted && !resource.downloadUrl.isNullOrBlank()) {
                        TextButton(onClick = { enqueueDocumentDownload(context, resource) }) { Text("Download document") }
                    }
                    val informationLink = resource.infoUrl ?: resource.sourceUrl
                    if (!informationLink.isNullOrBlank()) {
                        TextButton(onClick = { uriHandler.openUri(informationLink) }) { Text("Open official information") }
                    }
                    TextButton(onClick = { showDetails = false }) { Text("Close") }
                }
            }
        )
    }
}

@Composable
private fun MetadataRow(label: String, value: String) {
    Row(Modifier.fillMaxWidth().padding(vertical = 3.dp), verticalAlignment = Alignment.Top) {
        Text(label, modifier = Modifier.weight(0.38f), color = Muted, fontSize = 10.sp)
        Text(value, modifier = Modifier.weight(0.62f), color = MainText, fontSize = 10.sp)
    }
}

@Composable
private fun HomeScreen(search: String, onSearch: (String) -> Unit, saved: Set<String>, onSaved: (Set<String>) -> Unit, directoryResources: List<Resource>, onTools: () -> Unit, onExplore: () -> Unit) {
    Header("SOUTH AFRICAN PROPERTY RESEARCH")
    LazyColumn(Modifier.fillMaxSize()) {
        item {
            Column(Modifier.padding(horizontal = 20.dp).padding(top = 24.dp)) {
                Text("Property research,", color = MainText, fontSize = 27.sp, fontWeight = FontWeight.Bold)
                Text("organised.", color = Navy, fontSize = 27.sp, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(7.dp))
                Text("Free public property resources and practical offline tools.", color = Muted, fontSize = 13.sp)
            }
            Spacer(Modifier.height(19.dp))
            SearchField(search, onSearch)
            SectionHeading("Quick access", "View all") { onExplore() }
        }
        item {
            val quick = listOf(
                Triple("Property records", Icons.Outlined.Domain, "Deeds and title information"),
                Triple("Cadastral & survey", Icons.Outlined.Map, "Diagrams and survey records"),
                Triple("Municipal info", Icons.Outlined.AccountBalance, "Rates, GIS and contacts"),
                Triple("Zoning & planning", Icons.Outlined.LocationCity, "Land use and schemes")
            )
            Column(Modifier.padding(horizontal = 20.dp)) {
                quick.chunked(2).forEach { pair ->
                    Row(horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                        pair.forEach { (title, icon, desc) ->
                            Column(Modifier.weight(1f).padding(bottom = 10.dp).background(Color.White, RoundedCornerShape(12.dp)).clickable { onExplore() }.padding(13.dp)) {
                                Icon(icon, null, tint = Gold, modifier = Modifier.size(22.dp))
                                Spacer(Modifier.height(12.dp))
                                Text(title, color = MainText, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                                Spacer(Modifier.height(3.dp))
                                Text(desc, color = Muted, fontSize = 10.sp, lineHeight = 14.sp)
                            }
                        }
                    }
                }
            }
        }
        item {
            SectionHeading("Property tools")
            Row(Modifier.padding(horizontal = 20.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ToolPill("Bond calculator", Icons.Outlined.Calculate, Modifier.weight(1f), onTools)
                ToolPill("Rental yield", Icons.Outlined.HomeWork, Modifier.weight(1f), onTools)
            }
            Row(Modifier.padding(horizontal = 20.dp, vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ToolPill("Commission", Icons.Outlined.Percent, Modifier.weight(1f), onTools)
                ToolPill("Seller proceeds", Icons.Outlined.Payments, Modifier.weight(1f), onTools)
            }
        }
        item { SectionHeading("Featured resources") }
        items(directoryResources.take(3)) { resource ->
            ResourceCard(resource, resource.title in saved, {
                onSaved(if (resource.title in saved) saved - resource.title else saved + resource.title)
            })
        }
        item {
            Row(Modifier.fillMaxWidth().padding(20.dp).background(Color(0xFFEFF2F5), RoundedCornerShape(11.dp)).padding(14.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.CloudOff, null, tint = Muted)
                Spacer(Modifier.width(10.dp))
                Column {
                    Text("Offline-ready", color = MainText, fontSize = 13.sp, fontWeight = FontWeight.SemiBold)
                    Text("Saved information and tools remain available on this device.", color = Muted, fontSize = 11.sp)
                }
            }
            Spacer(Modifier.height(10.dp))
        }
    }
}

@Composable
private fun ToolPill(title: String, icon: ImageVector, modifier: Modifier = Modifier, onClick: () -> Unit = {}) {
    Row(modifier.clickable { onClick() }.background(Color.White, RoundedCornerShape(10.dp)).padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = Navy, modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(7.dp))
        Text(title, color = MainText, fontSize = 11.sp, fontWeight = FontWeight.Medium)
    }
}

@Composable
private fun ExploreScreen(search: String, onSearch: (String) -> Unit, saved: Set<String>, onSaved: (Set<String>) -> Unit, directoryResources: List<Resource>, searchResults: List<Resource>) {
    var selectedCategory by remember { mutableStateOf("All") }
    val categories = remember(directoryResources) {
        listOf("All") + directoryResources.map { it.category }.distinct().sorted()
    }
    val searchedResources = if (search.isBlank()) directoryResources else searchResults
    val visibleResources = if (selectedCategory == "All") searchedResources
        else searchedResources.filter { it.category == selectedCategory }

    Header()
    Column(Modifier.fillMaxSize()) {
        ScreenTitle("Explore", "Browse South African property resources")
        SearchField(search, onSearch)
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState())
                .padding(horizontal = 20.dp, vertical = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp)
        ) {
            categories.forEach { category ->
                FilterChip(
                    selected = selectedCategory == category,
                    onClick = { selectedCategory = category },
                    label = { Text(category, fontSize = 11.sp) },
                    colors = FilterChipDefaults.filterChipColors(
                        selectedContainerColor = Navy,
                        selectedLabelColor = Color.White
                    )
                )
            }
        }
        Text(
            "${visibleResources.size} resources",
            modifier = Modifier.padding(horizontal = 20.dp, vertical = 3.dp),
            color = Muted,
            fontSize = 11.sp,
            fontWeight = FontWeight.Medium
        )
        if (visibleResources.isEmpty()) {
            Column(
                Modifier.fillMaxWidth().padding(horizontal = 28.dp, vertical = 42.dp),
                horizontalAlignment = Alignment.CenterHorizontally
            ) {
                Icon(Icons.Outlined.SearchOff, null, tint = Muted, modifier = Modifier.size(34.dp))
                Spacer(Modifier.height(10.dp))
                Text("No matching resources", color = MainText, fontWeight = FontWeight.SemiBold)
                Text(
                    "Try another search term or clear the category filter.",
                    color = Muted,
                    fontSize = 12.sp
                )
                Spacer(Modifier.height(10.dp))
                TextButton(onClick = {
                    selectedCategory = "All"
                    onSearch("")
                }) {
                    Text("Clear filters")
                }
            }
        } else {
            LazyColumn(Modifier.fillMaxSize().padding(top = 6.dp)) {
                items(visibleResources, key = { it.title }) { resource ->
                    ResourceCard(resource, resource.title in saved, {
                        onSaved(if (resource.title in saved) saved - resource.title else saved + resource.title)
                    })
                }
            }
        }
    }
}

private fun calculateTransferDuty(value: Double): Double = when {
    value <= 1_210_000.0 -> 0.0
    value <= 1_663_800.0 -> (value - 1_210_000.0) * 0.03
    value <= 2_329_300.0 -> 13_614.0 + (value - 1_663_800.0) * 0.06
    value <= 2_994_800.0 -> 53_544.0 + (value - 2_329_300.0) * 0.08
    value <= 13_310_000.0 -> 106_784.0 + (value - 2_994_800.0) * 0.11
    else -> 1_241_456.0 + (value - 13_310_000.0) * 0.13
}

@Composable
private fun ToolsScreen() {
    var selected by remember { mutableStateOf("Bond repayment") }
    var amount by remember { mutableStateOf("1500000") }
    var rate by remember { mutableStateOf("11.0") }
    var years by remember { mutableStateOf("20") }
    var monthlyRent by remember { mutableStateOf("12000") }
    var commission by remember { mutableStateOf("5") }
    var vat by remember { mutableStateOf(true) }
    var saleSubjectToVat by remember { mutableStateOf(false) }
    val principal = amount.toDoubleOrNull()?.takeIf { it >= 0.0 } ?: 0.0
    val annualRateValue = rate.toDoubleOrNull()?.takeIf { it in 0.0..100.0 }
    val annualRate = (annualRateValue ?: 0.0) / 1200.0
    val yearsValue = years.toIntOrNull()?.takeIf { it in 1..50 } ?: 0
    val months = yearsValue * 12
    val bondPayment = if (months == 0) 0.0 else if (annualRate == 0.0) principal / months else {
        val factor = Math.pow(1.0 + annualRate, months.toDouble())
        principal * annualRate * factor / (factor - 1.0)
    }
    val rent = monthlyRent.toDoubleOrNull()?.takeIf { it >= 0.0 } ?: 0.0
    val price = principal
    val commissionValue = commission.toDoubleOrNull()?.takeIf { it in 0.0..100.0 } ?: 0.0
    val commissionRate = commissionValue / 100.0
    val commissionBase = price * commissionRate
    val commissionTotal = commissionBase * if (vat) 1.15 else 1.0
    val transferDuty = if (saleSubjectToVat) 0.0 else calculateTransferDuty(price)
    val money = { value: Double -> "R " + "%,.2f".format(java.util.Locale("en", "ZA"), value) }
    val uriHandler = LocalUriHandler.current

    Header()
    LazyColumn {
        item {
            ScreenTitle("Property tools", "Practical estimates calculated on your device")
            Column(Modifier.padding(horizontal = 20.dp)) {
                Text("Choose a calculator", color = Muted, fontSize = 11.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(8.dp))
                val options = listOf("Bond repayment", "Commission", "Rental yield", "Seller proceeds", "Transfer duty")
                options.chunked(2).forEach { row ->
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.fillMaxWidth()) {
                        row.forEach { option ->
                            val active = selected == option
                            Text(option, modifier = Modifier.weight(1f).clickable { selected = option }
                                .background(if (active) Navy else Color.White, RoundedCornerShape(9.dp))
                                .padding(horizontal = 10.dp, vertical = 13.dp),
                                color = if (active) Color.White else MainText, fontSize = 12.sp,
                                fontWeight = FontWeight.SemiBold)
                        }
                        if (row.size == 1) Spacer(Modifier.weight(1f))
                    }
                    Spacer(Modifier.height(8.dp))
                }
            }
        }
        item {
            Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 6.dp)
                .background(Color.White, RoundedCornerShape(14.dp)).padding(16.dp)) {
                Text(selected, color = Navy, fontSize = 18.sp, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(5.dp))
                Text("Enter your figures below. Calculations run locally; no account or internet connection is required.",
                    color = Muted, fontSize = 11.sp)
                Spacer(Modifier.height(16.dp))
                when (selected) {
                    "Bond repayment" -> {
                        CalculatorInput("Loan amount (R)", amount) { amount = it }
                        CalculatorInput("Annual interest rate (%)", rate) { rate = it }
                        CalculatorInput("Loan term (years, 1–50)", years) { years = it }
                        if (annualRateValue == null || yearsValue == 0) {
                            Text("Enter an interest rate from 0–100% and a loan term from 1–50 years.", color = Color(0xFFB77A22), fontSize = 10.sp)
                        }
                        ResultPanel("Estimated monthly repayment", if (months == 0) "Enter a valid loan term" else money(bondPayment))
                        Text("Excludes bank fees, insurance, rates and other ownership costs. Actual lender terms may differ.",
                            color = Muted, fontSize = 10.sp)
                    }
                    "Commission" -> {
                        CalculatorInput("Property sale price (R)", amount) { amount = it }
                        CalculatorInput("Commission rate (%)", commission) { commission = it }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = vat, onCheckedChange = { vat = it })
                            Text("Include 15% VAT", color = MainText, fontSize = 12.sp)
                        }
                        ResultPanel("Commission amount", money(commissionBase))
                        ResultPanel("Total including VAT", money(commissionTotal))
                        Text("Confirm the agreed commission rate and applicable VAT treatment with the parties.", color = Muted, fontSize = 10.sp)
                    }
                    "Rental yield" -> {
                        CalculatorInput("Property purchase value (R)", amount) { amount = it }
                        CalculatorInput("Monthly rental income (R)", monthlyRent) { monthlyRent = it }
                        val grossYield = if (price > 0) rent * 12 / price * 100 else 0.0
                        ResultPanel("Gross annual rental yield", if (price <= 0) "Enter a purchase value" else "%.2f%%".format(java.util.Locale.US, grossYield))
                        Text("Gross yield excludes vacancies, levies, rates, maintenance, management fees and finance costs.",
                            color = Muted, fontSize = 10.sp)
                    }
                    "Seller proceeds" -> {
                        CalculatorInput("Expected sale price (R)", amount) { amount = it }
                        CalculatorInput("Selling costs / bond settlement (R)", monthlyRent) { monthlyRent = it }
                        CalculatorInput("Commission rate (%)", commission) { commission = it }
                        val costs = rent + commissionTotal
                        ResultPanel("Estimated proceeds before other costs", money(price - costs))
                        Text("Commission VAT setting above applies here. Excludes tax, cancellation fees and other settlement adjustments.",
                            color = Muted, fontSize = 10.sp)
                    }
                    else -> {
                        CalculatorInput("Property value / consideration (R)", amount) { amount = it }
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Checkbox(checked = saleSubjectToVat, onCheckedChange = { saleSubjectToVat = it })
                            Text("Sale is subject to VAT", color = MainText, fontSize = 12.sp)
                        }
                        ResultPanel("Estimated transfer duty", money(transferDuty))
                        Text(
                            if (saleSubjectToVat) "A transaction subject to VAT is generally exempt from transfer duty. Confirm that the transaction qualifies before relying on this estimate."
                            else "Uses SARS progressive rates for acquisitions on or after 1 April 2025. Rates and thresholds must be checked for the agreement date.",
                            color = Muted, fontSize = 10.sp, lineHeight = 15.sp
                        )
                        TextButton(onClick = { uriHandler.openUri("https://www.sars.gov.za/tax-rates/transfer-duty/") }) {
                            Text("View official SARS rates")
                        }
                    }
                }
            }
        }
        item {
            Column(Modifier.padding(20.dp)) {
                Text("Important", color = MainText, fontSize = 12.sp, fontWeight = FontWeight.SemiBold)
                Text("These are indicative calculations, not financial, tax or legal advice. Transfer duty depends on the acquisition date, consideration or fair value and transaction-specific exemptions. Conveyancing fees and other costs are not included.",
                    color = Muted, fontSize = 11.sp, lineHeight = 16.sp)
            }
        }
    }
}

@Composable
private fun CalculatorInput(label: String, value: String, onValue: (String) -> Unit) {
    Column(Modifier.fillMaxWidth().padding(bottom = 12.dp)) {
        Text(label, color = Muted, fontSize = 11.sp, fontWeight = FontWeight.Medium)
        Spacer(Modifier.height(5.dp))
        androidx.compose.material3.OutlinedTextField(
            value = value, onValueChange = { onValue(it.filter { c -> c.isDigit() || c == '.' }) },
            modifier = Modifier.fillMaxWidth(), singleLine = true,
            textStyle = androidx.compose.ui.text.TextStyle(color = MainText, fontSize = 14.sp),
            shape = RoundedCornerShape(9.dp)
        )
    }
}

@Composable
private fun ResultPanel(label: String, value: String) {
    Column(Modifier.fillMaxWidth().padding(vertical = 6.dp).background(Color(0xFFF3F5F7), RoundedCornerShape(9.dp)).padding(13.dp)) {
        Text(label, color = Muted, fontSize = 10.sp)
        Spacer(Modifier.height(3.dp))
        Text(value, color = Navy, fontSize = 20.sp, fontWeight = FontWeight.Bold)
    }
}

@Composable
private fun SavedScreen(saved: Set<String>, onSaved: (Set<String>) -> Unit, directoryResources: List<Resource>) {
    Header()
    Column {
        ScreenTitle("Saved", "Your bookmarked resources on this device")
        if (saved.isEmpty()) {
            Column(Modifier.fillMaxWidth().padding(36.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                Icon(Icons.Outlined.Bookmarks, null, tint = Muted, modifier = Modifier.size(42.dp))
                Spacer(Modifier.height(12.dp))
                Text("Nothing saved yet", color = MainText, fontWeight = FontWeight.SemiBold)
                Text("Bookmark resources to keep them close at hand.", color = Muted, fontSize = 12.sp)
            }
        } else {
            directoryResources.filter { it.title in saved }.forEach { resource ->
                ResourceCard(resource, true, { onSaved(saved - resource.title) })
            }
        }
    }
}


@Composable
private fun ResourceLibraryScreen(
    title: String,
    supporting: String,
    resources: List<Resource>,
    saved: Set<String>,
    onSaved: (Set<String>) -> Unit,
    onBack: () -> Unit,
    showCategoryFilters: Boolean = true
) {
    var query by remember(title) { mutableStateOf("") }
    var selectedCategory by remember(title) { mutableStateOf("All categories") }
    var selectedAccess by remember(title) { mutableStateOf("All access") }
    val categories = listOf("All categories") + resources.map { it.category }.distinct().sorted()
    val accessOptions = listOf("All access", "Free access", "Paid / fees", "Registration", "Request from authority")
    val filtered = resources.filter { resource ->
        val textMatch = query.isBlank() || resource.title.contains(query, ignoreCase = true) ||
            resource.organisation.contains(query, ignoreCase = true) ||
            resource.description.contains(query, ignoreCase = true) || resource.category.contains(query, ignoreCase = true)
        val categoryMatch = selectedCategory == "All categories" || resource.category == selectedCategory
        val access = resource.accessType.uppercase()
        val accessMatch = when (selectedAccess) {
            "Free access" -> access.contains("FREE") || access.contains("PUBLIC")
            "Paid / fees" -> access.contains("PAID") || access.contains("FEE")
            "Registration" -> access.contains("REGISTRATION")
            "Request from authority" -> access.contains("REQUEST")
            else -> true
        }
        textMatch && categoryMatch && accessMatch
    }
    Header()
    LazyColumn(Modifier.fillMaxSize()) {
        item {
            Column(Modifier.padding(horizontal = 20.dp)) {
                TextButton(onClick = onBack, contentPadding = PaddingValues(0.dp)) {
                    Icon(Icons.Outlined.ArrowBack, contentDescription = null, modifier = Modifier.size(16.dp))
                    Spacer(Modifier.width(5.dp))
                    Text("Back to More")
                }
            }
            ScreenTitle(title, supporting)
            SearchField(query, { query = it })
            Spacer(Modifier.height(10.dp))
            Text(filtered.size.toString() + if (filtered.size == 1) " resource" else " resources",
                modifier = Modifier.padding(horizontal = 20.dp, vertical = 8.dp), color = Muted, fontSize = 11.sp)
        }
        if (showCategoryFilters && categories.size > 1) {
            item {
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp),
                    horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                    categories.forEach { category ->
                        FilterChip(selected = selectedCategory == category, onClick = { selectedCategory = category },
                            label = { Text(category, fontSize = 10.sp) })
                    }
                }
            }
        }
        item {
            Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 8.dp),
                horizontalArrangement = Arrangement.spacedBy(7.dp)) {
                accessOptions.forEach { access ->
                    FilterChip(selected = selectedAccess == access, onClick = { selectedAccess = access },
                        label = { Text(access, fontSize = 10.sp) })
                }
            }
        }
        if (filtered.isEmpty()) {
            item {
                Column(Modifier.fillMaxWidth().padding(32.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Icon(Icons.Outlined.Description, contentDescription = null, tint = Muted, modifier = Modifier.size(36.dp))
                    Spacer(Modifier.height(10.dp))
                    Text("No matching documents", color = MainText, fontWeight = FontWeight.SemiBold)
                    Text("Try another search or clear the filters.", color = Muted, fontSize = 12.sp)
                    TextButton(onClick = { query = ""; selectedCategory = "All categories"; selectedAccess = "All access" }) { Text("Clear filters") }
                }
            }
        } else {
            items(filtered, key = { it.title }) { resource ->
                ResourceCard(resource, resource.title in saved, {
                    onSaved(if (resource.title in saved) saved - resource.title else saved + resource.title)
                })
            }
        }
        item {
            Text("Documents open from their original publisher. PropertyDesk does not reproduce restricted material. Check amendments and current regulations before relying on an Act.",
                modifier = Modifier.padding(20.dp), color = Muted, fontSize = 10.sp, lineHeight = 15.sp)
        }
    }
}
@Composable
private fun MoreScreen(onOpen: (String) -> Unit) {
    Header()
    LazyColumn {
        item { ScreenTitle("More", "Reference areas and app information") }
        items(listOf("Legislation & compliance", "Transaction reference library", "Document Centre", "Suburb & area intelligence", "Professional directory", "Research map", "Sources & verification", "Offline storage", "About PropertyDesk")) { item ->
            val available = item == "Legislation & compliance" || item == "Document Centre"
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 4.dp)
                    .background(Color.White, RoundedCornerShape(10.dp))
                    .clickable(enabled = available) { onOpen(item) }
                    .padding(16.dp),
                verticalAlignment = Alignment.CenterVertically
            ) {
                Icon(Icons.Outlined.FolderOpen, null, tint = if (available) Gold else Navy)
                Spacer(Modifier.width(12.dp))
                Text(item, modifier = Modifier.weight(1f), color = MainText, fontSize = 13.sp)
                Text(if (available) "Open" else "Planned", color = if (available) Green else Muted, fontSize = 10.sp)
            }
        }
        item {
            Text("PropertyDesk • Version 0.1.0", color = Muted, fontSize = 11.sp,
                modifier = Modifier.fillMaxWidth().padding(24.dp))
        }
    }
}
