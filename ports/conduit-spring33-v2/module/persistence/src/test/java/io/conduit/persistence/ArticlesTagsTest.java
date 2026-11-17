package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.model.Article;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import io.conduit.persistence.jpa.TagJpaRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/** RULE-037: tagging an article stores an articles_tags row; both columns are required. */
@PersistenceTest
class ArticlesTagsTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired UserJpaRepository users;
  @Autowired ArticleJpaRepository articles;
  @Autowired TagJpaRepository tags;

  @Test
  void taggingAnArticleStoresTheLink() {
    User user = users.saveAndFlush(new User("at_u", "at_u@example.com", "digest"));
    Tag tag = tags.saveAndFlush(new Tag("at-tag"));
    Article article = new Article(user, "T", "t", "d", "b");
    article.getTags().add(tag);
    articles.saveAndFlush(article);

    assertThat(
            jdbc.queryForList(
                "SELECT article_id, tag_id FROM articles_tags WHERE article_id = ?",
                article.getId()))
        .containsExactly(Map.of("article_id", article.getId(), "tag_id", tag.getId()));
  }

  @Test
  void nullArticleOrTagIsRejected() {
    assertThatThrownBy(
            () -> jdbc.update("INSERT INTO articles_tags (article_id, tag_id) VALUES (NULL, 1)"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void nullTagIsRejected() {
    assertThatThrownBy(
            () -> jdbc.update("INSERT INTO articles_tags (article_id, tag_id) VALUES (1, NULL)"))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void tableHasOnlyTheTwoColumns() {
    assertThat(Rows.columns(jdbc, "articles_tags")).containsExactly("article_id", "tag_id");
  }
}
