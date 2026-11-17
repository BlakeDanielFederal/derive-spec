package io.conduit.persistence;

import static org.assertj.core.api.Assertions.assertThat;

import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import org.junit.jupiter.api.Test;

/** RULE-023: favorites are article/user pair records with no uniqueness on the pair. */
class FavoritePairsTest extends JpaTestBase {

  @Test
  void favoriteRecorded_asAnArticleUserPair() {
    User author = em.persist(new User("r023a", "r023a@example.com", "digest"));
    User fan = em.persist(new User("r023b", "r023b@example.com", "digest"));
    Article article = em.persist(new Article(author, "r023 article", "d", "b"));

    article.getFavoritedBy().add(fan);
    em.flush();

    assertThat(
            jdbc.queryForList(
                "select user_id from articles_users where article_id = ?",
                Long.class,
                article.getId()))
        .containsExactly(fan.getId());
    assertThat(columns("articles_users")).containsExactly("article_id", "user_id");
  }

  @Test
  void samePairInsertedAgain_isAcceptedByTheDataStore() {
    long user = insertUser("r023", "r023@example.com");
    long article = insertArticle(user, "r023 pair");

    jdbc.update("insert into articles_users (article_id, user_id) values (?, ?)", article, user);
    jdbc.update("insert into articles_users (article_id, user_id) values (?, ?)", article, user);

    assertThat(
            jdbc.queryForObject(
                "select count(*) from articles_users where article_id = ? and user_id = ?",
                Integer.class,
                article,
                user))
        .isEqualTo(2);
    assertThat(indexes("articles_users"))
        .containsEntry(
            "index_articles_users_on_article_id_and_user_id",
            "CREATE INDEX index_articles_users_on_article_id_and_user_id ON public.articles_users"
                + " USING btree (article_id, user_id)");
  }
}
