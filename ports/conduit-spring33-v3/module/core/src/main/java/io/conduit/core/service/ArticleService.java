package io.conduit.core.service;

import io.conduit.core.error.ArticleNotFoundException;
import io.conduit.core.error.NotOwnerException;
import io.conduit.core.error.UnsupportedArticleInputException;
import io.conduit.core.error.ValidationErrors;
import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.TagRepository;
import jakarta.transaction.Transactional;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Article rules: required fields (RULE-009), title unique on create (RULE-010), owner (RULE-015),
 * slug from title (RULE-002), tag find-or-create (RULE-017), slug lookup (RULE-034), owner-only
 * update and delete (RULE-030, RULE-032, RULE-027), idempotent favorites (RULE-023), the list
 * (RULE-033) and the feed (RULE-031).
 */
public class ArticleService {

  private final ArticleRepository articles;
  private final TagRepository tags;

  public ArticleService(ArticleRepository articles, TagRepository tags) {
    this.articles = articles;
    this.tags = tags;
  }

  /**
   * Saves a new article owned by {@code author}, then finds or creates each named tag and attaches
   * it, in one transaction.
   *
   * <p>A draft without a tag list is the legacy edge case (RULE-015 open question): legacy stores
   * the article and then fails the request. That is kept as the contract: the article is committed
   * without tags and {@link UnsupportedArticleInputException} is thrown afterwards.
   *
   * @throws io.conduit.core.error.ValidationException when a field is blank or the title is taken
   * @throws IllegalArgumentException when there is no author
   */
  @Transactional(dontRollbackOn = UnsupportedArticleInputException.class)
  public Article create(User author, ArticleDraft draft) {
    if (author == null) {
      throw new IllegalArgumentException("an article must have an author");
    }
    ValidationErrors errors = requireFields(draft.title(), draft.description(), draft.body());
    if (!ValidationErrors.isBlank(draft.title()) && articles.existsByTitle(draft.title())) {
      errors.add("title", ValidationErrors.TAKEN);
    }
    errors.throwIfAny();
    Article article =
        articles.save(new Article(author, draft.title(), draft.description(), draft.body()));
    if (draft.tagList() == null) {
      throw new UnsupportedArticleInputException("an article is created with a tag list");
    }
    for (String name : draft.tagList()) {
      article.addTag(tags.findByName(name).orElseGet(() -> tags.save(new Tag(name))));
    }
    return article;
  }

  /**
   * The first article with this slug (RULE-034).
   *
   * @throws ArticleNotFoundException when no article has it
   */
  @Transactional
  public Article findBySlug(String slug) {
    return articles.findBySlug(slug).orElseThrow(() -> new ArticleNotFoundException(slug));
  }

  /**
   * Applies the changes to the article with this slug, for its owner only (RULE-032). The result
   * must still have a title, description and body; the title is not checked for uniqueness (legacy
   * checks it on create only) and the slug follows the title.
   *
   * @throws ArticleNotFoundException for an unknown slug
   * @throws NotOwnerException when {@code current} does not own the article; nothing changes
   * @throws UnsupportedArticleInputException when the changes carry a tag list; nothing changes
   * @throws io.conduit.core.error.ValidationException when a changed field is blank
   */
  @Transactional
  public Article update(User current, String slug, ArticleChanges changes) {
    Article article = findOwned(current, slug);
    if (changes.tagList() != null) {
      throw new UnsupportedArticleInputException("tags cannot be changed on update");
    }
    requireFields(
            changes.title() != null ? changes.title() : article.getTitle(),
            changes.description() != null ? changes.description() : article.getDescription(),
            changes.body() != null ? changes.body() : article.getBody())
        .throwIfAny();
    article.applyChanges(changes.title(), changes.description(), changes.body());
    return articles.save(article);
  }

  /**
   * Deletes the article with this slug and its tag and favorite rows, for its owner only
   * (RULE-027). Comments are not removed: an article that has comments cannot be deleted (the
   * store's foreign key refuses it, as in legacy; RULE-027 open question).
   *
   * @throws ArticleNotFoundException for an unknown slug
   * @throws NotOwnerException when {@code current} does not own the article
   */
  @Transactional
  public void delete(User current, String slug) {
    articles.delete(findOwned(current, slug));
  }

  /**
   * Favorites the article for {@code current} unless already done (RULE-018, RULE-023): set-add,
   * open to any user including the author. The article's row is locked first, so concurrent
   * favorites by one user still leave one record.
   *
   * @throws ArticleNotFoundException for an unknown slug
   */
  @Transactional
  public Article favorite(User current, String slug) {
    Article article =
        articles.findBySlugForUpdate(slug).orElseThrow(() -> new ArticleNotFoundException(slug));
    article.favorite(current);
    return articles.save(article);
  }

  /**
   * Removes {@code current}'s favorite of the article; no error if there was none (RULE-019).
   *
   * @throws ArticleNotFoundException for an unknown slug
   */
  @Transactional
  public Article unfavorite(User current, String slug) {
    Article article = findBySlug(slug);
    article.unfavorite(current);
    return articles.save(article);
  }

  /** The filtered article list, newest first (RULE-033). */
  @Transactional
  public List<Article> list(ArticleQuery query) {
    return articles.findAll(query);
  }

  /**
   * The feed (RULE-031): articles whose author is in the current user's {@code followers} (users
   * who follow them), newest first, unpaged. Provisional: whether legacy's association means
   * followers or followed users is an open question; the observable legacy direction is kept.
   */
  @Transactional
  public List<Article> feed(User current) {
    return articles.findByAuthorsFollowing(current.getId());
  }

  /** {@link #describe(List, User)} for one article. */
  @Transactional
  public ArticleDetails describe(Article article, User viewer) {
    return describe(List.of(article), viewer).get(0);
  }

  /**
   * Adds tag names, favorite counts and the viewer's favorite flag to the articles, with one
   * batched query each. A null viewer has favorited nothing.
   */
  @Transactional
  public List<ArticleDetails> describe(List<Article> page, User viewer) {
    if (page.isEmpty()) {
      return List.of();
    }
    List<Long> ids = page.stream().map(Article::getId).distinct().toList();
    Map<Long, List<String>> tagNames = articles.findTagNames(ids);
    Map<Long, Long> favorites = articles.countFavorites(ids);
    Set<Long> favorited =
        viewer == null || viewer.getId() == null
            ? Set.of()
            : articles.findFavoritedIds(viewer.getId(), ids);
    return page.stream()
        .map(
            a ->
                new ArticleDetails(
                    a,
                    tagNames.getOrDefault(a.getId(), List.of()),
                    favorites.getOrDefault(a.getId(), 0L),
                    favorited.contains(a.getId())))
        .toList();
  }

  private Article findOwned(User current, String slug) {
    Article article = findBySlug(slug);
    if (!article.isOwnedBy(current)) {
      throw new NotOwnerException();
    }
    return article;
  }

  private static ValidationErrors requireFields(String title, String description, String body) {
    return new ValidationErrors()
        .requirePresent("title", title)
        .requirePresent("description", description)
        .requirePresent("body", body);
  }
}
