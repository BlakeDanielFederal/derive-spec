package io.conduit.persistence.jpa;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import java.util.List;
import java.util.Optional;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;

public interface ArticleJpaRepository
    extends JpaRepository<Article, Long>, JpaSpecificationExecutor<Article> {

  Optional<Article> findFirstBySlugOrderByIdAsc(String slug);

  boolean existsByTitle(String title);

  List<Article> findByAuthor(User author);

  List<Article> findByFavoritedBy(User user);
}
