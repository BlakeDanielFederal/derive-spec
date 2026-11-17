package io.conduit.api.controller;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.patch;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.put;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.security.TokenService;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.MockHttpServletRequestBuilder;

/**
 * RULE-041: the user routes are only login, sign-up, current user and update; user show, update by
 * id and delete, and comment edit, match no route (404, with or without a token).
 */
@ApiWebMvcTest(
    controllers = {
      AuthenticationController.class,
      UsersController.class,
      CurrentUserController.class
    })
class RouteSurfaceTest {

  @Autowired MockMvc mvc;
  @Autowired io.conduit.core.testing.InMemoryUserRepository userRows;
  @Autowired TokenService tokens;
  @Autowired UserService users;

  private String auth;

  @BeforeEach
  void token() {
    userRows.clear();
    auth = "Bearer " + tokens.issue(users.register(new NewUser("jo", "jo@example.com", "pw")));
  }

  private void notRouted(MockHttpServletRequestBuilder request) throws Exception {
    mvc.perform(request).andExpect(status().isNotFound());
    mvc.perform(request.header("Authorization", auth)).andExpect(status().isNotFound());
  }

  @Test
  void matchingRoutes_areDispatched() throws Exception {
    mvc.perform(get("/api/user").header("Authorization", auth)).andExpect(status().isOk());
    mvc.perform(
            post("/api/auth/login")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"email\":\"jo@example.com\",\"password\":\"pw\"}"))
        .andExpect(status().isOk());
  }

  @Test
  void userUpdateOrDeleteById_isNotRoutable() throws Exception {
    notRouted(delete("/api/users/jo"));
    notRouted(put("/api/users/jo").contentType(MediaType.APPLICATION_JSON).content("{}"));
    notRouted(patch("/api/users/1"));
    notRouted(delete("/api/user"));
    notRouted(patch("/api/user").contentType(MediaType.APPLICATION_JSON).content("{}"));
  }

  @Test
  void userShow_isNotServed() throws Exception {
    // Legacy routes users#show but has no such action: 404 either way.
    notRouted(get("/api/users/1"));
  }

  @Test
  void commentEdit_isNotRoutable() throws Exception {
    notRouted(put("/api/articles/a-slug/comments/1"));
    notRouted(patch("/api/articles/a-slug/comments/1"));
    notRouted(get("/api/articles/a-slug/comments/1/edit"));
  }

  @Test
  void loginOnlyAcceptsPost() throws Exception {
    notRouted(get("/api/auth/login"));
  }
}
