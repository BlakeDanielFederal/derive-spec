package io.conduit.tag;

import io.conduit.support.ApiTest;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/**
 * RULE-069: TagsController#index (app/controllers/tags_controller.rb:4-6) renders
 * {@code Tag.pluck(:name)}. Legacy SQLite answers {@code SELECT name FROM tags} from the unique
 * index on name, so the names come in byte order (uppercase before lowercase), not id order.
 */
class TagListingTest extends ApiTest {

    @Autowired
    private TagRepository tags;

    @Test
    void tagsRequested() throws Exception {
        tags.save(new Tag("zeta"));
        tags.save(new Tag("alpha"));
        tags.save(new Tag("Beta"));
        tags.save(new Tag("beta"));
        String token = signedUp("jake");
        MvcResult result = perform(get("/api/tags").header("Authorization", "Token " + token));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(result.getResponse().getContentAsString()).isEqualTo("{\"tags\":[\"Beta\",\"alpha\",\"beta\",\"zeta\"]}");
        assertThat(perform(get("/api/tags.json")).getResponse().getStatus()).isEqualTo(200);
    }

    @Test
    void unauthenticatedRequest() throws Exception {
        tags.save(new Tag("dragons"));
        tags.save(new Tag("angular"));
        MvcResult result = perform(get("/api/tags"));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(result.getResponse().getContentAsString()).isEqualTo("{\"tags\":[\"angular\",\"dragons\"]}");
        assertThat(perform(get("/api/tags")).getResponse().getContentAsString())
                .isEqualTo(perform(get("/api/tags").header("Authorization", "Token garbage")).getResponse().getContentAsString());
        assertThat(perform(get("/api/tags")).getResponse().getContentAsString()).isEqualTo("{\"tags\":[\"angular\",\"dragons\"]}");
    }
}
