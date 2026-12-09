package com.propertydesk.data

import androidx.room.Database
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(
    entities = [ResourceEntity::class],
    version = 2,
    exportSchema = false
)
abstract class PropertyDeskDatabase : RoomDatabase() {
    abstract fun resourceDao(): ResourceDao

    companion object {
        val MIGRATION_1_2: Migration = object : Migration(1, 2) {
            override fun migrate(database: SupportSQLiteDatabase) {
                database.execSQL("ALTER TABLE resource_catalogue ADD COLUMN directDocumentUrl TEXT")
                database.execSQL("ALTER TABLE resource_catalogue ADD COLUMN downloadUrl TEXT")
                database.execSQL("ALTER TABLE resource_catalogue ADD COLUMN infoUrl TEXT")
                database.execSQL("ALTER TABLE resource_catalogue ADD COLUMN documentFormat TEXT")
                database.execSQL("ALTER TABLE resource_catalogue ADD COLUMN downloadPermitted INTEGER NOT NULL DEFAULT 0")
            }
        }
    }
}
