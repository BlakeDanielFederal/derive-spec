package io.conduit.api.controller;

import io.conduit.api.response.ArticleAssembler;
import io.conduit.api.response.SingleArticleResponse;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleService;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * Favorites by slug (RULE-034): POST favorites, DELETE unfavorites; both need a token and answer
 * 200 with the article as the acting user sees it (RULE-022). An unknown slug answers 500, the
 * legacy outcome (see ApiExceptionHandler).
 */
@RestController
@RequestMapping("/api/articles/{slug}/favorite")
public class FavoritesController {

  private final ArticleService articles;

  public FavoritesController(ArticleService articles) {
    this.articles = articles;
  }

  @PostMapping
  public SingleArticleResponse favorite(
      @AuthenticationPrincipal User user, @PathVariable String slug) {
    return ArticleAssembler.single(articles.favorite(slug, user));
  }

  @DeleteMapping
  public SingleArticleResponse unfavorite(
      @AuthenticationPrincipal User user, @PathVariable String slug) {
    return ArticleAssembler.single(articles.unfavorite(slug, user));
  }
}
