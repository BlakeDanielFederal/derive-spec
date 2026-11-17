package io.conduit.api.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.WebTestDomain;
import io.conduit.api.security.TokenService;
import io.conduit.core.model.Article;
import io.conduit.core.model.Follow;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryFollowRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * The article endpoints over HTTP: create and the article JSON, show by slug (RULE-034), owner-only
 * update (RULE-032) and delete (RULE-027), the list (RULE-033), the feed (RULE-031), favorites and
 * the top-level routes (RULE-040).
 */
@ApiWebMvcTest(
    controllers = {
      ArticlesController.class,
      FavoritesController.class,
      TagsController.class,
      CommentsController.class
    })
@Import(WebTestDomain.class)
class ArticlesControllerTest {

  @Autowired MockMvc mvc;
  @Autowired InMemoryUserRepository userRows;
  @Autowired InMemoryArticleRepository articleRows;
  @Autowired InMemoryTagRepository tagRows;
  @Autowired InMemoryFollowRepository follows;
  @Autowired UserService users;
  @Autowired TokenService tokens;

  private String owner;
  private String other;

  @BeforeEach
  void users() {
    userRows.clear();
    articleRows.clear();
    tagRows.clear();
    follows.clear();
    owner = "Bearer " + tokens.issue(users.register(new NewUser("own", "own@example.com", "pw")));
    other = "Bearer " + tokens.issue(users.register(new NewUser("oth", "oth@example.com", "pw")));
  }

  private ResultActions send(MockHttpServletRequestBuilder request, String auth, String json)
      throws Exception {
    if (auth != null) {
      request.header("Authorization", auth);
    }
    if (json != null) {
      request.contentType(MediaType.APPLICATION_JSON).content(json);
    }
    return mvc.perform(request);
  }

  private ResultActions create(String title, String tagList) throws Exception {
    String tags = tagList == null ? "" : ",\"tagList\":" + tagList;
    return send(
        post("/api/articles"),
        owner,
        "{\"article\":{\"title\":\""
            + title
            + "\",\"description\":\"d\",\"body\":\"b\""
            + tags
            + "}}");
  }

  @Test
  void create_rendersTheArticle() throws Exception {
    create("Hello World", "[\"x\",\"y\"]")
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.title").value("Hello World"))
        .andExpect(jsonPath("$.article.slug").value("hello-world"))
        .andExpect(jsonPath("$.article.description").value("d"))
        .andExpect(jsonPath("$.article.body").value("b"))
        .andExpect(jsonPath("$.article.author.username").value("own"))
        .andExpect(jsonPath("$.article.author.email").value("own@example.com"))
        .andExpect(jsonPath("$.article.favorited").value(false))
        .andExpect(jsonPath("$.article.favoritesCount").value(0))
        .andExpect(jsonPath("$.article.tagList[0]").value("x"))
        .andExpect(jsonPath("$.article.tagList[1]").value("y"))
        .andExpect(jsonPath("$.article.id").doesNotExist())
        .andExpect(jsonPath("$.article.user_id").doesNotExist());
  }

  @Test
  void createWithoutTagList_storesTheArticleAndAnswers500AsLegacy() throws Exception {
    create("No Tags", null).andExpect(status().isInternalServerError());
    assertThat(articleRows.all()).extracting(Article::getTitle).containsExactly("No Tags");
  }

  @Test
  void createWithoutAnArticlePayload_is400_andWithoutAToken_401() throws Exception {
    send(post("/api/articles"), owner, "{}").andExpect(status().isBadRequest());
    send(post("/api/articles"), owner, "{\"article\":{}}").andExpect(status().isBadRequest());
    send(post("/api/articles"), null, "{}").andExpect(status().isUnauthorized());
  }

  // RULE-034

  @Test
  void slugMatchingAnArticle_isShown() throws Exception {
    create("Find Me", "[]");
    send(get("/api/articles/find-me"), other, null)
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.title").value("Find Me"));
    send(get("/api/articles/find-me"), null, null).andExpect(status().isUnauthorized());
  }

  @Test
  void slugSharedBySeveralArticles_usesTheFirst() throws Exception {
    create("Shared", "[]");
    create("Other", "[]");
    send(put("/api/articles/other"), owner, "{\"article\":{\"title\":\"Shared\",\"body\":\"2\"}}")
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.slug").value("shared"));

    send(get("/api/articles/shared"), owner, null).andExpect(jsonPath("$.article.body").value("b"));
  }

  @Test
  void characterisation_unknownSlug_isAServerErrorAsInLegacy() throws Exception {
    send(get("/api/articles/nope"), owner, null).andExpect(status().isInternalServerError());
    send(put("/api/articles/nope"), owner, "{\"article\":{\"body\":\"x\"}}")
        .andExpect(status().isInternalServerError());
    send(delete("/api/articles/nope"), owner, null).andExpect(status().isInternalServerError());
  }

  // RULE-032 / RULE-030

  @Test
  void nonOwnerUpdate_is401AndTheArticleIsUnchanged() throws Exception {
    create("Mine", "[]");
    send(put("/api/articles/mine"), other, "{\"article\":{\"body\":\"hijacked\"}}")
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
    assertThat(articleRows.all().get(0).getBody()).isEqualTo("b");
  }

  @Test
  void ownerUpdate_isApplied_withPutOrPatch() throws Exception {
    create("Mine", "[]");
    send(put("/api/articles/mine"), owner, "{\"article\":{\"body\":\"edited\"}}")
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.body").value("edited"));
    send(patch("/api/articles/mine"), owner, "{\"article\":{\"description\":\"d2\"}}")
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.description").value("d2"));
  }

  @Test
  void updateWithATagList_is500AndChangesNothing_asLegacy() throws Exception {
    create("Mine", "[\"keep\"]");
    send(put("/api/articles/mine"), owner, "{\"article\":{\"body\":\"x\",\"tagList\":[\"n\"]}}")
        .andExpect(status().isInternalServerError());
    send(put("/api/articles/mine"), other, "{\"article\":{\"body\":\"x\",\"tagList\":[\"n\"]}}")
        .andExpect(status().isUnauthorized());
    assertThat(articleRows.all().get(0).getBody()).isEqualTo("b");
  }

  @Test
  void blankFieldOnUpdate_is422WithTheFieldMap() throws Exception {
    create("Mine", "[]");
    send(put("/api/articles/mine"), owner, "{\"article\":{\"title\":\"\"}}")
        .andExpect(status().isUnprocessableEntity())
        .andExpect(content().json("{\"title\":[\"can't be blank\"]}", true));
  }

  // RULE-027

  @Test
  void nonOwnerDelete_is401AndTheArticleRemains() throws Exception {
    create("Mine", "[]");
    send(delete("/api/articles/mine"), other, null)
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
    assertThat(articleRows.all()).hasSize(1);
  }

  @Test
  void ownerDelete_is204() throws Exception {
    create("Mine", "[]");
    send(delete("/api/articles/mine"), owner, null).andExpect(status().isNoContent());
    assertThat(articleRows.all()).isEmpty();
  }

  // RULE-033

  @Test
  void list_isNewestFirst_countsThePage_andPagesOnlyWithBothParameters() throws Exception {
    create("First", "[\"t1\"]");
    create("Second", "[\"t2\"]");

    send(get("/api/articles"), owner, null)
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.articlesCount").value(2))
        .andExpect(jsonPath("$.articles[0].title").value("Second"));
    send(get("/api/articles?offset=1&limit=1"), owner, null)
        .andExpect(jsonPath("$.articlesCount").value(1))
        .andExpect(jsonPath("$.articles[0].title").value("First"));
    send(get("/api/articles?offset=1&limit="), owner, null)
        .andExpect(jsonPath("$.articlesCount").value(2));
    send(get("/api/articles?limit=1"), owner, null).andExpect(jsonPath("$.articlesCount").value(2));
    send(get("/api/articles?tag=t1&author=own&favorited="), owner, null)
        .andExpect(jsonPath("$.articlesCount").value(1))
        .andExpect(jsonPath("$.articles[0].title").value("First"));
    send(get("/api/articles"), null, null).andExpect(status().isUnauthorized());
  }

  @Test
  void listEntriesReportFavoritedFalse_evenForTheFavoritingReader() throws Exception {
    create("Liked", "[]");
    send(post("/api/articles/liked/favorite"), owner, null)
        .andExpect(jsonPath("$.article.favorited").value(true))
        .andExpect(jsonPath("$.article.favoritesCount").value(1));

    send(get("/api/articles"), owner, null)
        .andExpect(jsonPath("$.articles[0].favorited").value(false))
        .andExpect(jsonPath("$.articles[0].favoritesCount").value(1));
  }

  // RULE-031

  @Test
  void feed_listsArticlesByTheReadersFollowers() throws Exception {
    create("By owner", "[]");
    // "own" follows "oth": "own" is one of oth's followers, so oth's feed shows own's article.
    follows.save(
        new Follow(
            userRows.findByUsername("own").orElseThrow().getId(),
            userRows.findByUsername("oth").orElseThrow().getId()));

    send(get("/api/articles/feed"), other, null)
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.articlesCount").value(1))
        .andExpect(jsonPath("$.articles[0].title").value("By owner"));
    send(get("/api/articles/feed"), owner, null).andExpect(jsonPath("$.articlesCount").value(0));
  }

  // RULE-040

  @Test
  void topLevelArticlePath_routesToTheArticleActions() throws Exception {
    send(
            post("/articles"),
            owner,
            "{\"article\":{\"title\":\"Top\",\"description\":\"d\","
                + "\"body\":\"b\",\"tagList\":[]}}")
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.slug").value("top"));
    send(get("/articles"), owner, null).andExpect(jsonPath("$.articles[0].title").value("Top"));
    send(get("/articles"), null, null).andExpect(status().isUnauthorized());
    // Member routes are keyed by id, which never names an article: as an unknown slug.
    send(get("/articles/1"), owner, null).andExpect(status().isInternalServerError());
    send(delete("/articles/1"), owner, null).andExpect(status().isInternalServerError());
  }

  @Test
  void topLevelCommentsPath_needsATokenAndFindsNoArticle() throws Exception {
    for (MockHttpServletRequestBuilder request :
        new MockHttpServletRequestBuilder[] {
          get("/comments"), post("/comments"), delete("/comments/1")
        }) {
      mvc.perform(request).andExpect(status().isUnauthorized());
      mvc.perform(request.header("Authorization", owner)).andExpect(status().isNotFound());
    }
    mvc.perform(put("/comments/1")).andExpect(status().isNotFound());
  }

  @Test
  void topLevelTagsPath_isOpen_andApiTagsHasNoMemberRoutes() throws Exception {
    create("Tagged", "[\"t1\",\"t2\"]");
    mvc.perform(get("/tags"))
        .andExpect(status().isOk())
        .andExpect(content().json("{\"tags\":[\"t1\",\"t2\"]}", true));
    mvc.perform(get("/api/tags")).andExpect(status().isOk());
    mvc.perform(delete("/api/tags/1")).andExpect(status().isNotFound());
    mvc.perform(delete("/tags/1").header("Authorization", owner)).andExpect(status().isNotFound());
  }
}
