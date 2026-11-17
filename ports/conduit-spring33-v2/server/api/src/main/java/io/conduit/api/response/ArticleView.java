package io.conduit.api.response;

import com.fasterxml.jackson.annotation.JsonFormat;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.Instant;
import java.util.List;

/**
 * The legacy article representation: the article's own columns except id and user_id, the author
 * (public user fields), whether the viewer favorited it, the favorite count and the tag names.
 * Timestamps are UTC ISO-8601 with milliseconds.
 */
public record ArticleView(
    String title,
    String slug,
    String description,
    String body,
    @JsonProperty("created_at")
        @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", timezone = "UTC")
        Instant createdAt,
    @JsonProperty("updated_at")
        @JsonFormat(pattern = "yyyy-MM-dd'T'HH:mm:ss.SSS'Z'", timezone = "UTC")
        Instant updatedAt,
    UserView author,
    boolean favorited,
    long favoritesCount,
    List<String> tagList) {}
