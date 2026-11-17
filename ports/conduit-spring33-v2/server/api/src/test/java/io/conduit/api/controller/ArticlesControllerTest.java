package io.conduit.api.controller;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.BDDMockito.given;
import static org.mockito.BDDMockito.willThrow;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.security.TokenService;
import io.conduit.api.support.ApiSliceTest;
import io.conduit.api.support.SliceMocks;
import io.conduit.api.support.TestUsers;
import io.conduit.core.error.NotFoundException;
import io.conduit.core.error.NotOwnerException;
import io.conduit.core.error.UnsupportedArticleInputException;
import io.conduit.core.error.ValidationException;
import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleChanges;
import io.conduit.core.service.ArticleDetails;
import io.conduit.core.service.ArticleDraft;
import io.conduit.core.service.ArticleService;
import io.conduit.core.service.UserService;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/** The articles resource over MockMvc: RULE-021, 004, 019, 057 statuses and the article JSON. */
@ApiSliceTest
class ArticlesControllerTest extends SliceMocks {

  @Autowired MockMvc mvc;
  @Autowired TokenService tokens;
  @Autowired UserService userService;
  @Autowired ArticleService articleService;

  User alice;
  String token;
  ArticleDetails details;

  @BeforeEach
  void setUp() {
    alice = TestUsers.user(7, "alice", "alice@example.com");
    given(userService.findById(7L)).willReturn(Optional.of(alice));
    token = tokens.issue(7L);
    Article article =
        new Article(alice, "How to Train Your Dragon", "how-to-train-your-dragon", "d", "b");
    details = new ArticleDetails(article, alice, List.of("dragons", "training"), 2, true);
  }

  MockHttpServletRequestBuilder authed(MockHttpServletRequestBuilder request) {
    return request
        .header("Authorization", "Token " + token)
        .contentType(MediaType.APPLICATION_JSON);
  }

  // RULE-021 Successful creation: 200 with the article representation
  @Test
  void createReturns200WithTheArticle() throws Exception {
    given(articleService.create(any(), any())).willReturn(details);

    mvc.perform(
            authed(post("/api/articles"))
                .content(
                    "{\"article\":{\"title\":\"How to Train Your Dragon\",\"description\":\"d\","
                        + "\"body\":\"b\",\"tagList\":[\"dragons\",\"training\"]}}"))
        .andExpect(status().isOk())
        .andExpect(
            content()
                .json(
                    "{\"article\":{\"title\":\"How to Train Your Dragon\","
                        + "\"slug\":\"how-to-train-your-dragon\",\"description\":\"d\",\"body\":\"b\","
                        + "\"created_at\":null,\"updated_at\":null,"
                        + "\"author\":{\"username\":\"alice\",\"email\":\"alice@example.com\","
                        + "\"bio\":null,\"image\":null},"
                        + "\"favorited\":true,\"favoritesCount\":2,"
                        + "\"tagList\":[\"dragons\",\"training\"]}}",
                    true));
    ArgumentCaptor<ArticleDraft> draft = ArgumentCaptor.forClass(ArticleDraft.class);
    verify(articleService).create(eq(alice), draft.capture());
    assertThat(draft.getValue())
        .isEqualTo(
            new ArticleDraft("How to Train Your Dragon", "d", "b", List.of("dragons", "training")));
  }

  // RULE-021 Failed validation on creation: 422 with the bare field map
  @Test
  void failedCreationIs422WithTheFieldMap() throws Exception {
    given(articleService.create(any(), any()))
        .willThrow(new ValidationException(Map.of("title", List.of("can't be blank"))));
    mvc.perform(
            authed(post("/api/articles")).content("{\"article\":{\"title\":\"\",\"tagList\":[]}}"))
        .andExpect(status().isUnprocessableEntity())
        .andExpect(content().json("{\"title\":[\"can't be blank\"]}", true));
  }

  @Test
  void createWithoutATagListIs500() throws Exception {
    given(articleService.create(any(), any()))
        .willThrow(new UnsupportedArticleInputException("a new article needs a tagList"));
    mvc.perform(
            authed(post("/api/articles"))
                .content("{\"article\":{\"title\":\"t\",\"description\":\"d\",\"body\":\"b\"}}"))
        .andExpect(status().isInternalServerError());
    verify(articleService).create(alice, new ArticleDraft("t", "d", "b", null));
  }

  @Test
  void aMissingOrEmptyArticleEnvelopeIs400() throws Exception {
    mvc.perform(authed(post("/api/articles")).content("{}")).andExpect(status().isBadRequest());
    mvc.perform(authed(post("/api/articles")).content("{\"article\":{}}"))
        .andExpect(status().isBadRequest());
    mvc.perform(authed(put("/api/articles/x")).content("{\"article\":{}}"))
        .andExpect(status().isBadRequest());
    verify(articleService, never()).create(any(), any());
  }

  @Test
  void everyArticleRouteNeedsAToken() throws Exception {
    mvc.perform(get("/api/articles/x"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
    mvc.perform(post("/api/articles").contentType(MediaType.APPLICATION_JSON).content("{}"))
        .andExpect(status().isUnauthorized());
    mvc.perform(put("/api/articles/x")).andExpect(status().isUnauthorized());
    mvc.perform(delete("/api/articles/x")).andExpect(status().isUnauthorized());
  }

  // RULE-057 Existing slug
  @Test
  void showReturnsTheArticleForTheSlug() throws Exception {
    given(articleService.get("how-to-train-your-dragon", alice)).willReturn(details);
    mvc.perform(authed(get("/api/articles/how-to-train-your-dragon")))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.slug").value("how-to-train-your-dragon"))
        .andExpect(jsonPath("$.article.tagList[1]").value("training"));
  }

  // RULE-057 Unmatched slug: legacy answers a server error on show, update and delete
  @Test
  void anUnmatchedSlugIs500() throws Exception {
    given(articleService.get(eq("nope"), any())).willThrow(new NotFoundException("article"));
    given(articleService.update(eq("nope"), any(), any()))
        .willThrow(new NotFoundException("article"));
    willThrow(new NotFoundException("article")).given(articleService).delete(eq("nope"), any());
    mvc.perform(authed(get("/api/articles/nope"))).andExpect(status().isInternalServerError());
    mvc.perform(authed(put("/api/articles/nope")).content("{\"article\":{\"body\":\"x\"}}"))
        .andExpect(status().isInternalServerError());
    mvc.perform(authed(delete("/api/articles/nope"))).andExpect(status().isInternalServerError());
  }

  // RULE-004 Non-owner update: 401 {"errors":"Unauthorized"}
  @Test
  void nonOwnerUpdateIs401() throws Exception {
    given(articleService.update(eq("s"), any(), any())).willThrow(new NotOwnerException());
    mvc.perform(authed(put("/api/articles/s")).content("{\"article\":{\"body\":\"hacked\"}}"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
  }

  // RULE-004 Owner valid update
  @Test
  void ownerUpdateReturnsTheArticle() throws Exception {
    given(articleService.update(eq("s"), any(), any())).willReturn(details);
    mvc.perform(authed(put("/api/articles/s")).content("{\"article\":{\"body\":\"edited\"}}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.title").value("How to Train Your Dragon"));
    verify(articleService).update("s", alice, new ArticleChanges(null, null, "edited", false));
  }

  // RULE-004 Owner invalid update: 422 with the bare field map
  @Test
  void invalidUpdateIs422() throws Exception {
    given(articleService.update(eq("s"), any(), any()))
        .willThrow(new ValidationException(Map.of("body", List.of("can't be blank"))));
    mvc.perform(authed(put("/api/articles/s")).content("{\"article\":{\"body\":\"\"}}"))
        .andExpect(status().isUnprocessableEntity())
        .andExpect(content().json("{\"body\":[\"can't be blank\"]}", true));
  }

  @Test
  void anUpdateCarryingATagListIsPassedOnAsSuch() throws Exception {
    given(articleService.update(eq("s"), any(), any()))
        .willThrow(new UnsupportedArticleInputException("an update cannot change the tagList"));
    mvc.perform(authed(put("/api/articles/s")).content("{\"article\":{\"tagList\":[]}}"))
        .andExpect(status().isInternalServerError());
    verify(articleService).update("s", alice, new ArticleChanges(null, null, null, true));
  }

  // RULE-019 Non-owner delete: 401
  @Test
  void nonOwnerDeleteIs401() throws Exception {
    willThrow(new NotOwnerException()).given(articleService).delete(eq("s"), any());
    mvc.perform(authed(delete("/api/articles/s")))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
  }

  // RULE-019 Owner delete: 204, no body
  @Test
  void ownerDeleteIs204() throws Exception {
    mvc.perform(authed(delete("/api/articles/s")))
        .andExpect(status().isNoContent())
        .andExpect(content().string(""));
    verify(articleService).delete("s", alice);
  }
}
