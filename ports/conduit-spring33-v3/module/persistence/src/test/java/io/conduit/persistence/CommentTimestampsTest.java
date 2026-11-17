package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import java.time.Instant;
import org.junit.jupiter.api.Test;

/** RULE-025: comment timestamps are recorded automatically; no states, no soft delete. */
class CommentTimestampsTest extends JpaTestBase {

  @Test
  void commentCreated_timestampsSetAutomaticallyAndRefreshedOnModification()
      throws InterruptedException {
    User user = em.persist(new User("r025", "r025@example.com", "digest"));
    Article article = em.persist(new Article(user, "r025 article", "d", "b"));
    Comment comment = em.persistAndFlush(new Comment(article, user, "first"));

    Instant created = comment.getCreatedAt();
    assertThat(created).isNotNull();
    assertThat(comment.getUpdatedAt()).isEqualTo(created);

    Thread.sleep(5);
    comment.changeBody("edited");
    em.flush();

    assertThat(comment.getCreatedAt()).isEqualTo(created);
    assertThat(comment.getUpdatedAt()).isAfter(created);
    em.clear();
    Comment reloaded = em.find(Comment.class, comment.getId());
    assertThat(reloaded.getUpdatedAt()).isAfter(reloaded.getCreatedAt());
  }

  @Test
  void commentsHaveNoStateOrSoftDeleteColumn() {
    assertThat(columns("comments"))
        .containsExactly("id", "body", "article_id", "user_id", "created_at", "updated_at");
  }
}
