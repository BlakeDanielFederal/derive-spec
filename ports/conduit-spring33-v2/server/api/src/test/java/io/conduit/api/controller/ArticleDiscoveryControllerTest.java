package io.conduit.api.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.isNull;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.security.TokenService;
import io.conduit.api.support.ApiSliceTest;
import io.conduit.api.support.SliceMocks;
import io.conduit.api.support.TestUsers;
import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.repository.ArticleFilter;
import io.conduit.core.service.ArticleDetails;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * Article discovery over MockMvc: RULE-045 list parameters and shape, RULE-044 feed address,
 * RULE-051 routing, RULE-052 root-level routes, RULE-060 tag routes.
 */
@ApiSliceTest
class ArticleDiscoveryControllerTest extends SliceMocks {

  @Autowired MockMvc mvc;
  @Autowired TokenService tokens;

  User alice;
  String token;
  ArticleDetails details;

  @BeforeEach
  void setUp() {
    alice = TestUsers.user(7, "alice", "alice@example.com");
    given(userServiceMock.findById(7L)).willReturn(Optional.of(alice));
    token = tokens.issue(7L);
    Article article = new Article(alice, "Dragons", "dragons", "d", "b");
    details = new ArticleDetails(article, alice, List.of("x"), 3, false);
    given(articleServiceMock.list(any(), any(), any())).willReturn(List.of(details, details));
    given(articleServiceMock.feed(any())).willReturn(List.of(details));
  }

  MockHttpServletRequestBuilder authed(MockHttpServletRequestBuilder request) {
    return request.header("Authorization", "Token " + token);
  }

  // RULE-045 List without parameters: {articles, articlesCount}
  @Test
  void listAnswersArticlesAndTheirCount() throws Exception {
    mvc.perform(authed(get("/api/articles")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.articlesCount").value(2))
        .andExpect(jsonPath("$.articles[0].slug").value("dragons"))
        .andExpect(jsonPath("$.articles[0].author.username").value("alice"))
        .andExpect(jsonPath("$.articles[0].favoritesCount").value(3))
        .andExpect(jsonPath("$.articles[0].tagList[0]").value("x"))
        .andExpect(jsonPath("$.articles[0].id").doesNotExist());
    verify(articleServiceMock).list(ArticleFilter.NONE, null, null);
  }

  // RULE-045 Filters and paging supplied; blank values count as absent
  @Test
  void parametersReachTheServiceBlankOnesAsAbsent() throws Exception {
    mvc.perform(authed(get("/api/articles?tag=t&author=&favorited=bob&offset=&limit=2")))
        .andExpect(status().isOk());
    verify(articleServiceMock).list(new ArticleFilter("t", null, "bob"), null, 2);

    mvc.perform(authed(get("/api/articles?author=alice&offset=1&limit=1")))
        .andExpect(status().isOk());
    verify(articleServiceMock).list(new ArticleFilter(null, "alice", null), 1, 1);
  }

  // RULE-045 paging values must be non-negative integers (no Ruby number parsing)
  @Test
  void malformedPagingIsABadRequest() throws Exception {
    for (String q : List.of("offset=abc&limit=1", "offset=1&limit=2abc", "offset=-1&limit=1")) {
      mvc.perform(authed(get("/api/articles?" + q))).andExpect(status().isBadRequest());
    }
    verify(articleServiceMock, never()).list(any(), any(), any());
  }

  // RULE-045: the list needs a token (legacy does not skip its authorization)
  @Test
  void listNeedsAToken() throws Exception {
    mvc.perform(get("/api/articles"))
        .andExpect(status().isUnauthorized())
        .andExpect(jsonPath("$.errors").value("Unauthorized"));
  }

  // RULE-044 / RULE-051 Feed address is not treated as a slug; paging ignored
  @Test
  void feedIsTheFeedNotASlug() throws Exception {
    mvc.perform(authed(get("/api/articles/feed?offset=0&limit=1")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.articlesCount").value(1))
        .andExpect(jsonPath("$.articles[0].slug").value("dragons"));
    verify(articleServiceMock).feed(alice);
    verify(articleServiceMock, never()).get(anyString(), any());
    mvc.perform(get("/api/articles/feed")).andExpect(status().isUnauthorized());
  }

  // RULE-052 Standard REST request at a root-level path: /articles and /tags dispatch
  @Test
  void rootLevelArticlesAndTags() throws Exception {
    mvc.perform(authed(get("/articles?author=alice")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.articlesCount").value(2));
    verify(articleServiceMock).list(new ArticleFilter(null, "alice", null), null, null);
    mvc.perform(get("/articles")).andExpect(status().isUnauthorized());

    given(tagServiceMock.allNames()).willReturn(List.of("a", "b"));
    mvc.perform(get("/tags"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.tags[1]").value("b"));
  }

  // RULE-052 Root-level article addressed by id: no slug, so no article (legacy answers 500)
  @Test
  void rootLevelArticleByIdFindsNoArticle() throws Exception {
    mvc.perform(authed(get("/articles/1"))).andExpect(status().isInternalServerError());
    mvc.perform(
            authed(put("/articles/1"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"article\":{\"body\":\"x\"}}"))
        .andExpect(status().isInternalServerError());
    mvc.perform(authed(delete("/articles/1"))).andExpect(status().isInternalServerError());
    mvc.perform(get("/articles/1")).andExpect(status().isUnauthorized());
    verify(articleServiceMock, never()).get(any(), any());
    verify(articleServiceMock, never()).delete(any(), any());
  }

  // RULE-060 Other tag operations under the versioned API are not provided
  @Test
  void onlyTheTagListIsRouted() throws Exception {
    mvc.perform(authed(post("/api/tags"))).andExpect(status().isNotFound());
    mvc.perform(authed(get("/api/tags/1"))).andExpect(status().isNotFound());
    mvc.perform(authed(put("/api/tags/1"))).andExpect(status().isNotFound());
    mvc.perform(authed(delete("/api/tags/1"))).andExpect(status().isNotFound());
    mvc.perform(authed(delete("/tags/1"))).andExpect(status().isNotFound());
    verifyNoInteractions(tagServiceMock);
  }

  // PATCH /api/articles/:slug is routed to update, as legacy's resources route does
  @Test
  void patchUpdatesLikePut() throws Exception {
    given(articleServiceMock.update(eq("dragons"), any(), any())).willReturn(details);
    mvc.perform(
            authed(patch("/api/articles/dragons"))
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"article\":{\"body\":\"x\"}}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.slug").value("dragons"));
    verify(articleServiceMock).update(eq("dragons"), eq(alice), any());
    verify(articleServiceMock, never()).list(any(), isNull(), isNull());
  }
}
