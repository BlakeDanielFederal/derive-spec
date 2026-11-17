package io.conduit.core.service;

import io.conduit.core.error.ValidationErrors;
import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.TagRepository;
import jakarta.transaction.Transactional;

/**
 * Article rules: required fields (RULE-009), title unique on create (RULE-010), ownership
 * (RULE-015), slug from title (RULE-002) and tag find-or-create (RULE-017).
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
   * it. Article and tags are written in one transaction (design D4).
   *
   * @throws io.conduit.core.error.ValidationException when a field is blank or the title is taken
   * @throws IllegalArgumentException when there is no author, or no tag list (legacy fails such a
   *     request after validation; see the RULE-015 open question)
   */
  @Transactional
  public Article create(User author, ArticleDraft draft) {
    if (author == null) {
      throw new IllegalArgumentException("an article must have an author");
    }
    ValidationErrors errors = requireFields(draft.title(), draft.description(), draft.body());
    if (!ValidationErrors.isBlank(draft.title()) && articles.existsByTitle(draft.title())) {
      errors.add("title", ValidationErrors.TAKEN);
    }
    errors.throwIfAny();
    if (draft.tagList() == null) {
      throw new IllegalArgumentException("tagList is required");
    }
    Article article =
        articles.save(new Article(author, draft.title(), draft.description(), draft.body()));
    for (String name : draft.tagList()) {
      article.addTag(tags.findByName(name).orElseGet(() -> tags.save(new Tag(name))));
    }
    return article;
  }

  /**
   * Applies the given changes. The result must still have a title, description and body; the title
   * is not checked for uniqueness here (legacy checks it on create only) and tags are untouched.
   * Ownership is checked by the caller.
   */
  @Transactional
  public Article update(Article article, ArticleChanges changes) {
    requireFields(
            changes.title() != null ? changes.title() : article.getTitle(),
            changes.description() != null ? changes.description() : article.getDescription(),
            changes.body() != null ? changes.body() : article.getBody())
        .throwIfAny();
    article.applyChanges(changes.title(), changes.description(), changes.body());
    return articles.save(article);
  }

  private static ValidationErrors requireFields(String title, String description, String body) {
    return new ValidationErrors()
        .requirePresent("title", title)
        .requirePresent("description", description)
        .requirePresent("body", body);
  }
}
