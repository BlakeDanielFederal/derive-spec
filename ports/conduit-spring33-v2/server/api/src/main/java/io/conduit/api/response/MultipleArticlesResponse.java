package io.conduit.api.response;

import java.util.List;

/**
 * {@code {"articles": [...], "articlesCount": n}}: the article list and the feed. The count is the
 * number of articles returned (after paging), as legacy reports it (RULE-045).
 */
public record MultipleArticlesResponse(List<ArticleView> articles, int articlesCount) {

  public static MultipleArticlesResponse of(List<ArticleView> articles) {
    return new MultipleArticlesResponse(articles, articles.size());
  }
}
