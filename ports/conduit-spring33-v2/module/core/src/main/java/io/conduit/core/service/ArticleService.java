package io.conduit.core.service;

import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.NotOwnerException;
import io.conduit.core.error.UnsupportedArticleInputException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.Article;
import io.conduit.core.model.Owned;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleFilter;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.OffsetLimit;
import io.conduit.core.repository.TagRepository;
import jakarta.transaction.Transactional;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * Article authoring (RULE-001, 004, 012, 013, 014, 019, 021, 028, 057), discovery (RULE-044, 045,
 * 058) and favorites (RULE-022, 029, 030). Articles are found by slug; title, description and body
 * are required on every save; the title is unique on create only; the slug is re-derived from the
 * title on every save; tags are found or created by name and attached after the article is saved;
 * only the author may update or delete. Lists render without a viewer, as legacy does, so their
 * {@code favorited} is always false.
 */
public class ArticleService {

  static final String BLANK = "can't be blank";
  static final String TAKEN = "has already been taken";

  private final ArticleRepository articles;
  private final TagRepository tags;

  public ArticleService(ArticleRepository articles, TagRepository tags) {
    this.articles = articles;
    this.tags = tags;
  }

  /**
   * Creates an article owned by {@code author} (RULE-021). A create without a tag list keeps the
   * legacy outcome: the article is stored, then the request fails ({@link
   * UnsupportedArticleInputException} does not roll the transaction back).
   */
  @Transactional(dontRollbackOn = UnsupportedArticleInputException.class)
  public ArticleDetails create(User author, ArticleDraft draft) {
    Map<String, List<String>> errors =
        requiredFields(draft.title(), draft.description(), draft.body());
    if (draft.title() != null && articles.existsByTitle(draft.title())) {
      add(errors, "title", TAKEN);
    }
    if (!errors.isEmpty()) {
      throw new ValidationException(errors);
    }

    Article article =
        articles.save(
            new Article(
                author, draft.title(), Slugs.of(draft.title()), draft.description(), draft.body()));
    if (draft.tagList() == null) {
      throw new UnsupportedArticleInputException("a new article needs a tagList");
    }
    syncTags(article, draft.tagList());
    return details(articles.save(article), author);
  }

  /** The article with this slug as {@code viewer} sees it (RULE-057). */
  @Transactional
  public ArticleDetails get(String slug, User viewer) {
    return details(find(slug), viewer);
  }

  /** Updates an article its author owns (RULE-004); the slug follows the title (RULE-001). */
  @Transactional
  public ArticleDetails update(String slug, User current, ArticleChanges changes) {
    Article article = find(slug);
    requireOwner(article, current);
    if (changes.tagListGiven()) {
      throw new UnsupportedArticleInputException("an update cannot change the tagList");
    }
    String title = changes.title() != null ? changes.title() : article.getTitle();
    String description =
        changes.description() != null ? changes.description() : article.getDescription();
    String body = changes.body() != null ? changes.body() : article.getBody();
    Map<String, List<String>> errors = requiredFields(title, description, body);
    if (!errors.isEmpty()) {
      throw new ValidationException(errors);
    }

    article.setTitle(title);
    article.setSlug(Slugs.of(title));
    article.setDescription(description);
    article.setBody(body);
    return details(articles.save(article), current);
  }

  /**
   * The article list (RULE-045): newest first, narrowed by the filters that are given; offset and
   * limit page the list only when both are given (one alone is ignored), and there is no default
   * limit.
   */
  @Transactional
  public List<ArticleDetails> list(ArticleFilter filter, Integer offset, Integer limit) {
    OffsetLimit page = offset != null && limit != null ? new OffsetLimit(offset, limit) : null;
    if (page != null && page.limit() == 0) {
      return List.of();
    }
    return details(articles.findAll(filter, page), null);
  }

  /**
   * The feed (RULE-044), unpaged and newest first: the articles whose author follows {@code
   * current}. That is the legacy direction (its {@code followers} association), kept as the
   * contract while the question is open (design.md D5).
   */
  @Transactional
  public List<ArticleDetails> feed(User current) {
    return details(articles.findByAuthorFollowing(current.getId()), null);
  }

  /** Favorites the article (RULE-022, idempotent per RULE-029) and shows it to {@code user}. */
  @Transactional
  public ArticleDetails favorite(String slug, User user) {
    Article article = find(slug);
    if (articles.favoritedBy(user.getId(), List.of(article.getId())).isEmpty()) {
      articles.addFavorite(article, user);
    }
    return details(article, user);
  }

  /** Removes the user's favorite, if any (RULE-030), and shows the article to {@code user}. */
  @Transactional
  public ArticleDetails unfavorite(String slug, User user) {
    Article article = find(slug);
    articles.removeFavorite(article, user);
    return details(article, user);
  }

  /** Deletes an article its author owns (RULE-019). */
  @Transactional
  public void delete(String slug, User current) {
    Article article = find(slug);
    requireOwner(article, current);
    articles.delete(article);
  }

  /**
   * The representation data of several articles in a bounded number of queries: one for the
   * favorite counts and one for the viewer's favorites, whatever the number of articles.
   */
  @Transactional
  public List<ArticleDetails> details(List<Article> list, User viewer) {
    List<Long> ids = list.stream().map(Article::getId).toList();
    Map<Long, Long> counts = ids.isEmpty() ? Map.of() : articles.countFavorites(ids);
    Set<Long> favorited =
        viewer == null || ids.isEmpty() ? Set.of() : articles.favoritedBy(viewer.getId(), ids);
    List<ArticleDetails> result = new ArrayList<>(list.size());
    for (Article article : list) {
      result.add(
          new ArticleDetails(
              article,
              article.getAuthor(),
              article.getTags().stream().map(Tag::getName).toList(),
              counts.getOrDefault(article.getId(), 0L),
              favorited.contains(article.getId())));
    }
    return result;
  }

  private ArticleDetails details(Article article, User viewer) {
    return details(List.of(article), viewer).get(0);
  }

  /** RULE-028: each name is found or created, then attached (a repeated name twice). */
  private void syncTags(Article article, List<String> names) {
    Map<String, Tag> seen = new HashMap<>();
    for (String name : names) {
      Tag tag =
          seen.computeIfAbsent(
              name, n -> tags.findByName(n).orElseGet(() -> tags.save(new Tag(n))));
      article.getTags().add(tag);
    }
  }

  private Article find(String slug) {
    return articles.findFirstBySlug(slug).orElseThrow(() -> new NotFoundException("article"));
  }

  /** The shared ownership rule (RULE-012) applied before any change. */
  static void requireOwner(Owned record, User current) {
    if (!record.isOwnedBy(current)) {
      throw new NotOwnerException();
    }
  }

  private static Map<String, List<String>> requiredFields(
      String title, String description, String body) {
    Map<String, List<String>> errors = new LinkedHashMap<>();
    if (isBlank(title)) {
      add(errors, "title", BLANK);
    }
    if (isBlank(description)) {
      add(errors, "description", BLANK);
    }
    if (isBlank(body)) {
      add(errors, "body", BLANK);
    }
    return errors;
  }

  private static void add(Map<String, List<String>> errors, String field, String message) {
    errors.computeIfAbsent(field, k -> new ArrayList<>()).add(message);
  }

  private static boolean isBlank(String value) {
    return value == null || value.isBlank();
  }
}
