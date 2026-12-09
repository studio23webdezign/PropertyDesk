package com.propertydesk.data

import android.content.Context
import androidx.room.Room

object PropertyDeskDatabaseProvider {
    @Volatile
    private var instance: PropertyDeskDatabase? = null

    fun get(context: Context): PropertyDeskDatabase =
        instance ?: synchronized(this) {
            instance ?: Room.databaseBuilder(
                context.applicationContext,
                PropertyDeskDatabase::class.java,
                "propertydesk.db"
            ).build().also { instance = it }
        }
}
