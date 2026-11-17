package io.conduit.api;

import io.conduit.api.security.JwtConfiguration;
import io.conduit.api.security.SecurityConfiguration;
import java.lang.annotation.Documented;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.context.annotation.Import;
import org.springframework.core.annotation.AliasFor;
import org.springframework.test.context.ActiveProfiles;

/**
 * A @WebMvcTest slice with the application's own security filter chain, the JWT encoder and
 * decoder, the in-memory user service ({@link WebTestUsers}) and the test profile.
 */
@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Documented
@WebMvcTest
@ActiveProfiles("test")
@Import({SecurityConfiguration.class, JwtConfiguration.class, WebTestUsers.class})
public @interface ApiWebMvcTest {

  @AliasFor(annotation = WebMvcTest.class, attribute = "controllers")
  Class<?>[] controllers() default {};
}
