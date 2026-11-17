package io.conduit.article;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.common.LegacyServerError;
import io.conduit.user.User;
import io.conduit.user.UserRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/**
 * RULE-026 (articles#favorite/unfavorite, app/controllers/articles_controller.rb:57-67), RULE-031
 * and RULE-032 (Article#favorite/unfavorite, app/models/article.rb:24-30) and RULE-036 (the
 * favorite routes, config/routes.rb:11-12).
 */
class ArticleFavoritesTest extends ArticleApiTest {

    @Autowired
    private ArticleService service;
    @Autowired
    private ArticleRepository articles;
    @Autowired
    private UserRepository users;

    private long favoriteRows(String username) {
        return jdbc.queryForObject("SELECT count(*) FROM articles_users x JOIN users u ON u.id = x.user_id "
                + "WHERE u.username = ?", Long.class, username);
    }

    private JsonNode article(MvcResult result) throws Exception {
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        return body(result).get("article");
    }

    // ---- RULE-026 -------------------------------------------------------------------------

    @Test
    void favoriteAnArticleBySlug() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        create(jake, "Liked", "t");
        assertThat(masked(as(jane, post("/api/articles/liked/favorite")))).isEqualTo("{\"article\":{\"title\":\"Liked\","
                + "\"slug\":\"liked\",\"description\":\"desc\",\"body\":\"body\","
                + "\"created_at\":\"<ts>\",\"updated_at\":\"<ts>\","
                + "\"author\":{\"username\":\"jake\",\"email\":\"jake@example.com\",\"image\":null,\"bio\":null},"
                + "\"favorited\":true,\"favoritesCount\":1,\"tagList\":[\"t\"]}}");
        assertThat(favoriteRows("jane")).isOne();
        // a no-op favorite still answers the article
        assertThat(article(as(jane, post("/api/articles/liked/favorite"))).get("favoritesCount").asInt()).isOne();
        // an unknown slug: nil.favorite raises (500); no token: 401
        assertThatThrownBy(() -> as(jane, post("/api/articles/nope/favorite"))).hasRootCauseInstanceOf(LegacyServerError.class);
        assertThat(perform(post("/api/articles/liked/favorite")).getResponse().getStatus()).isEqualTo(401);
    }

    @Test
    void unfavoriteAnArticleBySlug() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        create(jake, "Liked", "t");
        as(jane, post("/api/articles/liked/favorite"));
        as(jake, post("/api/articles/liked/favorite"));
        JsonNode article = article(as(jane, delete("/api/articles/liked/favorite")));
        assertThat(article.get("favorited").asBoolean()).isFalse();
        assertThat(article.get("favoritesCount").asInt()).isOne();
        assertThat(favoriteRows("jane")).isZero();
        assertThatThrownBy(() -> as(jane, delete("/api/articles/nope/favorite"))).hasRootCauseInstanceOf(LegacyServerError.class);
        assertThat(perform(delete("/api/articles/liked/favorite")).getResponse().getStatus()).isEqualTo(401);
    }

    // ---- RULE-031 -------------------------------------------------------------------------

    @Test
    void firstFavorite() {
        User jake = users.saveAndFlush(new User("jake", "jake@example.com", null));
        Article article = articles.saveAndFlush(new Article(jake, "T", "D", "B"));
        service.favorite(article, jake);
        assertThat(articles.isFavoritedBy(article.getId(), jake.getId())).isTrue();
        assertThat(articles.countFavorites(article.getId())).isOne();
    }

    @Test
    void duplicateFavoriteIgnored() {
        User jake = users.saveAndFlush(new User("jake", "jake@example.com", null));
        Article article = articles.saveAndFlush(new Article(jake, "T", "D", "B"));
        service.favorite(article, jake);
        service.favorite(article, jake);
        assertThat(articles.countFavorites(article.getId())).isOne();
    }

    // ---- RULE-032 -------------------------------------------------------------------------

    @Test
    void unfavoriteAnExistingFavorite() {
        User jake = users.saveAndFlush(new User("jake", "jake@example.com", null));
        User jane = users.saveAndFlush(new User("jane", "jane@example.com", null));
        Article article = articles.saveAndFlush(new Article(jake, "T", "D", "B"));
        service.favorite(article, jake);
        service.favorite(article, jane);
        service.unfavorite(article, jake);
        assertThat(articles.isFavoritedBy(article.getId(), jake.getId())).isFalse();
        assertThat(articles.isFavoritedBy(article.getId(), jane.getId())).isTrue();
    }

    @Test
    void unfavoriteWithoutAPriorFavorite() throws Exception {
        String jake = signedUp("jake");
        String jane = signedUp("jane");
        create(jake, "Liked", "t");
        as(jake, post("/api/articles/liked/favorite"));
        JsonNode article = article(as(jane, delete("/api/articles/liked/favorite")));
        assertThat(article.get("favorited").asBoolean()).isFalse();
        assertThat(article.get("favoritesCount").asInt()).isOne();
        assertThat(count("articles_users")).isOne();
    }

    // ---- RULE-036 -------------------------------------------------------------------------

    @Test
    void postCreatesAFavorite() throws Exception {
        String jake = signedUp("jake");
        create(jake, "Liked", "t");
        // routed to favorite, not to the article resource (and not to a comment or show route)
        assertThat(article(as(jake, post("/api/articles/liked/favorite"))).get("favorited").asBoolean()).isTrue();
        assertThat(article(as(jake, post("/api/articles/liked/favorite"))).get("favoritesCount").asInt()).isOne();
        assertThat(article(as(jake, post("/api/articles/liked/favorite.json"))).get("favoritesCount").asInt()).isOne();
        assertThat(favoriteRows("jake")).isOne();
        // only POST and DELETE are routed on /favorite
        assertThat(as(jake, get("/api/articles/liked/favorite")).getResponse().getStatus()).isEqualTo(404);
    }

    @Test
    void deleteRetiresAFavorite() throws Exception {
        String jake = signedUp("jake");
        create(jake, "Liked", "t");
        as(jake, post("/api/articles/liked/favorite"));
        as(jake, post("/api/articles/liked/favorite"));
        assertThat(article(as(jake, delete("/api/articles/liked/favorite"))).get("favorited").asBoolean()).isFalse();
        assertThat(article(as(jake, delete("/api/articles/liked/favorite"))).get("favoritesCount").asInt()).isZero();
        assertThat(favoriteRows("jake")).isZero();
        // the article itself is untouched
        assertThat(count("articles")).isOne();
    }
}
