package io.conduit.api.response;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleDetails;
import io.conduit.core.service.ArticleService;
import java.util.List;
import org.springframework.stereotype.Component;

/**
 * Builds the article response records. The tag names, favorite counts and favorite flags of a whole
 * page come from one batched query each ({@link ArticleService#describe(List, User)}), and authors
 * are loaded with the articles, so a page costs a fixed number of queries.
 */
@Component
public class ArticleAssembler {

  private final ArticleService articles;

  public ArticleAssembler(ArticleService articles) {
    this.articles = articles;
  }

  /** One article; {@code favorited} is computed for the viewer. */
  public SingleArticleResponse single(Article article, User viewer) {
    return new SingleArticleResponse(view(articles.describe(article, viewer)));
  }

  /**
   * A list. Legacy renders lists without the viewer, so {@code favorited} is false in every list
   * entry (kept as the contract).
   */
  public MultipleArticlesResponse multiple(List<Article> page) {
    return MultipleArticlesResponse.of(
        articles.describe(page, null).stream().map(ArticleAssembler::view).toList());
  }

  static ArticleView view(ArticleDetails details) {
    Article a = details.article();
    return new ArticleView(
        a.getTitle(),
        a.getSlug(),
        a.getDescription(),
        a.getBody(),
        a.getCreatedAt(),
        a.getUpdatedAt(),
        UserView.of(a.getAuthor()),
        details.favorited(),
        details.favoritesCount(),
        details.tagList());
  }
}
