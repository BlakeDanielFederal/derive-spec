package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.Comment;
import io.conduit.core.model.User;
import io.conduit.core.repository.CommentRepository;
import java.util.List;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.TestPropertySource;

/**
 * derive-article-comments against PostgreSQL: the stored comment row (RULE-036), the unscoped list
 * with its authors in a bounded number of queries (RULE-035), the author-scoped lookup and the hard
 * delete (RULE-028).
 */
@TestPropertySource(properties = "spring.jpa.properties.hibernate.generate_statistics=true")
class CommentQueriesTest extends JpaTestBase {

  @Autowired CommentRepository comments;

  private User user(String name) {
    return em.persist(new User(name, name + "@example.com", "digest"));
  }

  @Test
  void savedComment_storesBodyArticleAndUser() {
    User writer = user("cq_w");
    Article article = em.persist(new Article(writer, "cq article", "d", "b"));

    Comment saved = comments.save(new Comment(article, writer, "hello"));
    em.flush();

    assertThat(
            jdbc.queryForMap(
                "select body, article_id, user_id from comments where id = ?", saved.getId()))
        .containsEntry("body", "hello")
        .containsEntry("article_id", article.getId())
        .containsEntry("user_id", writer.getId());
    em.clear();
    assertThat(comments.findById(saved.getId()).orElseThrow().getArticleId())
        .isEqualTo(article.getId());
  }

  @Test
  void findAll_isEveryCommentInIdOrder_withAuthors_inOneQuery() {
    User a = user("cq_a");
    User b = user("cq_b");
    Article one = em.persist(new Article(a, "cq one", "d", "b"));
    Article two = em.persist(new Article(b, "cq two", "d", "b"));
    Comment c1 = comments.save(new Comment(one, a, "1"));
    Comment c2 = comments.save(new Comment(two, b, "2"));
    Comment c3 = comments.save(new Comment(one, b, "3"));
    em.flush();
    em.clear();
    Statistics stats =
        em.getEntityManager()
            .getEntityManagerFactory()
            .unwrap(SessionFactory.class)
            .getStatistics();
    stats.clear();

    List<Comment> all = comments.findAll();
    List<String> authors = all.stream().map(c -> c.getAuthor().getUsername()).toList();

    assertThat(all)
        .extracting(Comment::getId)
        .containsSubsequence(c1.getId(), c2.getId(), c3.getId());
    assertThat(all.get(all.size() - 1).getId()).isEqualTo(c3.getId());
    assertThat(authors.subList(authors.size() - 3, authors.size()))
        .containsExactly("cq_a", "cq_b", "cq_b");
    assertThat(stats.getPrepareStatementCount()).isEqualTo(1);
  }

  @Test
  void findByIdAndAuthor_findsOnlyTheAuthorsOwnComment() {
    User writer = user("cq_own");
    User other = user("cq_oth");
    Article article = em.persist(new Article(writer, "cq own", "d", "b"));
    Comment comment = comments.save(new Comment(article, writer, "x"));
    em.flush();

    assertThat(comments.findByIdAndAuthor(comment.getId(), writer)).contains(comment);
    assertThat(comments.findByIdAndAuthor(comment.getId(), other)).isEmpty();
    assertThat(comments.findByIdAndAuthor(-1L, writer)).isEmpty();
  }

  @Test
  void delete_removesTheRow() {
    User writer = user("cq_del");
    Article article = em.persist(new Article(writer, "cq del", "d", "b"));
    Comment comment = comments.save(new Comment(article, writer, "x"));
    em.flush();

    comments.delete(comment);
    em.flush();

    assertThat(
            jdbc.queryForObject(
                "select count(*) from comments where id = ?", Integer.class, comment.getId()))
        .isZero();
  }
}
