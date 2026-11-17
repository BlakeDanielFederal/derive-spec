package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.Follow;
import io.conduit.core.model.Tag;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.core.repository.FollowRepository;
import io.conduit.core.repository.TagRepository;
import io.conduit.core.repository.UserRepository;
import io.conduit.core.service.UserRemovalService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;

/**
 * RULE-020: destroying a user destroys their articles and comments and removes the follower rows
 * that involve them, through the real adapters, in one transaction. No endpoint triggers it.
 */
class UserRemovalTest extends JpaTestBase {

  @Autowired UserRepository users;
  @Autowired ArticleRepository articles;
  @Autowired CommentRepository comments;
  @Autowired FollowRepository follows;
  @Autowired TagRepository tags;

  private User gone;
  private User stays;
  private Article goneArticle;
  private Article staysArticle;

  @BeforeEach
  void content() {
    gone = users.save(new User("r020gone", "r020gone@example.com", "digest"));
    stays = users.save(new User("r020stays", "r020stays@example.com", "digest"));
    Tag tag = tags.save(new Tag("r020tag"));
    goneArticle = new Article(gone, "R020 gone article", "d", "b");
    goneArticle.addTag(tag);
    goneArticle.getFavoritedBy().add(stays);
    goneArticle = articles.save(goneArticle);
    staysArticle = new Article(stays, "R020 stays article", "d", "b");
    staysArticle.addTag(tag);
    staysArticle.getFavoritedBy().add(gone);
    staysArticle = articles.save(staysArticle);
    comments.save(new Comment(staysArticle, gone, "by gone on stays"));
    comments.save(new Comment(staysArticle, stays, "by stays on stays"));
    comments.save(new Comment(goneArticle, gone, "by gone on gone"));
    follows.save(new Follow(gone.getId(), stays.getId()));
    follows.save(new Follow(stays.getId(), gone.getId()));
    em.flush();
  }

  private UserRemovalService service() {
    return new UserRemovalService(users, articles, comments, follows);
  }

  private int count(String sql, Object... args) {
    return jdbc.queryForObject(sql, Integer.class, args);
  }

  @Test
  void userDestroyed_articlesAndCommentsDestroyed() {
    service().remove(gone.getId());
    em.flush();

    assertThat(count("select count(*) from users where id = ?", gone.getId())).isZero();
    assertThat(count("select count(*) from articles where user_id = ?", gone.getId())).isZero();
    assertThat(count("select count(*) from comments where user_id = ?", gone.getId())).isZero();
    assertThat(
            count("select count(*) from articles_tags where article_id = ?", goneArticle.getId()))
        .isZero();
    assertThat(
            count(
                "select count(*) from articles_users where article_id = ? or user_id = ?",
                goneArticle.getId(),
                gone.getId()))
        .isZero();
    // The other user's content stays.
    assertThat(count("select count(*) from users where id = ?", stays.getId())).isOne();
    assertThat(count("select count(*) from articles where user_id = ?", stays.getId())).isOne();
    assertThat(count("select count(*) from comments where user_id = ?", stays.getId())).isOne();
    assertThat(
            count("select count(*) from articles_tags where article_id = ?", staysArticle.getId()))
        .isOne();
  }

  @Test
  void userDestroyed_followerRowsRemoved() {
    service().remove(gone.getId());
    em.flush();

    assertThat(
            count(
                "select count(*) from followers where follower_id = ? or following_id = ?",
                gone.getId(),
                gone.getId()))
        .isZero();
  }
}
