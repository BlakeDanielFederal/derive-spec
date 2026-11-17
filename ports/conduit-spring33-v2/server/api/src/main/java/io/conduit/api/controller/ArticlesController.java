package io.conduit.api.controller;

import io.conduit.api.request.ArticleListParams;
import io.conduit.api.request.ArticleParams;
import io.conduit.api.request.WriteArticleRequest;
import io.conduit.api.response.ArticleAssembler;
import io.conduit.api.response.MultipleArticlesResponse;
import io.conduit.api.response.SingleArticleResponse;
import io.conduit.core.error.NotFoundException;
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
import org.springframework.web.bind.annotation.ModelAttribute;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.ResponseStatus;
import org.springframework.web.bind.annotation.RestController;

/**
 * Articles: the list and feed (RULE-045, RULE-044) and authoring by slug (RULE-021, 057, 004, 019).
 * Every route needs a token. Create answers 200 (not 201) and delete 204, as legacy; a non-owner
 * gets 401 and an unknown slug 500 (see ApiExceptionHandler). Legacy also routes the root-level
 * {@code /articles} paths to the same actions (RULE-052); they are mapped here too.
 */
@RestController
public class ArticlesController {

  private final ArticleService articles;

  public ArticlesController(ArticleService articles) {
    this.articles = articles;
  }

  /** RULE-045: the filtered, optionally paged list, newest first. */
  @GetMapping({"/api/articles", "/articles"})
  public MultipleArticlesResponse list(@Valid @ModelAttribute ArticleListParams params) {
    return ArticleAssembler.multiple(
        articles.list(params.filter(), params.offset(), params.limit()));
  }

  /** RULE-044: the feed; a collection route, so "feed" is never looked up as a slug. */
  @GetMapping("/api/articles/feed")
  public MultipleArticlesResponse feed(@AuthenticationPrincipal User user) {
    return ArticleAssembler.multiple(articles.feed(user));
  }

  @PostMapping({"/api/articles", "/articles"})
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

  /** PUT and PATCH both update, as legacy's resource route does. */
  @RequestMapping(
      path = "/api/articles/{slug}",
      method = {RequestMethod.PUT, RequestMethod.PATCH})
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
   * RULE-052: legacy routes the id-keyed root paths to the slug actions, which carry no slug there
   * and so find no article: the unknown-article outcome of these routes (500).
   */
  @RequestMapping(
      path = "/articles/{id}",
      method = {RequestMethod.GET, RequestMethod.PUT, RequestMethod.PATCH, RequestMethod.DELETE})
  public void byId() {
    throw new NotFoundException("article");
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
