package io.conduit.api.request;

import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;

/** POST /api/articles and PUT /api/articles/:slug: {@code {"article": {...}}}. */
public record WriteArticleRequest(@NotNull @Valid ArticleParams article) {}
