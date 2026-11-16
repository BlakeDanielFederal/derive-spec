package io.conduit.article;

import io.conduit.tag.Tag;
import io.conduit.tag.TagRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;

/** RULE-030: Article#sync_tags, find-or-create by name then append (app/models/article.rb:16-22). */
class ArticleTagSyncTest extends ArticleApiTest {

    @Autowired
    TagRepository tags;

    @Test
    void existingTagAttached() throws Exception {
        Long dragons = tags.saveAndFlush(new Tag("dragons")).getId();
        String jake = signedUp("jake");
        MvcResult result = create(jake, "Dragons", "dragons");
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(count("tags")).isOne();
        assertThat(jdbc.queryForObject("SELECT tag_id FROM articles_tags", Long.class)).isEqualTo(dragons);
        assertThat(body(result).at("/article/tagList").toString()).isEqualTo("[\"dragons\"]");
    }

    @Test
    void newTagCreated() throws Exception {
        String jake = signedUp("jake");
        MvcResult result = create(jake, "Dragons", "dragons", "angular");
        assertThat(jdbc.queryForList("SELECT name FROM tags ORDER BY id", String.class))
                .containsExactly("dragons", "angular");
        assertThat(tagNamesOf("dragons")).containsExactly("dragons", "angular");
        assertThat(body(result).at("/article/tagList").toString()).isEqualTo("[\"dragons\",\"angular\"]");
        // legacy has no include? guard: a repeated name is attached twice; scalars are cast to
        // strings and nulls are dropped by Rails' params munging
        MvcResult repeated = as(jake, jsonBody(post("/api/articles"), "{\"article\":{\"title\":\"Again\","
                + "\"description\":\"d\",\"body\":\"b\",\"tagList\":[\"dragons\",5,true,null,\"dragons\"]}}"));
        assertThat(body(repeated).at("/article/tagList").toString()).isEqualTo("[\"dragons\",\"5\",\"t\",\"dragons\"]");
        assertThat(count("tags")).isEqualTo(4);
    }
}
