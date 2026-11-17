package io.conduit.api.error;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.core.model.Article;
import io.conduit.core.model.User;
import io.conduit.core.service.ArticleChanges;
import io.conduit.core.service.ArticleDraft;
import io.conduit.core.service.ArticleService;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryArticleRepository;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import io.conduit.core.testing.PlainTextPasswordEncoder;
import java.util.List;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.TestConfiguration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Import;
import org.springframework.http.MediaType;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

/**
 * RULE-006, RULE-009 and RULE-010 through the 422 mapping: the real domain services (over in-memory
 * repositories) behind a probe controller, so a domain validation failure is observed as the HTTP
 * status and field map a client gets. The real endpoints are added by later changes.
 */
@ApiWebMvcTest
@Import({DomainValidationHttpTest.Probe.class, DomainValidationHttpTest.Services.class})
@WithMockUser
class DomainValidationHttpTest {

  @TestConfiguration
  static class Services {
    @Bean
    InMemoryUserRepository userRepository() {
      return new InMemoryUserRepository();
    }

    @Bean
    UserService userService(InMemoryUserRepository users) {
      return new UserService(users, new PlainTextPasswordEncoder());
    }

    @Bean
    InMemoryArticleRepository articleRepository() {
      return new InMemoryArticleRepository();
    }

    @Bean
    ArticleService articleService(InMemoryArticleRepository articles) {
      return new ArticleService(articles, new InMemoryTagRepository());
    }
  }

  @RestController
  static class Probe {
    private final UserService users;
    private final ArticleService articles;
    private final InMemoryArticleRepository articleRows;
    private final InMemoryUserRepository userRows;

    Probe(
        UserService users,
        ArticleService articles,
        InMemoryArticleRepository articleRows,
        InMemoryUserRepository userRows) {
      this.users = users;
      this.articles = articles;
      this.articleRows = articleRows;
      this.userRows = userRows;
    }

    @PostMapping("/probe/users")
    Long register(@RequestBody NewUser user) {
      return users.register(user).getId();
    }

    @PostMapping("/probe/articles")
    String create(@RequestBody ArticleDraft draft) {
      User author = userRows.findByUsername("author").orElseThrow();
      return articles.create(author, draft).getSlug();
    }

    @PutMapping("/probe/articles/{slug}")
    String update(@PathVariable String slug, @RequestBody ArticleChanges changes) {
      Article article = articleRows.findBySlug(slug).orElseThrow();
      return articles.update(article, changes).getSlug();
    }
  }

  @Autowired MockMvc mvc;
  @Autowired InMemoryUserRepository userRows;
  @Autowired InMemoryArticleRepository articleRows;
  @Autowired UserService users;
  @Autowired ArticleService articles;

  @BeforeEach
  void author() {
    if (userRows.findByUsername("author").isEmpty()) {
      users.register(new NewUser("author", "author@example.com", "pw"));
    }
  }

  private org.springframework.test.web.servlet.ResultActions postJson(String path, String json)
      throws Exception {
    return mvc.perform(post(path).contentType(MediaType.APPLICATION_JSON).content(json));
  }

  // RULE-006

  @ParameterizedTest(name = "blank {0}")
  @CsvSource(
      delimiter = '|',
      value = {
        "username | {\"username\":\"\",\"email\":\"b1@example.com\",\"password\":\"pw\"}",
        "email    | {\"username\":\"b2\",\"email\":\" \",\"password\":\"pw\"}",
        "password | {\"username\":\"b3\",\"email\":\"b3@example.com\",\"password\":\"\"}",
      })
  void blankRequiredField_is422WithErrors(String field, String json) throws Exception {
    postJson("/probe/users", json)
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$." + field).isArray());
  }

  @Test
  void duplicateEmailOnCreate_is422WithErrors() throws Exception {
    postJson(
            "/probe/users",
            "{\"username\":\"r006\",\"email\":\"r006@example.com\",\"password\":\"pw\"}")
        .andExpect(status().isOk());
    postJson(
            "/probe/users",
            "{\"username\":\"r006c\",\"email\":\"r006@example.com\",\"password\":\"pw\"}")
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$.email").isArray())
        .andExpect(jsonPath("$.username").doesNotExist());
  }

  @Test
  void duplicateUsernameOnCreate_is422WithErrors() throws Exception {
    postJson(
            "/probe/users",
            "{\"username\":\"r006u\",\"email\":\"r006u@example.com\",\"password\":\"pw\"}")
        .andExpect(status().isOk());
    postJson(
            "/probe/users",
            "{\"username\":\"r006u\",\"email\":\"r006b@example.com\",\"password\":\"pw\"}")
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$.username").isArray());
    assertThat(userRows.findByEmail("r006b@example.com")).isEmpty();
  }

  // RULE-009

  @ParameterizedTest(name = "blank {0} on create")
  @CsvSource(
      delimiter = '|',
      value = {
        "title       | {\"title\":\"\",\"description\":\"d\",\"body\":\"b\",\"tagList\":[]}",
        "description | {\"title\":\"R009 a\",\"description\":\"\",\"body\":\"b\",\"tagList\":[]}",
        "body        | {\"title\":\"R009 b\",\"description\":\"d\",\"tagList\":[]}",
      })
  void blankFieldOnCreate_is422WithErrors(String field, String json) throws Exception {
    postJson("/probe/articles", json)
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$." + field).isArray());
  }

  @ParameterizedTest(name = "blank {0} on update")
  @CsvSource(
      delimiter = '|',
      value = {
        "title       | {\"title\":\"\"}",
        "description | {\"description\":\" \"}",
        "body        | {\"body\":\"\"}",
      })
  void blankFieldOnUpdate_is422WithErrors(String field, String json) throws Exception {
    if (articleRows.findBySlug("r009-valid-article").isEmpty()) {
      articles.create(
          userRows.findByUsername("author").orElseThrow(),
          new ArticleDraft("R009 valid article", "d", "b", List.of()));
    }
    mvc.perform(
            put("/probe/articles/r009-valid-article")
                .contentType(MediaType.APPLICATION_JSON)
                .content(json))
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$." + field).isArray());
  }

  // RULE-010

  @Test
  void duplicateTitleOnCreate_is422WithErrors() throws Exception {
    String json =
        "{\"title\":\"R010 Dup Title\",\"description\":\"d\",\"body\":\"b\",\"tagList\":[]}";
    postJson("/probe/articles", json).andExpect(status().isOk());
    postJson("/probe/articles", json)
        .andExpect(status().isUnprocessableEntity())
        .andExpect(jsonPath("$.title").isArray());
  }
}
