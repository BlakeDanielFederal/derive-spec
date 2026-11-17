package io.conduit.article;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import java.util.ArrayList;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/**
 * RULE-051 (ArticlesController#index, app/controllers/articles_controller.rb:4-13) and RULE-055
 * (Article filter scopes, app/models/article.rb:12-14).
 */
class ArticleListingTest extends ArticleApiTest {

    private String jake;

    /** Three articles by jake, created oldest-first, with their created_at reversed against id order. */
    private void threeArticles() throws Exception {
        jake = signedUp("jake");
        create(jake, "First", "dragons");
        create(jake, "Second", "angular");
        create(jake, "Third");
    }

    private JsonNode list(String query) throws Exception {
        MvcResult result = as(jake, get("/api/articles" + query));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        return body(result);
    }

    private static List<String> titles(JsonNode listing) {
        List<String> out = new ArrayList<>();
        listing.get("articles").forEach(a -> out.add(a.get("title").asText()));
        return out;
    }

    // ---- RULE-051 -------------------------------------------------------------------------

    @Test
    void listingWithoutPagingParameters() throws Exception {
        threeArticles();
        // ordered by created_at, not id: make the first article the newest
        jdbc.update("UPDATE articles SET created_at = now() + interval '1 hour' WHERE slug = 'first'");
        JsonNode listing = list("");
        assertThat(titles(listing)).containsExactly("First", "Third", "Second");
        assertThat(listing.get("articlesCount").asInt()).isEqualTo(3);
        // anonymous listing: every ArticlesController action requires a token
        MvcResult anonymous = perform(get("/api/articles"));
        assertThat(anonymous.getResponse().getStatus()).isEqualTo(401);
        assertThat(anonymous.getResponse().getContentAsString()).isEqualTo("{\"errors\":\"Unauthorized\"}");
        assertThat(as(jake, get("/api/articles.json")).getResponse().getStatus()).isEqualTo(200);
    }

    @Test
    void listingWithOffsetAndLimit() throws Exception {
        threeArticles();
        JsonNode page = list("?offset=1&limit=1");
        assertThat(titles(page)).containsExactly("Second");
        // articlesCount is the size of the page, not the total
        assertThat(page.get("articlesCount").asInt()).isEqualTo(1);
        assertThat(titles(list("?offset=0&limit=2"))).containsExactly("Third", "Second");
        assertThat(list("?offset=0&limit=0").get("articlesCount").asInt()).isZero();
        // offset is cast like String#to_i; a negative offset is no offset
        assertThat(titles(list("?offset=abc&limit=1"))).containsExactly("Third");
        assertThat(titles(list("?offset=1.7&limit=1"))).containsExactly("Second");
        assertThat(titles(list("?offset=-1&limit=1"))).containsExactly("Third");
        // a negative limit is no limit (SQLite LIMIT -1)
        assertThat(list("?offset=1&limit=-1").get("articlesCount").asInt()).isEqualTo(2);
        // limit goes through Kernel#Integer: a non-integer raises (500)
        for (String bad : List.of("abc", "1.5", "2x")) {
            assertThatThrownBy(() -> as(jake, get("/api/articles?offset=0&limit=" + bad)))
                    .hasRootCauseInstanceOf(io.conduit.common.LegacyServerError.class);
        }
        assertThat(titles(list("?offset=0&limit=0x1"))).containsExactly("Third");
    }

    @Test
    void onlyOnePagingParameterSupplied() throws Exception {
        threeArticles();
        assertThat(list("?limit=1").get("articlesCount").asInt()).isEqualTo(3);
        assertThat(list("?offset=2").get("articlesCount").asInt()).isEqualTo(3);
        assertThat(list("?offset=&limit=1").get("articlesCount").asInt()).isEqualTo(3);
        // a whitespace-only value is blank, so not present
        assertThat(body(as(jake, get("/api/articles").param("offset", " ").param("limit", "1")))
                .get("articlesCount").asInt()).isEqualTo(3);
    }

    // ---- RULE-055 (and RULE-051 wiring) ---------------------------------------------------

    @Test
    void filterByTag() throws Exception {
        threeArticles();
        assertThat(titles(list("?tag=dragons"))).containsExactly("First");
        // a tag linked twice lists the article twice (inner join, no eager load)
        create(jake, "Doubled", "dup", "dup");
        JsonNode doubled = list("?tag=dup");
        assertThat(titles(doubled)).containsExactly("Doubled", "Doubled");
        assertThat(doubled.get("articlesCount").asInt()).isEqualTo(2);
        // an empty filter value is not present: no filtering
        assertThat(list("?tag=").get("articlesCount").asInt()).isEqualTo(4);
        // paging and filtering compose in one query
        assertThat(titles(list("?tag=dup&offset=1&limit=5"))).containsExactly("Doubled");
    }

    @Test
    void filterByAuthor() throws Exception {
        threeArticles();
        String jane = signedUp("jane");
        create(jane, "By Jane");
        assertThat(titles(list("?author=jane"))).containsExactly("By Jane");
        assertThat(titles(list("?author=jake"))).containsExactly("Third", "Second", "First");
        // the author filter eager-loads the author: duplicate rows collapse into one article
        create(jake, "Doubled", "dup", "dup");
        JsonNode doubled = list("?tag=dup&author=jake");
        assertThat(titles(doubled)).containsExactly("Doubled");
        assertThat(doubled.get("articlesCount").asInt()).isOne();
    }

    @Test
    void filterByFavoriter() throws Exception {
        threeArticles();
        String jane = signedUp("jane");
        String john = signedUp("john");
        as(jane, post("/api/articles/second/favorite"));
        as(john, post("/api/articles/second/favorite"));
        as(jane, post("/api/articles/third/favorite"));
        assertThat(titles(list("?favorited=jane"))).containsExactly("Third", "Second");
        assertThat(titles(list("?favorited=john"))).containsExactly("Second");
        // with an author filter, the favorited condition lands on the author's users join
        // (legacy: both scopes say users.username): it then requires the author's username and
        // at least one favoriter
        assertThat(list("?author=jake&favorited=jane").get("articlesCount").asInt()).isZero();
        assertThat(titles(list("?author=jake&favorited=jake"))).containsExactly("Third", "Second");
    }

    @Test
    void noMatch() throws Exception {
        threeArticles();
        assertThat(list("?tag=nope").get("articlesCount").asInt()).isZero();
        assertThat(list("?author=nobody").get("articles").size()).isZero();
        // exact matching: a partial value or a different case matches nothing
        assertThat(list("?tag=drag").get("articlesCount").asInt()).isZero();
        assertThat(list("?tag=Dragons").get("articlesCount").asInt()).isZero();
        assertThat(list("?author=JAKE").get("articlesCount").asInt()).isZero();
        assertThat(list("?author=ja").get("articlesCount").asInt()).isZero();
    }

    /** Task 2.4: the filter columns compare byte-wise in the target database (collation C.UTF-8). */
    @Test
    void filterCollationIsCaseSensitive() {
        String collation = jdbc.queryForObject(
                "SELECT datcollate FROM pg_database WHERE datname = current_database()", String.class);
        assertThat(collation).isEqualTo("C.UTF-8");
        assertThat(jdbc.queryForObject("SELECT 'Dragons' = 'dragons'", Boolean.class)).isFalse();
    }
}
