package io.conduit.api.support;

import io.conduit.api.config.ConduitProperties;
import io.conduit.api.security.JwtConfig;
import io.conduit.api.security.LegacyAuthenticationEntryPoint;
import io.conduit.api.security.SecurityConfig;
import io.conduit.api.security.TokenService;
import io.conduit.api.security.UserJwtAuthenticationConverter;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.TestPropertySource;

/** A {@code @WebMvcTest} slice with the real security chain and token handling. */
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@WebMvcTest
@Import({
  SecurityConfig.class,
  JwtConfig.class,
  TokenService.class,
  LegacyAuthenticationEntryPoint.class,
  UserJwtAuthenticationConverter.class
})
@EnableConfigurationProperties(ConduitProperties.class)
@TestPropertySource(properties = "conduit.secret=" + ApiSliceTest.SECRET)
public @interface ApiSliceTest {
  String SECRET = "slice-test-signing-secret-0123456789abcdef";
}
