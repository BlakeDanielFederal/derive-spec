package io.conduit.api.response;

/** {@code {"article": {...}}}: create, show, update, favorite and unfavorite. */
public record SingleArticleResponse(ArticleView article) {}
