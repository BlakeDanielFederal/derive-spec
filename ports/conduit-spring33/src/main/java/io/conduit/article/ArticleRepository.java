package io.conduit.article;

import io.conduit.user.User;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface ArticleRepository extends JpaRepository<Article, Long> {

    boolean existsByTitle(String title);

    /** Legacy {@code user.articles}, in id order. */
    List<Article> findByUserOrderByIdAsc(User user);

    /**
     * Legacy {@code Article.find_by_slug(slug)}: the first match. Slugs are not unique (RULE-067);
     * SQLite answers the lowest rowid first, so the lowest id is taken.
     */
    Optional<Article> findFirstBySlugOrderByIdAsc(String slug);

    /** Legacy {@code tags.pluck(:name)}: one name per articles_tags row, duplicates included, in insertion order. */
    @Query(value = "SELECT t.name FROM articles_tags x JOIN tags t ON t.id = x.tag_id "
            + "WHERE x.article_id = :article ORDER BY x.ctid", nativeQuery = true)
    List<String> tagNames(@Param("article") Long article);

    /** Legacy {@code tags << tag} on a saved article: one articles_tags row, with no include? guard. */
    @Modifying(flushAutomatically = true)
    @Query(value = "INSERT INTO articles_tags (article_id, tag_id) VALUES (:article, :tag)", nativeQuery = true)
    int insertTagLink(@Param("article") Long article, @Param("tag") Long tag);

    /** Legacy {@code users.count}: articles_users rows of the article. */
    @Query(value = "SELECT count(*) FROM articles_users WHERE article_id = :article", nativeQuery = true)
    long countFavorites(@Param("article") Long article);

    /** Legacy {@code users.include?(user)}. */
    @Query(value = "SELECT EXISTS (SELECT 1 FROM articles_users WHERE article_id = :article AND user_id = :user)",
            nativeQuery = true)
    boolean isFavoritedBy(@Param("article") Long article, @Param("user") Long user);

    /** Legacy {@code users << user} on an article: one articles_users row. */
    @Modifying(flushAutomatically = true)
    @Query(value = "INSERT INTO articles_users (article_id, user_id) VALUES (:article, :user)", nativeQuery = true)
    int insertFavorite(@Param("article") Long article, @Param("user") Long user);

    /** Legacy {@code users.delete user}: every articles_users row of the pair. */
    @Modifying(flushAutomatically = true)
    @Query(value = "DELETE FROM articles_users WHERE article_id = :article AND user_id = :user", nativeQuery = true)
    int deleteFavorite(@Param("article") Long article, @Param("user") Long user);
}
