package io.conduit.article;

import io.conduit.user.User;
import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface ArticleRepository extends JpaRepository<Article, Long> {

    boolean existsByTitle(String title);

    /** Legacy {@code user.articles}, in id order. */
    List<Article> findByUserOrderByIdAsc(User user);
}
