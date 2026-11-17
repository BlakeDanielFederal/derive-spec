package io.conduit.api.controller;

import io.conduit.api.request.WriteArticleRequest;
import io.conduit.api.response.ArticleAssembler;
import io.conduit.api.response.MultipleArticlesResponse;
import io.conduit.api.response.SingleArticleResponse;
import io.conduit.core.error.ArticleNotFoundException;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleQuery;
import io.conduit.core.service.ArticleService;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * Articles: list (RULE-033), feed (RULE-031), create, show by slug (RULE-034), owner-only update
 * (RULE-032) and delete (RULE-027). Every route needs a token. The collection routes also answer at
 * the top-level {@code /articles} path, as legacy routes them (RULE-040).
 *
 * <p>API notes (legacy contract, pending SME): an unknown slug answers 500; a non-owner gets 401; a
 * create without {@code tagList} stores the article and answers 500; an update with {@code tagList}
 * changes nothing and answers 500; a successful delete answers 204.
 */
@RestController
public class ArticlesController {

  private final ArticleService articles;
  private final ArticleAssembler assembler;

  public ArticlesController(ArticleService articles, ArticleAssembler assembler) {
    this.articles = articles;
    this.assembler = assembler;
  }

  @GetMapping({"/api/articles", "/articles"})
  public MultipleArticlesResponse list(
      @RequestParam(required = false) String tag,
      @RequestParam(required = false) String author,
      @RequestParam(required = false) String favorited,
      @RequestParam(required = false) Integer offset,
      @RequestParam(required = false) Integer limit) {
    ArticleQuery query =
        new ArticleQuery(given(tag), given(author), given(favorited), offset, limit);
    return assembler.multiple(articles.list(query));
  }

  @GetMapping("/api/articles/feed")
  public MultipleArticlesResponse feed(@AuthenticationPrincipal User current) {
    return assembler.multiple(articles.feed(current));
  }

  @PostMapping({"/api/articles", "/articles"})
  public SingleArticleResponse create(
      @AuthenticationPrincipal User current, @Valid @RequestBody WriteArticleRequest request) {
    return assembler.single(articles.create(current, request.article().toDraft()), current);
  }

  @GetMapping("/api/articles/{slug}")
  public SingleArticleResponse show(
      @AuthenticationPrincipal User current, @PathVariable String slug) {
    return assembler.single(articles.findBySlug(slug), current);
  }

  @RequestMapping(
      path = "/api/articles/{slug}",
      method = {RequestMethod.PUT, RequestMethod.PATCH})
  public SingleArticleResponse update(
      @AuthenticationPrincipal User current,
      @PathVariable String slug,
      @Valid @RequestBody WriteArticleRequest request) {
    return assembler.single(articles.update(current, slug, request.article().toChanges()), current);
  }

  @DeleteMapping("/api/articles/{slug}")
  public ResponseEntity<Void> delete(
      @AuthenticationPrincipal User current, @PathVariable String slug) {
    articles.delete(current, slug);
    return ResponseEntity.noContent().build();
  }

  /**
   * The top-level member routes (RULE-040). Legacy routes them to the same actions, keyed by {@code
   * id} instead of {@code slug}, so they never identify an article: they answer as an unknown slug
   * does.
   */
  @RequestMapping(
      path = "/articles/{id}",
      method = {RequestMethod.GET, RequestMethod.PUT, RequestMethod.PATCH, RequestMethod.DELETE})
  public SingleArticleResponse topLevelMember(@PathVariable String id) {
    throw new ArticleNotFoundException(null);
  }

  /** Legacy treats a blank filter like an absent one. */
  private static String given(String value) {
    return value == null || value.isBlank() ? null : value;
  }
}
