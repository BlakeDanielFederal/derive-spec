package io.conduit.api.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.WebTestDomain;
import io.conduit.api.security.TokenService;
import io.conduit.core.model.Tag;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryTagRepository;
import io.conduit.core.testing.InMemoryUserRepository;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;

/** derive-tags RULE-042: {@code GET /api/tags} gives every tag name to anyone. */
@ApiWebMvcTest(controllers = TagsController.class)
@Import(WebTestDomain.class)
class TagsControllerTest {

  private static final String ALL = "{\"tags\":[\"Zeta\",\"_under\",\"alpha\",\"beta\"]}";

  @Autowired MockMvc mvc;
  @Autowired InMemoryTagRepository tagRows;
  @Autowired InMemoryUserRepository userRows;
  @Autowired UserService users;
  @Autowired TokenService tokens;

  @BeforeEach
  void tags() {
    tagRows.clear();
    userRows.clear();
    for (String name : new String[] {"beta", "alpha", "_under", "Zeta"}) {
      tagRows.save(new Tag(name));
    }
  }

  @Test
  void unauthenticatedRequest_getsEveryTagName() throws Exception {
    mvc.perform(get("/api/tags")).andExpect(status().isOk()).andExpect(content().json(ALL, true));
  }

  @Test
  void authenticatedRequest_getsTheSameList() throws Exception {
    String token =
        "Bearer " + tokens.issue(users.register(new NewUser("tagger", "tagger@x.com", "pw")));

    mvc.perform(get("/api/tags").header("Authorization", token))
        .andExpect(status().isOk())
        .andExpect(content().json(ALL, true));
  }

  @Test
  void aTokenIsNotEvenRead_soABadOneDoesNotMatter() throws Exception {
    mvc.perform(get("/api/tags").header("Authorization", "Bearer not-a-jwt"))
        .andExpect(status().isOk())
        .andExpect(content().json(ALL, true));
  }
}
