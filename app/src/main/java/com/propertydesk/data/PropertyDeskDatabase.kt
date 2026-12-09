package com.propertydesk.data

import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [ResourceEntity::class],
    version = 1,
    exportSchema = false
)
abstract class PropertyDeskDatabase : RoomDatabase() {
    abstract fun resourceDao(): ResourceDao
}
