package com.propertydesk

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

private val Navy = Color(0xFF17263A)
private val DeepNavy = Color(0xFF101C2B)
private val Gold = Color(0xFFB88A45)
private val AppBg = Color(0xFFF5F6F8)
private val Border = Color(0xFFE3E7ED)
private val MainText = Color(0xFF202B38)
private val Muted = Color(0xFF687587)
private val Green = Color(0xFF24845B)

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
    var saved by remember { mutableStateOf(setOf<String>()) }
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
                    Destination.Home -> HomeScreen(search, { search = it }, saved, { saved = it })
                    Destination.Explore -> ExploreScreen(search, { search = it }, saved, { saved = it })
                    Destination.Tools -> ToolsScreen()
                    Destination.Saved -> SavedScreen(saved, { saved = it })
                    Destination.More -> MoreScreen()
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

private data class Resource(val title: String, val organisation: String, val category: String, val description: String)

private val resources = listOf(
    Resource("Deeds Registry", "Department of Agriculture, Land Reform and Rural Development", "National records", "Official deeds registration information and access guidance."),
    Resource("Chief Surveyor-General", "Department of Agriculture, Land Reform and Rural Development", "Cadastral & survey", "Survey records, diagrams and cadastral information."),
    Resource("Municipal valuation rolls", "Local municipalities", "Municipal information", "Find municipal valuation roll and property rates resources."),
    Resource("Spatial Planning & Land Use", "Municipal planning authorities", "Zoning & planning", "Planning schemes, land-use applications and spatial frameworks.")
)

@Composable
private fun ResourceCard(resource: Resource, isSaved: Boolean, onSave: () -> Unit, onOpen: () -> Unit = {}) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 5.dp)
            .background(Color.White, RoundedCornerShape(12.dp)).clickable { onOpen() }.padding(15.dp),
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
            Text(resource.category.uppercase(), color = Gold, fontSize = 9.sp, fontWeight = FontWeight.Bold, letterSpacing = 0.5.sp)
        }
        IconButton(onClick = onSave) {
            Icon(if (isSaved) Icons.Outlined.Bookmark else Icons.Outlined.BookmarkBorder,
                contentDescription = if (isSaved) "Remove bookmark" else "Save resource",
                tint = if (isSaved) Gold else Muted)
        }
    }
}

@Composable
private fun HomeScreen(search: String, onSearch: (String) -> Unit, saved: Set<String>, onSaved: (Set<String>) -> Unit) {
    Header("SOUTH AFRICAN PROPERTY RESEARCH")
    LazyColumn(Modifier.fillMaxSize()) {
        item {
            Column(Modifier.padding(horizontal = 20.dp).padding(top = 24.dp)) {
                Text("Property research,", color = MainText, fontSize = 27.sp, fontWeight = FontWeight.Bold)
                Text("organised.", color = Navy, fontSize = 27.sp, fontWeight = FontWeight.Bold)
                Spacer(Modifier.height(7.dp))
                Text("Your reference point for public property information.", color = Muted, fontSize = 13.sp)
            }
            Spacer(Modifier.height(19.dp))
            SearchField(search, onSearch)
            SectionHeading("Quick access", "View all") { }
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
                            Column(Modifier.weight(1f).padding(bottom = 10.dp).background(Color.White, RoundedCornerShape(12.dp)).padding(13.dp)) {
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
                ToolPill("Bond calculator", Icons.Outlined.Calculate, Modifier.weight(1f))
                ToolPill("Transfer duty", Icons.Outlined.ReceiptLong, Modifier.weight(1f))
            }
            Row(Modifier.padding(horizontal = 20.dp, vertical = 8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                ToolPill("Commission", Icons.Outlined.Percent, Modifier.weight(1f))
                ToolPill("Seller proceeds", Icons.Outlined.Payments, Modifier.weight(1f))
            }
        }
        item { SectionHeading("Featured resources") }
        items(resources.take(3)) { resource ->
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
private fun ToolPill(title: String, icon: ImageVector, modifier: Modifier = Modifier) {
    Row(modifier.background(Color.White, RoundedCornerShape(10.dp)).padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, null, tint = Navy, modifier = Modifier.size(18.dp))
        Spacer(Modifier.width(7.dp))
        Text(title, color = MainText, fontSize = 11.sp, fontWeight = FontWeight.Medium)
    }
}

@Composable
private fun ExploreScreen(search: String, onSearch: (String) -> Unit, saved: Set<String>, onSaved: (Set<String>) -> Unit) {
    Header()
    Column {
        ScreenTitle("Explore", "Browse South African property resources")
        SearchField(search, onSearch)
        LazyColumn(Modifier.fillMaxSize().padding(top = 10.dp)) {
            items(resources.filter { search.isBlank() || (it.title + it.organisation + it.category).contains(search, true) }) { resource ->
                ResourceCard(resource, resource.title in saved, {
                    onSaved(if (resource.title in saved) saved - resource.title else saved + resource.title)
                })
            }
            item { SectionHeading("More directories") }
            items(listOf("Property market research", "Legislation & compliance", "Transaction reference library", "Document centre", "Suburb & area intelligence", "Professional directory", "Research map")) { name ->
                Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 4.dp).background(Color.White, RoundedCornerShape(10.dp)).padding(15.dp), verticalAlignment = Alignment.CenterVertically) {
                    Icon(Icons.Outlined.FolderOpen, null, tint = Navy)
                    Spacer(Modifier.width(12.dp))
                    Text(name, modifier = Modifier.weight(1f), color = MainText, fontSize = 13.sp, fontWeight = FontWeight.Medium)
                    Text("Planned", color = Muted, fontSize = 10.sp)
                }
            }
        }
    }
}

@Composable
private fun ToolsScreen() {
    Header()
    LazyColumn {
        item { ScreenTitle("Property tools", "Calculators and practical estimates") }
        items(listOf(
            "Bond repayment calculator" to "Estimate monthly repayments from loan amount, rate and term.",
            "Affordability calculator" to "Estimate a purchase budget from income and expenses.",
            "Transfer duty estimator" to "Estimate duty using an effective-dated SARS schedule.",
            "Bond registration estimate" to "Plan for indicative registration-related costs.",
            "Commission calculator" to "Calculate commission with optional VAT.",
            "Seller proceeds" to "Estimate net proceeds after selected costs.",
            "Rental yield" to "Calculate gross and net rental yield."
        )) { (title, desc) ->
            Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 5.dp).background(Color.White, RoundedCornerShape(12.dp)).padding(15.dp)) {
                Text(title, color = MainText, fontSize = 14.sp, fontWeight = FontWeight.SemiBold)
                Spacer(Modifier.height(4.dp))
                Text(desc, color = Muted, fontSize = 12.sp)
                Spacer(Modifier.height(8.dp))
                Text("Calculator planned for next implementation step", color = Gold, fontSize = 10.sp, fontWeight = FontWeight.Medium)
            }
        }
    }
}

@Composable
private fun SavedScreen(saved: Set<String>, onSaved: (Set<String>) -> Unit) {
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
            resources.filter { it.title in saved }.forEach { resource ->
                ResourceCard(resource, true, { onSaved(saved - resource.title) })
            }
        }
    }
}

@Composable
private fun MoreScreen() {
    Header()
    LazyColumn {
        item { ScreenTitle("More", "Reference areas and app information") }
        items(listOf("Legislation & compliance", "Transaction reference library", "Document centre", "Suburb & area intelligence", "Professional directory", "Research map", "Sources & verification", "Offline storage", "About PropertyDesk")) { item ->
            Row(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 4.dp).background(Color.White, RoundedCornerShape(10.dp)).padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.FolderOpen, null, tint = Navy)
                Spacer(Modifier.width(12.dp))
                Text(item, modifier = Modifier.weight(1f), color = MainText, fontSize = 13.sp)
                Icon(Icons.Outlined.ChevronRight, null, tint = Muted)
            }
        }
        item {
            Text("PropertyDesk • Version 0.1.0", color = Muted, fontSize = 11.sp,
                modifier = Modifier.fillMaxWidth().padding(24.dp))
        }
    }
}
