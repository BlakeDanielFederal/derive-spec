package io.conduit.api.controller;

import io.conduit.api.request.ArticleParams;
import io.conduit.api.request.WriteArticleRequest;
import io.conduit.api.response.ArticleAssembler;
import io.conduit.api.response.SingleArticleResponse;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleChanges;
import io.conduit.core.service.ArticleDraft;
import io.conduit.core.service.ArticleService;
import jakarta.validation.Valid;
import java.util.List;
import java.util.Map;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Article authoring by slug (RULE-021, 057, 004, 019). Every route needs a token. Create answers
 * 200 (not 201) and delete 204, as legacy; a non-owner gets 401 and an unknown slug 500 (see
 * ApiExceptionHandler).
 */
@RestController
public class ArticlesController {

  private final ArticleService articles;

  public ArticlesController(ArticleService articles) {
    this.articles = articles;
  }

  @PostMapping("/api/articles")
  public SingleArticleResponse create(
      @AuthenticationPrincipal User user, @Valid @RequestBody WriteArticleRequest request) {
    ArticleParams p = request.article();
    return ArticleAssembler.single(
        articles.create(user, new ArticleDraft(p.title(), p.description(), p.body(), p.tagList())));
  }

  @GetMapping("/api/articles/{slug}")
  public SingleArticleResponse show(@AuthenticationPrincipal User user, @PathVariable String slug) {
    return ArticleAssembler.single(articles.get(slug, user));
  }

  @PutMapping("/api/articles/{slug}")
  public SingleArticleResponse update(
      @AuthenticationPrincipal User user,
      @PathVariable String slug,
      @Valid @RequestBody WriteArticleRequest request) {
    ArticleParams p = request.article();
    return ArticleAssembler.single(
        articles.update(
            slug,
            user,
            new ArticleChanges(p.title(), p.description(), p.body(), p.tagList() != null)));
  }

  @DeleteMapping("/api/articles/{slug}")
  @ResponseStatus(HttpStatus.NO_CONTENT)
  public void delete(@AuthenticationPrincipal User user, @PathVariable String slug) {
    articles.delete(slug, user);
  }

  /**
   * A failed create or update answers 422 with the bare field map, {@code {"title": ["can't be
   * blank"]}}, not wrapped in {@code errors}: the legacy contract of these routes.
   */
  @ExceptionHandler(ValidationException.class)
  ResponseEntity<Map<String, List<String>>> invalid(ValidationException e) {
    return ResponseEntity.unprocessableEntity().body(e.getErrors());
  }
}
