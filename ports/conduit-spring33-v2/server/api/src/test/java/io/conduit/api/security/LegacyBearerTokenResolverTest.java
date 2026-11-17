package io.conduit.api.security;

import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;

/** RULE-042: the Authorization header forms legacy accepts. */
class LegacyBearerTokenResolverTest {

  final LegacyBearerTokenResolver resolver = new LegacyBearerTokenResolver(request -> false);

  static MockHttpServletRequest withHeader(String value) {
    MockHttpServletRequest request = new MockHttpServletRequest("GET", "/api/user");
    if (value != null) {
      request.addHeader("Authorization", value);
    }
    return request;
  }

  @Test
  void bearerTokenAndBareFormsAreAccepted() {
    assertThat(resolver.resolve(withHeader("Bearer abc.def.ghi"))).isEqualTo("abc.def.ghi");
    assertThat(resolver.resolve(withHeader("Token abc.def.ghi"))).isEqualTo("abc.def.ghi");
    assertThat(resolver.resolve(withHeader("token  abc.def.ghi"))).isEqualTo("abc.def.ghi");
    assertThat(resolver.resolve(withHeader("abc.def.ghi"))).isEqualTo("abc.def.ghi");
  }

  @Test
  void missingHeaderResolvesToNoToken() {
    assertThat(resolver.resolve(withHeader(null))).isNull();
  }

  @Test
  void schemeWithoutTokenIsAnInvalidToken() {
    assertThatThrownBy(() -> resolver.resolve(withHeader("Bearer")))
        .isInstanceOf(InvalidBearerTokenException.class);
    assertThatThrownBy(() -> resolver.resolve(withHeader("Bearer ")))
        .isInstanceOf(InvalidBearerTokenException.class);
  }

  @Test
  void requestsThatSkipAuthenticationAreNotRead() {
    LegacyBearerTokenResolver skipping = new LegacyBearerTokenResolver(request -> true);
    assertThat(skipping.resolve(withHeader("Bearer abc.def.ghi"))).isNull();
  }
}
