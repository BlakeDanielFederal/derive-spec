package io.conduit.api.controller;

import static org.mockito.ArgumentMatchers.any;
import static org.mockito.BDDMockito.given;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.security.TokenService;
import io.conduit.api.support.ApiSliceTest;
import io.conduit.api.support.SliceMocks;
import io.conduit.api.support.TestUsers;
import io.conduit.core.error.NotFoundException;
import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleDetails;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.web.servlet.MockMvc;

/** The favorite endpoint over MockMvc (RULE-034, RULE-022, RULE-002). */
@ApiSliceTest
class FavoritesControllerTest extends SliceMocks {

  @Autowired MockMvc mvc;
  @Autowired TokenService tokens;

  User bob;
  String token;
  Article article;

  @BeforeEach
  void setUp() {
    bob = TestUsers.user(8, "bob", "bob@example.com");
    given(userServiceMock.findById(8L)).willReturn(Optional.of(bob));
    token = tokens.issue(8L);
    article =
        new Article(TestUsers.user(7, "alice", "a@example.com"), "Dragons", "dragons", "d", "b");
  }

  // RULE-034 POST creates favorite / RULE-022 rendered for the acting user / RULE-002 fields
  @Test
  void postFavoritesAndAnswersTheArticleForTheActingUser() throws Exception {
    given(articleServiceMock.favorite("dragons", bob))
        .willReturn(new ArticleDetails(article, article.getAuthor(), List.of("t"), 1, true));
    mvc.perform(post("/api/articles/dragons/favorite").header("Authorization", "Token " + token))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.favorited").value(true))
        .andExpect(jsonPath("$.article.favoritesCount").value(1))
        .andExpect(jsonPath("$.article.tagList[0]").value("t"))
        .andExpect(jsonPath("$.article.author.username").value("alice"))
        .andExpect(jsonPath("$.article.id").doesNotExist())
        .andExpect(jsonPath("$.article.user_id").doesNotExist());
  }

  // RULE-034 DELETE retires favorite
  @Test
  void deleteUnfavorites() throws Exception {
    given(articleServiceMock.unfavorite("dragons", bob))
        .willReturn(new ArticleDetails(article, article.getAuthor(), List.of(), 0, false));
    mvc.perform(delete("/api/articles/dragons/favorite").header("Authorization", "Token " + token))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.favorited").value(false))
        .andExpect(jsonPath("$.article.favoritesCount").value(0));
  }

  // RULE-034 favorite needs a token; GET is not routed; RULE-022 unknown slug answers 500
  @Test
  void tokenRoutingAndUnknownSlug() throws Exception {
    mvc.perform(post("/api/articles/dragons/favorite"))
        .andExpect(status().isUnauthorized())
        .andExpect(jsonPath("$.errors").value("Unauthorized"));
    verify(articleServiceMock, never()).favorite(any(), any());
    mvc.perform(get("/api/articles/dragons/favorite").header("Authorization", "Token " + token))
        .andExpect(status().isNotFound());
    given(articleServiceMock.favorite("nope", bob)).willThrow(new NotFoundException("article"));
    mvc.perform(post("/api/articles/nope/favorite").header("Authorization", "Token " + token))
        .andExpect(status().isInternalServerError());
  }
}
