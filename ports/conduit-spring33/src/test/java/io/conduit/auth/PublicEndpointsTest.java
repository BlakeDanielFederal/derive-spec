package io.conduit.auth;

import io.conduit.support.ApiTest;
import io.conduit.tag.Tag;
import io.conduit.tag.TagRepository;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.test.web.servlet.MvcResult;

import java.util.Map;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;

/**
 * RULE-054: login, tags#index, profiles#show and users#create skip authorization; everything
 * else requires a token. The probe controllers stand in for controllers that later changes add
 * (profiles#show is a method-level opt-out, articles#index has none).
 */
@Import({PublicEndpointsTest.ProbeProfilesController.class, PublicEndpointsTest.ProbeArticlesController.class})
class PublicEndpointsTest extends ApiTest {

    /** Like legacy ProfilesController: {@code skip_before_action :authorize_request, only: [:show]}. */
    @RestController
    static class ProbeProfilesController {
        @SkipAuthorization
        @GetMapping("/probe/profiles/{username}")
        Map<String, Object> show(@PathVariable String username, @CurrentUser io.conduit.user.User currentUser) {
            return Map.of("profile", username, "anonymous", currentUser == null);
        }

        @org.springframework.web.bind.annotation.PostMapping("/probe/profiles/{username}/follow")
        Map<String, Object> follow(@PathVariable String username) {
            return Map.of("followed", username);
        }
    }

    /** A controller with no opt-out at all, like legacy ArticlesController and CommentsController. */
    @RestController
    static class ProbeArticlesController {
        @GetMapping("/probe/articles")
        Map<String, Object> index() {
            return Map.of("articles", java.util.List.of());
        }
    }

    @Autowired
    private TagRepository tags;

    @Test
    void tagListingWithoutToken() throws Exception {
        tags.save(new Tag("dragons"));
        tags.save(new Tag("angular"));
        MvcResult result = perform(get("/api/tags"));
        assertThat(result.getResponse().getStatus()).isEqualTo(200);
        assertThat(result.getResponse().getContentAsString()).isEqualTo("{\"tags\":[\"angular\",\"dragons\"]}");
        // a token that would be rejected elsewhere is ignored here
        assertThat(perform(get("/api/tags").header("Authorization", "Token garbage")).getResponse().getStatus())
                .isEqualTo(200);
    }

    @Test
    void loginProfileViewingAndRegistrationWithoutToken() throws Exception {
        assertThat(register("jake").getResponse().getStatus()).isEqualTo(201);
        assertThat(login("jake@example.com", PASSWORD).getResponse().getStatus()).isEqualTo(200);
        MvcResult profile = perform(get("/probe/profiles/jake"));
        assertThat(profile.getResponse().getStatus()).isEqualTo(200);
        assertThat(body(profile).get("anonymous").asBoolean()).isTrue();
        // the opt-out is per action: the controller's other actions stay protected
        MvcResult follow = perform(org.springframework.test.web.servlet.request.MockMvcRequestBuilders
                .post("/probe/profiles/jake/follow"));
        assertThat(follow.getResponse().getStatus()).isEqualTo(401);
    }

    @Test
    void articleListingWithoutTokenIsUnauthorized() throws Exception {
        for (String path : new String[]{"/probe/articles", "/api/user"}) {
            MvcResult result = perform(get(path));
            assertThat(result.getResponse().getStatus()).as(path).isEqualTo(401);
            assertThat(result.getResponse().getContentAsString()).isEqualTo("{\"errors\":\"Unauthorized\"}");
        }
        String token = signedUp("jake");
        assertThat(perform(get("/probe/articles").header("Authorization", "Token " + token)).getResponse().getStatus())
                .isEqualTo(200);
    }
}
