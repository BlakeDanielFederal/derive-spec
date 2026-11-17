package io.conduit.core.service;

import io.conduit.core.model.Article;
import java.util.List;

/**
 * An article with what its representation needs besides its own row: tag names in stored order, the
 * number of favorite records and whether the viewer favorited it.
 */
public record ArticleDetails(
    Article article, List<String> tagList, long favoritesCount, boolean favorited) {}
