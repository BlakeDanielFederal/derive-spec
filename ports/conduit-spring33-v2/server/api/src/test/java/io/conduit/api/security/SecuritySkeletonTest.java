package io.conduit.api.security;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import io.conduit.api.config.ConduitProperties;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.web.servlet.MockMvc;

/** The filter chain denies by default with the legacy 401 body and creates no session. */
@WebMvcTest
@Import({SecurityConfig.class, LegacyAuthenticationEntryPoint.class})
@EnableConfigurationProperties(ConduitProperties.class)
@TestPropertySource(properties = "conduit.secret=0123456789abcdef0123456789abcdef")
class SecuritySkeletonTest {

  @Autowired MockMvc mvc;

  @Test
  void unlistedRouteWithoutTokenGivesLegacy401() throws Exception {
    mvc.perform(get("/api/anything"))
        .andExpect(status().isUnauthorized())
        .andExpect(content().json("{\"errors\":\"Unauthorized\"}", true))
        .andExpect(header().doesNotExist("Set-Cookie"));
  }
}
