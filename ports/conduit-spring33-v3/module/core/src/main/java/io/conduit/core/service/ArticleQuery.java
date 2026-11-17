package io.conduit.core.service;

/**
 * Article list filters (RULE-033): tag name, author username and the username of a user who
 * favorited the article, each applied when given. Offset and limit page the list only when both are
 * given; one alone is ignored.
 */
public record ArticleQuery(
    String tag, String author, String favorited, Integer offset, Integer limit) {

  public static ArticleQuery all() {
    return new ArticleQuery(null, null, null, null, null);
  }

  public boolean paged() {
    return offset != null && limit != null;
  }
}
