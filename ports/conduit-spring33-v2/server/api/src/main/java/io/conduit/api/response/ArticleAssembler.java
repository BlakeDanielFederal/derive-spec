package io.conduit.api.response;

import io.conduit.core.model.Article;
import io.conduit.core.service.ArticleDetails;
import java.util.List;

/**
 * Builds article response records from {@link ArticleDetails}, which the domain service loads in a
 * bounded number of queries; nothing here touches the database.
 */
public final class ArticleAssembler {

  private ArticleAssembler() {}

  public static ArticleView view(ArticleDetails details) {
    Article article = details.article();
    return new ArticleView(
        article.getTitle(),
        article.getSlug(),
        article.getDescription(),
        article.getBody(),
        article.getCreatedAt(),
        article.getUpdatedAt(),
        UserView.of(details.author()),
        details.favorited(),
        details.favoritesCount(),
        details.tagList());
  }

  public static MultipleArticlesResponse multiple(List<ArticleDetails> list) {
    return MultipleArticlesResponse.of(list.stream().map(ArticleAssembler::view).toList());
  }

  public static SingleArticleResponse single(ArticleDetails details) {
    return new SingleArticleResponse(view(details));
  }
}
