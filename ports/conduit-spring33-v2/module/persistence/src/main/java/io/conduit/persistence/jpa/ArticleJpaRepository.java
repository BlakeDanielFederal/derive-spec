package io.conduit.persistence.jpa;

import io.conduit.core.model.Article;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

/** Spring Data repository for {@link Article}; list filters use Specifications. */
public interface ArticleJpaRepository
    extends JpaRepository<Article, Long>, JpaSpecificationExecutor<Article> {

  /**
   * Derived delete: loads and removes each article of the author, so Hibernate also removes the
   * article's own articles_tags and articles_users links.
   */
  void deleteByAuthorId(Long authorId);
}
