package io.conduit.persistence.adapter;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Repository;

@Repository
class ArticleRepositoryAdapter implements ArticleRepository {

  private final ArticleJpaRepository jpa;

  ArticleRepositoryAdapter(ArticleJpaRepository jpa) {
    this.jpa = jpa;
  }

  @Override
  public Article save(Article article) {
    return jpa.save(article);
  }

  @Override
  public Optional<Article> findBySlug(String slug) {
    return jpa.findFirstBySlugOrderByIdAsc(slug);
  }

  @Override
  public boolean existsByTitle(String title) {
    return jpa.existsByTitle(title);
  }

  @Override
  public List<Article> findAllByAuthor(User author) {
    return jpa.findByAuthor(author);
  }

  @Override
  public List<Article> findAllFavoritedBy(User user) {
    return jpa.findByFavoritedBy(user);
  }

  @Override
  public void delete(Article article) {
    jpa.delete(article);
  }
}
