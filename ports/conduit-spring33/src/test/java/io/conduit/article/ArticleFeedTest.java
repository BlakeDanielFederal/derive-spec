package io.conduit.article;

import com.fasterxml.jackson.databind.JsonNode;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MvcResult;

import java.util.ArrayList;
import java.util.List;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/**
 * RULE-050: ArticlesController#feed (app/controllers/articles_controller.rb:15-19) lists the
 * articles of {@code @current_user.followers}: the users who follow the current user (followers
 * rows with following_id = me), not the users the current user follows. Kept as legacy.
 */
class ArticleFeedTest extends ArticleApiTest {

    private List<String> feedTitles(String token) throws Exception {
        MvcResult result = as(token, get("/api/articles/feed"));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        JsonNode feed = body(result);
        List<String> out = new ArrayList<>();
        feed.get("articles").forEach(a -> out.add(a.get("title").asText()));
        assertThat(feed.get("articlesCount").asInt()).isEqualTo(out.size());
        return out;
    }

    @Test
    void authenticatedUserRequestsFeed() throws Exception {
        String jake = signedUp("jake");
        String fan = signedUp("fan");
        create(fan, "Fan One");
        create(fan, "Fan Two");
        create(fan, "Fan Three");
        // fan follows jake: fan is in jake.followers, so fan's articles are in jake's feed
        as(fan, post("/api/profiles/jake/follow"));
        assertThat(feedTitles(jake)).containsExactly("Fan Three", "Fan Two", "Fan One");
        // no paging: offset and limit are ignored
        assertThat(as(jake, get("/api/articles/feed?offset=0&limit=1")).getResponse().getContentAsString())
                .contains("\"articlesCount\":3");
        // favorited is rendered without a viewer
        as(jake, post("/api/articles/fan-one/favorite"));
        assertThat(as(jake, get("/api/articles/feed")).getResponse().getContentAsString())
                .doesNotContain("\"favorited\":true");
        assertThat(perform(get("/api/articles/feed")).getResponse().getStatus()).isEqualTo(401);
        assertThat(as(jake, get("/api/articles/feed.json")).getResponse().getStatus()).isEqualTo(200);
    }

    @Test
    void articleByAnUnrelatedAuthor() throws Exception {
        String jake = signedUp("jake");
        String idol = signedUp("idol");
        String other = signedUp("other");
        create(idol, "Idol Article");
        create(other, "Other Article");
        create(jake, "Own Article");
        // jake follows idol: idol is NOT in jake.followers, so idol's article is not in the feed
        as(jake, post("/api/profiles/idol/follow"));
        assertThat(feedTitles(jake)).isEmpty();
        // ... but jake's article is in idol's feed (jake follows idol)
        assertThat(feedTitles(idol)).containsExactly("Own Article");
        assertThat(feedTitles(other)).isEmpty();
    }
}
