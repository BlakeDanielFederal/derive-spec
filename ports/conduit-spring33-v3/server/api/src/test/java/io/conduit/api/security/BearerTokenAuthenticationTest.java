package io.conduit.api.security;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.ApiWebMvcTest;
import io.conduit.api.config.ConduitProperties;
import io.conduit.api.controller.CurrentUserController;
import io.conduit.api.controller.UsersController;
import io.conduit.core.model.User;
import io.conduit.core.service.NewUser;
import io.conduit.core.service.UserService;
import io.conduit.core.testing.InMemoryUserRepository;
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.JwsHeader;
import org.springframework.security.oauth2.jwt.JwtClaimsSet;
import org.springframework.security.oauth2.jwt.JwtEncoder;
import org.springframework.security.oauth2.jwt.JwtEncoderParameters;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.ResultActions;

/**
 * RULE-004: every non-exempt endpoint needs a valid token for an existing user; any failure is 401
 * {"errors":"Unauthorized"}. The token is the last word of the Authorization header.
 */
@ApiWebMvcTest(controllers = {CurrentUserController.class, UsersController.class})
class BearerTokenAuthenticationTest {

  private static final String UNAUTHORIZED = "{\"errors\":\"Unauthorized\"}";

  @Autowired MockMvc mvc;
  @Autowired TokenService tokens;
  @Autowired JwtEncoder encoder;
  @Autowired UserService users;
  @Autowired InMemoryUserRepository userRows;
  @Autowired ConduitProperties properties;

  private User jo;

  @BeforeEach
  void registerJo() {
    userRows.clear();
    jo = users.register(new NewUser("jo", "jo@example.com", "pw"));
  }

  private ResultActions current(String authorization) throws Exception {
    return authorization == null
        ? mvc.perform(get("/api/user"))
        : mvc.perform(get("/api/user").header("Authorization", authorization));
  }

  @ParameterizedTest(name = "\"{0} <token>\"")
  @ValueSource(strings = {"Bearer ", "Token ", "", "anything at all ", "Bearer   "})
  void validToken_anySchemePrefix_proceedsAsThatUser(String prefix) throws Exception {
    current(prefix + tokens.issue(jo))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.user.username").value("jo"));
  }

  @Test
  void missingAuthorizationHeader_is401NotAServerError() throws Exception {
    current(null)
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @ParameterizedTest(name = "\"{0}\"")
  @ValueSource(strings = {"", "Bearer", "Bearer not.a.token", "Bearer garbage"})
  void emptyOrMalformedToken_is401(String header) throws Exception {
    current(header)
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void tokenFollowedByAnotherWord_is401_becauseOnlyTheLastWordIsTheToken() throws Exception {
    current("Bearer " + tokens.issue(jo) + " extra")
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void badlySignedToken_is401() throws Exception {
    ConduitProperties other =
        TokenServiceTest.properties("some-other-signing-secret-0123456789abcdef");
    String forged =
        new TokenService(new JwtConfiguration().jwtEncoder(other), other, Clock.systemUTC())
            .issue(jo);

    current("Bearer " + forged)
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void expiredToken_is401() throws Exception {
    Instant issued = Instant.now().minus(Duration.ofHours(49));
    String expired =
        new TokenService(encoder, properties, Clock.fixed(issued, ZoneOffset.UTC)).issue(jo);

    current("Bearer " + expired)
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void userNoLongerExists_is401() throws Exception {
    String token = tokens.issue(jo);
    userRows.delete(jo);

    current("Bearer " + token)
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void tokenWithoutUserId_is401() throws Exception {
    String token = sign(JwtClaimsSet.builder().expiresAt(Instant.now().plusSeconds(600)).build());

    current("Bearer " + token)
        .andExpect(status().isUnauthorized())
        .andExpect(content().json(UNAUTHORIZED, true));
  }

  @Test
  void tokenWithANonNumericUserId_is401() throws Exception {
    String token =
        sign(
            JwtClaimsSet.builder()
                .claim("user_id", "jo")
                .expiresAt(Instant.now().plusSeconds(600))
                .build());

    current("Bearer " + token).andExpect(status().isUnauthorized());
  }

  @Test
  void exemptEndpoint_ignoresABadToken() throws Exception {
    mvc.perform(
            post("/api/users")
                .header("Authorization", "Bearer not.a.token")
                .contentType(MediaType.APPLICATION_JSON)
                .content(
                    "{\"user\":{\"username\":\"ann\",\"email\":\"ann@example.com\","
                        + "\"password\":\"pw\"}}"))
        .andExpect(status().isCreated());
  }

  @Test
  void badTokenOnAnUnknownRoute_is404AsInLegacy() throws Exception {
    mvc.perform(get("/api/no-such-route").header("Authorization", "Bearer not.a.token"))
        .andExpect(status().isNotFound());
  }

  private String sign(JwtClaimsSet claims) {
    return encoder
        .encode(JwtEncoderParameters.from(JwsHeader.with(MacAlgorithm.HS256).build(), claims))
        .getTokenValue();
  }
}
