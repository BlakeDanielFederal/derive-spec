package io.conduit.api.request;

import io.conduit.core.repository.ArticleFilter;
import jakarta.validation.constraints.PositiveOrZero;

/**
 * The query parameters of GET /api/articles (RULE-045): the optional tag, author and favorited
 * filters and the offset and limit. A blank value counts as absent, as legacy treats it; offset and
 * limit, when given, are non-negative integers (anything else is a 400).
 */
public record ArticleListParams(
    String tag,
    String author,
    String favorited,
    @PositiveOrZero Integer offset,
    @PositiveOrZero Integer limit) {

  public ArticleFilter filter() {
    return new ArticleFilter(given(tag), given(author), given(favorited));
  }

  private static String given(String value) {
    return value == null || value.isBlank() ? null : value;
  }
}
