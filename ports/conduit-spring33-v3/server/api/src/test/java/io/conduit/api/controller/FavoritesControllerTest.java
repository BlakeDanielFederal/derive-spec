package io.conduit.api.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.WebTestDomain;
import io.conduit.api.security.TokenService;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;

/**
 * derive-article-favorites over HTTP: {@code POST} and {@code DELETE /api/articles/:slug/favorite}
 * (RULE-018, RULE-019) and the favorite fields of the article JSON (RULE-003).
 */
@ApiWebMvcTest(controllers = {ArticlesController.class, FavoritesController.class})
@Import(WebTestDomain.class)
class FavoritesControllerTest {

  @Autowired MockMvc mvc;
  @Autowired InMemoryUserRepository userRows;
  @Autowired InMemoryArticleRepository articleRows;
  @Autowired InMemoryTagRepository tagRows;
  @Autowired UserService users;
  @Autowired TokenService tokens;

  private String author;
  private String reader;

  @BeforeEach
  void setUp() throws Exception {
    userRows.clear();
    articleRows.clear();
    tagRows.clear();
    author = token("fauthor");
    reader = token("freader");
    mvc.perform(
            post("/api/articles")
                .header("Authorization", author)
                .contentType(MediaType.APPLICATION_JSON)
                .content(
                    "{\"article\":{\"title\":\"Fav Me\",\"description\":\"d\",\"body\":\"b\","
                        + "\"tagList\":[\"t1\",\"t2\"]}}"))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.favorited").value(false))
        .andExpect(jsonPath("$.article.favoritesCount").value(0));
  }

  private String token(String name) {
    return "Bearer " + tokens.issue(users.register(new NewUser(name, name + "@x.com", "pw")));
  }

  // RULE-018

  @Test
  void firstFavorite_answersTheArticleFavoritedWithCountOne() throws Exception {
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", reader))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.slug").value("fav-me"))
        .andExpect(jsonPath("$.article.favorited").value(true))
        .andExpect(jsonPath("$.article.favoritesCount").value(1));
  }

  @Test
  void repeatedFavorite_keepsTheCountAtOne() throws Exception {
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", reader));
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", reader))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.favoritesCount").value(1));
  }

  @Test
  void authorFavoritesOwnArticle() throws Exception {
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", author))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.favorited").value(true))
        .andExpect(jsonPath("$.article.favoritesCount").value(1));
  }

  @Test
  void favoriteNeedsAToken_andAnUnknownSlugIs500AsLegacy() throws Exception {
    mvc.perform(post("/api/articles/fav-me/favorite")).andExpect(status().isUnauthorized());
    mvc.perform(delete("/api/articles/fav-me/favorite")).andExpect(status().isUnauthorized());
    mvc.perform(post("/api/articles/nope/favorite").header("Authorization", reader))
        .andExpect(status().isInternalServerError());
    mvc.perform(delete("/api/articles/nope/favorite").header("Authorization", reader))
        .andExpect(status().isInternalServerError());
  }

  // RULE-019

  @Test
  void unfavorite_removesTheReadersFavorite() throws Exception {
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", author));
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", reader));

    mvc.perform(delete("/api/articles/fav-me/favorite").header("Authorization", reader))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.favorited").value(false))
        .andExpect(jsonPath("$.article.favoritesCount").value(1));
  }

  @Test
  void unfavoriteNeverFavorited_is200AndChangesNothing() throws Exception {
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", author));

    mvc.perform(delete("/api/articles/fav-me/favorite").header("Authorization", reader))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.article.favorited").value(false))
        .andExpect(jsonPath("$.article.favoritesCount").value(1));
  }

  // RULE-003

  @Test
  void viewerFlag_isPerViewer_onTheSingleArticleRoutes() throws Exception {
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", reader));

    mvc.perform(get("/api/articles/fav-me").header("Authorization", reader))
        .andExpect(jsonPath("$.article.favorited").value(true))
        .andExpect(jsonPath("$.article.favoritesCount").value(1));
    mvc.perform(get("/api/articles/fav-me").header("Authorization", author))
        .andExpect(jsonPath("$.article.favorited").value(false))
        .andExpect(jsonPath("$.article.favoritesCount").value(1));
  }

  @Test
  void articleJson_hasTheTagListAndNeitherIdNorUserId() throws Exception {
    mvc.perform(post("/api/articles/fav-me/favorite").header("Authorization", reader))
        .andExpect(jsonPath("$.article.tagList[0]").value("t1"))
        .andExpect(jsonPath("$.article.tagList[1]").value("t2"))
        .andExpect(jsonPath("$.article.id").doesNotExist())
        .andExpect(jsonPath("$.article.user_id").doesNotExist())
        .andExpect(jsonPath("$.article.author.username").value("fauthor"));
  }
}
