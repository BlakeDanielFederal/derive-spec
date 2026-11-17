package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleRepository;
import io.conduit.core.repository.CommentRepository;
import io.conduit.persistence.jpa.UserJpaRepository;
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;

/** The comment port against PostgreSQL: RULE-024 stored rows, RULE-046 listing, RULE-023 lookup. */
@PersistenceTest
class CommentRepositoryAdapterTest {

  @Autowired JdbcTemplate jdbc;
  @Autowired CommentRepository comments;
  @Autowired ArticleRepository articles;
  @Autowired UserJpaRepository users;
  @Autowired EntityManager em;

  @Test
  void saveListFindAndDelete() {
    User alice = users.findById(Rows.user(jdbc, "cra_a", "cra_a@example.com")).orElseThrow();
    User bob = users.findById(Rows.user(jdbc, "cra_b", "cra_b@example.com")).orElseThrow();
    Article one = articles.findFirstBySlug(slug(alice, "cra-one")).orElseThrow();
    Article two = articles.findFirstBySlug(slug(alice, "cra-two")).orElseThrow();

    Comment c1 = comments.save(new Comment(one, bob, "on one"));
    Comment c2 = comments.save(new Comment(two, alice, "on two"));
    assertThat(c1.getId()).isNotNull();
    assertThat(c1.getCreatedAt()).isNotNull();
    assertThat(
            jdbc.queryForMap(
                "SELECT body, article_id, user_id FROM comments WHERE id = ?", c1.getId()))
        .containsEntry("body", "on one")
        .containsEntry("article_id", one.getId())
        .containsEntry("user_id", bob.getId());
    em.clear();

    assertThat(comments.findAll())
        .extracting(Comment::getBody)
        .containsSubsequence("on one", "on two");
    assertThat(comments.findByIdAndAuthorId(c1.getId(), bob.getId())).isPresent();
    assertThat(comments.findByIdAndAuthorId(c1.getId(), alice.getId())).isEmpty();

    comments.delete(comments.findByIdAndAuthorId(c2.getId(), alice.getId()).orElseThrow());
    assertThat(
            jdbc.queryForObject(
                "SELECT count(*) FROM comments WHERE id = ?", Integer.class, c2.getId()))
        .isZero();
  }

  String slug(User author, String slug) {
    Rows.article(jdbc, author.getId(), slug);
    return slug;
  }
}
