package io.conduit.core.repository;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import java.util.List;
import java.util.Optional;

/** Articles storage, implemented by the persistence module. */
public interface ArticleRepository {

  Article save(Article article);

  /** The first article with this slug; slugs are not unique (see RULE-002 open question). */
  Optional<Article> findBySlug(String slug);

  boolean existsByTitle(String title);

  /** Articles written by this user. */
  List<Article> findAllByAuthor(User author);

  /** Articles this user has favorited ({@code articles_users}). */
  List<Article> findAllFavoritedBy(User user);

  void delete(Article article);
}
