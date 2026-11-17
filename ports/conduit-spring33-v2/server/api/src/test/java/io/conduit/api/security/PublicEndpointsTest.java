package io.conduit.api.security;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;

/** RULE-049: exactly login, registration, profile show and the tag list are open. */
class PublicEndpointsTest {

  static boolean open(String method, String path) {
    MockHttpServletRequest request = new MockHttpServletRequest(method, path);
    request.setServletPath(path);
    return PublicEndpoints.MATCHER.matches(request);
  }

  @Test
  void legacyExemptionsAreOpen() {
    assertThat(open("POST", "/api/auth/login")).isTrue();
    assertThat(open("POST", "/api/users")).isTrue();
    assertThat(open("GET", "/api/profiles/jake")).isTrue();
    assertThat(open("GET", "/api/tags")).isTrue();
  }

  @Test
  void everythingElseIsProtected() {
    assertThat(open("GET", "/api/user")).isFalse();
    assertThat(open("PUT", "/api/user")).isFalse();
    assertThat(open("POST", "/api/profiles/jake/follow")).isFalse();
    assertThat(open("DELETE", "/api/profiles/jake/follow")).isFalse();
    assertThat(open("GET", "/api/articles")).isFalse();
    assertThat(open("POST", "/api/tags")).isFalse();
  }
}
