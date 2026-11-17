package io.conduit.config;

import org.junit.jupiter.api.Nested;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ConfigurableApplicationContext;
import org.springframework.core.env.Environment;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

/** RULE-080: the test profile loads everything at boot only when CI is non-blank. */
class CiEagerLoadingTest {

    // RULE-080 CI variable set
    @Nested
    @SpringBootTest(properties = "CI=true")
    @ActiveProfiles("test")
    class CiSet {

        @Autowired
        ConfigurableApplicationContext context;

        @Autowired
        Environment env;

        @Test
        void eagerLoadingEnabled() {
            assertThat(env.getProperty("spring.main.lazy-initialization", Boolean.class)).isFalse();
            assertThat(context.getBeanFactory().containsSingleton("commentsController")).isTrue();
        }
    }

    // RULE-080 CI variable absent or blank
    @Nested
    @SpringBootTest(properties = "CI=  ")
    @ActiveProfiles("test")
    class CiBlank {

        @Autowired
        ConfigurableApplicationContext context;

        @Autowired
        Environment env;

        @Test
        void eagerLoadingNotEnabled() {
            assertThat(env.getProperty("spring.main.lazy-initialization", Boolean.class)).isTrue();
            assertThat(context.getBeanFactory().containsSingleton("commentsController")).isFalse();
        }
    }
}
