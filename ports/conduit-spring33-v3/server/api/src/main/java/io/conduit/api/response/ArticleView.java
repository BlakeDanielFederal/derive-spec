package io.conduit.api.response;

import com.fasterxml.jackson.annotation.JsonProperty;
import java.time.Instant;
import java.util.List;

/**
 * An article as every article endpoint renders it: its own fields (never the id or user id), the
 * author as the public user, whether the viewer favorited it, the favorite count and the tag names.
 */
public record ArticleView(
    String title,
    String slug,
    String description,
    String body,
    @JsonProperty("created_at") Instant createdAt,
    @JsonProperty("updated_at") Instant updatedAt,
    UserView author,
    boolean favorited,
    long favoritesCount,
    List<String> tagList) {}
