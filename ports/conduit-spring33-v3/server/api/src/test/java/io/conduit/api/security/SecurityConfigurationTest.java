package io.conduit.api.security;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.controller.AuthenticationController;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.Import;
import org.springframework.security.test.context.support.WithMockUser;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

/** Deny by default with the legacy 401 body; unknown routes answer 404 as in legacy. */
@ApiWebMvcTest(controllers = AuthenticationController.class)
@Import(SecurityConfigurationTest.ProtectedController.class)
class SecurityConfigurationTest {

  @Autowired MockMvc mvc;

  @RestController
  static class ProtectedController {
    @GetMapping("/probe/protected")
    String hello() {
      return "hello";
    }
  }

  @Test
  void knownRouteWithoutAuthentication_is401WithTheLegacyBody() throws Exception {
    mvc.perform(get("/probe/protected"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true));
  }

  @Test
  void knownRouteWithAuthentication_isServed() throws Exception {
    mvc.perform(
            get("/probe/protected")
                .with(
                    org.springframework.security.test.web.servlet.request
                        .SecurityMockMvcRequestPostProcessors.user("u")))
        .andExpect(status().isOk());
  }

  @Test
  void unknownRouteWithoutAuthentication_is404() throws Exception {
    mvc.perform(get("/api/no-such-route")).andExpect(status().isNotFound());
  }

  @Test
  void unknownMethodOnAKnownRouteWithoutAuthentication_is404() throws Exception {
    mvc.perform(delete("/probe/protected")).andExpect(status().isNotFound());
  }

  @Test
  @WithMockUser
  void unknownRouteWithAuthentication_is404() throws Exception {
    mvc.perform(get("/api/no-such-route")).andExpect(status().isNotFound());
  }

  @Test
  void sessionsAreNotCreated() throws Exception {
    mvc.perform(get("/probe/protected")).andExpect(header().doesNotExist("Set-Cookie"));
  }
}
