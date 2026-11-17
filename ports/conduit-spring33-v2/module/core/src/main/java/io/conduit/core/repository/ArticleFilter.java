package io.conduit.core.repository;

/**
 * The optional filters of the article list (RULE-045, RULE-058): each one that is not null narrows
 * the list by an exact match: a tag name, the author's username, or the username of a user who
 * favorited the article. The filters combine with AND.
 */
public record ArticleFilter(String tag, String author, String favorited) {

  public static final ArticleFilter NONE = new ArticleFilter(null, null, null);
}
