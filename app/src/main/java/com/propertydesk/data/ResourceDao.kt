package com.propertydesk.data

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface ResourceDao {
    @Query("SELECT * FROM resource_catalogue ORDER BY category, title")
    fun observeAll(): Flow<List<ResourceEntity>>

    @Query("""
        SELECT * FROM resource_catalogue
        WHERE (:query = '' OR title LIKE '%' || :query || '%'
            OR organisation LIKE '%' || :query || '%'
            OR category LIKE '%' || :query || '%'
            OR description LIKE '%' || :query || '%'
            OR coverage LIKE '%' || :query || '%'
            OR accessType LIKE '%' || :query || '%')
        ORDER BY title
    """)
    fun search(query: String): Flow<List<ResourceEntity>>

    @Query("SELECT * FROM resource_catalogue WHERE id = :id LIMIT 1")
    suspend fun findById(id: String): ResourceEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(resources: List<ResourceEntity>)

    @Query("DELETE FROM resource_catalogue WHERE id = :id")
    suspend fun deleteById(id: String)

    @Query("SELECT COUNT(*) FROM resource_catalogue")
    suspend fun count(): Int
}
