package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.AuditedEntity;
import io.conduit.core.model.Comment;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.persistence.jpa.ArticleJpaRepository;
import io.conduit.persistence.jpa.CommentJpaRepository;
import io.conduit.persistence.jpa.TagJpaRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * RULE-040: created_at/updated_at are set (UTC) on create and update of the main tables; the
 * association tables carry no timestamps.
 */
@PersistenceTest
class TimestampsTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired UserJpaRepository users;
  @Autowired ArticleJpaRepository articles;
  @Autowired CommentJpaRepository comments;
  @Autowired TagJpaRepository tags;

  @Test
  void createSetsBothTimestampsOnEveryMainTable() {
    Instant before = Instant.now().minusSeconds(1);
    User user = users.saveAndFlush(new User("ts_u", "ts_u@example.com", "digest"));
    Article article = articles.saveAndFlush(new Article(user, "T", "t", "d", "b"));
    Comment comment = comments.saveAndFlush(new Comment(article, user, "c"));
    Tag tag = tags.saveAndFlush(new Tag("ts-tag"));

    for (AuditedEntity e : List.<AuditedEntity>of(user, article, comment, tag)) {
      assertThat(e.getCreatedAt()).isAfter(before).isBeforeOrEqualTo(Instant.now());
      assertThat(e.getUpdatedAt()).isEqualTo(e.getCreatedAt());
    }
    for (String table : List.of("users", "articles", "comments", "tags")) {
      assertThat(
              jdbc.queryForObject(
                  "SELECT count(*) FROM "
                      + table
                      + " WHERE created_at IS NULL OR updated_at IS NULL",
                  Long.class))
          .as(table)
          .isZero();
    }
  }

  @Test
  void storedValuesAreUtc() {
    User user = users.saveAndFlush(new User("ts_utc", "ts_utc@example.com", "digest"));
    Instant stored =
        jdbc.queryForObject(
                "SELECT created_at AT TIME ZONE 'UTC' FROM users WHERE id = ?",
                java.sql.Timestamp.class,
                user.getId())
            .toInstant();
    assertThat(Duration.between(user.getCreatedAt(), stored).abs())
        .isLessThan(Duration.ofSeconds(1));
  }

  @Test
  void updateRefreshesUpdatedAtOnly() throws InterruptedException {
    User user = users.saveAndFlush(new User("ts_upd", "ts_upd@example.com", "digest"));
    Instant created = user.getCreatedAt();
    Thread.sleep(5);

    user.setBio("changed");
    users.saveAndFlush(user);

    assertThat(user.getCreatedAt()).isEqualTo(created);
    assertThat(user.getUpdatedAt()).isAfter(created);
  }

  @Test
  void mainTimestampColumnsAreNotNull() {
    assertThat(
            jdbc.queryForList(
                "SELECT table_name || '.' || column_name FROM information_schema.columns"
                    + " WHERE table_schema = current_schema()"
                    + " AND column_name IN ('created_at', 'updated_at') AND is_nullable = 'NO'",
                String.class))
        .containsExactlyInAnyOrder(
            "users.created_at", "users.updated_at",
            "articles.created_at", "articles.updated_at",
            "comments.created_at", "comments.updated_at",
            "tags.created_at", "tags.updated_at");
  }

  @Test
  void associationTablesCarryNoTimestamps() {
    for (String table : List.of("followers", "articles_tags", "articles_users")) {
      assertThat(Rows.columns(jdbc, table)).as(table).doesNotContain("created_at", "updated_at");
    }
  }
}
