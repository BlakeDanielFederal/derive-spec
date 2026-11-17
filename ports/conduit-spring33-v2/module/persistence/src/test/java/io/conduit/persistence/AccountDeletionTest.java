package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import io.conduit.core.service.AccountDeletionService;
import io.conduit.persistence.adapter.ArticleRepositoryAdapter;
import io.conduit.persistence.adapter.CommentRepositoryAdapter;
import io.conduit.persistence.adapter.UserRepositoryAdapter;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.dao.DataIntegrityViolationException;
import org.springframework.jdbc.core.JdbcTemplate;

/**
 * RULE-020: deleting a user deletes their articles and comments. RULE-039: the foreign keys still
 * block it when another user's comment sits on one of the articles, and follower rows stay.
 */
@PersistenceTest
class AccountDeletionTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired UserRepositoryAdapter users;
  @Autowired ArticleRepositoryAdapter articles;
  @Autowired CommentRepositoryAdapter comments;

  AccountDeletionService service;

  @BeforeEach
  void setUp() {
    service = new AccountDeletionService(users, articles, comments);
  }

  @Test
  void userIsDestroyedWithTheirArticlesAndComments() {
    long gone = Rows.user(jdbc, "del_gone", "del_gone@example.com");
    long stays = Rows.user(jdbc, "del_stays", "del_stays@example.com");
    long own = Rows.article(jdbc, gone, "del-own");
    long theirs = Rows.article(jdbc, stays, "del-theirs");
    Rows.comment(jdbc, own, gone, "on my own article");
    Rows.comment(jdbc, theirs, gone, "on their article");
    long tag = Rows.tag(jdbc, "del-tag");
    jdbc.update("INSERT INTO articles_tags (article_id, tag_id) VALUES (?, ?)", own, tag);
    jdbc.update("INSERT INTO articles_users (article_id, user_id) VALUES (?, ?)", own, stays);
    jdbc.update("INSERT INTO followers (follower_id, following_id) VALUES (?, ?)", stays, gone);

    service.delete(gone);

    assertThat(count("users WHERE id = " + gone)).isZero();
    assertThat(count("articles WHERE user_id = " + gone)).isZero();
    assertThat(count("comments WHERE user_id = " + gone)).isZero();
    assertThat(count("articles WHERE id = " + theirs)).isOne();
    assertThat(count("tags WHERE id = " + tag)).isOne();
    // Follower rows are not cleaned up (no constraint, no application cleanup).
    assertThat(count("followers WHERE following_id = " + gone)).isOne();
  }

  @Test
  void anotherUsersCommentOnTheirArticleBlocksTheDeletion() {
    long gone = Rows.user(jdbc, "del_gone2", "del_gone2@example.com");
    long other = Rows.user(jdbc, "del_other2", "del_other2@example.com");
    long own = Rows.article(jdbc, gone, "del-own2");
    Rows.comment(jdbc, own, other, "a reader's comment");

    assertThatThrownBy(() -> service.delete(gone))
        .isInstanceOf(DataIntegrityViolationException.class);
  }

  @Test
  void joinRowsRemainWhenArticleRowsAreDeleted() {
    long user = Rows.user(jdbc, "del_join", "del_join@example.com");
    long article = Rows.article(jdbc, user, "del-join");
    long tag = Rows.tag(jdbc, "del-join-tag");
    jdbc.update("INSERT INTO articles_tags (article_id, tag_id) VALUES (?, ?)", article, tag);
    jdbc.update("INSERT INTO articles_users (article_id, user_id) VALUES (?, ?)", article, user);
    jdbc.update("INSERT INTO followers (follower_id, following_id) VALUES (?, ?)", user, user);

    jdbc.update("DELETE FROM articles WHERE id = ?", article);
    jdbc.update("DELETE FROM users WHERE id = ?", user);

    assertThat(count("articles_tags WHERE article_id = " + article)).isOne();
    assertThat(count("articles_users WHERE article_id = " + article)).isOne();
    assertThat(count("followers WHERE follower_id = " + user)).isOne();
  }

  @Test
  void usersAndArticlesHaveNoSoftDeleteColumns() {
    assertThat(Rows.columns(jdbc, "users")).doesNotContain("deleted_at", "status");
    assertThat(Rows.columns(jdbc, "articles")).doesNotContain("deleted_at", "status");
  }

  private int count(String fromWhere) {
    return jdbc.queryForObject("SELECT count(*) FROM " + fromWhere, Integer.class);
  }
}
