package io.conduit.article;

import io.conduit.support.PostgresIntegrationTest;
import io.conduit.user.User;
import io.conduit.user.UserRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.transaction.support.TransactionTemplate;

import java.util.List;
import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-040: favouriting an article inserts an articles_users row. */
class ArticleFavoritesAssociationTest extends PostgresIntegrationTest {

    @Autowired
    ArticleRepository articles;

    @Autowired
    UserRepository users;

    @Autowired
    TransactionTemplate tx;

    @Test
    void userFavouritesAnArticle() {
        User author = users.saveAndFlush(new User("author", "author@example.com", null));
        Long fanId = users.saveAndFlush(new User("fan", "fan@example.com", null)).getId();
        Long articleId = articles.saveAndFlush(new Article(author, "T", "D", "B")).getId();

        tx.executeWithoutResult(s -> articles.findById(articleId).orElseThrow()
                .addFavoritedBy(users.findById(fanId).orElseThrow()));

        List<Map<String, Object>> rows = jdbc.queryForList("SELECT article_id, user_id FROM articles_users");
        assertThat(rows).hasSize(1);
        assertThat(((Number) rows.get(0).get("article_id")).longValue()).isEqualTo(articleId);
        assertThat(((Number) rows.get(0).get("user_id")).longValue()).isEqualTo(fanId);
    }

    @Test
    void articleUserPairIsIndexedNonUniquely() {
        Map<String, Object> idx = jdbc.queryForMap(
                "SELECT indexdef FROM pg_indexes WHERE tablename = 'articles_users' "
                        + "AND indexname = 'index_articles_users_on_article_id_and_user_id'");
        String def = (String) idx.get("indexdef");
        assertThat(def).contains("(article_id, user_id)").doesNotContain("UNIQUE");
    }
}
