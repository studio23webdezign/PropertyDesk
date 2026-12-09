package com.propertydesk.data

import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

/**
 * A public-information directory record. Preview records must not be treated as verified sources.
 * Dates use ISO-8601 (yyyy-MM-dd); null means the source has not yet been verified.
 */
@Entity(
    tableName = "resource_catalogue",
    indices = [Index("category"), Index("verificationStatus"), Index("title")]
)
data class ResourceEntity(
    @PrimaryKey val id: String,
    val title: String,
    val organisation: String,
    val category: String,
    val description: String,
    val sourceUrl: String? = null,
    val directDocumentUrl: String? = null,
    val downloadUrl: String? = null,
    val infoUrl: String? = null,
    val documentFormat: String? = null,
    val downloadPermitted: Boolean = false,
    val accessType: String = "PUBLIC",
    val coverage: String = "SOUTH_AFRICA",
    val verificationStatus: String = "PREVIEW",
    val lastVerifiedAt: String? = null,
    val caveat: String? = null
)
