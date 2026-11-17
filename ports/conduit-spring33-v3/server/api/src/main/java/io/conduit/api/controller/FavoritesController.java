package io.conduit.api.controller;

import io.conduit.api.response.ArticleAssembler;
import io.conduit.api.response.SingleArticleResponse;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleService;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

/** Favorite and unfavorite an article by slug, idempotently (RULE-023); both need a token. */
@RestController
public class FavoritesController {

  private final ArticleService articles;
  private final ArticleAssembler assembler;

  public FavoritesController(ArticleService articles, ArticleAssembler assembler) {
    this.articles = articles;
    this.assembler = assembler;
  }

  @PostMapping("/api/articles/{slug}/favorite")
  public SingleArticleResponse favorite(
      @AuthenticationPrincipal User current, @PathVariable String slug) {
    return assembler.single(articles.favorite(current, slug), current);
  }

  @DeleteMapping("/api/articles/{slug}/favorite")
  public SingleArticleResponse unfavorite(
      @AuthenticationPrincipal User current, @PathVariable String slug) {
    return assembler.single(articles.unfavorite(current, slug), current);
  }
}
