package io.conduit.api.response;

import java.util.List;

/**
 * {@code {"articles": [...], "articlesCount": n}}: the list and the feed. The count is the number
 * of articles in this response, after paging, as in legacy (RULE-033 open question).
 */
public record MultipleArticlesResponse(List<ArticleView> articles, int articlesCount) {

  public static MultipleArticlesResponse of(List<ArticleView> articles) {
    return new MultipleArticlesResponse(articles, articles.size());
  }
}
