package io.conduit.core.service;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import java.util.List;

/**
 * An article with everything its representation needs, read inside the transaction: the author, the
 * tag names in attachment order, the favorite count and whether the viewer favorited it.
 */
public record ArticleDetails(
    Article article, User author, List<String> tagList, long favoritesCount, boolean favorited) {}
